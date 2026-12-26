#!/usr/bin/env python3
"""Day planner: hard filters -> transparent formula ranker -> OR-Tools day solver.

    python planner.py --date 2027-01-09 --start 09:00 --end 19:00 --adults 2 --children 4 --elders 1 \\
        --diet vegetarian --interests history,museum

Places come only from the database. A place with no usable opening hours is never scheduled.
"""
import argparse
import datetime
import math
import pathlib
import sqlite3

from ortools.sat.python import cp_model

from rules import LUNCH_MIN, VISIT_MIN, Trip, fmt, parse_hours

ROOT = pathlib.Path(__file__).parent
DB = ROOT / 'data' / 'planner.db'
DAY_NAMES = ['Mondays', 'Tuesdays', 'Wednesdays', 'Thursdays', 'Fridays', 'Saturdays', 'Sundays']
MAX_ATTRACTIONS = 25      # the solver looks at the top-ranked attractions only
EATERY_BONUS = 500        # lunch at an eatery with evidence is worth about one mid-ranked attraction

# The ranker: score = sum(weight * feature), every feature in 0..1. Only features the data supports.
WEIGHTS = {'interest': 0.40, 'notability': 0.25, 'verification': 0.15, 'sources': 0.10, 'freshness': 0.10}
LEVEL_SCORE = {'field-verified': 1.0, 'official-source': 0.75, 'desk-researched': 0.5, 'seed-only': 0.25}
DIET_TAG = {'vegetarian': 'diet_vegetarian', 'vegan': 'diet_vegan', 'jain': 'diet_jain', 'halal': 'diet_halal'}


def open_db(path=DB):
    """Open the database, building it from the committed seed on first use."""
    fresh = not pathlib.Path(path).exists()
    db = sqlite3.connect(path)
    if fresh:
        db.executescript((ROOT / 'data' / 'seed.sql').read_text())
    return db


def load_places(db):
    """Every place with its best fact per key (known values first, then the source register's rank)."""
    places = {}
    for pid, name, kind, cat, level, key, value, raw, sid, source, url, retrieved, observed in db.execute(
            '''SELECT p.id, p.name, p.kind, p.category, p.verification_level, f.key, f.value, f.raw_value,
                      s.id, s.name, f.source_url, f.retrieved_on, f.observed_on
               FROM place p JOIN fact f ON f.place_id = p.id JOIN source s ON s.id = f.source_id
               ORDER BY p.id, f.key, f.value IS NULL, s.rank'''):
        p = places.setdefault(pid, {'id': pid, 'name': name, 'kind': kind, 'category': set(cat.split(',')),
                                    'level': level, 'facts': {}, 'sources': set(), 'dates': []})
        p['facts'].setdefault(key, {'value': value, 'raw': raw, 'source': source, 'url': url,
                                    'retrieved': retrieved, 'observed': observed})
        p['sources'].add(sid)
        # the source's own date; an official page read live counts as observed on the day it was fetched
        p['dates'].append(observed or (retrieved if sid.startswith('official') else None))
    return list(places.values())


def windows(p, trip):
    """[(earliest start, latest start)] for this place on the trip day; [] when it cannot be fitted."""
    f = p['facts']
    if p['kind'] == 'eatery':
        if not trip.lunch_window:
            return []
        (lo, hi), dur = trip.lunch_window, LUNCH_MIN + trip.rest_min
    else:
        lo, hi, dur = trip.start_min, trip.end_min - VISIT_MIN, VISIT_MIN
    if f.get('last_entry', {}).get('value'):
        h, m = f['last_entry']['value'].split(':')
        hi = min(hi, int(h) * 60 + int(m))
    spans = parse_hours(f['opening_hours']['value'])[trip.weekday]
    return [(max(a, lo), min(b - dur, hi)) for a, b in spans if max(a, lo) <= min(b - dur, hi)]


