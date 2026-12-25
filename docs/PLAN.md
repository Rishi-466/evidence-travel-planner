# Evidence-backed AI travel assistant: landscape, compliance and build plan

Prepared 25 December 2026. Research was done by web search and by reading primary pages where possible. Anything marked **(U)** could not be verified against a primary or reliable source and should be checked before it is relied on or quoted. Nothing here is legal advice.

---

## 0. One-page summary

**What to build.** A trip planner for Hyderabad first, then India, then the world, whose difference is that every recommendation and every rupee in the budget is tied to a dated, linked piece of evidence, and the day plan is produced by a constraint solver, not written freehand by a language model.

**Why this is not another travel-planner demo.** The field is crowded but the products cluster in two groups, and neither does this:

| Group | Examples | What they optimise | What they leave out |
|---|---|---|---|
| Booking platforms adding a chat layer | MakeMyTrip Myra, ixigo TARA, Yatra DIYA, Booking.com, Expedia, Google AI Mode | Getting you to a booking they earn from | Total trip cost outside what they sell (local transport, food, entry fees); why a place was picked; honest "we don't know" |
| AI-native planners | Mindtrip, Layla, Wanderlog, GuideGeek | A good-looking itinerary quickly | Evidence per claim; India realities; feasible timing; a real budget |

**The five gaps nobody fills well** (detail in section 1.3):

1. Recommendations with cited, dated evidence and a stated confidence, including "why not" for places left out.
2. An honest whole-trip budget in INR, bottom-up, as ranges, with a source and date for every number.
3. India realities: train waitlists, festivals, monsoon, queues, weekly closures, veg/Jain food, accessibility, women's and solo safety.
4. Group and multi-generation constraints (a toddler plus a grandparent with a bad knee changes the whole day).
5. Works offline, and says "not enough data" in place of guessing.

**The three compliance facts that shape the design.**

1. **Google Maps reviews cannot be the evidence store.** Google's Places policies forbid storing reviews, scraping, and creating content derived from Maps content; the API returns at most 5 reviews per place. Google data can be shown live with attribution, not mined. The same is true of Tripadvisor (only the location ID may be cached) and, in practice, YouTube (no scraping, no stored copies, no derived data from API data). The original brief ("pick places from Google Maps reviews and YouTube videos") has to be delivered a different way: see section 2.2.
2. **The free flight/hotel API the team would expect to use is gone.** Amadeus closed its self-service developer portal on 17 July 2026. Live bookable prices now need a commercial contract or an affiliate programme with traffic requirements. The budget engine must therefore be an estimator with stated sources, not a live fare feed.
3. **Indian consumer and privacy rules are tightening on fixed dates.** The Consumer Protection (E-Commerce) (Amendment) Rules 2026 take effect 1 January 2027 (yearly dark-pattern self-audit for e-commerce entities). Core DPDP obligations apply from 13 May 2027. Design for both now: all-in prices, no false urgency, consent and deletion built in.

**MVP in four weeks (Hyderabad only).** About 150 places (attractions and eateries), a hand-built and field-checked evidence store, a 1 to 3 day itinerary solver, a three-tier budget with ranges and sources, per-claim citations, re-planning for rain or closure, an offline-capable web app, and an evaluation harness with 30 human-checked itineraries. No booking, no affiliate links, no user accounts.

**The honest "lakhs of parameters" statement.** Per place the schema has 5,120 possible signal cells; the MVP will fill a small share of those with real observations (target 3,000+ source-linked observations across 150 places). Each plan request evaluates roughly one lakh stored values (features and travel times). Section 3.1 shows the arithmetic.

---

## Part 1. Landscape

### 1.1 Product survey (33 products)

How to read this: "Data" is where the product's content comes from. "Money" is the business model. Where a cell is general industry knowledge and not from a linked source it is marked (U).

#### Indian OTAs and planners

