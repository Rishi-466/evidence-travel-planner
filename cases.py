#!/usr/bin/env python3
"""The first ten test trips, taken from the hard cases in the README and the plan.

    python cases.py        # exit status 1 if any case has a violation or no plan

Each plan is checked by validate.validate(), which re-derives the constraints from the database.
Parts of a case the planner does not model yet are said so in the case name.
"""
import sys

from planner import find_places, open_db, plan_day
from rules import Trip, fmt
from validate import validate

CASES = [
    ('Friday-only visit', dict(date='2027-01-08', interests=('museum', 'history'))),
    ('Toddler and an elder, vegetarian', dict(date='2027-01-09', child_ages=(2,), elders=1, diet='vegetarian',
                                              interests=('kids', 'nature'))),
    ('Solo traveller arriving at 9 pm', dict(date='2027-01-12', start='21:00', end='23:30', adults=1)),
    ('Wheelchair user (monsoon effects not modelled)', dict(date='2027-07-14', wheelchair=True)),
    ('Jain family of six with grandparents', dict(date='2027-01-10', child_ages=(8, 11), elders=2, diet='jain',
                                                  interests=('religious', 'history'))),
    ('Two friends, long day (budget cap not modelled)', dict(date='2027-01-17', start='08:00', end='22:00',
                                                             interests=('nature', 'history'))),
    ('Friday evening in Ramzan, halal (festival effects not modelled)',
     dict(date='2027-02-19', start='16:00', end='22:00', diet='halal')),
    ('Late start, must-see museum with a last-entry time', dict(date='2027-01-11', start='15:30', end='19:00',
                                                                must_see='Salar Jung Museum')),
    ('Morning only with two elders, ends before lunch', dict(date='2027-01-14', start='06:00', end='12:30', elders=2,
                                                             interests=('religious', 'nature'))),
    ('Must-avoid and must-see, vegan, child of 5', dict(date='2027-01-16', end='18:00', child_ages=(5,), diet='vegan',
                                                        avoid='Charminar', must_see='Golconda')),
]


def main():
    db, clean = open_db(), 0
    for n, (name, kw) in enumerate(CASES, 1):
        kw = dict(kw, avoid=find_places(db, kw.get('avoid')), must_see=find_places(db, kw.get('must_see')))
        trip = Trip(**kw)
        result = plan_day(db, trip)
        print(f'\n{n}. {name}  [{trip.date} {trip.start}-{trip.end}]')
        if result['items'] is None:
            print('   NO PLAN:', result['error'])
            continue
        for it in result['items']:
            place = result['places'].get(it['place_id'])
            print(f'   {fmt(it["start"])}-{fmt(it["end"])} {it["kind"]:5} {place["name"] if place else "(own choice)"}')
        problems = validate(db, trip, result['items'])
        visits = sum(it['kind'] == 'visit' for it in result['items'])
        print(f'   {visits} visits, {len(result["why_not"])} places in the why-not list; violations: {problems or "none"}')
        clean += not problems
    print(f'\n{clean} of {len(CASES)} cases have zero constraint violations')
    return clean != len(CASES)


if __name__ == '__main__':
    sys.exit(main())
