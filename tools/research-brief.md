# Research brief: fully cost destinations for the TravelPlans site

Used by research agents (see the `travel-planner` skill); the output is merged by `tools/add_destinations.py`.
Today is <the date you are told>. The trip: **14 nights in January or February 2027, two travellers**:
- traveller A: **US passport**, flying from **St. Louis (STL)**
- traveller B: **Nigerian passport**, flying from **Port Harcourt (PHC)** (Lagos/Abuja connections are fine)

They meet at the destination. You must produce one complete JSON data entry per destination in your list.

## How to research
- Use WebSearch/WebFetch. **Visa rules for BOTH passports must be checked against official sources first**
  (government e-visa portal, immigration department, embassy site, IATA Timatic summaries), then a recent
  (2025/2026) secondary source. If sources conflict, say so in `need` and pick the safer (stricter) rule.
- Fares: rough economy round-trip ranges for Jan/Feb (Google Flights / Kayak / momondo / farecompare style
  pages, or route knowledge). Say in the route text which airline/hub is typical.
- Hotels: mid-range double room per night (one room for both). Daily: food + local transport + sights for
  BOTH people per day. Extras: domestic flights/ferries/transfers/park fees beyond daily (for both).
  Visa: total visa/eTA/entry fees for both people.
- If a safari/package/liveaboard dominates the cost, use `package` (nights it covers, cost range, what).
- Every link you put in must be https and should load (check official links). Prefer official links.
- Label uncertain things honestly ("estimate", "unconfirmed").

## Output: ONE file, a JSON array, written with the Write tool to the path you are given
Each element exactly this shape (example = the Philippines, already on the site):

```json
{
  "id": "philippines",               // lowercase a-z only, no spaces/hyphens
  "name": "Philippines",             // use EXACTLY the name given in your list
  "region": "Southeast Asia",        // use EXACTLY the region given in your list
  "color": "#0b5fa5",                // a distinct mid-dark hex colour (readable as a 4px border on white and dark)
  "flightUS": [900, 1300],           // USD round trip STL
  "flightNG": [1300, 2100],          // USD round trip PHC (or via Lagos)
  "hotel": [50, 120],                // USD per night, room for two
  "daily": [70, 110],                // USD per day for both
  "extras": [350, 750],              // USD total for both
  "package": null,                   // or {"nights": 5, "cost": [2700, 5200], "what": "5-night safari, lodging and meals included"}
  "visa": [30, 80],                  // USD total for both people (use [0, 0] when free)
  "scores": {"weather": 5, "visa": 2, "travel": 1, "variety": 5},  // 1 worst..5 best for Jan/Feb; visa = ease for BOTH; travel = ease of getting there from STL+PHC
  "leadDays": 45,                    // days before departure the slower passport's paperwork should start; >= both entry days
  "leadWhy": "one sentence: what drives the lead time",
  "events": [ {"from": "2027-01-17", "to": "2027-01-17", "kind": "good", "text": "Sinulog grand parade, Cebu City"} ],  // Jan/Feb 2027 festivals (kind good) or problems like elections/closures (kind bad); [] if none; say "estimate" if dates unconfirmed
  "flags": ["short warnings, each under ~90 chars"],
  "entry": {
    "us": {"kind": "online", "days": 3, "need": "full sentence(s) of what to do", "link": "https://official-site", "short": "No visa, 30 days; eTravel form"},
    "ng": {"kind": "consulate", "days": 45, "need": "...", "link": "https://...", "short": "Embassy visa or e-Visa; police certificate needed"}
  },
  "season": "one line on Jan/Feb weather",
  "route": "one line: typical routings from PHC and STL",
  "chartNote": "very short note, under 35 chars",
  "profile": {
    "why": "2-3 sentences: why go, and the main catch",
    "extrasWhat": "what the extras pay for",
    "route": ["Place, N nights: what to do.", "... 4 to 6 steps covering 14 nights"],
    "sources": [ {"label": "Official e-visa portal", "url": "https://..."}, "... 4 to 8 sources incl. visa rules for each passport, fares, an event" ]
  },
  "top50": {"verdict": "Strong or Possible", "why": "one line for the ranking table (why realistic / the catch)", "source": "https://best single visa source", "rank": 12}  // rank only for a NEW place: where it belongs in the realism ranking
}
```

Rules for `entry` (validated by a script, so follow exactly):
- `kind` is one of `none` (nothing to file), `arrival` (visa or stamp on arrival), `online` (e-visa/eTA/online form before travel), `consulate` (embassy/agent/sponsored visa).
- `days` = days before departure to start that passport's paperwork (0 for none). `leadDays` must be >= both.
- `short` <= 80 characters. Start it with "No visa" ONLY when no visa is needed (a free online arrival form is still "No visa ...; X form").
- `need` = precise current rule with fee and length of stay, and any yellow fever / onward ticket / insurance requirement.
- Also add `"pack"` inside `entry.ng` ONLY if the Nigerian visa is a heavy embassy/sponsored one: then add, at the top level of that element, `"visaPack": {"id": same as pack, "short": "Name", "title": "...", "color": hex, "where": "...", "fee": "...", "time": "...", "startBy": "...", "note": "...", "steps": ["at least 5 concrete steps"], "sources": [{"label": "...", "url": "https://..."}]}`.

Finally, at the end of your reply, report in a few lines: anything where the old screen data (given in your list) was WRONG, and anything you could not verify.
