"""Rules shared by the planner and the validator: trip description, the fixed day rules,
and opening-hours parsing. Parsing is strict on purpose: anything not fully understood
returns None (= unknown), because a guessed timetable is worse than "not enough data"."""
import datetime
import html
import re
from dataclasses import dataclass

# Day rules. The durations are ASSUMPTIONS, not evidence: the store has no visit-length data yet.
VISIT_MIN = 60                      # assumed length of every attraction visit
LUNCH_MIN = 60
LUNCH_FROM, LUNCH_TO = 720, 840     # lunch must start between 12:00 and 14:00
REST_MIN = 45                       # rest straight after lunch when the party has under-6s or elders


def hm(text):
    h, m = text.split(':')
    return int(h) * 60 + int(m)


def fmt(minutes):
    return '%02d:%02d' % divmod(minutes, 60)


@dataclass(frozen=True)
class Trip:
    date: str                       # ISO date of the day to plan
    start: str = '09:00'
    end: str = '19:00'
    adults: int = 2
    child_ages: tuple = ()
    elders: int = 0
    wheelchair: bool = False
    diet: str = None                # vegetarian | vegan | jain | halal
    interests: tuple = ()           # history, museum, religious, nature, kids, shopping
    avoid: tuple = ()               # place ids
    must_see: tuple = ()            # place ids

    @property
    def weekday(self):
        return datetime.date.fromisoformat(self.date).weekday()

    @property
    def start_min(self):
        return hm(self.start)

    @property
    def end_min(self):
        return hm(self.end)

    @property
    def rest_min(self):
        return REST_MIN if self.elders or any(a < 6 for a in self.child_ages) else 0

    @property
    def lunch_window(self):
        """(earliest, latest) lunch start that fits the day, or None when the day misses the lunch slot."""
        lo, hi = max(self.start_min, LUNCH_FROM), min(LUNCH_TO, self.end_min - LUNCH_MIN - self.rest_min)
        return (lo, hi) if lo <= hi else None


DAYS = ['Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa', 'Su']
_D = '(?:Mo|Tu|We|Th|Fr|Sa|Su|PH)'
_RULE = re.compile(rf'[,\s]*((?:{_D}(?:\s*-\s*{_D})?[,\s]*)+)?((?:\d\d?:\d\d\s*-\s*\d\d?:\d\d[,\s]*)+|off|closed)[,\s]*')


def _days(text):
    if not text:
        return set(range(7))
    out = set()
    for a, b in re.findall(rf'({_D})(?:\s*-\s*({_D}))?', text):
        if 'PH' in (a, b):  # public holidays are not modelled
            continue
        i, j = DAYS.index(a), DAYS.index(b or a)
        out |= {d % 7 for d in range(i, j + 1 if j >= i else j + 8)}
    return out


def parse_hours(s):
    """OSM opening_hours subset -> {weekday 0=Mon..6=Sun: [(open_min, close_min), ...]}.
    A close time at or before the open time means past midnight (close_min > 1440).
    Returns None if any part of the string is not understood. PH rules are ignored."""
    s = s.strip()
    if s == '24/7':
        return {d: [(0, 1440)] for d in range(7)}
    week, seen = {d: [] for d in range(7)}, False
    for rule in s.split(';'):
        rule = re.sub(r'\s+open$', '', rule.strip())
        pos = 0
        while pos < len(rule):
            m = _RULE.match(rule, pos)
            if not m:
                return None
            pos = m.end()
            spans = []
            for a, b, c, d in re.findall(r'(\d\d?):(\d\d)\s*-\s*(\d\d?):(\d\d)', m.group(2)):
                start, end = int(a) * 60 + int(b), int(c) * 60 + int(d)
                if start > 1440 or end > 1440 or int(b) > 59 or int(d) > 59:
                    return None
                spans.append((start, end if end > start else end + 1440))
            for day in _days(m.group(1)):
                week[day] = spans
            seen = True
    return week if seen else None


_WD = {'mon': 'Mo', 'tue': 'Tu', 'wed': 'We', 'thu': 'Th', 'fri': 'Fr', 'sat': 'Sa', 'sun': 'Su'}
_DAYW = r'(mon|tue|wed|thu|fri|sat|sun)[a-z]*'
_T = r'(?:\d{1,2}(?::\d\d)?\s*(?:am|pm)?|noon)'
_TR = rf'({_T})\s*-\s*({_T})'


def _minutes(t, suffix):
    if t == 'noon':
        return 720
    m = re.fullmatch(r'(\d{1,2})(?::(\d\d))?\s*(am|pm)?', t)
    h, mins, ap = int(m.group(1)), int(m.group(2) or 0), m.group(3) or suffix
    if ap is None:
        return h * 60 + mins if m.group(2) and h <= 24 else None  # bare "10" is ambiguous
    if not 1 <= h <= 12:
        return None
    return (h % 12 + (12 if ap == 'pm' else 0)) * 60 + mins


def wikivoyage_hours(text):
    """Free-text hours from a Wikivoyage listing -> OSM opening_hours string, or None.
    Only plain "days + time ranges + closed <day>" wording is accepted; any leftover
    words (prayer breaks, show times, "daytime") make the whole text unknown."""
    t = html.unescape(text).lower().replace('–', '-').replace('—', '-')
    closed, ph_off = set(), ''
    if re.search(r',?\s*closed on (national|public) holidays', t):
        t, ph_off = re.sub(r',?\s*closed on (national|public) holidays', ' ', t), '; PH off'

    def _closed(m):
        closed.add(_WD[m.group(1) or m.group(2)])
        return ' '
    t = re.sub(rf'[,(]?\s*(?:closed(?: on)? {_DAYW}|{_DAYW} closed)\s*\)?', _closed, t)
    t = re.sub(r'\(all days\)|daily|every day', ' ', t).strip(' ,.')
    days = set(DAYS)
    m = re.match(rf'((?:{_DAYW}(?:\s*-\s*{_DAYW})?[\s,]+)+)', t)
    if m:
        osm_days = re.sub(_DAYW, lambda d: _WD[d.group(1)], m.group(1))
        days, t = {DAYS[d] for d in _days(osm_days)}, t[m.end():]
    if t in ('24 hours', '24 hrs'):
        spans = ['00:00-24:00']
    else:
        if not re.fullmatch(rf'{_TR}(?:\s*(?:,|and)\s*{_TR})*', t):
            return None
        spans = []
        for a, b in re.findall(_TR, t):
            suffix = (re.search(r'am|pm', b) or [None])[0]
            start, end = _minutes(a, suffix), _minutes(b, None)
            if start is None or end is None or end <= start:
                return None
            spans.append('%02d:%02d-%02d:%02d' % (*divmod(start, 60), *divmod(end, 60)))
    open_days = [d for d in DAYS if d in days and d not in closed]
    if not open_days:
        return None
    off = ''.join(f'; {d} off' for d in DAYS if d in closed)
    return f"{','.join(open_days)} {','.join(spans)}{off}{ph_off}"
