# Evidence Travel Planner

A trip planner for Hyderabad first, then India, where every recommendation and every rupee in the budget is tied to a dated, linked piece of evidence.

> **Status: the desk-work part of weeks 1 and 2 is built; nothing has been checked in the field.** There is a seeded Hyderabad database from open data, hard filters, the formula ranker, the day solver, an independent validator and a command-line planner. There are no field visits, no budget, no interface and no language model yet. Measured numbers are in [What works today](#what-works-today); everything else in this README is a target or an estimate from the plan. The full plan, with sources, is in [docs/PLAN.md](docs/PLAN.md).

## What works today

Measured on 26 December 2026 by running the commands below on one laptop.

```
uv venv --python 3.11 .venv && uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python planner.py --date 2027-01-09 --adults 2 --children 4 --elders 1 --diet vegetarian --interests history,museum
.venv/bin/python cases.py            # the ten test trips, each checked by the validator
.venv/bin/python -m unittest         # tests for the parsers, filters, ranker, solver and validator
.venv/bin/python ingest.py           # optional: rebuild the database from the open sources
```

The planner builds `data/planner.db` from the committed `data/seed.sql` on first use, so no network is needed to try it. It prints the day plan, the facts used for each stop with source and retrieval date, and the "why not" list.

### Coverage of the seed database

150 places: 100 attractions and 50 eateries. A fact counts only if it has a usable value with a source URL and a retrieval date.

| | Attractions (100) | Eateries (50) |
|---|---|---|
| Coordinates | 100 | 50 |
| Usable opening hours | 21 | 50 |
| Hours given only as text the parser will not guess at | 2 | 0 |
| Entry fee (Indian adult) | 15 | not applicable |
| Wheelchair tag | 3 | 16 |
| Verification level: field-verified | 0 | 0 |
| Verification level: official-source | 2 | 0 |
| Verification level: desk-researched | 0 | 0 |
| Verification level: seed-only | 98 | 50 |

The week 1 bar ("every place has hours, fees, coordinates and a verification level") is **not met**: every place has coordinates and a verification level, but 79 of 100 attractions have no usable hours and 85 have no fee. Open data does not hold them. Those places are never scheduled; they appear in the "why not" list as "not enough data".

- Attraction hours come from Wikivoyage (13 places), OpenStreetMap (7) and official pages (2); one place has hours from two sources. Fees come from Wikivoyage (15 places, several last edited in 2022 or 2023) and one official page, which replaces the Wikivoyage figure for the same museum.
- The two official pages read were the Salar Jung Museum and Statue of Equality "plan your visit" pages. The museum page gives 10:00 to 18:00, closed Fridays, ticket counter closing at 17:15, and ₹100 for an Indian adult; the ₹50 quoted in the plan is out of date. The Telangana Tourism and Birla Science Museum sites did not respond, so Charminar and Golconda have no official facts.
- Eateries were picked from 1,608 OpenStreetMap entries by how much evidence each carries (hours, then diet, wheelchair and cuisine tags), not by quality. 30 carry a vegetarian tag, 3 vegan, 3 halal, 1 Jain.
- The store holds 596 sourced facts. It holds no observations and no costs yet.

### Test trips

`cases.py` runs ten trips taken from the hard cases: a Friday-only visit, a toddler with an elder, a 9 pm arrival, a wheelchair user, a Jain family of six, a long day for two friends, a Friday evening in Ramzan, a late start with a must-see museum, a morning that ends before lunch, and a must-avoid with a must-see.

**10 of 10 produce zero constraint violations**, as judged by `validate.py`, which re-reads the facts and re-derives every rule without using the filter or solver code. The ten run in about 20 seconds in total. The 20 unit tests pass.

Read that result with its limits:

- The wheelchair trip schedules no attractions at all, only lunch. Just 3 attractions carry a wheelchair tag: one says "no", one says "limited", and the one that says "yes" has no usable hours.
- The Jain family gets "lunch: your own choice". The single Jain-tagged eatery was a candidate, but it is a 17 to 26 minute free-flow drive from the scheduled stops and the solver scored the detour as not worth it.
- Monsoon, Ramzan and the ₹1,500 budget are in the case names but are not modelled, so those parts are untested.

### What is estimated or assumed

- **Travel times are estimates.** Free-flow driving times for all 22,350 ordered pairs come from the public OSRM demo server, which routes on OpenStreetMap. The plan asks for congestion multipliers measured in the field; the ones used (morning 1.5, midday 1.3, evening 1.8, night 1.0) and the 10 minutes added to every leg are assumptions.
- **Every visit is assumed to last 60 minutes**, lunch 60 minutes starting between 12:00 and 14:00, and the rest block 45 minutes. There is no visit-length evidence yet.
- **Public holidays are ignored.** Hours such as "closed on public holidays" are stored but not applied.

### The ranker

The formula is `0.40 × interest match + 0.25 × notability + 0.15 × verification level + 0.10 × source count + 0.10 × freshness`. Notability is the number of Wikidata sitelinks; it is not in the plan's feature list and stands in until observations exist. Not implemented, because there is no data for them: aspect scores by traveller type, season and time band; cost against the budget tier; distance from a base; weather exposure; festival effect.

### Changes from the planned stack

| Plan | Used here | Why |
|---|---|---|
| Postgres + PostGIS | SQLite, same tables; coordinates stored as a sourced fact | Postgres is not installed and Docker was not running; no system software was installed |
| Own routing engine on OpenStreetMap data | Public OSRM demo server, three cached requests | Running an engine needs Docker or a build |
| FastAPI service | A command-line script | An interface is outside this slice |

### Known gaps

- No field visits, trip reports, observations, budget, citation checker, language model or interface.
- The solver has no base location, so travel from a hotel or station is not counted. Fixed show times, maximum walking and the soft constraints for heat and effort are not modelled.
- The solver uses one travel time per pair, the slowest time band the day touches. This is safe but can waste a few minutes.
- Categories are assigned by keyword from OpenStreetMap tags, Wikidata types and the place name; 21 attractions fall under "other".
- Safety is not modelled: the 9 pm case sends a solo traveller to a garden listed as open 24 hours.

### Data licences

`data/seed.sql` contains data derived from OpenStreetMap and is offered under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/): © OpenStreetMap contributors. It also holds facts from Wikivoyage (CC BY-SA 4.0, each linked to the page revision it came from), Wikidata (CC0) and two official pages (facts only, cited by URL). Travel times are from the Project OSRM demo server. The `source` table in the database is the source register. Nothing from Google Maps, YouTube, Tripadvisor or Reddit is stored.

