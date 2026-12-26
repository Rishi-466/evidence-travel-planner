"""Independent check of a day plan against the hard constraints.

Shares no code with the filters or the solver: it re-reads the facts from the database with its
own queries and re-derives every rule. The only shared pieces are the rule constants, the Trip
description and the opening-hours parser in rules.py (which has its own tests)."""
import math

from rules import LUNCH_FROM, LUNCH_MIN, LUNCH_TO, VISIT_MIN, fmt, hm, parse_hours

DIET_KEY = {'vegetarian': 'diet_vegetarian', 'vegan': 'diet_vegan', 'jain': 'diet_jain', 'halal': 'diet_halal'}


def _fact(db, place_id, key):
    row = db.execute('''SELECT f.value FROM fact f JOIN source s ON s.id = f.source_id
                        WHERE f.place_id = ? AND f.key = ? AND f.value IS NOT NULL
                        ORDER BY s.rank LIMIT 1''', (place_id, key)).fetchone()
    return row and row[0]


def _travel(db, a, b, depart):
    row = db.execute('SELECT freeflow_min FROM travel_time WHERE from_place = ? AND to_place = ?', (a, b)).fetchone()
    if not row or row[0] is None:
        return None
    for start, end, mult, over in db.execute('SELECT start_min, end_min, multiplier, overhead_min FROM time_band'):
        if start <= depart < end or (start > end and (depart >= start or depart < end)):
            return math.ceil(row[0] * mult) + over


def validate(db, trip, items):
    """-> list of violation strings; empty means the plan honours every hard constraint."""
    bad = []
    items = sorted(items, key=lambda it: it['start'])
    day_start, day_end = hm(trip.start), hm(trip.end)
    needs_rest = bool(trip.elders) or any(age < 6 for age in trip.child_ages)

    here, free_at, visited = None, None, []
    for it in items:
        what = f'{it["kind"]} {fmt(it["start"])}-{fmt(it["end"])}'
        if it['start'] < day_start or it['end'] > day_end:
            bad.append(f'{what}: outside the day {trip.start}-{trip.end}')
        if free_at is not None and it['start'] < free_at:
            bad.append(f'{what}: overlaps the previous item')
        pid = it['place_id']
        if pid is None:
            if it['kind'] == 'visit':
                bad.append(f'{what}: a visit with no place')
            free_at = it['end']
            continue
        row = db.execute('SELECT name, kind FROM place WHERE id = ?', (pid,)).fetchone()
        if not row:
            bad.append(f'{what}: place {pid} is not in the database')
            continue
        name, kind = row
        what = f'{name} {fmt(it["start"])}-{fmt(it["end"])}'
        if (kind == 'eatery') != (it['kind'] in ('lunch', 'rest')):
            bad.append(f'{what}: a {kind} scheduled as a {it["kind"]}')
        if it['kind'] == 'visit' and it['end'] - it['start'] < VISIT_MIN:
            bad.append(f'{what}: visit shorter than {VISIT_MIN} min')
        if pid in trip.avoid:
            bad.append(f'{what}: on the must-avoid list')

        hours = _fact(db, pid, 'opening_hours')
        week = hours and parse_hours(hours)
        if not week:
            bad.append(f'{what}: scheduled without known opening hours')
        elif not week[trip.weekday]:
            bad.append(f'{what}: closed on this weekday ({hours})')
        elif not any(a <= it['start'] and it['end'] <= b for a, b in week[trip.weekday]):
            bad.append(f'{what}: not inside opening hours ({hours})')
        last_entry = _fact(db, pid, 'last_entry')
        if last_entry and it['kind'] == 'visit' and it['start'] > hm(last_entry):
            bad.append(f'{what}: arrives after last entry {last_entry}')

        if trip.wheelchair and _fact(db, pid, 'wheelchair') != 'yes':
            bad.append(f'{what}: no evidence of wheelchair access')
        if kind == 'eatery' and trip.diet and _fact(db, pid, DIET_KEY[trip.diet]) not in ('yes', 'only'):
            bad.append(f'{what}: no evidence of {trip.diet} food')

        if here is not None and pid != here:
            need = _travel(db, here, pid, free_at)
            if need is None:
                bad.append(f'{what}: no travel time known from the previous stop')
            elif it['start'] - free_at < need:
                bad.append(f'{what}: needs {need} min travel from the previous stop, has {it["start"] - free_at}')
        if it['kind'] == 'visit':
            visited.append(pid)
        here, free_at = pid, it['end']

    if len(set(visited)) != len(visited):
        bad.append('a place is visited twice')
    for pid in trip.must_see:
        if pid not in visited:
            bad.append(f'must-see place {pid} is not in the plan')

    lunches = [it for it in items if it['kind'] == 'lunch']
    rests = [it for it in items if it['kind'] == 'rest']
    lunch_fits = max(day_start, LUNCH_FROM) <= min(LUNCH_TO, day_end - LUNCH_MIN - (45 if needs_rest else 0))
    if lunch_fits and len(lunches) != 1:
        bad.append(f'expected exactly one lunch, found {len(lunches)}')
    for it in lunches:
        if not LUNCH_FROM <= it['start'] <= LUNCH_TO or it['end'] - it['start'] < LUNCH_MIN:
            bad.append(f'lunch {fmt(it["start"])}-{fmt(it["end"])}: outside the 12:00-14:00 slot or too short')
    if needs_rest and lunches:
        ok = [r for r in rests if r['start'] == lunches[0]['end'] and r['end'] - r['start'] >= 45
              and r['place_id'] == lunches[0]['place_id']]
        if not ok:
            bad.append('party has under-6s or elders but there is no 45-minute rest block straight after lunch')
    elif rests and not lunches:
        bad.append('rest block without a lunch')
    return bad
