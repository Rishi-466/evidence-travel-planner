#!/usr/bin/env python3
"""Build the Hyderabad seed database from open data and a few official pages.

    python ingest.py          # writes data/planner.db and data/seed.sql, prints coverage

Re-runnable. Every HTTP response is cached in .cache/ with the date it was fetched,
so each thing is requested once; delete .cache/ to refetch. Nothing is typed in from
memory: a fact is stored only if it was parsed out of a fetched response, otherwise
it is stored as unknown (value NULL) or not at all.
"""
import datetime
import hashlib
import html
import itertools
import json
import math
import pathlib
import re
import sqlite3
import time
import urllib.parse
import urllib.request

from rules import parse_hours, wikivoyage_hours

ROOT = pathlib.Path(__file__).parent
CACHE = ROOT / '.cache'
DB = ROOT / 'data' / 'planner.db'
UA = 'hyderabad-open-data-ingest/0.1 (one-off local script; responses cached)'
N_ATTRACTIONS, N_EATERIES = 100, 50

SOURCES = [  # the source register; rank = which source wins when two disagree (lower wins)
    # id, name, kind, licence, attribution, url, rank
    ('osm', 'OpenStreetMap (via Overpass API)', 'open-data', 'ODbL 1.0',
     '© OpenStreetMap contributors', 'https://www.openstreetmap.org/copyright', 1),
    ('wikivoyage', 'Wikivoyage (English), Hyderabad district articles', 'open-data', 'CC BY-SA 4.0',
     'Wikivoyage contributors; facts extracted, each linked to the exact page revision',
     'https://en.wikivoyage.org/wiki/Hyderabad', 2),
    ('wikidata', 'Wikidata', 'open-data', 'CC0 1.0', 'Wikidata', 'https://www.wikidata.org/', 3),
    ('osrm', 'Project OSRM public demo server (car profile)', 'derived', 'ODbL 1.0',
     'Routing by Project OSRM; road data © OpenStreetMap contributors', 'https://project-osrm.org/', 9),
]

# Assumed, unmeasured. The plan wants these measured in the field; until then they are estimates.
TIME_BANDS = [  # band, start_min, end_min, congestion multiplier, per-leg overhead minutes
    ('morning', 360, 660, 1.5, 10),
    ('midday', 660, 960, 1.3, 10),
    ('evening', 960, 1260, 1.8, 10),
    ('night', 1260, 360, 1.0, 10),
]

OVERPASS = '''[out:json][timeout:90][bbox:17.20,78.25,17.60,78.65];
(
  nwr[tourism~"^(attraction|museum|zoo|theme_park|gallery|viewpoint|aquarium)$"][name];
  nwr[historic][name];
  nwr[leisure~"^(park|garden|nature_reserve|water_park)$"][name][wikidata];
  nwr[amenity=place_of_worship][name][wikidata];
  nwr[amenity~"^(restaurant|cafe|fast_food)$"][name];
);
out center tags meta;'''
WV_PAGES = ['Hyderabad/Old City', 'Hyderabad/Golconda', 'Hyderabad/Central', 'Hyderabad/North',
            'Hyderabad/West', 'Hyderabad/East', 'Hyderabad/South']

# Official pages. A fact is stored only if `pattern` matches the fetched page text, and the
# stored value is built from what matched, so a page that changes yields "unknown", not a stale guess.
# (qid, source id, publisher, url, key, pattern over tag-stripped text, value template)
OFFICIAL = [
    ('Q1864572', 'official:salarjungmuseum.in', 'Salar Jung Museum', 'https://salarjungmuseum.in/plan-your-visit/',
     'opening_hours', r'From 10:00 am to 6:00 pm \(open continuously\)\..{0,80}?The museum is open every day '
     r'except Fridays and official closed holidays', 'Mo-Th,Sa,Su 10:00-18:00; Fr off; PH off'),
    ('Q1864572', 'official:salarjungmuseum.in', 'Salar Jung Museum', 'https://salarjungmuseum.in/plan-your-visit/',
     'last_entry', r'The booking/ticket counter closes at 5:15 pm', '17:15'),
    ('Q1864572', 'official:salarjungmuseum.in', 'Salar Jung Museum', 'https://salarjungmuseum.in/plan-your-visit/',
     'entry_fee_inr', r'Entry Fee Adult \(above 18 Years\) for Indians\..{0,200}?₹ (\d+)/-', r'\1'),
    ('Q30668287', 'official:statueofequality.org', 'Statue of Equality', 'https://statueofequality.org/plan-your-visit/',
     'opening_hours', r'We are open from \* Hours: 7:00 AM to 8:30 PM', 'Mo-Su 07:00-20:30'),
]