## The idea

Most AI trip planners write a confident paragraph and a timetable in one go. This one splits the work:

- **Places come only from a database the team builds and checks.** The planner cannot recommend a place that does not exist.
- **A constraint solver builds the day plan**, using opening hours, travel time, meals and rest. A language model does not write the timetable.
- **Every sentence on screen maps to a stored observation** with a source link and a date. Where the evidence is thin, the app says "not enough data".
- **The budget is built bottom-up**, as ranges, with a source and date on every number.

## Why build it

The plan surveyed 33 products. They fall into two groups, and neither does the above:

| Group | Examples | What they optimise | What they leave out |
|---|---|---|---|
| Booking platforms with a chat layer | MakeMyTrip Myra, ixigo TARA, Yatra DIYA, Booking.com, Expedia, Google AI Mode | Getting you to a booking they earn from | Costs outside what they sell; why a place was picked; an honest "we don't know" |
| AI-native planners | Mindtrip, Layla, Wanderlog, GuideGeek | A good-looking itinerary quickly | Evidence per claim; India realities; feasible timing; a real budget |

The gaps the plan found:

1. **Evidence with counts, dates and confidence**, including "why not" for places left out.
2. **An honest whole-trip budget in rupees**: the auto from the station, the entry ticket, the camera fee, lunch for five.
3. **India realities**: train waitlists, festivals, monsoon, queues, weekly closures, veg and Jain food, accessibility, safety for women and solo travellers.
4. **Who is travelling**: a toddler plus a grandparent with a bad knee changes the whole day.
5. **Refusing to guess.** In one sponsored 2026 survey, 16% of travellers who used AI said it sent them to something that does not exist.
6. **Free offline use.**
7. **No seller's bias.** A planner that sells nothing can rank honestly.

On the academic TravelPlanner benchmark, GPT-4 alone met all constraints on 0.6% of tasks, while approaches that pair a language model with an algorithmic planner are reported at about 97%. That is the technical case for the solver.

## Where the evidence comes from