def exclusion_reason(p, trip):
    """Why a hard filter removes this place, or None. The first rule that applies wins."""
    f = p['facts']
    if p['id'] in trip.avoid:
        return 'On your must-avoid list'
    h = f.get('opening_hours')
    if not h:
        return 'Not enough data: no opening hours in any source'
    if h['value'] is None:
        return f'Not enough data: hours not machine-readable ("{h["raw"]}", {h["source"]})'
    if not parse_hours(h['value'])[trip.weekday]:
        return f'Closed on {DAY_NAMES[trip.weekday]} ({h["source"]}, retrieved {h["retrieved"]})'
    if trip.wheelchair:
        w = f.get('wheelchair')
        if not w:
            return 'Not enough evidence for wheelchair access'
        if w['value'] != 'yes':
            return f'Wheelchair access is "{w["value"]}" ({w["source"]}, retrieved {w["retrieved"]})'
    if p['kind'] == 'eatery' and trip.diet:
        d = f.get(DIET_TAG[trip.diet])
        if not d:
            return f'Not enough evidence that it serves {trip.diet} food'
        if d['value'] not in ('yes', 'only'):
            return f'{trip.diet} food: "{d["value"]}" ({d["source"]}, retrieved {d["retrieved"]})'
    if p['kind'] == 'eatery' and not trip.lunch_window:
        return 'No lunch slot inside this trip\'s hours'
    if not windows(p, trip):
        return f'Open hours ({h["value"]}) do not fit your day'
    return None


def hard_filter(places, trip):
    """-> (kept places, [(place, reason)] removed)."""
    kept, removed = [], []
    for p in places:
        reason = exclusion_reason(p, trip)
        if reason:
            removed.append((p, reason))
        else:
            kept.append(p)
    return kept, removed


def features(p, trip):
    newest = max((d for d in p['dates'] if d), default=None)
    age = (datetime.date.fromisoformat(trip.date) - datetime.date.fromisoformat(newest)).days if newest else None
    return {
        'interest': 1.0 if p['category'] & set(trip.interests) else 0.0,
        # Wikidata sitelink count as a notability proxy; not in the plan's feature list, added because
        # without observations nothing else separates Charminar from a minor monument.
        'notability': min(1.0, math.log1p(int(p['facts'].get('sitelinks', {}).get('value') or 0)) / math.log1p(50)),
        'verification': LEVEL_SCORE[p['level']],
        'sources': min(1.0, len(p['sources']) / 3),
        'freshness': 0.0 if age is None else max(0.0, 1 - max(age, 0) / 730),  # newest dated evidence, 0 after two years
    }


def score(p, trip):
    return sum(WEIGHTS[k] * v for k, v in features(p, trip).items())


def leg_minutes(db, a, b, depart):
    """Estimated minutes from place a to place b when leaving at `depart` (minutes after midnight)."""
    free, = db.execute('SELECT freeflow_min FROM travel_time WHERE from_place=? AND to_place=?', (a, b)).fetchone()
    mult, over = db.execute('SELECT multiplier, overhead_min FROM time_band WHERE (start_min <= ? AND ? < end_min) '
                            'OR (start_min > end_min AND (? >= start_min OR ? < end_min))', (depart,) * 4).fetchone()
    return math.ceil(free * mult) + over