CATEGORIES = [  # first column: category; second: keywords looked for in OSM tags and Wikidata "instance of" labels
    ('museum', 'museum|gallery|planetarium'),
    ('kids', 'zoo|aquarium|amusement|theme_park|theme park|water_park|water park'),
    ('religious', 'mosque|temple|church|place_of_worship|shrine|dargah|gurdwara|monastery|cathedral'),
    ('history', 'fort|palace|tomb|monument|mausoleum|archaeolog|heritage|memorial|castle|ruins|stepwell|city gate|historic'),
    ('nature', 'park|garden|lake|reservoir|forest|nature|hill|rock formation'),
    ('shopping', 'market|bazaar|shopping'),
]


def fetch(name, url, data=None):
    """Return (text, date retrieved). Cached on disk by request, so each is sent once."""
    key = name + '-' + hashlib.sha1((url + json.dumps(data, sort_keys=True)).encode()).hexdigest()[:10]
    body, meta = CACHE / key, CACHE / (key + '.meta.json')
    if not meta.exists():
        CACHE.mkdir(exist_ok=True)
        req = urllib.request.Request(url, data=data and urllib.parse.urlencode(data).encode(),
                                     headers={'User-Agent': UA})
        with urllib.request.urlopen(req, timeout=120) as r:
            body.write_bytes(r.read())
        meta.write_text(json.dumps({'url': url, 'retrieved_on': datetime.date.today().isoformat()}))
        time.sleep(1.5)  # be polite to the public APIs
    return body.read_text(errors='replace'), json.loads(meta.read_text())['retrieved_on']


def api(name, base, **params):
    text, day = fetch(name, base + '?' + urllib.parse.urlencode(params))
    return json.loads(text), day


def listings(wikitext):
    """Yield (kind, fields) for each {{see|...}} / {{do|...}} listing in a Wikivoyage page."""
    for m in re.finditer(r'\{\{\s*(see|do)\s*\|', wikitext):
        fields, cur, depth, i = [], '', 0, m.end()
        while i < len(wikitext):
            two = wikitext[i:i + 2]
            if two in ('{{', '[['):
                depth, cur, i = depth + 1, cur + two, i + 2
            elif two in ('}}', ']]'):
                if depth == 0:
                    break
                depth, cur, i = depth - 1, cur + two, i + 2
            elif wikitext[i] == '|' and depth == 0:
                fields, cur, i = fields + [cur], '', i + 1
            else:
                cur, i = cur + wikitext[i], i + 1
        parts = (f.partition('=') for f in fields + [cur])
        yield m.group(1), {k.strip(): v.strip() for k, _, v in parts if v.strip()}


def plain_name(s):
    s = re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', html.unescape(s)).replace("'''", '').replace("''", '')
    return None if '{{' in s or not s.strip() else s.strip()


def wikivoyage_fee(text):
    """Indian-adult entry fee in rupees from listing price text, or None. Only unambiguous wording."""
    t = html.unescape(text).strip()
    if t.lower() == 'free':
        return 0
    m = re.match(r'(?:adults?:?\s*)?₹\s?(\d+(?:,\d{3})*)'
                 r'(?=$|[,;](?!\d)| \(for Indians\)| for Indians| for entry| for adults)', t, re.I)
    return int(m.group(1).replace(',', '')) if m else None


def category(hints):
    text = ' '.join(hints).lower()
    return ','.join(c for c, words in CATEGORIES if re.search(words, text)) or 'other'


