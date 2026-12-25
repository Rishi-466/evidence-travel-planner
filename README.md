# Evidence Travel Planner

A trip planner for Hyderabad first, then India, where every recommendation and every rupee in the budget is tied to a dated, linked piece of evidence.

> **Status: planning.** This repository holds the research and build plan. No code has been written yet. Every number below is a target or an estimate from the plan, not a measured result. The full plan, with sources, is in [docs/PLAN.md](docs/PLAN.md).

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

None of these have been measured yet.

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
docs/PLAN.md   Full research and build plan, with sources. Items marked (U) are unverified
README.md      This file
```

Code will be added here as the build starts.