def solve(db, trip, kept, time_limit=10):
    """Pick and order stops with CP-SAT. Returns (items, [places not scheduled]) or (None, reason).
    Hard: opening hours and last entry (via windows), travel time between stops, day start and end,
    one lunch in the lunch slot, a rest block after lunch when needed, must-sees, no repeats."""
    ranked = sorted(kept, key=lambda p: -score(p, trip))
    attractions = [p for p in ranked if p['kind'] == 'attraction']
    musts = [p for p in attractions if p['id'] in trip.must_see]
    pool = musts + [p for p in attractions if p not in musts][:MAX_ATTRACTIONS - len(musts)]
    eateries = [p for p in ranked if p['kind'] == 'eatery']
    ids = [p['id'] for p in pool + eateries]
    marks = ','.join('?' * len(ids))
    free = dict(((a, b), m) for a, b, m in db.execute(
        f'SELECT from_place, to_place, freeflow_min FROM travel_time WHERE from_place IN ({marks}) '
        f'AND to_place IN ({marks})', ids + ids))
    nodes = [None] + pool + eateries            # node 0 is the start/end of the day, not a place
    n, start_day, end_day, rest = len(nodes), trip.start_min, trip.end_min, trip.rest_min
    lunch_len = LUNCH_MIN + rest

    # ponytail: one travel time per pair = the slowest time band the day touches (conservative, keeps the
    # model linear). Upgrade path: per-band arcs if the lost minutes ever matter.
    mult, over = db.execute('SELECT max(multiplier), max(overhead_min) FROM time_band WHERE '
                            '(start_min < end_min AND start_min < ? AND end_min > ?) OR '
                            '(start_min > end_min AND (? > start_min OR ? < end_min))',
                            (end_day, start_day, end_day, start_day)).fetchone()

    m = cp_model.CpModel()
    visit = [None] + [m.NewBoolVar(f'visit{i}') for i in range(1, n)]
    start = [None] + [m.NewIntVar(start_day, end_day, f'start{i}') for i in range(1, n)]
    dur = [0] + [VISIT_MIN if p['kind'] == 'attraction' else lunch_len for p in nodes[1:]]
    own_lunch = [None] * n                       # own_lunch[i]: lunch (and rest) straight after stop i, no eatery
    first = [None] * n
    arcs, travel_cost = [(0, 0, m.NewBoolVar('empty_day'))], []
    for i in range(1, n):
        p = nodes[i]
        arcs.append((i, i, visit[i].Not()))
        wins = windows(p, trip)
        pick = [m.NewBoolVar(f'win{i}_{k}') for k in range(len(wins))]
        m.Add(sum(pick) == visit[i])
        for b, (lo, hi) in zip(pick, wins):
            m.Add(start[i] >= lo).OnlyEnforceIf(b)
            m.Add(start[i] <= hi).OnlyEnforceIf(b)
        first[i] = m.NewBoolVar(f'first{i}')
        arcs += [(0, i, first[i]), (i, 0, m.NewBoolVar(f'last{i}'))]
        m.Add(start[i] + dur[i] <= end_day).OnlyEnforceIf(visit[i])
        if p['id'] in trip.must_see:
            m.Add(visit[i] == 1)
        if trip.lunch_window and p['kind'] == 'attraction':
            own_lunch[i] = m.NewBoolVar(f'own_lunch{i}')
            m.AddImplication(own_lunch[i], visit[i])
            m.Add(start[i] + dur[i] >= trip.lunch_window[0]).OnlyEnforceIf(own_lunch[i])
            m.Add(start[i] + dur[i] <= trip.lunch_window[1]).OnlyEnforceIf(own_lunch[i])
    for i in range(1, n):
        for j in range(1, n):
            minutes = free.get((nodes[i]['id'], nodes[j]['id']))
            if i == j or minutes is None:
                continue
            leg, lit = math.ceil(minutes * mult) + over, m.NewBoolVar(f'arc{i}_{j}')
            arcs.append((i, j, lit))
            pause = lunch_len * own_lunch[i] if own_lunch[i] is not None else 0
            m.Add(start[j] >= start[i] + dur[i] + leg + pause).OnlyEnforceIf(lit)
            travel_cost.append(leg * lit)
    m.AddCircuit(arcs)
    lunch_first = lunch_at = None
    if trip.lunch_window:                        # exactly one lunch: at an eatery, after a stop, or before the first stop
        lunch_first = m.NewBoolVar('lunch_first')
        lunch_at = m.NewIntVar(*trip.lunch_window, 'lunch_at')
        for i in range(1, n):
            m.Add(start[i] >= lunch_at + lunch_len).OnlyEnforceIf([first[i], lunch_first])
        m.Add(sum(visit[i] for i in range(1, n) if nodes[i]['kind'] == 'eatery')
              + sum(v for v in own_lunch if v is not None) + lunch_first == 1)
    # Redundant but tightens the search a lot: everything scheduled, plus the driving, fits in the day.
    own = sum(v for v in own_lunch if v is not None) + (lunch_first if lunch_first is not None else 0)
    m.Add(sum(dur[i] * visit[i] for i in range(1, n)) + sum(travel_cost) + lunch_len * own <= end_day - start_day)
    value = sum(int(1000 * score(nodes[i], trip)) * visit[i] if nodes[i]['kind'] == 'attraction'
                else EATERY_BONUS * visit[i] for i in range(1, n))
    # Soft: less driving (stands in for the plan's backtracking penalty); then earlier starts, as a tie-break only.
    m.Maximize(100000 * (value - sum(travel_cost)) - sum(start[i] - start_day for i in range(1, n)))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit
    solver.parameters.random_seed = 1
    status = solver.Solve(m)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None, 'No day plan satisfies the hard constraints (check the must-see places and the hours).'

    items = []
    if lunch_first is not None and solver.Value(lunch_first):
        items += lunch_items(None, solver.Value(lunch_at), rest)
    for i in sorted((i for i in range(1, n) if solver.Value(visit[i])), key=lambda i: solver.Value(start[i])):
        p, s = nodes[i], solver.Value(start[i])
        if p['kind'] == 'eatery':
            items += lunch_items(p['id'], s, rest)
        else:
            items.append({'kind': 'visit', 'place_id': p['id'], 'start': s, 'end': s + VISIT_MIN})
            if own_lunch[i] is not None and solver.Value(own_lunch[i]):
                items += lunch_items(None, s + VISIT_MIN, rest)
    chosen = {it['place_id'] for it in items}
    return items, [p for p in kept if p['id'] not in chosen]