def collect():
    """Fetch everything and return (places, extra sources). A place is a dict with name, kind,
    hints, wikidata_id, osm_id and facts = [(key, value, raw, source, url, retrieved, observed)]."""
    osm, osm_day = fetch('overpass', 'https://overpass-api.de/api/interpreter', {'data': OVERPASS})
    elements = json.loads(osm)['elements']
    wv, wv_day = api('wikivoyage', 'https://en.wikivoyage.org/w/api.php', action='query', prop='revisions',
                     rvprop='content|ids', rvslots='main', titles='|'.join(WV_PAGES), format='json',
                     formatversion=2)

    def osm_facts(e):
        t, url = e['tags'], f"https://www.openstreetmap.org/{e['type']}/{e['id']}"
        lat, lon = (e.get('lat'), e.get('lon')) if 'lat' in e else (e['center']['lat'], e['center']['lon'])
        out = [('coordinates', f'{lat:.6f},{lon:.6f}', None)]
        if 'opening_hours' in t:
            out.append(('opening_hours', t['opening_hours'] if parse_hours(t['opening_hours']) else None,
                        t['opening_hours']))
        for tag, key in (('wheelchair', 'wheelchair'), ('diet:vegetarian', 'diet_vegetarian'),
                         ('diet:vegan', 'diet_vegan'), ('diet:halal', 'diet_halal'),
                         ('diet:jain', 'diet_jain'), ('cuisine', 'cuisine'), ('website', 'website')):
            if tag in t:
                out.append((key, t[tag], None))
        return [(k, v, raw, 'osm', url, osm_day, e['timestamp'][:10]) for k, v, raw in out]

    def osm_hints(e):
        return [e['tags'].get(k, '') for k in ('tourism', 'historic', 'leisure', 'amenity')]

    def is_eatery(e):
        return e['tags'].get('amenity') in ('restaurant', 'cafe', 'fast_food')

    # --- attractions: Wikivoyage listings, joined to OSM and Wikidata by Wikidata id only (no name guessing)
    cand = {}  # key -> place
    for page in wv['query']['pages']:
        rev = page['revisions'][0]
        url = 'https://en.wikivoyage.org/w/index.php?' + urllib.parse.urlencode(
            {'title': page['title'], 'oldid': rev['revid']})
        for kind, f in listings(rev['slots']['main']['content']):
            name, qid = plain_name(f.get('name', '')), f.get('wikidata')
            key = qid or f"wv:{page['title']}:{name}"
            if not (name or qid) or key in cand:
                continue
            p = cand[key] = {'name': name, 'kind': 'attraction', 'hints': [], 'wikidata_id': qid,
                             'osm_id': None, 'facts': [], 'priority': 0 if kind == 'see' else 2}
            seen = f.get('lastedit')

            def add(k, v, raw=None):
                p['facts'].append((k, None if v is None else str(v), raw, 'wikivoyage', url, wv_day, seen))
            try:
                add('coordinates', '%.6f,%.6f' % (float(f['lat']), float(f['long'])))
            except (KeyError, ValueError):
                pass
            if 'hours' in f:
                add('opening_hours', wikivoyage_hours(f['hours']), f['hours'])
            if 'price' in f:
                add('entry_fee_inr', wikivoyage_fee(f['price']), f['price'])
    for e in elements:
        if is_eatery(e):
            continue
        qid, oid = e['tags'].get('wikidata'), f"{e['type']}/{e['id']}"
        if qid in cand and cand[qid]['osm_id']:
            continue  # a second OSM element for the same Wikidata item
        p = cand.setdefault(qid or 'osm:' + oid, {
            'name': None, 'kind': 'attraction', 'hints': [], 'wikidata_id': qid, 'osm_id': None, 'facts': [],
            'priority': 1})
        p['osm_id'], p['osm_name'] = oid, (e['tags'].get('name:en') or e['tags']['name']).split(';')[0]
        p['hints'] += osm_hints(e)
        p['facts'] += osm_facts(e)

    # --- Wikidata: coordinates, official website, sitelink count, "instance of" for the category
    qids = sorted(k for k in cand if re.fullmatch(r'Q\d+', k))
    entities, wd_day = {}, None
    for i in range(0, len(qids), 50):
        d, wd_day = api('wikidata', 'https://www.wikidata.org/w/api.php', action='wbgetentities',
                        ids='|'.join(qids[i:i + 50]), props='labels|claims|sitelinks', languages='en',
                        format='json')
        entities.update(d['entities'])

    def claim_values(e, prop):
        return [c['mainsnak']['datavalue']['value'] for c in e.get('claims', {}).get(prop, [])
                if 'datavalue' in c['mainsnak']]
    classes = sorted({v['id'] for e in entities.values() for v in claim_values(e, 'P31')})
    class_label = {}
    for i in range(0, len(classes), 50):
        d, _ = api('wikidata-classes', 'https://www.wikidata.org/w/api.php', action='wbgetentities',
                   ids='|'.join(classes[i:i + 50]), props='labels', languages='en', format='json')
        class_label.update({q: e.get('labels', {}).get('en', {}).get('value', '') for q, e in d['entities'].items()})
    for qid in qids:
        e, p, url = entities[qid], cand[qid], f'https://www.wikidata.org/wiki/{qid}'
        p['name'] = p['name'] or e.get('labels', {}).get('en', {}).get('value')
        p['hints'] += [class_label[v['id']] for v in claim_values(e, 'P31')]
        for c in claim_values(e, 'P625')[:1]:
            p['facts'].append(('coordinates', f"{c['latitude']:.6f},{c['longitude']:.6f}", None, 'wikidata', url, wd_day, None))
        for site in claim_values(e, 'P856')[:1]:
            p['facts'].append(('website', site, None, 'wikidata', url, wd_day, None))
        p['facts'].append(('sitelinks', str(len(e.get('sitelinks', {}))), None, 'wikidata', url, wd_day, None))

    # --- official pages
    sources = {}
    for qid, sid, publisher, url, key, pattern, value in OFFICIAL:
        page, day = fetch('official', url)
        if qid not in cand:
            continue
        page = re.sub(r'(?s)<(script|style).*?</\1>', ' ', page)
        text = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', page)))
        m = re.search(pattern, text, re.I)
        sources[sid] = (sid, publisher, 'official', 'Publisher copyright; facts only, cited by URL',
                        publisher, url, 0)
        cand[qid]['facts'].append((key, m.expand(value) if m else None, m.group(0) if m else None,
                                   sid, url, day, None))

    # An attraction must be a Wikivoyage listing or have a Wikidata item. An OSM element with no
    # Wikidata tag is merged into such a place only on an exact name match within 300 m; otherwise it is left out.
    def latlon(p):
        return next((tuple(map(float, f[1].split(','))) for f in p['facts'] if f[0] == 'coordinates'), None)

    def km(a, b):
        return math.hypot((a[0] - b[0]) * 111.2, (a[1] - b[1]) * 111.2 * math.cos(math.radians(a[0])))
    listed = [p for k, p in cand.items() if not k.startswith('osm:')]
    for p in listed:  # name: Wikivoyage, else Wikidata label, else OSM
        p['name'] = p['name'] or p.get('osm_name')
    for o in (p for k, p in cand.items() if k.startswith('osm:')):
        for p in listed:
            if (not p['osm_id'] and p['name'] and p['name'].casefold() == o['osm_name'].casefold()
                    and latlon(p) and km(latlon(p), latlon(o)) < 0.3):
                p['osm_id'], p['facts'], p['hints'] = o['osm_id'], p['facts'] + o['facts'], p['hints'] + o['hints']
                break
    located = [p for p in listed if p['name'] and latlon(p)]
    for p in located:
        p['hints'].append(p['name'])
    print(f'attraction candidates: {len(listed)}; with a name and coordinates: {len(located)}')

    # Chosen by evidence, like the eateries: places with usable hours first, then by number of
    # Wikipedia-family sitelinks on Wikidata (a rough notability signal), then Wikivoyage "see" order.
    def evidence(p):
        known = {f[0]: f[1] for f in p['facts'] if f[1] is not None}
        return (-('opening_hours' in known), -int(known.get('sitelinks', 0)), p['priority'])
    attractions = sorted(located, key=evidence)[:N_ATTRACTIONS]

    # --- eateries: OpenStreetMap only (Wikivoyage eat listings mostly lack coordinates).
    # Chosen by how much evidence the element carries, NOT by quality: usable hours first,
    # then a vegetarian tag, a wheelchair tag, a cuisine tag.
    def richness(e):
        t = e['tags']
        return (-bool(parse_hours(t.get('opening_hours', ''))), -('diet:vegetarian' in t),
                -('wheelchair' in t), -('cuisine' in t), e['id'])
    eateries = [{'name': e['tags'].get('name:en') or e['tags']['name'], 'kind': 'eatery', 'hints': ['food'],
                 'wikidata_id': e['tags'].get('wikidata'), 'osm_id': f"{e['type']}/{e['id']}",
                 'facts': osm_facts(e)}
                for e in sorted(filter(is_eatery, elements), key=richness)[:N_EATERIES]]
    return attractions + eateries, list(sources.values())


