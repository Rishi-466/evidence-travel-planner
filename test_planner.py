"""Tests for the hours parsers, filters, ranker, solver and validator.

    python -m unittest -v

They run on a small made-up database (clearly fake places), so they do not depend on the seed data.
"""
import sqlite3
import unittest
from pathlib import Path

from ingest import wikivoyage_fee
from planner import features, hard_filter, load_places, plan_day, score
from rules import Trip, parse_hours, wikivoyage_hours
from validate import validate

FORT, MUSEUM, TOMB, VEG_CAFE, GRILL, GARDEN = 1, 2, 3, 4, 5, 6
SATURDAY, FRIDAY = '2027-01-09', '2027-01-08'


def fake_db():
    db = sqlite3.connect(':memory:')
    db.executescript((Path(__file__).parent / 'schema.sql').read_text())
    db.executemany('INSERT INTO source VALUES (?,?,?,?,?,?,?)', [
        ('osm', 'Test OSM', 'open-data', 'ODbL', 'test', 'http://example.org', 1),
        ('official:test', 'Test official page', 'official', 'none', 'test', 'http://example.org', 0)])
    db.executemany('INSERT INTO time_band VALUES (?,?,?,?,?)', [
        ('morning', 360, 660, 1.5, 10), ('midday', 660, 960, 1.3, 10),
        ('evening', 960, 1260, 1.8, 10), ('night', 1260, 360, 1.0, 10)])
    db.executemany('INSERT INTO place VALUES (?,?,?,?,NULL,NULL,?)', [
        (FORT, 'Test Fort', 'attraction', 'history', 'seed-only'),
        (MUSEUM, 'Test Museum', 'attraction', 'museum', 'official-source'),
        (TOMB, 'Test Tomb', 'attraction', 'history', 'seed-only'),
        (VEG_CAFE, 'Test Veg Cafe', 'eatery', 'food', 'seed-only'),
        (GRILL, 'Test Grill', 'eatery', 'food', 'seed-only'),
        (GARDEN, 'Test Garden', 'attraction', 'nature', 'seed-only')])
    facts = [
        (FORT, 'opening_hours', 'Mo-Su 09:00-17:00', None, 'osm'),
        (FORT, 'sitelinks', '40', None, 'osm'),
        (MUSEUM, 'opening_hours', 'Sa-Th 10:00-17:00; Fr off', None, 'official:test'),
        (MUSEUM, 'opening_hours', 'Mo-Su 00:00-24:00', None, 'osm'),   # outranked by the official page
        (MUSEUM, 'last_entry', '16:00', None, 'official:test'),
        (TOMB, 'coordinates', '17.0,78.0', None, 'osm'),
        (VEG_CAFE, 'opening_hours', 'Mo-Su 11:00-22:00', None, 'osm'),
        (VEG_CAFE, 'diet_vegetarian', 'only', None, 'osm'),
        (VEG_CAFE, 'wheelchair', 'yes', None, 'osm'),
        (GRILL, 'opening_hours', 'Mo-Su 11:00-22:00', None, 'osm'),
        (GARDEN, 'opening_hours', None, 'daytime', 'osm')]
    db.executemany('INSERT INTO fact (place_id, key, value, raw_value, source_id, source_url, retrieved_on) '
                   "VALUES (?,?,?,?,?,'http://example.org','2026-12-26')", facts)
    db.executemany('INSERT INTO travel_time VALUES (?,?,10,?)',
                   [(a, b, 'osm') for a in range(1, 7) for b in range(1, 7) if a != b])
    return db


class Hours(unittest.TestCase):
    def test_osm_syntax(self):
        self.assertEqual(parse_hours('Sa-Th 10:00-17:00; Fr off')[4], [])
        self.assertEqual(parse_hours('Sa-Th 10:00-17:00; Fr off')[5], [(600, 1020)])
        self.assertEqual(parse_hours('12:00-15:00, 19:00-23:00')[0], [(720, 900), (1140, 1380)])
        self.assertEqual(parse_hours('Mo-Su 13:00-02:00')[6], [(780, 1560)])  # past midnight
        self.assertEqual(parse_hours('24/7')[3], [(0, 1440)])

    def test_unknown_is_not_guessed(self):
        for text in ('', 'sunrise-sunset', '08:00-22/00', 'daytime', 'Mo-Su 10:00-17:00 by appointment'):
            self.assertIsNone(parse_hours(text), text)

    def test_wikivoyage_text(self):
        self.assertEqual(wikivoyage_hours('10:30AM&ndash;5PM (closed Fri)'), 'Mo,Tu,We,Th,Sa,Su 10:30-17:00; Fr off')
        self.assertEqual(wikivoyage_hours('2-8:30PM'), 'Mo,Tu,We,Th,Fr,Sa,Su 14:00-20:30')
        for text in ('daytime', 'Mon–Sat 9AM–5PM, closed on Fri 1–2PM for prayers', '10-5PM',
                     '10AM–5PM (closed Fri), ticket office closes at 4:15PM'):
            self.assertIsNone(wikivoyage_hours(text), text)

    def test_wikivoyage_fee(self):
        self.assertEqual(wikivoyage_fee('Free'), 0)
        self.assertEqual(wikivoyage_fee('₹50 (for Indians), ₹400 (for foreigners)'), 50)
        self.assertEqual(wikivoyage_fee('Adults ₹10, children ₹5'), 10)
        for text in ('seems free', '₹1,200-2,000', 'museum ₹40, planetarium ₹40', 'Price for foreigners ₹50/100'):
            self.assertIsNone(wikivoyage_fee(text), text)