The original brief was to pick places from Google Maps reviews and YouTube videos. The research found that cannot be done by mining those sources:

| Source | What its terms allow |
|---|---|
| Google Maps | Store the place ID only. Reviews may be shown live with attribution, at most 5 per place. No storing, scraping or content derived from them |
| YouTube | No scraping, no stored copies, no derived data. Only the video's owner can download its captions |
| Tripadvisor | Only the location ID may be cached |
| Reddit | Needs approval; no model training on its content |

So the plan builds an evidence store the team may legally keep:

| Source | What it gives |
|---|---|
| Team field visits to the top 30 places, with a fixed checklist | Fees, queue times, steps counted, toilets, wheelchair path, UPI acceptance, real auto fares |
| Official pages (ASI, museums, Telangana Tourism, Hyderabad Metro, TGSRTC) | Fees, timings, closures, fares |
| Open data (OpenStreetMap, Wikidata, Wikivoyage, Overture) | Geometry, hours, wheelchair tags, descriptions |
| Trip reports submitted with consent | Observations and costs by traveller type |
| Blogs and news, facts only, with a link | Prices, festival effects |
| Video notes, with the creator's permission or logged by hand | Crowding, walking effort, food, each with a timestamp link |

Google Maps appears only as a live, attributed panel beside the team's own evidence. Nothing from it is stored.

Every place carries a verification level that the interface shows: field-verified, official-source, desk-researched, or seed-only.

## How it works

```
Sources (field forms, official pages, open data, trip reports)
      │  Python ingestion jobs
      ▼
Postgres + PostGIS + pgvector   ← facts, observations, costs, embeddings, geo
      ▲
FastAPI service ── parse profile → filter + retrieve → rank → solve (OR-Tools)
      │            → budget → explain → verify citations
      ▼
React + TypeScript PWA
  Own map tiles (so offline caching is allowed)
  Service worker caches the plan, evidence cards and tiles
  Optional live "On Google Maps" panel, attributed
```

### Choosing a place

1. **Hard filter.** Remove places closed on the trip dates, beyond the party's mobility limit, failing the diet rule, or on the must-avoid list. Each removal records its reason.
2. **Retrieve** by category, area and interests, plus search over observation text for wishes such as "quiet places my grandmother can sit".
3. **Score** about 120 features per candidate: interest match, evidence for this traveller type, season and time of day, source count, freshness, cost against the budget tier, distance, weather exposure, festival effect.
4. **Rank.** A transparent weighted formula ships first. A learned ranker replaces it only once it beats the formula on the test set.
5. **Diversify**, so the list is not five forts, with an indoor option for monsoon and summer afternoons.
6. **Score confidence** from source count, agreement and freshness. Below a floor, the place is never auto-scheduled.
7. **Explain with citations.** A checker confirms every sentence maps to a stored row; anything unsupported is deleted.
8. **"Why not".** Excluded places are listed with the stored reason, such as "Closed on Fridays".

### Building the day

The schedule is solved with Google OR-Tools.

- **Hard constraints:** opening hours and last entry, weekly closed days, fixed show times, travel time between stops, arrival and departure times, maximum continuous walking, a lunch slot, a rest block when the party includes under-6s or elders.
- **Soft constraints:** outdoor stops at midday in summer, backtracking across the city, more than one high-effort stop a day for elders.
- **Re-planning:** rain, a closure or a late start becomes a changed constraint and the solver re-runs for the time left, showing what changed and why.

The language model has three jobs only: turn the traveller's words into a profile, reword explanations, and answer questions from stored evidence.

### What "lakhs of parameters" honestly means

| Quantity | First version (150 places) |
|---|---|
| Signal cells per place in the schema | 5,120 (40 aspects × 8 traveller types × 4 seasons × 4 time bands). This is capacity, not data |
| Source-linked observations stored | Target of 3,000 or more, counted from the database |
| Data points scored per plan | About 1 lakh: 150 candidates × 120 features, plus a 150 × 150 travel-time table in 4 time bands |

## The budget

Built per person per day, then summed for the party:

| Line | How it is computed |
|---|---|
| Stay | Nightly price band for the tier and area × rooms needed |
| Local transport | Summed over the actual scheduled legs: metro and bus fare tables, auto and cab estimated from distance, vehicles needed for the party size |
| Food | Meals per day × observed price band for the tier and diet |
| Entry and extras | Exact fees for the scheduled places by visitor type, plus camera, parking and guide |
| Getting there | Typical train fare by class, or an indicative flight fare |
| Contingency | 10% |