def best(facts, key, rank):
    """The known value for key from the highest-ranked source, or None."""
    known = [f for f in facts if f[0] == key and f[1] is not None]
    return min(known, key=lambda f: rank[f[3]])[1] if known else None


def travel_times(db, rank):
    """Free-flow driving minutes for every ordered pair, from the OSRM public demo server.
    Its table service takes at most 100 points, so places go in chunks of 50, two chunks per request."""
    coords = {}
    for pid, in db.execute('SELECT id FROM place'):
        facts = db.execute('SELECT key, value, raw_value, source_id FROM fact WHERE place_id=?', (pid,)).fetchall()
        lat, lon = best(facts, 'coordinates', rank).split(',')
        coords[pid] = f'{lon},{lat}'
    ids = sorted(coords)
    chunks = [ids[i:i + 50] for i in range(0, len(ids), 50)]
    for a, b in list(itertools.combinations(range(len(chunks)), 2)) or [(0, 0)]:
        group = chunks[a] + (chunks[b] if b != a else [])
        text, _ = fetch('osrm', 'https://router.project-osrm.org/table/v1/driving/'
                        + ';'.join(coords[i] for i in group) + '?annotations=duration')
        for i, row in zip(group, json.loads(text)['durations']):
            db.executemany('INSERT OR IGNORE INTO travel_time VALUES (?,?,?,?)',
                           [(i, j, None if sec is None else round(sec / 60, 1), 'osrm')
                            for j, sec in zip(group, row) if i != j])