def lunch_items(place_id, at, rest):
    out = [{'kind': 'lunch', 'place_id': place_id, 'start': at, 'end': at + LUNCH_MIN}]
    if rest:
        out.append({'kind': 'rest', 'place_id': place_id, 'start': at + LUNCH_MIN, 'end': at + LUNCH_MIN + rest})
    return out


def plan_day(db, trip):
    """-> {'items': [...] or None, 'error': str or None, 'why_not': [(place, reason)], 'places': {id: place}}"""
    places = load_places(db)
    kept, why_not = hard_filter(places, trip)
    removed = {p['id']: reason for p, reason in why_not}
    blocked = [f'{p["name"]}: {removed[p["id"]]}' for p in places if p['id'] in trip.must_see and p['id'] in removed]
    if blocked:
        items, left = None, 'A must-see place cannot be scheduled. ' + '; '.join(blocked)
    else:
        items, left = solve(db, trip, kept)
    if items is None:
        return {'items': None, 'error': left, 'why_not': why_not, 'places': {p['id']: p for p in places}}
    considered = {p['id'] for p in sorted((p for p in kept if p['kind'] == 'attraction'),
                                          key=lambda p: -score(p, trip))[:MAX_ATTRACTIONS]}
    for p in left:
        if p['kind'] == 'eatery':
            reason = 'Another lunch option was chosen'
        elif p['id'] in considered:
            reason = 'Did not fit the day: higher-ranked or closer stops filled your hours'
        else:
            reason = f'Outranked: not among the top {MAX_ATTRACTIONS} places for your interests'
        why_not.append((p, reason))
    return {'items': items, 'error': None, 'why_not': why_not, 'places': {p['id']: p for p in places}}


def cite(fact):
    seen = f', source dated {fact["observed"]}' if fact['observed'] else ''
    return f'[{fact["source"]}, retrieved {fact["retrieved"]}{seen}] {fact["url"]}'