class Filters(unittest.TestCase):
    def reasons(self, **kw):
        kept, removed = hard_filter(load_places(fake_db()), Trip(**kw))
        return {p['id'] for p in kept}, {p['id']: reason for p, reason in removed}

    def test_closed_day_and_thin_evidence(self):
        kept, why = self.reasons(date=FRIDAY)
        self.assertIn('Closed on Fridays', why[MUSEUM])       # the official page outranks the OSM "always open"
        self.assertIn('no opening hours', why[TOMB])
        self.assertIn('not machine-readable', why[GARDEN])
        self.assertEqual(kept, {FORT, VEG_CAFE, GRILL})

    def test_open_day_keeps_museum(self):
        self.assertIn(MUSEUM, self.reasons(date=SATURDAY)[0])

    def test_must_avoid(self):
        self.assertEqual(self.reasons(date=SATURDAY, avoid=(FORT,))[1][FORT], 'On your must-avoid list')

    def test_wheelchair_needs_evidence(self):
        kept, why = self.reasons(date=SATURDAY, wheelchair=True)
        self.assertEqual(kept, {VEG_CAFE})
        self.assertIn('Not enough evidence for wheelchair', why[FORT])

    def test_diet(self):
        kept, why = self.reasons(date=SATURDAY, diet='vegetarian')
        self.assertIn(VEG_CAFE, kept)
        self.assertIn('Not enough evidence that it serves vegetarian', why[GRILL])

    def test_hours_outside_the_day(self):
        self.assertIn('do not fit your day', self.reasons(date=SATURDAY, start='18:00', end='21:00')[1][FORT])


class Ranker(unittest.TestCase):
    def test_formula(self):
        places = {p['id']: p for p in load_places(fake_db())}
        fort, museum = places[FORT], places[MUSEUM]
        plain, keen = Trip(date=SATURDAY), Trip(date=SATURDAY, interests=('history',))
        self.assertAlmostEqual(score(fort, keen) - score(fort, plain), 0.40)   # the interest weight
        self.assertEqual(score(museum, keen), score(museum, plain))
        self.assertGreater(features(museum, plain)['verification'], features(fort, plain)['verification'])
        self.assertGreater(features(fort, plain)['notability'], features(museum, plain)['notability'])
        self.assertTrue(all(0 <= v <= 1 for v in features(fort, keen).values()))


class SolverAndValidator(unittest.TestCase):
    def setUp(self):
        self.db = fake_db()
        self.trip = Trip(date=SATURDAY, child_ages=(3,), diet='vegetarian')
        self.items = plan_day(self.db, self.trip)['items']

    def bad(self, items=None, trip=None):
        return ' | '.join(validate(self.db, trip or self.trip, items or self.items))

    def test_plan_is_valid(self):
        kinds = [(it['kind'], it['place_id']) for it in self.items]
        self.assertIn(('visit', FORT), kinds)
        self.assertIn(('visit', MUSEUM), kinds)
        self.assertIn(('lunch', VEG_CAFE), kinds)
        self.assertIn(('rest', VEG_CAFE), kinds)
        self.assertLessEqual(next(it['start'] for it in self.items if it['place_id'] == MUSEUM), 16 * 60)
        self.assertEqual(self.bad(), '')

    def test_only_database_places_are_scheduled(self):
        self.assertNotIn(TOMB, [it['place_id'] for it in self.items])
        self.assertNotIn(GARDEN, [it['place_id'] for it in self.items])

    def test_must_see_that_is_closed_gives_no_plan(self):
        result = plan_day(self.db, Trip(date=FRIDAY, must_see=(MUSEUM,)))
        self.assertIsNone(result['items'])
        self.assertIn('Closed on Fridays', result['error'])

    def test_no_lunch_when_the_day_misses_the_slot(self):
        trip = Trip(date=SATURDAY, start='15:00', end='18:00')
        items = plan_day(self.db, trip)['items']
        self.assertEqual({it['kind'] for it in items}, {'visit'})
        self.assertEqual(self.bad(items, trip), '')

    def test_validator_catches_closed_day(self):
        self.assertIn('closed on this weekday', self.bad(trip=Trip(date=FRIDAY, child_ages=(3,), diet='vegetarian')))

    def test_validator_catches_impossible_travel(self):
        items = [dict(it) for it in self.items]
        visits = [it for it in items if it['kind'] == 'visit']
        visits[1]['start'], visits[1]['end'] = visits[0]['end'], visits[0]['end'] + 60
        self.assertRegex(self.bad(items), 'min travel from the previous stop|overlaps')

    def test_validator_catches_missing_lunch_and_rest(self):
        self.assertIn('exactly one lunch', self.bad([it for it in self.items if it['kind'] == 'visit']))
        self.assertIn('no 45-minute rest', self.bad([it for it in self.items if it['kind'] != 'rest']))

    def test_validator_catches_unknown_place_and_unknown_hours(self):
        ghost = {'kind': 'visit', 'place_id': 999, 'start': 18 * 60, 'end': 19 * 60}
        self.assertIn('not in the database', self.bad(self.items + [ghost]))
        self.assertIn('without known opening hours', self.bad(self.items + [dict(ghost, place_id=TOMB)]))

    def test_validator_catches_day_bounds_last_entry_and_diet(self):
        self.assertIn('outside the day', self.bad(trip=Trip(date=SATURDAY, end='12:00', child_ages=(3,),
                                                            diet='vegetarian')))
        late = [{'kind': 'visit', 'place_id': MUSEUM, 'start': 16 * 60 + 1, 'end': 17 * 60}]
        self.assertIn('after last entry', self.bad(late, Trip(date=SATURDAY, start='15:00', end='18:00')))
        self.assertIn('no evidence of jain food', self.bad(trip=Trip(date=SATURDAY, child_ages=(3,), diet='jain')))


if __name__ == '__main__':
    unittest.main()