def main():
    places, official_sources = collect()
    DB.parent.mkdir(exist_ok=True)
    DB.unlink(missing_ok=True)
    db = sqlite3.connect(DB)
    db.executescript((ROOT / 'schema.sql').read_text())
    db.executemany('INSERT INTO source VALUES (?,?,?,?,?,?,?)', SOURCES + official_sources)
    db.executemany('INSERT INTO time_band VALUES (?,?,?,?,?)', TIME_BANDS)
    for p in places:
        official = any(f[3].startswith('official') and f[1] is not None for f in p['facts'])
        pid = db.execute('INSERT INTO place (name, kind, category, wikidata_id, osm_id, verification_level) '
                         'VALUES (?,?,?,?,?,?)',
                         (p['name'], p['kind'], 'food' if p['kind'] == 'eatery' else category(p['hints']),
                          p['wikidata_id'], p['osm_id'], 'official-source' if official else 'seed-only')).lastrowid
        db.executemany('INSERT INTO fact (place_id, key, value, raw_value, source_id, source_url, retrieved_on, '
                       'observed_on) VALUES (?,?,?,?,?,?,?,?)', [(pid, *f) for f in p['facts']])
    rank = dict(db.execute('SELECT id, rank FROM source'))
    travel_times(db, rank)
    db.commit()
    header = ('-- Seed database written by ingest.py. Contains data derived from OpenStreetMap, so this file is\n'
              '-- made available under the Open Database License (ODbL) 1.0. © OpenStreetMap contributors.\n'
              '-- Also: facts from Wikivoyage (CC BY-SA 4.0), Wikidata (CC0), official pages cited by URL, and\n'
              '-- travel times from the Project OSRM demo server. Per-row sources are in the fact and source tables.\n')
    (ROOT / 'data' / 'seed.sql').write_text(header + '\n'.join(db.iterdump()) + '\n')
    coverage(db)


def coverage(db):
    """Print measured coverage: a fact counts only if it has a known (non-NULL) value."""
    q = '''SELECT p.kind, p.verification_level, count(*) AS places,
             sum(EXISTS(SELECT 1 FROM fact f WHERE f.place_id=p.id AND f.key='coordinates' AND f.value IS NOT NULL)),
             sum(EXISTS(SELECT 1 FROM fact f WHERE f.place_id=p.id AND f.key='opening_hours' AND f.value IS NOT NULL)),
             sum(EXISTS(SELECT 1 FROM fact f WHERE f.place_id=p.id AND f.key='opening_hours' AND f.value IS NULL)
                 AND NOT EXISTS(SELECT 1 FROM fact f WHERE f.place_id=p.id AND f.key='opening_hours' AND f.value IS NOT NULL)),
             sum(EXISTS(SELECT 1 FROM fact f WHERE f.place_id=p.id AND f.key='entry_fee_inr' AND f.value IS NOT NULL)),
             sum(EXISTS(SELECT 1 FROM fact f WHERE f.place_id=p.id AND f.key='wheelchair'))
           FROM place p GROUP BY 1, 2 ORDER BY 1, 2'''
    print('kind        level            places coords hours hours-text-only fee wheelchair-tag')
    for row in db.execute(q):
        print('%-11s %-16s %6d %6d %5d %15d %3d %14d' % row)
    print('facts:', db.execute('SELECT count(*) FROM fact').fetchone()[0],
          '| travel pairs:', db.execute('SELECT count(*) FROM travel_time').fetchone()[0],
          '| pairs with no route:', db.execute('SELECT count(*) FROM travel_time WHERE freeflow_min IS NULL').fetchone()[0])


if __name__ == '__main__':
    main()