def print_plan(db, trip, result):
    places = result['places']
    print(f'Day plan for {trip.date} ({DAY_NAMES[trip.weekday][:-1]}), {trip.start}-{trip.end}; '
          f'{trip.adults} adults, children aged {list(trip.child_ages) or "none"}, {trip.elders} elders'
          f'{", wheelchair user" if trip.wheelchair else ""}{", " + trip.diet if trip.diet else ""}')
    if result['items'] is None:
        print('\nNO PLAN:', result['error'])
    last = None
    for it in result['items'] or []:
        p = places.get(it['place_id'])
        if p and last and last != p['id']:
            print(f'    | travel about {leg_minutes(db, last, p["id"], prev_end)} min '
                  f'(ESTIMATE: OSRM free-flow time x assumed congestion factor + assumed overhead)')
        label = {'visit': p and p['name'], 'rest': 'Rest block (under-6s or elders in the party)',
                 'lunch': f'Lunch at {p["name"]}' if p else
                 'Lunch: your own choice nearby (no eatery in the data fits this day and diet)'}[it['kind']]
        print(f'\n{fmt(it["start"])}-{fmt(it["end"])}  {label}')
        if p and it['kind'] != 'rest':
            print(f'    verification level: {p["level"]}; ranker score {score(p, trip):.2f} '
                  + ' '.join(f'{k}={v:.2f}' for k, v in features(p, trip).items()))
            for key, title in (('opening_hours', 'hours'), ('last_entry', 'last entry'),
                               ('entry_fee_inr', 'entry fee (Indian adult, Rs)'), ('coordinates', 'coordinates'),
                               ('wheelchair', 'wheelchair'), (DIET_TAG.get(trip.diet), f'{trip.diet} food')):
                f = p['facts'].get(key)
                if f and f['value'] is not None:
                    print(f'    {title}: {f["value"]}  {cite(f)}')
                elif key == 'opening_hours' or (key == 'entry_fee_inr' and p['kind'] == 'attraction'):
                    said = f' (source text not normalised: "{f["raw"]}" {cite(f)})' if f else ''
                    print(f'    {title}: not enough data{said}')
            if it['kind'] == 'visit':
                print(f'    visit length: {VISIT_MIN} min (ASSUMPTION; no visit-length evidence yet)')
        if p:
            last = p['id']
        prev_end = it['end']
    print('\nWhy not (every place left out, with the stored reason):')
    by_reason = {}
    for p, reason in result['why_not']:
        by_reason.setdefault(reason, []).append(p['name'])
    for reason, names in sorted(by_reason.items(), key=lambda kv: -len(kv[1])):
        print(f'  {reason} [{len(names)}]: ' + '; '.join(sorted(names)))
    print('\nSources: ' + ' | '.join(f'{name} ({licence}; {attribution})' for name, licence, attribution in
                                     db.execute('SELECT name, licence, attribution FROM source ORDER BY rank')))
    print('Estimates only. Hours and fees can change: verify before you travel.')


def find_places(db, names):
    """Place ids for a comma-separated list of exact names (case-insensitive) or numeric ids."""
    ids = []
    for name in filter(None, (s.strip() for s in (names or '').split(','))):
        rows = db.execute('SELECT id FROM place WHERE id = ? OR name = ? COLLATE NOCASE', (name, name)).fetchall()
        if not rows:
            raise SystemExit(f'No place called "{name}" in the database (places are never invented).')
        ids += [r[0] for r in rows]
    return tuple(ids)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    # argparse turns a ValueError from these into a one-line usage error instead of a traceback
    def day(s): return datetime.date.fromisoformat(s).isoformat()
    def clock(s): return datetime.datetime.strptime(s, '%H:%M').strftime('%H:%M')
    def count(s):
        if int(s) < 0: raise ValueError(s)
        return int(s)
    def ages(s): return tuple(count(x) for x in s.split(',') if x)
    ap.add_argument('--date', required=True, type=day, help='YYYY-MM-DD')
    ap.add_argument('--start', default='09:00', type=clock, help='HH:MM')
    ap.add_argument('--end', default='19:00', type=clock, help='HH:MM')
    ap.add_argument('--adults', type=count, default=2)
    ap.add_argument('--children', default=(), type=ages, help='ages, comma-separated, e.g. 3,9')
    ap.add_argument('--elders', type=count, default=0)
    ap.add_argument('--wheelchair', action='store_true')
    ap.add_argument('--diet', choices=sorted(DIET_TAG))
    ap.add_argument('--interests', default='', help='history,museum,religious,nature,kids,shopping')
    ap.add_argument('--avoid', help='place names or ids, comma-separated')
    ap.add_argument('--must-see', help='place names or ids, comma-separated')
    a = ap.parse_args()
    if a.adults + a.elders + len(a.children) < 1:
        ap.error('the party needs at least one traveller')
    db = open_db()
    trip = Trip(date=a.date, start=a.start, end=a.end, adults=a.adults,
                child_ages=a.children, elders=a.elders,
                wheelchair=a.wheelchair, diet=a.diet, interests=tuple(x for x in a.interests.split(',') if x),
                avoid=find_places(db, a.avoid), must_see=find_places(db, a.must_see))
    if not trip.start_min < trip.end_min <= 1440:
        raise SystemExit('--end must be after --start, on the same day')
    result = plan_day(db, trip)
    print_plan(db, trip, result)
    if result['items'] is not None:
        from validate import validate
        problems = validate(db, trip, result['items'])
        print('\nIndependent validator:', 'no constraint violations' if not problems else problems)


if __name__ == '__main__':
    main()
