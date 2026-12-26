-- Evidence Travel Planner schema (week 1 slice).
-- Written for SQLite; the shape maps directly onto the planned Postgres + PostGIS store
-- (coordinates would become a geometry column there).

-- Source register: the licence of every dataset the store keeps.
CREATE TABLE source (
  id          TEXT PRIMARY KEY,
  name        TEXT NOT NULL,
  kind        TEXT NOT NULL CHECK (kind IN ('open-data', 'official', 'derived')),
  licence     TEXT NOT NULL,
  attribution TEXT NOT NULL,
  url         TEXT NOT NULL,
  rank        INTEGER NOT NULL     -- when two sources disagree on a fact, the lower rank wins
);

CREATE TABLE place (
  id          INTEGER PRIMARY KEY,
  name        TEXT NOT NULL,
  kind        TEXT NOT NULL CHECK (kind IN ('attraction', 'eatery')),
  category    TEXT NOT NULL,           -- comma-separated: history, museum, religious, nature, kids, shopping, food, other
  wikidata_id TEXT,
  osm_id      TEXT,                    -- e.g. node/123
  verification_level TEXT NOT NULL
    CHECK (verification_level IN ('field-verified', 'official-source', 'desk-researched', 'seed-only'))
);

-- One row per sourced statement about a place. Nothing is stored without a source and a date.
-- value is NULL when the source says something that could not be safely normalised;
-- the source's own wording is then kept in raw_value and the fact counts as unknown.
CREATE TABLE fact (
  id           INTEGER PRIMARY KEY,
  place_id     INTEGER NOT NULL REFERENCES place(id),
  key          TEXT NOT NULL,          -- coordinates, opening_hours, last_entry, entry_fee_inr, wheelchair,
                                       -- diet_vegetarian, diet_vegan, diet_halal, diet_jain, cuisine, website, sitelinks
  value        TEXT,
  raw_value    TEXT,
  source_id    TEXT NOT NULL REFERENCES source(id),
  source_url   TEXT NOT NULL,
  retrieved_on TEXT NOT NULL,          -- date this project fetched it
  observed_on  TEXT                    -- date the source itself gives (OSM edit, Wikivoyage listing "lastedit")
);
CREATE INDEX fact_place ON fact(place_id, key);

-- Travel times are ESTIMATES: free-flow driving minutes from a routing engine,
-- multiplied by an assumed congestion factor per time band, plus an assumed per-leg overhead.
CREATE TABLE time_band (
  band         TEXT PRIMARY KEY,
  start_min    INTEGER NOT NULL,       -- minutes after midnight, inclusive
  end_min      INTEGER NOT NULL,       -- exclusive; the night band wraps past midnight
  multiplier   REAL NOT NULL,          -- ASSUMED, not measured
  overhead_min INTEGER NOT NULL        -- ASSUMED minutes added to every leg (parking, walk to the gate)
);

CREATE TABLE travel_time (
  from_place INTEGER NOT NULL REFERENCES place(id),
  to_place   INTEGER NOT NULL REFERENCES place(id),
  freeflow_min REAL,                   -- NULL = no route found
  source_id  TEXT NOT NULL REFERENCES source(id),
  PRIMARY KEY (from_place, to_place)
) WITHOUT ROWID;
