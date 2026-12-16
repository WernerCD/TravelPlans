# Travel Plans

Trip research and comparisons, published at **https://wernercd.github.io/TravelPlans/**.

## Features
- A home page listing each trip being planned.
- **Winter 2027** (`winter-2027.html`): a two-week January/February trip for one US and one Nigerian passport. Germany, Barbados and Japan compared on visas, flights, hotels, daily costs and weather; alternatives (Thailand, Kenya, Sri Lanka, Vietnam, Senegal, Cape Verde, Malaysia, Tanzania with Zanzibar, Egypt, Italy and more); visa rules for both passports re-checked against official sources on 27 Nov 2026 (`visaChecked` in the JSON); Air Peace and safe connections; official links; an animated cost chart.
- **At a glance** (`glance.js`, top of `winter-2027.html#at-a-glance`): compact tables with one row per destination in three views (visas and season with ✓/⚠/✕ marks, costs for two, getting there), sortable and filterable, generated from the trip JSON (`entry.*.short`, `season`, `route`; costs use the planner's arithmetic), so they never need hand updates. Phones get one card per destination.
- **Trip Planner** (`planner.html` + `planner.js` + `data/winter-2027.json`): set dates, nights, hotel level and weights; destinations re-rank with costs for two, the latest safe date to start visas, and events inside the dates. Settings stay in the browser (`travel.planner.<trip>`); Copy link puts them in a `#s=start,nights,tier,weights` link that overrides saved settings. Each destination's `more` field is the link to its full plan. Every result has a **Plan this trip** panel: itemised cost with each traveller's share, dated steps (paperwork from `leadDays`, flights at a 60-day rule of thumb, events, trip dates) and an .ics download built in the browser. The JSON is the one place to change a destination's numbers; after changing it, update the copies `check_site.py` lists (and re-run `tools/make_gif.py`), or the deploy stops.
- **When to go** (`when.html` + `when.js`): grid of every Monday first night (Jan to Mar 2027) by destination: paperwork still possible from today (`leadDays`), festivals and shutdown holidays (`events`), earliest safe start; picking a week opens the planner or paperwork page for that date. Stay length comes from the planner's saved settings.
- **Paperwork deadlines** (`paperwork.html` + `paperwork.js`): pick a first night; for every destination, what each passport must do before flying (`entry.us` / `entry.ng` in the JSON: kind, days ahead, what, official link), the start-by date, whether it is still safe from today, and an .ics of all deadlines. Shares the planner's saved start date; `#d=YYYY-MM-DD` links. `check_site.py` also fails if any page's menu or footer differs from the home page's. It fails if a destination lacks entry rules or its `leadDays` is shorter than either passport's `days`.
- **Visa pack** (`visa-pack.html` + `visapack.js` + `data/visa-pack.json`): one ordered document checklist per visa the Nigerian passport needs, with fee, processing time and official sources; ticks saved in the browser (`travel.visapack`), `#p=<pack>` links, print view. `entry.ng.pack` in the trip JSON links each destination to its list.
- **Offline** (`sw.js` + `manifest.webmanifest`, registered by `theme.js`): network-first service worker that keeps every page, script and data file for reading without a connection; installable on a phone. CI stamps `?v=dev` in all pages and scripts with the commit id, so each deploy gets a fresh cache.
- Light and dark themes (key `travel.theme`), update notice for long-open tabs, print-friendly pages.

## Where the data lives (data is separate from presentation)
| File | Holds | Read by |
|---|---|---|
| `site/data/winter-2027.json` | every costed destination: fares, hotel and daily ranges, extras, visas (`entry.us` / `entry.ng`), season, route, events, flags, chart note, optional `profile` | planner, paperwork, when, at-a-glance (in the browser) and `tools/build_pages.py`, `tools/make_gif.py` |
| `site/data/ranking.json` | the realism ranking (file order = rank): name, region, why, source, `plan` (the id of its entry in `winter-2027.json`), an optional `adjust` {points, why} for a judgement call, and the `verdict`, `score` and `parts` that `tools/rank.py` computes | `top50.js` |
| `site/data/visa-pack.json` | Nigerian document checklists | `visapack.js` |

Pages hold layout and prose only. Numbers inside prose are markers that `tools/build_pages.py` fills from the JSON:
`<!--fig:japan.total-->...<!--/fig-->` (keys `total`, `flightUS`, `flightNG`, `extras`, `visa`, `package`, `hotel14`, `daily14`, `hotelN`, `dailyN`), `<!--fig:count-->` (how many costed destinations), `<!--gen:chart-->` (the chart image and its alt text) and `<!--gen:profiles-->` (a profile card for every destination, in Top 50 order; `profile` holds why, extrasWhat, route, notes and sources) and `<!--gen:links-->` (official visa sites). Since 2026-11-29 no destination has a hand-written section: every place, including the original thirteen, is a generated card, and check_site fails unless there is one card and one links row per destination.

**To change data:** edit the JSON, then run `python tools/build_pages.py` and `python tools/make_gif.py`. `check_site.py` (run by CI) fails if any page or the chart is out of date, or if a cost figure is typed by hand in a comparison table or route.
**To add or re-research destinations:** research them in the shape `tools/research-brief.md` describes (one JSON array per batch), then `python tools/add_destinations.py batch.json --dry` to validate and without `--dry` to merge: it writes the `winter-2027.json` entry (with a `profile`, so a detail card is generated), the `ranking.json` row (at `top50.rank`) and any Nigerian visa pack. `--refresh` replaces places that already exist. Then run `build_pages.py`, `make_gif.py` and `check_site.py`. The `travel-planner` Claude skill walks through refresh, suggest and add.

**Ranking:** `python tools/rank.py` scores every place out of 100 from the trip data (Nigerian paperwork 35, US paperwork 10, getting there 20, weather 15, cost 10, variety 10, plus a judgement `adjust` of up to 15 either way) and sets the verdict: Strong = no embassy visa for either passport, weather 3+ of 5, no adjust of -10 or worse and a score of 65+. Run it after any data change; `check_site.py` fails if the order is out of date. To move a place, change its data or give it an `adjust` with a reason; never reorder the file by hand.

**Filters:** the ranking's include/exclude chips come from `site/filters.js` (three states per chip; include = alternatives within a group, exclude removes, groups AND together; state in `?f=+ng:none,-when:late` and localStorage `travel.rankfilters`). `top50.js` gives each row its tags per group. `check_site.py` runs the filter rules under node.

**Projection from today:** `site/today.js` (browser) and `tools/projection.py` (`--today YYYY-MM-DD`, `--json`) work out from a date which places are still possible within the trip `window` {firstNight, lastFirstNight} in `winter-2027.json`: earliest safe first night = today + `leadDays`, and paperwork closes on lastFirstNight - `leadDays`. The ranking shows it as an Earliest start column and a summary; `check_site.py` runs today.js under node and fails if it disagrees with projection.py.

**Data cross-checks:** `python tools/validate_data.py` (run by `check_site.py`) fails when fields contradict each other: a visa pack's start date outside the place's Paperwork deadline, an entry `kind` its summary contradicts, fees in the summaries above the visa range, event dates outside Jan/Feb 2027 or on 2026's Lunar New Year / Ramadan / Carnival dates, and a two-week route whose stops don't all give nights adding up to 14.

**Freshness:** every destination has `checked: {visa, costs, events}` (the date each part was last researched) and the trip file has `staleAfter` (days: visa 30, costs 45, events 60). `site/fresh.js` works out the age in the browser, so the planner, paperwork, when, at-a-glance, Top 50 and profile cards show "Checked <date>" or an amber **Stale** warning on their own as time passes. `python tools/stale_report.py` lists stale parts (`--soon N` looks ahead, `--ids` for a refresh batch); `check_site.py` warns about them without failing and fails on missing or future dates. `add_destinations.py` stamps today on merged entries.

**Checked claims:** a ranking word typed by hand ("the cheapest", "the only place", "shortest flight", "top pick") fails the deploy unless it sits in `<span class="claim" data-claim="rule:id[:scope]">`, which `tools/claims.py` re-checks against the data on every build (rules: cheapest, priciest, nearest, cheaper, novisa, onlynovisa; scope = ids or a region). The JSON may not hold ranking words at all. `check_site.py` also fails when a Strong verdict needs an embassy visa, a Possible place ranks above a Strong one, two destinations share a colour, an event kind is unknown, or a visa-pack fee is above its destination's visa range. `<!--gen:links-->` writes the official visa sites for all destinations. `python tools/check_links.py` checks every external link on demand.

**Long lists are paged** by `site/pager.js` (10, 25 or all, remembered as `travel.pagesize`) with a region filter on every list; `profiles.js` pages the profile cards. The cost chart shows the cheapest 20 (`CHART_MAX` in `build_pages.py`).

## Data and copyright
Prices are ranges taken from airline and fare-site listings on the research date, and entry rules come from public government and news sources. Each trip page lists its sources. Nothing here is a quote or legal advice; confirm with airlines and official sites before booking.

## Layout
```
site/            the published site (GitHub Pages serves this folder)
  index.html     trip list
  winter-2027.html
  planner.html
  when.html
  paperwork.html
  visa-pack.html
  sw.js, manifest.webmanifest  offline support
  changes.html   change log
  404.html
  styles.css, theme.js, version.js, icon.svg, og.png, winter-trip-costs.gif
tools/
  validate_data.py     cross-checks fields that must agree (packs vs deadlines, kinds vs summaries, routes, dates)
  projection.py        what is still possible from a date (twin of site/today.js; --today, --json)
  rank.py              orders ranking.json by the realism score and sets each verdict (--check, --show)
  add_destinations.py  validates and merges researched destinations into the three JSON files (--dry, --refresh)
  claims.py            verifies data-claim spans and bans unchecked ranking words (used by check_site.py)
  check_links.py       fetches every external link once and lists the ones that fail (on demand)
  stale_report.py      lists destinations whose visa, price or event data is past its staleAfter limit
  research-brief.md    the research brief and entry shape used to cost a destination
  build_pages.py fills figures, counts, chart alt text and profiles in the pages from the JSON (--check for CI)
  check_site.py  page check run by CI before every deploy; also fails if any copied cost figure
                 (tables, route totals, flight lines, chart alt text, make_gif.py) drifts from the trip JSON
  make_gif.py    renders winter-trip-costs.gif and og.png (needs Pillow)
.github/workflows/pages.yml
```
Layout and conventions follow the D&D Toolbox sites: static HTML, no build step, a separate `changes.html`, `?v=dev` asset links that CI replaces with the commit id.

## Run locally
```
python -m http.server 8000 --directory site
python tools/check_site.py
```
Add a trip: copy `winter-2027.html`, add a card to `index.html` and a footer link on every page, and log it in `changes.html`.

## Credits and license
Code is MIT licensed (see `LICENSE`). Fonts: Fraunces and Inter from Google Fonts.