| # | Product | What it actually does | Data | Money | Concrete weaknesses |
|---|---|---|---|---|---|
| 1 | **MakeMyTrip + Myra** | Largest Indian OTA. Myra is a GenAI assistant (launched Aug 2025; Myra 2.0 reported May 2026) for discovery, booking and post-sales by text and voice in English, Hindi and other Indian languages. OpenAI API tie-up announced Feb 2026. ([BusinessWire](https://www.businesswire.com/news/home/20250806170695/en/MakeMyTrip-Launches-Multilingual-GenAI-Trip-Planning-Assistant-Making-Travel-Booking-Conversational-and-Inclusive/), [Nasdaq](https://www.nasdaq.com/press-release/makemytrip-deepens-ai-first-strategy-openai-collaboration-2026-02-18), [India TV](https://www.indiatvnews.com/technology/news/makemytrip-myra-2-0-ai-asssistant-to-help-completing-travel-bookings-through-voice-conversations-2026-05-14-1041087)) | Own inventory (airlines, hotels, buses, trains), own reviews | Commission, markup, convenience fees, ads (U) | Recommends what it sells. No local-transport or food budget. Trustpilot reviews complain of fees retained after airline cancellations ([Trustpilot](https://ca.trustpilot.com/review/www.makemytrip.com?page=6)). 281 complaints on the National Consumer Helpline travel dashboard since 25 Apr 2025 ([NCH](https://consumerhelpline.gov.in/public/dashboard/companywiserefund/6)); these are filings, not findings. |
| 2 | **Goibibo** | Sister brand of MakeMyTrip; flights, hotels, buses, trains. Uses AI for personalisation and fare prediction; no separate 2026 planner found ([Skift](https://skift.com/2025/07/22/we-asked-5-online-travel-agencies-in-india-how-theyre-really-using-ai/)). | Shared group inventory | Same as MMT (U) | 363 NCH complaints since 25 Apr 2025 ([NCH](https://consumerhelpline.gov.in/public/dashboard/companywiserefund/6)). No itinerary planning. |
| 3 | **ixigo + TARA** | Relaunched as an "AI-native" app on 13 May 2026. TARA plans, books and manages trips by voice or text in English, Hindi and Hinglish; Trip Mode gathers boarding pass, gate and alerts. ChatGPT apps for ixigo, AbhiBus and ConfirmTkt in Apr 2026. ([PhocusWire](https://www.phocuswire.com/news/technology/ixigo-launches-travel-app-conversational-booking-agentic-ai), [AltexSoft](https://www.altexsoft.com/travel-industry-news/ixigo-turns-travel-app-into-an-ai-trip-assistant/)) | Train, flight, bus inventory; strongest rail utility data in India (waitlist prediction via ConfirmTkt) (U) | Ticketing fees and commissions; trains over 40% of revenue ([Inc42](https://inc42.com/features/travel-tech-2025-review-regulations-disruption-and-reality-checks)) | Strong on transport, thin on "what to do there". No evidence per recommendation. No whole-trip budget. |
| 4 | **Cleartrip** | Flipkart-owned OTA (U); flights, hotels, buses. No AI planner found in 2025-26 coverage. | Own inventory | Commission, fees (U) | No planning layer at all. |
| 5 | **EaseMyTrip** | OTA. Integrated with the ChatGPT app in Apr 2026 ([Business Today](https://www.businesstoday.in/amp/technology/story/openais-chatgpt-app-integrates-easemytrip-what-it-means-for-users-523894-2026-04-03)). | Own inventory | Commission (U); a convenience fee that, per its own replies, applies when another discount is used | Reviewers report a convenience fee appearing at the payment page ([Trustpilot](https://www.trustpilot.com/review/easemytrip.com?page=6)): the drip-pricing pattern. |
| 6 | **Yatra + DIYA** | DIYA launched Aug 2025; multi-city planning and booking added Apr 2026; chat and voice. ([AltexSoft](https://www.altexsoft.com/travel-industry-news/yatra-launches-an-ai-travel-agent-for-end-to-end-booking/), [Skift](https://skift.com/2025/08/18/what-makemytrip-and-yatras-back-to-back-ai-launches-signal-for-indian-otas/)) | Own inventory | Commission; corporate travel (U) | "100 languages" and "world's first" are company claims. Planning is a route to booking; no evidence or budget beyond bookables. |
| 7 | **IRCTC + AskDISHA 2.0** | Official rail ticketing. AskDISHA 2.0 (CoRover) books, cancels, tracks refunds and PNR by voice/text ([Business Today](https://www.businesstoday.in/personal-finance/news/story/irctc-askdisha-2-ai-assistant-train-ticket-booking-refund-cancellation-478255-2025-05-29)). | Indian Railways reservation system | Service charges, catering, tourism packages (U) | A transaction bot, not a planner. Early users reported issues with Tatkal waitlist preferences and chatbot fees. |
| 8 | **redBus** | Bus ticketing (MakeMyTrip group); also sells train tickets. No AI planner found. | Bus operator inventory, own ratings | Commission (U) | Single mode; nothing on the destination. |
| 9 | **Thrillophilia** | Marketplace for tours, activities and packages. | Local operators | Commission/markup on packages (U) | Many refund and cancellation complaints on consumer forums ([ConsumerComplaints](https://www.consumercomplaints.in/bycompany/thrillophilia-a480931.html), [Voxya](https://voxya.com/consumer-complaints/refund-not-provided-by-thrillophilia-/244468)); self-selected, but a consistent pattern. Sells packages, does not plan around the traveller. |
| 10 | **Holidify** | Destination guides plus a marketplace of 3,000+ travel agents after merging with TripCrafters (2023) ([Inc42](https://inc42.com/buzz/travel-planning-startups-holdify-tripcrafters-merge/)). | Editorial content, agent quotes | Commission on agent-sold packages | Editorial lists, not personalised. Lead-gen model means your enquiry goes to agents. |
| 11 | **Tripoto** | Community travelogues and itineraries. | User-written trip stories | Ads, sponsored posts, affiliate (low-confidence source: [Vizologi](https://vizologi.com/business-strategy-canvas/tripoto-business-model-canvas/)) (U) | Unstructured stories; variable quality and age; no constraint-aware plan or budget. |
| 12 | **TripHobo / Inspirock** | Older template-style itinerary builders. Inspirock was acquired by Klarna in Oct 2021 ([CB Insights](https://www.cbinsights.com/company/inspirock)). TripHobo's current status (U). | POI databases | Affiliate (U) | Pre-LLM, static popularity lists; effectively stalled (U). |

#### Global platforms

| # | Product | What it actually does | Data | Money | Concrete weaknesses |
|---|---|---|---|---|---|
| 13 | **Google (AI Mode Canvas, Ask Maps, Flight Deals)** | Canvas builds a trip plan in a side panel from Search, Maps reviews/photos and the web (US desktop, Labs, as of Nov 2025). Agentic restaurant booking live in the US; flight/hotel booking promised with partners, no date found. Ask Maps (Gemini chat inside Maps) launched 12 Mar 2026 in the US and India, English only in India. ([Google blog](https://blog.google/products/search/agentic-plans-booking-travel-canvas-ai-mode/), [Google Maps blog](https://blog.google/products-and-platforms/products/maps/ask-maps-immersive-navigation/), [Business Today](https://www.businesstoday.in/amp/technology/story/google-maps-gets-ask-maps-feature-in-india-and-the-us-know-how-this-ai-feature-works-523290-2026-03-31)) | 300M places, 500M contributors' reviews; Search index | Ads; referral to partners | The strongest competitor on raw data. Still no bottom-up INR budget, no per-claim evidence with counts and dates, no India train/festival logic, no offline plan. Canvas is US-only. Popularity-led. |
| 14 | **Tripadvisor** | Reviews plus an OpenAI-built itinerary generator (2023). Data licensed into Perplexity (Jan 2025), ChatGPT app, Claude and Alexa+ (2026). ([PhocusWire](https://www.phocuswire.com/tripadvisor-perplexity-ai-partnership), [Tripadvisor newsroom](https://tripadvisor.mediaroom.com/2026-04-23-How-AI-Is-Changing-the-Way-We-Plan-Travel)) | 1bn+ reviews and contributions; Viator's 300k experiences | Hotel referral, Viator commissions, data licensing | India coverage skews to foreign visitors (U). Review authenticity is a long-running concern (U). Itineraries are lists; timing and budget are weak. |
| 15 | **Booking.com AI Trip Planner** | Chat planner inside the app, beta 2023, widened 2024-25; a human confirms each booking. | Own accommodation inventory and reviews | Commission | A USA TODAY test could not book a rental car through it ([Yahoo/USA TODAY](https://ca.news.yahoo.com/ai-trip-planning-tool-best-134756743.html)). Accommodation-first; activities and local costs thin. |
| 16 | **Expedia Romie (+ Layla)** | Romie: AI assistant for planning and group chat, opt-in via EG Labs on iPhone in the US. Expedia acquired Layla on 31 Jul 2026 ([Expedia IR](https://ir.expediagroup.com/news-and-events/news/news-details/2026/Expedia-Group-acquires-Layla-accelerating-its-AI-powered-trip-planning-and-booking-strategy/default.aspx)). | Expedia Group supply | Commission, merchant margin | US-centric; India is not a focus market. Labs-gated. |
| 17 | **Kayak (AI Mode, then "Ask AI")** | Natural-language metasearch launched 15 Oct 2025 ([TechCrunch](https://techcrunch.com/2025/10/16/kayak-launches-an-ai-mode-for-travel-questions-search-and-bookings/)); renamed or replaced by "Ask AI" in spring 2026 (exact date (U)). | Metasearch feeds plus an LLM | Referral fees, ads | Search, not planning. No destination evidence. |
| 18 | **Skyscanner** | Flight metasearch. Savvy Search (2024, includes India) and "Explore with AI" beta (2026); ChatGPT app. ([Skyscanner](https://www.skyscanner.com/destinations/advice/savvy-search), [Skyscanner news](https://www.skyscanner.net/news/summer-product-release-2026-uk)) | Airline and OTA feeds | Referral fees | Inspiration plus flight price only. API closed to small developers (section 2.1). |
| 19 | **Airbnb** | Homes, experiences, services. AI support in 50+ languages; AI trip planning starting in the US in the 2026 update; a full AI travel agent reported for H1 2027 (single outlet, (U)). CEO has said a chatbot is the wrong interface for travel. ([Airbnb news](https://news.airbnb.com/airbnb-2026-fall-update), [YourStory](https://yourstory.com/ai-story/airbnb-ai-travel-agent-launch-2027)) | Own listings and reviews | Service fees | Closed world: only Airbnb supply. |
| 20 | **Rome2Rio** | Door-to-door multimodal route search. | Operator timetables, estimates; flights via GotoGate | Referral | Prices and durations are estimates; reviewers report car timings "way out" on an India trip and taxi prices far off ([Trustpilot](https://uk.trustpilot.com/review/rome2rio.com?page=9)). |
| 21 | **Klook** | Activities and tickets marketplace, strong in Asia. | Local operators | Commission | Complaints centre on meeting points, descriptions not matching, slow service ([ProductReview](https://www.productreview.com.au/listings/klook-travel)). Sells tickets, does not plan days. |
| 22 | **GetYourGuide** | Tours marketplace. | Local operators | Commission | Trustpilot about 3.8; last-minute cancellations, a different operator turning up, slow refunds ([Trustpilot](https://uk.trustpilot.com/review/www.getyourguide.com?page=5)). |
| 23 | **Viator** (Tripadvisor) | Tours marketplace; free Basic Access affiliate API ([Viator](https://partnerresources.viator.com/travel-commerce/affiliate/)). | Local operators | Commission | Same reseller issues; India long tail is thin (U). |

#### AI-native planners and 2025-26 entrants

| # | Product | What it actually does | Data | Money | Concrete weaknesses |
|---|---|---|---|---|---|
| 24 | **Wanderlog** | Collaborative itinerary builder with map, lists and an AI assistant. | Map and place data from third parties (U), user lists | Pro about $39.99/year for offline, route optimisation, Gmail import ([App Store](https://apps.apple.com/app/id1476732439)) | Offline is paywalled; slows on big trips; no in-app booking; cost figures are estimates ([Trustpilot](https://www.trustpilot.com/review/wanderlog.com?page=2)). You still do the research yourself. |
| 25 | **TripIt** (SAP Concur) | Organises bookings you already made from forwarded emails; Pro adds alerts. Apple Intelligence import added Apr 2026 ([TripIt](https://www.tripit.com/web/blog/news-culture/automate-travel-plans-tripit-pro-apple-intelligence)). | Your confirmation emails | Pro about $49/year (U) | Not a planner at all. |
| 26 | **Layla** | Conversational planner and booker (Berlin, 2023). Bought Roam Around (Feb 2024); bought by Expedia (Jul 2026). ([TechCrunch](https://techcrunch.com/2024/02/12/travel-startup-layla-acquires-flyr-backed-ai-itinerary-building-bot), [Skift](https://skift.com/2026/07/31/expedia-acquired-ai-trip-planner-layla-exclusive/)) | Partner supply (U) | Affiliate; paid tier (U) | Trustpilot about 3.5 with refund and billing complaints ([Trustpilot](https://www.trustpilot.com/review/layla.ai?page=2)); Outside reported a "memorable hallucination" ([Outside](https://www.outsideonline.com/adventure-travel/advice/ai-trip-planning)). |
| 27 | **Mindtrip** | Chat plus live map and auto-updating itinerary; agentic flight booking with Sabre and PayPal (Feb 2026), Mindtrip Stays (Jul 2026); white-label for tourism boards. About $22.5M raised. ([PhocusWire](https://www.phocuswire.com/news/startups/2025-hot-25-travel-startups-check-in-2026), [Skift](https://skift.com/2024/09/17/mindtrip-raises-12-million-in-tough-funding-environment-for-ai-trip-planners/)) | Sabre, partner content, creators | Bookings, B2B tools for destinations, creator revenue share | Afar's tester found it treated future dates as past and struggled with "downtown under $300" ([Afar](https://www.afar.com/magazine/we-tested-ai-travel-planning-apps-here-are-the-3-that-actually-worked)). US/Europe focus. Strong UI, so do not compete on UI. |
| 28 | **GuideGeek** (Matador) | Free chat assistant on WhatsApp, Instagram, Messenger; white-label bots for destinations ([GuideGeek](https://guidegeek.com/about)). | LLM plus Matador editorial and live sources (U) | Tourism-board contracts | Chat only: no map, no schedule solver, no budget. |
| 29 | **Roam Around** | Early ChatGPT-wrapper itinerary bot; folded into Layla in 2024 ([PhocusWire](https://www.phocuswire.com/startup-travel-planner-layla-acquires-ai-itinerary-builder-roam-around)). | LLM | n/a | The archetype of the "lakhs of demos" this project wants to avoid. |
| 30 | **Tripnotes** | AI planner that turned saved links and notes into itineraries (U). No 2026 information found; status (U). | (U) | (U) | (U) |
| 31 | **iPlan.ai** | Minute-by-minute day planner app ([App Store](https://apps.apple.com/app/id1611716564)). | POI database (U) | In-app purchase (U) | Recent updates are bug fixes only; no evidence layer. |
| 32 | **ChatGPT travel apps / OpenAI** | Booking.com and Expedia apps inside ChatGPT since Oct 2025; later Skyscanner, Viator, ixigo, EaseMyTrip. Booking completes on the partner site. OpenAI reportedly dropped in-chat hotel booking in Mar 2026 and later bought Odessia, an IATA-accredited agency (sequence (U)). ([Skift](https://skift.com/2025/10/06/expedia-booking-chatgpt-apps-openai/), [Hospitality Net](https://www.hospitalitynet.org/opinion/4135439/why-openai-bought-an-ai-travel-agent)) | Partner apps plus the model | Referral | General model: no India cost model, no persistent evidence store, no guarantee the plan is feasible. |
| 33 | **2026 entrants: Lola, Vayo, Voyagier, Instinct, Navifare** | Niche agents (experiences, frequent leisure travellers, luxury, text-based booking, cheap flights) named in PhocusWire's 2026 coverage ([PhocusWire](https://www.phocuswire.com/news/online/travel-newsmakers-2026)). | Partner supply | Bookings | All compete on booking; none is India-first or evidence-first. Details (U). |

#### What independent testing says about AI planners in general

- A US survey (Greetwell, fielded Aug 2026, 485 AI-using travellers) found 55% hit at least one bad recommendation: wrong prices, hours or details 27%; unavailable 21%; **a place or activity that does not exist 16%**; permanently closed 10% ([Stacker](https://stacker.com/stories/travel/survey-ai-hallucinated-travel-destinations-1-6-users)). It is a sponsored survey; weigh it accordingly.
- Reviewers repeatedly name timing and distances as the commonest failure ([The Traveler, 2026](https://www.thetraveler.org/best-ai-travel-planners-tested-on-real-trips-in-2026.md)).
- On the academic TravelPlanner benchmark, GPT-4 met all constraints on 0.6% of tasks ([paper](https://arxiv.org/html/2402.01622v4)). A trained agent reached 56.9% versus a GPT-5 baseline of 21.2% ([Planner-R1](https://arxiv.org/pdf/2509.25779v1)). Combining an LLM with an algorithmic planner reached 97% (Hao et al. 2025, as cited in [TravelBench](https://arxiv.org/html/2512.22673v1)). **This is the technical case for section 3.3: let a solver build the schedule.**

### 1.2 Gap analysis: capability × who has it

Key: ● does it well, ◐ partly, ○ not found. Judgements are from the sources above and from product descriptions; they are assessments, not measurements.

| Capability | Indian OTAs (MMT, ixigo, Yatra) | Google (AI Mode, Ask Maps) | Tripadvisor | Booking / Expedia | Mindtrip / Layla | Wanderlog | Content sites (Holidify, Tripoto) |
|---|---|---|---|---|---|---|---|
| Conversational planning | ● | ● | ◐ | ● | ● | ◐ | ○ |
| Book inside the product | ● | ◐ (restaurants; flights/hotels pending) | ◐ | ● | ● | ○ | ◐ (via agents) |
| Indian languages and voice | ● | ◐ (English in India for Ask Maps) | ○ | ○ | ○ | ○ | ○ |
| Map and route view | ◐ | ● | ◐ | ◐ | ● | ● | ○ |
| Each recommendation cites dated evidence with source count | ○ | ◐ (links, no counts or dates) | ◐ (review snippets) | ○ | ◐ (links) | ○ | ○ |
| States confidence / says "not enough data" | ○ | ○ | ○ | ○ | ○ | ○ | ○ |
| "Why not" for excluded places | ○ | ○ | ○ | ○ | ○ | ○ | ○ |
| Whole-trip INR budget incl. local transport, food, entry fees | ○ | ○ | ○ | ○ | ◐ (rough estimates) | ◐ (manual expense tracker) | ◐ (static "budget" articles) |
| Budget as ranges with a source and date per number | ○ | ○ | ○ | ○ | ○ | ○ | ○ |
| Schedule proven feasible (hours, travel time, closures) | ○ | ◐ | ○ | ○ | ◐ | ◐ (route optimise, Pro) | ○ |
| Train waitlist / confirmation odds | ● (ixigo/ConfirmTkt) | ○ | ○ | ○ | ○ | ○ | ○ |
| Festival, monsoon, weekly-closure awareness | ○ | ◐ | ○ | ○ | ○ | ○ | ◐ (articles) |
| Queue and crowd by time of day | ○ | ◐ (Popular Times) | ○ | ○ | ○ | ○ | ○ |
| Veg / Jain / halal food filtering that is reliable | ○ | ◐ | ◐ | ○ | ◐ | ○ | ○ |
| Accessibility (steps, wheelchair, toilets, shade, seating) | ○ | ◐ (wheelchair flag) | ◐ | ◐ (hotels) | ○ | ○ | ○ |
| Safety notes for women and solo travellers, sourced | ○ | ○ | ◐ (forums) | ○ | ○ | ○ | ◐ (blogs) |
| Multi-generation / group constraints in the schedule | ○ | ○ | ○ | ◐ (Romie group chat) | ◐ | ◐ (collaboration) | ○ |
| Re-plan on disruption (rain, closure, delay) | ◐ (transport alerts) | ◐ | ○ | ◐ | ◐ | ○ | ○ |
| Offline use | ◐ (tickets) | ◐ (offline maps) | ○ | ◐ | ○ | ◐ (paid) | ○ |
| No commercial bias in what is recommended | ○ | ◐ | ◐ | ○ | ◐ | ● | ◐ |

### 1.3 The gaps nobody fills well

1. **Evidence, counts, dates, confidence.** No product tells you "12 of 15 family reports from the last 18 months mention the climb at Golconda is hard with a stroller; 3 sources; newest March 2026" (illustrative wording, not real data). They give a paragraph that sounds sure.
2. **Honest total cost in INR.** Booking platforms price what they sell. Nobody prices the auto from the station, the entry ticket, the camera fee, lunch for five, and the buffer, and shows where each number came from.
3. **India realities.** Waitlist odds exist (ixigo), but nobody joins them to the day plan. Festivals that close roads, monsoon afternoons, Friday museum closures, 6 am openings, queue build-up, dry days, prayer-time closures: none is modelled.
4. **Who is travelling.** Toddlers, elders, mobility limits, Jain food, a group of 9 that needs two cabs: handled by free-text prompts at best, never by constraints.
5. **Refusing to guess.** Given that 16% of AI users in one survey report being sent to something that does not exist, a planner that can only output places from a verified database, and that says "not enough data" when evidence is thin, is a real differentiator.
6. **Offline and low-connectivity use**, free.
7. **No seller's bias.** A planner that sells nothing can rank honestly. This is a portfolio project's natural advantage.

What not to compete on: booking, inventory breadth, voice in ten languages, glossy UI. The incumbents have money and supply; a student team does not.

---

## Part 2. How these products really work, and compliance

### 2.1 Supply side: where prices and inventory come from

| Layer | Who | How access works | Realistic for a student team? |
|---|---|---|---|
| Flights via GDS / NDC | Amadeus, Sabre, Travelport | Commercial contract and accreditation. **Amadeus shut its self-service portal on 17 Jul 2026; only Enterprise access remains** ([PhocusWire](https://www.phocuswire.com/amadeus-shut-down-self-service-apis-portal-developers)). Sabre and Travelport are sales-gated. | No. |
| Flight aggregators with self-serve APIs | Duffel | Instant test tokens; reported pricing about $3 per order plus 1% of order value ([third-party summary](https://travel-code.com/news/amadeus-self-service-api-alternatives)) (U; check Duffel's own page). Built for selling tickets. | Only if you sell tickets. Not needed. |
| Flight metasearch | Skyscanner, Kayak | Partner approval; one source says Skyscanner refuses sites under 100k monthly users ([Geekflare](https://geekflare.com/guides/flight-booking-api/)) (U). Kiwi Tequila now routes sign-ups through its affiliates team (U). | No. |
| Flight price data for affiliates | Travelpayouts (Aviasales data API) | Free to join; cached "lowest fare" data API needs no brand approval; real-time search API is limited to user-initiated searches, default 100 requests/hour per user IP, no scraping or mixing with other metasearch ([Travelpayouts](https://support.travelpayouts.com/hc/en-us/articles/20384016664594-Brands-that-provide-access-to-APIs-and-data-feeds-for-Travelpayouts-partners), [search API rules](https://support.travelpayouts.com/hc/en-us/articles/30565016140434)). From 27 Apr 2026 some programmes need an access review. Their Hotellook hotel API is closed ([FAQ](https://support.travelpayouts.com/hc/en-us/articles/29534131568530-FAQ-on-the-closure-of-Hotellook)). | Yes, later, for indicative intercity fares. Coverage of Indian domestic fares (U). |
| Hotels | Booking.com Demand API; bedbanks (Hotelbeds, TBO etc.) | Demand API needs Managed Affiliate Partner status and a signed contract via an account manager ([Booking developers](https://developers.booking.com/demand/docs/getting-started/prerequisites.md)). Bedbanks need a B2B agreement and usually a deposit (U). The ordinary Booking affiliate programme gives links and widgets, not price data, and wants an established traffic source. | No API. Links later, if ever. |
| Rail | IRCTC | No open public API. Authorised B2B partners integrate under contract; a third party describes large bank guarantees (single vendor claim, (U)). RapidAPI-style "IRCTC" wrappers are unofficial and opaque ([example](https://socket.dev/npm/package/irctc-connect)). | No live data. Use published timetables and fare tables, and link out to IRCTC/ixigo for availability. |
| Bus | redBus, AbhiBus | Affiliate/B2B by agreement (U). TGSRTC publishes fares and routes (U). | Link out. |
| Tours and tickets | Viator, GetYourGuide, Klook | Viator Basic Access is free and immediate for affiliates ([Viator](https://partnerresources.viator.com/travel-commerce/affiliate/basic-access/golden-path/)). GYG and Klook need partner approval (U). | Viator later, optional. |
| Maps, places, routes | Google Maps Platform; Ola Maps; OSM-based | See below. | Yes, within free caps. |

**Google Maps Platform after the March 2025 change.** The $200 monthly credit was replaced by free monthly calls per SKU: 10,000 (Essentials), 5,000 (Pro), 1,000 (Enterprise) globally ([Google](https://developers.google.com/maps/billing-and-pricing/march-2025)). India-billed accounts get higher caps and lower prices ([India price list](https://developers.google.com/maps/billing-and-pricing/pricing-india)), read on 25 Dec 2026:

| SKU (India) | Free per month | Price per 1,000 after that |
|---|---|---|
| Text Search Essentials (IDs only) | Unlimited | free |
| Place Details Essentials | 70,000 | $1.50 |
| Place Details Pro | 35,000 | $5.10 |
| Place Details Enterprise + Atmosphere (the tier that returns reviews) | 7,000 | $7.50 |
| Text Search Pro / Nearby Search Pro | 35,000 | $9.60 |
| Routes: Compute Routes / Route Matrix Essentials | 70,000 | $1.50 |
| Dynamic Maps | 70,000 | $2.10 |
| Maps Grounding Pro | 35,000 | $4.20 |
| Weather Essentials | 70,000 | $0.06 |

A billing account is required (assumed to need a card; (U)). These caps are ample for a portfolio app; the constraint is the terms, not the price (next section).

**Ola Maps** lists 100,000 free monthly events per API, with prepaid credits beyond that from 1 Sep 2026 ([Ola Maps pricing](https://maps.olakrutrim.com/pricing), [2026 notice](https://maps.olakrutrim.com/pricing/update-2026)); the 5M figure in 2024 press is the old promotion. Storage and caching terms were not checked (U).

**What this means.** Live bookable prices are out of reach at zero cost. Maps, places, routes and weather are affordable. So the product should be a planner and estimator that links out to book, not a seller.

### 2.2 Data-use rules that constrain the design

| Source | Allowed | Not allowed | Compliant way to use it |
|---|---|---|---|
| **Google Maps Platform / Places API** ([policies](https://developers.google.com/maps/documentation/places/web-service/policies), [service terms](https://cloud.google.com/maps-platform/terms/maps-service-terms)) | Store place IDs indefinitely. Cache lat/lng up to 30 days. Display live content with Google Maps attribution, visually separated from other content. Show reviews with author credit, a link to the review on Google Maps, and a notice of how they are ordered. | "Pre-fetch, index, store, or redistribute Google Maps Content outside the Services." "Copy and save business names, addresses, or user reviews." Scraping or bulk export. "Don't create content based on Google Maps Content." At most 5 reviews per place are returned ([reference](https://developers.google.com/maps/documentation/places/web-service/reference/rest/v1/places)). | Keep only the place ID in your database. Fetch rating, hours and up to 5 reviews live at view time and show them in a clearly separated "From Google Maps" panel. **Do not run sentiment models over Google reviews or keep anything derived from them.** |
| **Grounding with Google Maps (Gemini API)** ([docs](https://aistudio.google.com/docs/maps-grounding)) | Let Gemini answer using Maps data: 5,000 free requests/month on Gemini 3+, then $14 per 1,000. Docs list trip planners as a use case. | Sources must directly follow the text they support, be viewable within one interaction, link to the returned URL, and be attributed to Google Maps. English prompts and responses only. Storage rules for grounded output are not stated on the page (U): assume not storable. | Use for an optional live "What Google Maps says right now" answer. Never write its output into the evidence store. |
| **YouTube** ([developer policies](https://developers.google.com/youtube/terms/developer-policies)) | Search and metadata via the Data API; embed the player; store non-authorised API data for at most 30 days, then delete or refresh. | Scraping YouTube or obtaining scraped data (III.E.6). Downloading, caching or storing copies of audiovisual content without written approval (III.E.1). Using API data "to create new or derived data or metrics" (III.E.4.h). `captions.download` needs permission to edit the video, so only the owner can pull transcripts ([reference](https://developers.google.com/youtube/v3/docs/captions/download)). Unofficial transcript libraries work by scraping, which the policy prohibits. | Three routes, in order of safety: **(a) Creator opt-in**: ask Hyderabad travel creators for written permission, or have them authorise via OAuth, and get transcripts from them; credit and embed their videos. **(b) Human field notes**: a team member watches a video and records factual observations (price seen, queue length, date) with a link and timestamp; the video is not copied. **(c) Gemini video understanding** accepts public YouTube URLs directly (free tier 8 hours of video per day; preview) ([docs](https://aistudio.google.com/docs/video-understanding)). It is Google's own feature, but the page says nothing on what you may do with the output; treat storing extracted facts as an open legal question (U). |
| **Tripadvisor Content API** ([caching policy](https://tripadvisor-content-api.readme.io/reference/caching-policy)) | Cache `location_id` without limit. Display live with logo, bubble rating and link-back. First 5,000 calls/month free on the legacy API; about 5 reviews per location (third-party figures, (U)). | "No caching, storing or indexing is permitted" for any other attribute. A third-party source says the legacy API sunsets 31 Aug 2026 in favour of a "Terra" API with 1,000 free calls (U). | Same pattern as Google: ID stored, content shown live, nothing mined. Low priority. |
| **Reddit** ([CPO Magazine summary of 2026 terms](https://www.cpomagazine.com/digital/reddits-2026-api-changes-what-enterprise-data-and-privacy-teams-need-to-know/)) | Approved non-commercial use at about 100 queries/minute per OAuth client (third-party figure, (U)). | Access now needs approval under the Responsible Builder Policy; commercial use needs a contract; training ML/AI models on Reddit content is banned without explicit permission, commercial or not; data may not be retained beyond the approved use case (terms updated 20 Jul 2026). Whether new free sign-ups are open is disputed (U). | Do not ingest. Link out to relevant threads. Revisit only with written approval. |
| **OpenStreetMap** | Free use, including commercial. | ODbL: attribute "© OpenStreetMap contributors"; if you publish a database derived from OSM, share it under ODbL (general knowledge of the licence; produced-work rules not re-read, (U)). | Use for geometry, opening hours where present, wheelchair tags, map tiles (Protomaps), routing. Keep OSM-derived tables separate from your own evidence tables so the share-alike duty stays contained. |
| **Overture Maps Places** ([guide](https://docs.overturemaps.org/guides/places)) | CDLA Permissive 2.0 / Apache 2.0, no share-alike, contains no OSM data. | Other Overture themes (base, buildings, transportation, divisions) carry ODbL ([attribution](https://docs.overturemaps.org/attribution)). | Seed the place list and IDs. Attribute. |
| **Wikivoyage** | CC BY-SA 4.0 (general knowledge; licence text not re-read for this report, (U)). | Reusing text without attribution and share-alike. | Best free source of practical travel text for India. Store with attribution; keep any adapted text under the same licence; prefer extracting facts and linking. |
| **Wikidata** | CC0 (general knowledge, (U)). | n/a | IDs, coordinates, official websites, heritage status, cross-links. |
| **data.gov.in** | Government Open Data Licence India: commercial and non-commercial use with attribution (provider, source, licence, URL) ([NDSAP/GODL summary](https://www.wikipedia.org/wiki/GODL)). | Applies only to data published on the OGD platform, not to every government website. | Tourism statistics, monument lists, approved-operator lists. |
| **Official sites (ASI, museums, state tourism, metro, RTC)** | Reading and citing facts (fees, hours, fares). | Copying pages or images wholesale; assume these sites are the department's copyright, not GODL. | Store the fact, the URL and the date read. Re-check on a schedule. Examples checked for this report: Salar Jung Museum ₹50 Indian adults, ₹20 children over 5, ₹1,000 foreign visitors, closed Fridays ([official](https://salarjungmuseum.in/Hours-and-admission.html)); Charminar and Golconda open from 6 am per a May 2026 report ([Siasat](https://www.siasat.com/hyderabad-charminar-golconda-fort-now-open-from-6-am-daily-3477720/amp/)); Golconda ₹25 Indian / ₹300 foreign per a non-official tourism site ([Hyderabad Tourism](https://hyderabadtourism.travel/golconda-fort-hyderabad)) (U until confirmed on the ASI portal). |
| **Blogs and news** | Linking; short quotation with credit; recording facts. | Copying articles; ignoring robots.txt or site terms. | Fetch politely, honour robots.txt, store extracted facts plus URL and date, not the article text. |
| **Weather** | Google Weather API (India: 70,000 free/month). Open-Meteo is free for non-commercial use (limits and licence (U)). | n/a | Pick one; keep it swappable. |

**The consequence for the original brief.** "Choose places from Google Maps reviews and YouTube videos" cannot be done by mining those two sources. It can be done honestly as:

1. **Own evidence store** built from sources that allow storage: the team's own field visits in Hyderabad, trip reports contributed by users, Wikivoyage, OSM, Overture, official sites, permitted creator transcripts, and facts recorded from blogs and videos with links.
2. **Live third-party panels** beside it: Google rating, hours and five reviews fetched at view time, with attribution, never stored and never fed to a model that writes to the store.

This is also the better engineering story: the team owns a dataset nobody else has.

### 2.3 Indian law and standards

| Rule | What it requires here | Status and dates |
|---|---|---|
| **DPDP Act 2023 + DPDP Rules 2025** | Clear notice and consent before collecting personal data; collect only what the plan needs; let users access, correct and erase; reasonable security; breach notice to the Board and affected users without delay with a detailed report within 72 hours; **verifiable parental consent for under-18s and no tracking or behavioural monitoring of children**; delete data when the purpose ends. Penalties up to ₹250 crore for security failures and up to ₹200 crore for breach-notice or child-data failures ([PIB](https://pib.gov.in/PressReleasePage.aspx?PRID=2190655)). | Rules notified 13 Nov 2025. Board provisions in force. Consent-manager rules from about 13 Nov 2026 (one source says "to be notified", (U)). Core duties from **13 May 2027** ([Bar & Bench](https://www.barandbench.com/law-firms/view-point/meity-notifies-final-digital-personal-data-protection-rules-2025)). |
| **Consumer Protection (E-Commerce) Rules 2020**, as amended 2026 | Applies to entities that sell or facilitate sales online. Show total price with break-up; grievance officer; no unfair trade practices (exact clause wording (U)). The 2026 amendment (G.S.R. 789(E), 9 Sep 2026) adds Rule 4(15): comply with the dark-pattern guidelines, run a **yearly self-audit**, and display a compliance certificate ([Bar & Bench](https://www.barandbench.com/law-firms/view-point/consumer-protection-e-commerce-amendment-rules-2026-from-consumer-disclosure-to-platform-governance), [SCC Online](https://www.scconline.com/blog/post/2026/09/14/consumer-protection-e-commerce-amendment-rules-2026-explained/)). | Amendment effective **1 Jan 2027**. Gazette PDF not read directly. |
| **Guidelines for Prevention and Regulation of Dark Patterns 2023** (CCPA) | 13 listed patterns, including false urgency, subscription traps and bait and switch; drip pricing and basket sneaking are on the list from general knowledge, but the list itself was not re-read (U). CCPA advised self-audits on 5 Jun 2025 and sent notices to 11 platforms ([Business Standard](https://www.business-standard.com/industry/news/ccpa-dark-patterns-advisory-online-platforms-125060800474_1.html), [Mondaq](https://www.mondaq.com/india/dodd-frank-consumer-protection-act/1635896/ccpas-crackdown-on-dark-patterns-mandates-self-audit-to-eliminate-dark-patterns-in-3-months)). | In force. Follow them even if the project is not an "e-commerce entity"; whether they bind a non-selling information site (U). |
| **IS 19000:2022** (BIS, online consumer reviews) | Process standard for collecting, moderating and publishing reviews, built on integrity, accuracy, privacy, security, transparency, accessibility and responsiveness. Described as voluntary by government in 2022 ([PIB](https://pib.gov.in/PressReleasePage.aspx?PRID=1882828)); a Feb 2026 BIS conformity scheme document uses mandatory-sounding wording but no Quality Control Order was found ([BIS](https://www.bis.gov.in/wp-content/uploads/2026/02/scheme-online-review-Feb-26.pdf)). Mandatory status (U). Clause-level requirements were not read (U). | Follow it as the design spec for user trip reports. It is cheap. |
| **Travel-agent registration** | Ministry of Tourism recognition of travel agents and online travel aggregators is **voluntary**: "not mandatory for the service providers to seek approval" ([MoT reply, Feb 2026](https://tourism.gov.in/sites/default/files/2026-02/usq.1500%20for%2009.02.2026.pdf), [guidelines](https://www.tourism.gov.in/sites/default/files/2019-11/taguideline.pdf)). No licence specific to showing prices or affiliate links was found. Selling air tickets needs IATA accreditation or a consolidator (U); selling anything brings GST and the e-commerce rules (U). | An information and planning site with outbound links does not need registration, on the sources found. Confirm with a lawyer before taking money. |
| **Advertising disclosure** | If affiliate links are added, label them and state that commission does not affect ranking (ASCI guidelines; general knowledge, (U)). | Not needed for the MVP, which carries no affiliate links. |
| **Liability for safety and medical content** | No statute found that licenses travel advice. The likely exposure is negligence, misleading claims under the Consumer Protection Act 2019, and defamation of places or neighbourhoods (general assessment, (U)). | See design rules below. |

**Design rules that follow.**

1. Prices: always all-in for the party, as a range, with "estimate" stated, source and date shown. Never a low headline number with fees added later. No countdowns, "only 2 left", or pre-ticked extras.
2. Personal data: the MVP needs no account. Trip profile stays in the browser. If accounts are added, do not ask for children's names or dates of birth; ask "ages of travellers" as numbers attached to the adult's profile, and take legal advice on whether that is a child's personal data.
3. Free LLM tiers may use prompts to improve the provider's products ([third-party summary of the Gemini free tier](https://apidog.com/blog/gemini-api-free-tier/)) (U). Send no personal data to the model: send the structured profile (ages, diet, budget tier), never names, phone numbers or free-text notes.
4. Safety: present what was reported, by how many, when, and link it; add official helplines from official pages; never label an area "unsafe" on thin anecdote; no medical advice beyond "check with a doctor" and official health pages. Put a plain disclaimer on every plan: estimates, verify before you travel.
5. User trip reports: follow IS 19000 (identify the author, do not edit reports, show the date, keep a moderation log, disclose incentives).

### 2.4 GDPR basics for the world phase

Applies once the product is offered to people in the EU/EEA or monitors them. The essentials: a lawful basis for each purpose (consent or contract here); prior consent for non-essential cookies; rights of access, erasure, portability and objection; privacy notice in plain language; data-processing agreements with processors (hosting, LLM provider); a transfer mechanism for data leaving the EEA; breach notice to the regulator within 72 hours; a representative in the EU if not established there; parental consent for children under 13 to 16 depending on the member state. Building DPDP-grade consent, deletion and minimisation now covers most of this. This paragraph is general knowledge and was not re-sourced for this report (U).

---

## Part 3. Product design that beats the field

### 3.1 Turning "lakhs of parameters" into something true

A planner does not have lakhs of *settings*. What it can honestly have is lakhs of *data points* behind each decision. The design has three parts that multiply.

**A. The per-place evidence store.** Every place has a fixed sheet of facts and a growing set of observations.

- *Static facts (about 60 per place):* coordinates, category, opening hours by weekday, closed days, entry fees by visitor type, camera and parking charges, typical visit length, ticket windows, steps and ramps, toilets, drinking water, nearest metro and bus stop, last-mile distance, dress code, official website, heritage status.
- *Observations:* each one is a single row: **place, aspect, polarity or value, traveller type, season, time band, source URL, source type, date observed, date collected, extraction confidence.**

| Dimension | Values | Count |
|---|---|---|
| Aspect | crowding, queue time, cleanliness, toilets, shade and heat, stairs, wheelchair path, stroller ease, seating, parking, public transport access, last-mile ease, signage and language, tout and guide pressure, ticketing ease, photography rules, time needed, kid engagement, elder comfort, safety by day, safety after dark, comfort for a woman alone, overcharging, veg food, Jain food, halal food, food hygiene, spice level, drinking water, price fairness, value for time, authenticity, photo value, historical depth, noise, rain exposure, mobile network, cash or UPI, dress and religious rules, pet policy | 40 |
| Traveller type | solo woman, solo man, couple, friends, family with under-6s, family with school-age children, three generations with elders, reduced mobility | 8 |
| Season | summer (Mar–May), monsoon (Jun–Sep), post-monsoon and festival (Oct–Nov), winter (Dec–Feb) | 4 |
| Time band | morning, midday, evening, night | 4 |

That is 40 × 8 × 4 × 4 = **5,120 possible signal cells per place**, plus the 60 static facts and a list of cost observations (what someone actually paid, when, for what).

**B. The traveller profile (about 25 fields).** Number of adults, children by age band, elders; mobility limits; diet (veg, Jain, halal, eggless, no onion-garlic); budget tier; pace (relaxed, normal, packed); interests with weights; start and end dates; arrival and departure times; base area or hotel; own vehicle or not; languages; must-see and must-avoid places.

**C. Live context.** Date-specific: weekday, public holidays, festival calendar (Bonalu, Bathukamma, Ramzan evenings at Charminar, Ganesh immersion road closures), weather forecast, sunrise and sunset, announced closures, known seasonal price multipliers.

**How many data points this really yields.**

| Quantity | Hyderabad MVP (150 places) | How to describe it |
|---|---|---|
| Schema capacity | 150 × 5,120 = 7.68 lakh cells | "A schema of 5,120 signal cells per place." Capacity is not data. Never quote it as data. |
| Static facts | 150 × 60 = 9,000 | "9,000 verified place attributes." |
| Observations actually stored | **Target 3,000+ at MVP** (average 20 per place; 100+ for Charminar and Golconda, under 10 for the long tail). Count it from the database. | "N source-linked observations from M distinct sources." |
| Data points evaluated per plan | 150 candidates × about 120 ranking features = 18,000; plus a 150 × 150 travel-time matrix in 4 time bands = 90,000. **About 1.08 lakh per request.** | "Each plan scores about 1 lakh data points." This one is literally true at MVP. |
| India phase (5,000 places) | 50,000+ observations is realistic; lakhs needs community contribution. | Quote the measured figure of the day. |

**Where the evidence comes from (all sources the team may keep; see 2.2).**

| Source | What it gives | Share at MVP |
|---|---|---|
| **Team field visits** (top 30 places, a fixed checklist, phone photos of fee boards and menus) | Fees, queue times at stated hours, steps counted, toilets, wheelchair path, UPI acceptance, real auto fares | The backbone. Highest trust. |
| **Official pages** (ASI, Salar Jung Museum, Telangana Tourism, Hyderabad Metro, TGSRTC) | Fees, timings, closures, fares | All static facts where one exists |
| **Open data** (OSM, Wikidata, Wikivoyage, Overture) | Geometry, hours, wheelchair tags, descriptions | Seed for all 150 places |
| **Traveller trip reports** submitted in the app with consent (IS 19000 process) | Observations and costs by traveller type | Starts at zero; seed with 30 to 50 reports from classmates and family |
| **Blogs and news**, facts only, with link | Observations, prices, festival effects | Desk research for the long tail |
| **Creator-permitted or hand-logged video notes** | Crowding, walking effort, food, time-of-day feel, each with a timestamp link | Top 20 Hyderabad videos |
| **Google Maps / Tripadvisor** | Shown live in an attributed panel only. **Not stored, not counted.** | 0 |

Every place carries a **verification level**: field-verified, official-source, desk-researched, or seed-only. The interface shows it.

### 3.2 How a place gets chosen

1. **Hard filter.** Remove places that are closed on the trip dates, exceed the mobility limit (for example more than N steps with no ramp, for a wheelchair user), fail the diet rule (for eateries), or are on the must-avoid list. Each removal records its reason.
2. **Retrieval.** Structured query (category, area, interests) plus vector search over observation text for free-text wishes such as "quiet places my grandmother can sit". At 150 places this can run in memory.
3. **Feature building.** About 120 features per candidate: interest match; evidence-weighted aspect scores *for this traveller type, season and time band*, falling back to broader cells when the specific cell is thin; source count; days since newest evidence; verification level; cost relative to tier; distance from base; weather exposure against the forecast; festival effect.
4. **Learned ranking.** A gradient-boosted ranker (LambdaMART). It starts from a transparent weighted formula; the model replaces the formula only once it beats it on the test set (3.6).
5. **Diversity.** Maximal marginal relevance so the list is not five forts; at least one indoor option per day in monsoon and in summer afternoons; meal stops near the route.
6. **Confidence.** High, medium or low from source count, source diversity, agreement between sources and freshness. Below a floor, the place is shown only under "not enough data yet" and is never auto-scheduled.
7. **Explanation with citations.** The evidence card is assembled from stored rows by a template: "Good for families with young children (7 reports, newest Nov 2026): shaded lawns, clean toilets. Watch for: 360 steps to the top (field-verified 12 Dec 2026)." The LLM may reword it, and a checker then confirms every sentence maps to a row ID; anything unsupported is deleted.
8. **"Why not".** The list of excluded and outranked places with the stored reason: "Closed on Fridays", "Not enough evidence for wheelchair access", "Similar to Golconda, which ranked higher for your interests", "Would push Day 2 past your 7 pm limit".

Because candidates only ever come from the place table, the system cannot recommend a place that does not exist.

### 3.3 Itinerary: a solver, not a language model

The schedule is an orienteering problem with time windows: pick and order stops to maximise total ranked value within each day. Use Google OR-Tools (CP-SAT or the routing solver).

**Hard constraints.** Opening hours and last-entry time by weekday; weekly closed days (Salar Jung Museum is closed on Fridays, [official page](https://salarjungmuseum.in/Hours-and-admission.html)); ticket-counter windows and fixed show times (the Golconda sound and light show); travel time between consecutive stops from the time-band matrix; day start and end; arrival and departure times; maximum continuous walking for the party; a lunch slot between set hours near the route; a rest block after lunch when the party has under-6s or elders; must-see places included.

**Soft constraints (penalties).** Outdoor stops in the 12–4 pm band in summer; backtracking across the city; more than one high-effort stop per day for elders; ending the day far from the base; low-confidence stops.

**Travel times.** Computed once, offline, from OpenStreetMap with an open routing engine for all 150 × 150 pairs, then scaled by time-band congestion multipliers measured in the field. This avoids both the cost and the caching limits of a commercial routing API. Ceiling: the multipliers are coarse; a live traffic API can replace them later.

**Re-planning.** A disruption (rain, a closure, a late start, "we are tired", a train delay) becomes a changed constraint; the solver re-runs for the remaining time with completed stops fixed, and the app shows what changed and why. Offline, the app uses a simpler insert-and-swap heuristic on the cached data and says that it is doing so.

**The LLM's job** is limited to turning the user's words into the profile, rewording explanations, and answering questions from stored evidence.

### 3.4 Budget engine

**Bottom-up, per person per day, then summed.**

| Line | How it is computed | Data source |
|---|---|---|
| Stay | Nightly price band for the tier and area × rooms needed, where rooms = ceiling(adults ÷ occupancy) with family-room rules | Manual monthly sample of 10 to 15 properties per tier per area, dated; deep link for live price |
| Local transport | Sum over the actual scheduled legs: metro fare table, bus fare, auto and cab estimated from distance; vehicles needed = ceiling(party ÷ seats) | Official fare tables; field-measured auto fares; cab fares as ranges |
| Food | Meals per day × observed price band per tier and diet | Field-collected menu prices and trip reports |
| Entry and extras | Exact fees for the scheduled places by visitor type, plus camera, parking, guide | Official pages, field photos of fee boards |
| Activities | Optional, listed separately | Operator pages |
| Getting there | Typical train fare by class or indicative flight fare from the origin city | Published rail fare tables; Travelpayouts cached fares, labelled indicative |
| Contingency | 10% | Stated as a rule |

**Three tiers.** *Shoestring* (hostel or budget lodge, metro and bus, street food and messes), *Comfort* (3-star, mix of metro and cabs, sit-down restaurants), *Premium* (4 to 5-star, private cab, known restaurants, guides).

**Rules.**
- **Ranges, not points.** Each line shows the 25th to 75th percentile of observations; the total adds the lines and says so. If a line has fewer than five observations it is marked "rough estimate".
- **A source and a date on every number.** Example of the format, using a verified figure: *Salar Jung Museum entry, Indian adult: Rs 50; child over 5: Rs 20; phone camera: Rs 50. Source: museum's Hours & Admission page, checked 25 Dec 2026.* Golconda Fort is listed at Rs 25 for Indian visitors by a tourism site, with older and conflicting figures elsewhere ([Hyderabad Tourism](https://hyderabadtourism.travel/golconda-fort-hyderabad)); that is exactly the kind of number that needs a field photo before the app states it.
- **Stale numbers age out.** Anything older than a set limit (say six months for food, twelve for fees) is flagged and widens the range.
- **Seasonality.** Multipliers for weekends, long weekends, festival weeks and peak season, each derived from observed samples and shown ("stay prices about 1.3× in the Dec 24 – Jan 1 week, from 14 sampled properties"). Until samples exist, no multiplier is applied and the app says so.
- **Group-size effects.** Costs per vehicle and per room are shared, costs per head are not; children's and seniors' fee categories are applied; the per-person figure is shown next to the party total.

**What "dynamic pricing" can honestly mean without paid supply APIs.**
1. *Date-aware:* the estimate changes with the chosen dates through the calendar multipliers.
2. *Party-aware:* it changes with headcount, ages and room sharing.
3. *Plan-aware:* it is recomputed from the actual scheduled legs and tickets whenever the plan changes.
4. *Freshness-aware:* each number carries its age, and old numbers widen the range.

It does **not** mean live bookable fares, and the interface must never imply that. Call it "date- and party-aware cost estimate". Where a live price exists, link out to it.

### 3.5 Trust rules

1. Every factual sentence on screen maps to a stored row with a source link and a date. A checker enforces this before display.
2. Freshness is always visible: "checked 12 Dec 2026", "newest report 5 weeks ago".
3. Thin evidence produces "not enough data", not a guess. Abstaining is a measured feature (3.6).
4. Our own evidence and third-party live panels are visually separate and separately attributed.
5. Safety notes are dated reports with counts, never a verdict about an area or its people.
6. No urgency cues, no pre-ticked extras, no price without its exclusions.
7. A "report an error" control on every card, and a public change log of corrections.

### 3.6 ML and evaluation

**Models.**

| Model | Purpose | Approach | Data | Offline metric and target |
|---|---|---|---|---|
| Observation extractor (aspect, polarity, traveller type, time band) | Turn text (trip reports, blog facts, field notes, video notes) into rows | Start with an LLM using structured output. Then distil into a small multilingual encoder so it runs cheaply, and on-device for offline report entry. English, Hinglish and Telugu-English mix. | 1,500 sentences hand-labelled by two people (report agreement); LLM-labelled silver set for distillation; public English aspect-sentiment sets for pre-training (U on which transfer well) | Macro-F1 on aspect ≥ 0.75; polarity accuracy ≥ 0.85; reported separately for code-mixed text |
| Place ranker | Order candidates for a profile | LambdaMART over the 120 features. Baseline: the hand-weighted formula. | 300+ pairwise judgements ("for this family, A or B?") from the team and 20 to 30 volunteers; later, which stops users keep or delete | nDCG@10 against held-out judgements; must beat the formula baseline or it does not ship |
| Cost estimator | Ranges per line and tier | Empirical quantiles first; quantile regression once there are enough observations | Dated cost observations | Coverage: the 25–75 range should contain about 50% of held-out real spends; report pinball loss |
| Confidence score | Decide when to abstain | Calibrated from source count, diversity, agreement, age | Places with known ground truth from field visits | Calibration error; abstention precision |

**The golden set.** 30 Hyderabad trip requests covering the hard cases (wheelchair user in monsoon; Jain family of six with grandparents; solo woman arriving at 9 pm; two friends on Rs 1,500 a day; a Friday-only visit; Ramzan week), each with a human-checked reference plan and a checklist. It runs in CI on every change.

**Itinerary and agent checks, all automatic.**

| Check | Target |
|---|---|
| Hard-constraint violations (closed, overlapping, impossible travel) | 0 |
| Places not in the database | 0 by construction; tested anyway |
| Sentences with no supporting row (faithfulness) | under 2% before the checker, 0 after |
| Citation points to a row that actually supports the sentence (sampled, human-checked) | ≥ 95% |
| Correct abstention on 20 deliberately unanswerable questions | ≥ 90% |
| Profile parsed correctly from free text | ≥ 95% of fields |
| Budget total inside the human reference range | ≥ 80% of golden cases |
| Human rating of plan quality against two general chat assistants, blind | Preferred in ≥ 60% of cases |
| Prompt-injection test: instructions hidden in a trip report are ignored | 100% |

**Cost and latency budgets (targets to measure against).** First plan in under 8 seconds at the 95th percentile, of which the solver gets 2 seconds; re-plan under 3 seconds; at most three LLM calls per plan; under Rs 1 of LLM spend per plan on a paid tier and zero on the free tier; evidence cards served without any LLM call.

### 3.7 Architecture and stack

Kept deliberately small. At MVP scale there are 150 places and a few thousand observations; anything heavier is unnecessary.

```
Sources (field forms, official pages, open data, trip reports)
      │  Python ingestion jobs, scheduled by GitHub Actions; raw copies in R2
      ▼
Postgres + PostGIS + pgvector   ← one database: facts, observations, costs, embeddings, geo
      ▲
FastAPI service ── LangGraph flow: parse profile → filter+retrieve → rank → solve (OR-Tools)
      │                              → budget → explain → verify citations
      ▼
React + TypeScript PWA on Cloudflare Pages
  MapLibre + Protomaps tiles on R2 (own tiles, so offline caching is allowed)
  Service worker caches plan, evidence cards and tiles for the trip area
  Optional live "On Google Maps" panel, fetched client-side, attributed
```

| Layer | Choice | Why | Free-tier note |
|---|---|---|---|
| Frontend | React, TypeScript, PWA, MapLibre | Team strength; offline needs own map tiles | Cloudflare Pages free |
| Map tiles | Protomaps single-file tiles from OSM on R2 | Google tiles may not be cached offline | R2 free allowance reported as 10 GB (U) |
| API | FastAPI in one container | OR-Tools needs ordinary Python | Any free container host; limits change, check (U) |
| Database | Postgres with PostGIS and pgvector | One store for structured, geo and vector search | Free managed tiers exist (U). All-Cloudflare alternative: D1 + Vectorize; Workers free is 100k requests a day and Vectorize 30M queried dimensions a month ([Cloudflare](https://developers.cloudflare.com/workers/platform/pricing/)); D1 free limits are hard-enforced since 1 Sep 2026 ([changelog](https://developers.cloudflare.com/changelog/post/2026-09-01-d1-free-tier-limit-enforcement/)). D1 has no geo queries, which is why Postgres is preferred. |
| Agent flow | LangGraph, six nodes, no free-roaming tool use | Deterministic and testable | Open source |
| LLM | A fast, cheap model behind one interface so it can be swapped | Three short calls per plan | Gemini free tier exists but inputs may be used to improve Google products; one Flash model is listed at $0.75 per million input tokens until 31 Dec 2026, rising after (U on which model) ([pricing](https://ai.google.dev/gemini-api/docs/pricing)) |
| Embeddings | Small open multilingual model, run locally at ingestion | No per-call cost | Free |
| Observability | Trace every plan: inputs, node timings, token cost, checker results | Needed for the latency and cost budgets | An open-source LLM tracing tool or plain structured logs |
| CI/CD | GitHub Actions: unit tests, golden-set evaluation as a release gate, deploy | Shows the full engineering lifecycle | Free for public repos |

**Monthly cost estimate.**

| Item | Free-tier-first | If free tiers are outgrown |
|---|---|---|
| Hosting, database, storage | Rs 0 | Rs 500–1,500 |
| LLM | Rs 0 on a free tier | About Rs 300–500 per 1,000 plans (U) |
| Google live panel | Rs 0 within India caps (7,000 review-tier calls a month) | $7.50 per 1,000 beyond |
| Domain | about Rs 1,000 a year | same |
| Field visits | Local travel and entry fees for about 30 places, one-off | — |
| **Total** | **about Rs 0–2,000 a month** | |

### 3.8 Roadmap

**MVP: Hyderabad, 4 weeks.**

| Week | Work | Done when |
|---|---|---|
| 1 | Schema; seed 100 attractions and 50 eateries from open data; static facts from official pages; field checklist; first 10 field visits; travel-time matrix | Every place has hours, fees, coordinates and a verification level |
| 2 | 20 more field visits; observation extractor (LLM version) with 500 labelled sentences; hard filters; formula ranker; solver producing feasible days | Golden cases 1–10 produce zero constraint violations |
| 3 | Budget engine with three tiers; evidence cards and citation checker; "why not"; confidence and abstention; React interface with map | Every sentence on screen has a source and date |
| 4 | Re-plan; offline mode; golden set to 30 and wired into CI; blind comparison against two chat assistants; privacy notice; demo video and write-up | Release gate passes; measured numbers written into the README |

**Ships:** web PWA for 1 to 3 day Hyderabad trips; profile form plus free-text; day-by-day timetable on a map; evidence card per stop; three-tier budget with sourced ranges; "why not" list; re-plan for rain, closure and late start; offline use; evaluation report.

**Does not ship in the MVP:** booking, payments, affiliate links, user accounts, live flight or hotel prices, trained ranker (the formula ships; the model ships when it beats it), regional-language interface, native apps.

**After the MVP.**

| Phase | Scope | Main new work |
|---|---|---|
| 2. Telangana and South India (2–3 months) | Warangal, Hampi, Mysuru, Bengaluru, Chennai, Kochi, Tirupati; multi-city trips | Intercity legs from rail and bus fare tables; train waitlist guidance (plan B if not confirmed); Telugu and Hindi interface; trip-report contributions with moderation; trained ranker; distilled extractor |
| 3. India (6 months) | Top 50 destinations | Contributor programme and creator partnerships; seasonal models (monsoon, hill-station closures, pilgrimage peaks); accessibility partnerships; affiliate links with disclosure if revenue is wanted |
| 4. World | Start with 5 cities popular with Indian travellers (Dubai, Singapore, Bangkok, Bali, Kathmandu) | Overture seed data; currency handling; visa information from official sources only; GDPR work; the "Indian traveller abroad" angle (veg food, UPI acceptance) as the niche |

**Risks and how to cut scope.**

| Risk | Likelihood | Response |
|---|---|---|
| Too little evidence, so the product abstains too often | High | Narrow to 60 places done well; show verification level; recruit classmates for trip reports |
| Field work takes longer than planned | High | Top 15 places field-verified, the rest official-source; say so in the interface |
| A source's terms are misread | Medium | Follow the table in 2.2; keep a source register with the licence of every dataset; when unsure, store a link and nothing else |
| Free tiers change (Amadeus did, in 2026) | Medium | One interface per external service; no single provider is load-bearing |
| The ranker cannot be shown to beat the formula | Medium | Ship the formula and report the comparison honestly; that is still a valid ML result |
| Solver too slow or infeasible for odd requests | Low | Time limit with a greedy fallback; relax soft constraints in a fixed order and tell the user which |
| Safety content causes harm or offence | Medium | Reports with counts and dates only; no area-level verdicts; human review before publishing |
| Scope creep toward booking | High | Booking is explicitly out until Phase 3 |

**Order of cuts if time runs short:** offline maps (keep offline plan text) → free-text input (keep the form) → Premium tier → re-plan types beyond rain and closure → eateries down to 25. **Never cut:** citations, dates, abstention, the solver, the golden set.

---

## Open questions for the team

1. **Commercial or portfolio only?** Several free allowances and licences (Open-Meteo, Reddit, affiliate programmes) differ between the two, and affiliate revenue brings disclosure and e-commerce duties.
2. **Will the team do field visits in Hyderabad?** About 30 places over two weeks. This is the single biggest differentiator; without it the MVP shrinks to official and open data.
3. **Video evidence route:** creator opt-in only (clean, slower), or also Gemini's public-YouTube-URL analysis with stored extractions (fast, legally unconfirmed)? This needs a decision, ideally with legal advice.
4. **Languages for the MVP:** English only, or Telugu and Hindi from the start?
5. **Is a billing account with a card acceptable** for the optional Google live panel, even though usage should stay within free caps?
6. **Team size and hours.** The 4-week plan assumes three to four people at roughly full time. With fewer, cut to 60 places.
7. **Should traveller trip reports open to the public in the MVP**, which brings moderation and IS 19000 process work, or stay invitation-only until Phase 2?

## Items marked unverified that matter most

- Exact free-tier limits of database and container hosts, R2, Workers AI and D1 row limits.
- Whether stored output from Gemini's YouTube URL analysis is permitted.
- Status of the Tripadvisor legacy Content API and the terms of its successor.
- Whether Reddit still accepts new free API applications.
- Whether an information-only planner counts as an "e-commerce entity", and the status of IS 19000 as voluntary or mandatory.
- Current ASI entry fees for Golconda and Charminar (third-party sites disagree; photograph the fee board).
- Duffel's current pricing; Skyscanner's partner threshold.
- Business-model and status details marked (U) in the landscape tables.