Three tiers: **Shoestring**, **Comfort** and **Premium**.

Rules:

- **Ranges, not single numbers.** A line with fewer than five observations is marked "rough estimate".
- **A source and a date on every number.**
- **Old numbers age out** and widen the range.
- **Group size matters.** Rooms and vehicles are shared, per-head costs are not, and child and senior fees are applied.

There is no reliable free feed of live flight or hotel prices, so the budget is an estimator that links out to book. "Dynamic" here means the estimate changes with the dates, the party and the plan. It does not mean live fares, and the interface must never imply that.

## Trust rules

1. Every factual sentence maps to a stored row with a source link and a date.
2. Freshness is always visible.
3. Thin evidence produces "not enough data", not a guess.
4. The team's evidence and third-party live panels are visually separate.
5. Safety notes are dated reports with counts, never a verdict about an area or its people.
6. No urgency cues, no pre-ticked extras, no price without its exclusions.
7. A "report an error" control on every card, and a public log of corrections.

## Targets

Only the first row has a measurement so far, on ten cases and not yet on the golden set: see [What works today](#what-works-today). The rest have not been measured.

| Check | Target |
|---|---|
| Hard-constraint violations (closed, overlapping, impossible travel) | 0 |
| Places not in the database | 0 |
| Sentences with no supporting row, after the checker | 0 |
| Citations that support their sentence (sampled, human-checked) | 95% or more |
| Correct "not enough data" on 20 unanswerable questions | 90% or more |
| Budget total inside the human reference range | 80% or more of test cases |
| Preferred over two general chat assistants in a blind rating | 60% or more of cases |
| First plan | Under 8 seconds at the 95th percentile |

A golden set of 30 Hyderabad trip requests gates every release. It covers the hard cases: a wheelchair user in monsoon, a Jain family of six with grandparents, a solo woman arriving at 9 pm, two friends on ₹1,500 a day, a Friday-only visit, Ramzan week.

## Legal ground rules

- **Prices** are always all-in for the party, as a range, marked as an estimate.
- **No account is needed** in the first version; the trip profile stays in the browser.
- **No personal data goes to a language model**: only the structured profile (ages, diet, budget tier).
- **Trip reports** follow India's online-review standard, IS 19000: identify the author, do not edit reports, show the date, keep a moderation log.
- **Source licences are respected** and recorded in a source register.

The plan designs for India's data-protection rules (core duties from 13 May 2027) and consumer-protection rules on dark patterns. It is not legal advice.

## First version scope

A four-week build, Hyderabad only:

| Week | Work | Done when |
|---|---|---|
| 1 | Schema; 100 attractions and 50 eateries seeded from open data; facts from official pages; first 10 field visits; travel-time table | Every place has hours, fees, coordinates and a verification level |
| 2 | 20 more field visits; observation extractor; hard filters; formula ranker; solver | The first 10 test cases produce zero constraint violations |
| 3 | Three-tier budget; evidence cards and citation checker; "why not"; confidence; interface with map | Every sentence on screen has a source and date |
| 4 | Re-plan; offline mode; 30-case golden set in CI; blind comparison; privacy notice | The release gate passes and measured numbers are written into this README |

**Not in the first version:** booking, payments, affiliate links, user accounts, live flight or hotel prices, regional-language interface, native apps.

Later phases extend to Telangana and South India, then the top 50 Indian destinations, then five cities abroad popular with Indian travellers.

If time runs short, the first cuts are offline maps and free-text input. Citations, dates, "not enough data", the solver and the golden set are never cut.

## Repository layout

```
docs/PLAN.md      Full research and build plan, with sources. Items marked (U) are unverified
schema.sql        Tables: source register, place, fact, time band, travel time
ingest.py         Builds the database from OpenStreetMap, Wikidata, Wikivoyage and official pages
data/seed.sql     The seeded database as SQL, written by ingest.py
rules.py          Trip description, day rules and the opening-hours parsers
planner.py        Hard filters, formula ranker, OR-Tools day solver and the command line
validate.py       Independent check of a plan against the hard constraints
cases.py          The ten test trips
test_planner.py   Unit tests
```
