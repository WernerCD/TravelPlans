"""TravelPlans site check v2 (adapted from the D&D Toolbox check_site.py).

CI runs it before every deploy, so a broken page never goes live:
    python tools/check_site.py
Checks every site/*.html page: <html lang>, one <h1>, a <title>, the header bar, footer and theme script;
non-404 pages also need a description, og:title, theme-color and the update notice; every local src/href exists.
Every cost figure copied into the pages, the chart alt text and make_gif.py must match site/data/<trip>.json.
Each destination needs entry.us/entry.ng rules (paperwork.html) that the planner leadDays covers.
Visa-pack checklists must be complete and sourced; every file the offline service worker precaches must exist.
Exit code 1 on any failure.
"""
import re, sys
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"
errors = []

def check_page(f):
    name = f.name
    html = f.read_text(encoding="utf-8")
    must = {"lang": r'<html lang="[a-z]', "title": r"<title>[^<]+</title>", "hub-bar": r'class="wrap hub-bar"',
            "footer": r'class="site-footer"', "theme": r"getItem\('travel\.theme'\)"}
    if name != "404.html":
        must.update({"description": r'<meta name="description"', "og:title": r'property="og:title"',
                     "theme-color": r'name="theme-color"', "version.js": r'src="version\.js\?v='})
    for k, rx in must.items():
        if not re.search(rx, html): errors.append(f"{name}: no {k}")
    if len(re.findall(r"<h1[ >]", html)) != 1: errors.append(f"{name}: needs exactly one <h1>")
    for ref in re.findall(r'(?:src|href)="([^"#:?]+)(?:\?[^"]*)?"', html):
        if ref.startswith("//") or ref in ("./", "/"): continue
        rel = re.sub(r"^/[^/]+/", "", ref) if ref.startswith("/") else ref
        if rel.endswith("/") or not rel: continue
        if not (SITE / rel).exists(): errors.append(f"{name}: links missing file {ref}")

import json, datetime
pack_refs, stale_parts = [], []
for j in SITE.rglob("*.json"):
    try:
        doc = json.loads(j.read_text(encoding="utf-8"))
        for d in doc.get("destinations", []):
            for k in ("id", "name", "region", "more", "color", "hotel", "daily", "scores", "leadDays", "entry", "season", "route"):
                if k not in d: errors.append(f"{j.name}: {d.get('id', '?')} has no {k}")
            # Per-passport entry rules feed paperwork.html; the planner's leadDays must cover the slowest one
            for p in ("us", "ng"):
                e = d.get("entry", {}).get(p)
                if not e: errors.append(f"{j.name}: {d.get('id', '?')} has no entry.{p}"); continue
                if e.get("kind") not in ("none", "arrival", "online", "consulate"): errors.append(f"{j.name}: {d['id']} entry.{p} has bad kind {e.get('kind')!r}")
                if not isinstance(e.get("days"), int) or e["days"] < 0: errors.append(f"{j.name}: {d['id']} entry.{p} needs whole days >= 0")
                elif e["days"] > d.get("leadDays", 0): errors.append(f"{j.name}: {d['id']} leadDays {d.get('leadDays')} is shorter than entry.{p}.days {e['days']}")
                if e.get("kind") in ("online", "consulate") and not e.get("days"): errors.append(f"{j.name}: {d['id']} entry.{p} is {e['kind']} but starts 0 days ahead")
                if not e.get("need"): errors.append(f"{j.name}: {d['id']} entry.{p} has no need text")
                if not e.get("short") or len(e["short"]) > 80: errors.append(f"{j.name}: {d['id']} entry.{p} needs a short summary (80 characters at most) for the at-a-glance table")
                if e.get("pack"): pack_refs.append((d["id"], p, e["pack"]))
            # Freshness: every destination records when each part was last researched (fresh.js warns when stale)
            ck = d.get("checked") or {}
            for part in ("visa", "costs", "events"):
                try:
                    when = datetime.date.fromisoformat(ck.get(part, ""))
                    if when > datetime.date.today(): errors.append(f"{j.name}: {d['id']} checked.{part} {when} is in the future")
                    elif (datetime.date.today() - when).days > doc.get("staleAfter", {}).get(part, 10**6):
                        stale_parts.append(f"{d['id']}.{part} ({(datetime.date.today() - when).days} days)")
                except ValueError:
                    errors.append(f"{j.name}: {d['id']} needs checked.{part} as YYYY-MM-DD")
    except Exception as e: errors.append(f"{j.relative_to(SITE)}: bad JSON ({e})")

# --- Numbers: the JSON is the only place a figure is written. tools/build_pages.py fills every
# <!--fig:id.key--> marker and the chart alt text from it; here we check (1) every page matches the builder's
# output and (2) no cost figure is still hand-typed where a destination's numbers belong.
sys.path.insert(0, str(SITE.parent / "tools"))
import build_pages
CLASS_ID = {"c-de": "germany", "c-bb": "barbados", "c-jp": "japan", "c-th": "thailand", "c-vn": "vietnam", "c-ke": "kenya",
            "c-lk": "srilanka", "c-sn": "senegal", "c-cv": "capeverde", "c-my": "malaysia", "c-tz": "tanzania", "c-eg": "egypt",
            "c-it": "italy", "c-ph": "philippines"}
FIG_ROWS = ("Rough total for 2", "From St. Louis", "From Port Harcourt", "Hotel, 14 nights", "Food, transport, sights")
RANGE = r"\$[\d,]+ to \$[\d,]+"

def check_numbers():
    import io, contextlib
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = build_pages.main(check=True)
    if rc: errors.extend(l for l in out.getvalue().splitlines() if l)
    import rank  # the ranking order, verdicts and scores are computed from the data (tools/rank.py)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = rank.main(["--check"])
    if rc: errors.extend(l for l in out.getvalue().splitlines() if l)
    import validate_data  # fields that must agree with each other: pack vs deadline, kind vs summary, routes, dates
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = validate_data.main()
    if rc: errors.extend(l for l in out.getvalue().splitlines() if l)
    seen = 0
    for page in sorted(SITE.glob("*.html")):
        html = page.read_text(encoding="utf-8")
        seen += len(re.findall(r"<!--fig:[a-z]+\.", html))
        bare = lambda t: re.findall(RANGE, re.sub(r"<!--fig:.*?<!--/fig-->", "", t, flags=re.S))
        for table in re.findall(r"<table.*?</table>", html, re.S):
            head = re.search(r"<thead>(.*?)</thead>", table, re.S)
            if not head or not any(c in CLASS_ID for c in re.findall(r'<th class="(c-[a-z]+)"', head.group(1))): continue
            for tr in re.findall(r"<tr>(.*?)</tr>", table, re.S):
                lab = re.search(r"<th>([^<]+)</th>", tr)
                if lab and lab.group(1).strip() in FIG_ROWS and bare(tr):
                    errors.append(f"{page.name}: '{lab.group(1).strip()}' row has hand-typed figures {bare(tr)}; use <!--fig:...--> markers")
        hand = re.sub(r"<!--gen:[a-z]+-->.*?<!--/gen-->", "", html, flags=re.S)  # generated blocks are fine
        for m in re.finditer(r"Total: about (" + RANGE + ")", hand):
            errors.append(f"{page.name}: route total {m.group(1)} is hand-typed; use <!--fig:<id>.total--> (build_pages.py)")
        for img in re.findall(r'<img src="winter-trip-costs\.gif"[^>]*>', html):
            if "<!--gen:chart-->" + img not in html: errors.append(f"{page.name}: chart image is outside <!--gen:chart--> so its alt text isn't generated")
    return seen

def check_chart():
    st = SITE.parent / "tools" / "chart.stamp"  # written by make_gif.py; no Pillow needed here
    if not st.exists() or st.read_text(encoding="utf-8").strip() != build_pages.chart_stamp(build_pages.load()):
        errors.append("winter-trip-costs.gif is out of date with the trip JSON: run python tools/make_gif.py")

def check_projection():
    """site/today.js (browser) and tools/projection.py must agree, for a few fixed days. Needs node (CI has it)."""
    import shutil, subprocess, datetime as dt, projection
    node = shutil.which("node")
    if not node: print("check_site: node not found, skipped the today.js / projection.py comparison"); return
    trip = json.loads((SITE / "data" / "winter-2027.json").read_text(encoding="utf-8"))
    if "window" not in trip: errors.append("winter-2027.json: needs window {firstNight, lastFirstNight} for today.js"); return
    days = ["2026-12-14", "2027-01-05", "2027-02-14", "2027-03-01"]
    js = ("const T=require(process.argv[1]),fs=require('fs'),trip=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));"
          "for(const day of process.argv.slice(3)){const p=day.split('-');const t=Date.UTC(+p[0],+p[1]-1,+p[2]);"
          "for(const d of trip.destinations)console.log(day+' '+JSON.stringify(T.status(d,trip,t)));}")
    out = subprocess.run([node, "-e", js, str(SITE / "today.js"), str(SITE / "data" / "winter-2027.json"), *days],
                         capture_output=True, text=True, timeout=60)
    if out.returncode: errors.append(f"today.js failed under node: {out.stderr.strip()[:200]}"); return
    got = {}
    for line in out.stdout.splitlines():
        day, rec = line.split(" ", 1); r = json.loads(rec); got[(day, r["id"])] = r
    for day in days:
        for r in projection.project(trip, dt.date.fromisoformat(day)):
            j = got.get((day, r["id"]))
            if j != r: errors.append(f"projection {day} {r['id']}: today.js says {j}, projection.py says {r}"); return

def check_filters():
    """site/filters.js include/exclude rules, tested under node: include = alternatives within a group, exclude removes,
    groups AND together, the chip cycle and the ?f= round trip."""
    import shutil, subprocess
    node = shutil.which("node")
    if not node: print("check_site: node not found, skipped the filters.js tests"); return
    js = r"""
const F=require(process.argv[1]); let bad=[];
const ok=(c,m)=>{ if(!c) bad.push(m); };
const ghana={ng:['none'],when:['open'],region:['West Africa'],extra:['yf','events']};
const japan={ng:['consulate'],when:['soon'],region:['East Asia'],extra:[]};
const italy={ng:['consulate'],when:['late'],region:['Europe'],extra:['events']};
const D={when:{late:-1}};
ok(F.match(ghana,D)&&F.match(japan,D)&&!F.match(italy,D),'default hides too late only');
ok(F.match(ghana,{})&&F.match(italy,{}),'empty state shows all');
const inc={ng:{none:1,arrival:1}};
ok(F.match(ghana,inc)&&!F.match(japan,inc),'include no visa / on arrival');
ok(!F.match(ghana,{extra:{yf:-1}})&&F.match(japan,{extra:{yf:-1}}),'exclude a multi tag');
ok(F.match(ghana,{ng:{none:1},when:{late:-1}})&&!F.match(italy,{ng:{none:1},when:{late:-1}}),'groups AND');
ok(!F.match(japan,{ng:{consulate:1},when:{soon:-1}}),'include and exclude across groups');
ok(F.match(italy,{extra:{events:1}})&&!F.match(japan,{extra:{events:1}}),'include a multi tag');
ok(!F.match({ng:[]},{ng:{none:1}}),'a row without the tag fails an include');
let s={}; s=F.cycle(s,'ng','none'); ok(s.ng.none===1,'cycle 1 include');
s=F.cycle(s,'ng','none'); ok(s.ng.none===-1,'cycle 2 exclude'); s=F.cycle(s,'ng','none'); ok(!s.ng,'cycle 3 clear');
const st={ng:{none:1},when:{late:-1},region:{'Middle East':-1}};
ok(F.encode(F.decode(F.encode(st)))===F.encode(st)&&JSON.stringify(F.decode(F.encode(st)).region)==='{"Middle East":-1}','round trip');
ok(JSON.stringify(F.decode('junk,+ng:none,x'))==='{"ng":{"none":1}}','bad tokens ignored');
console.log(bad.join('\n'));
"""
    out = subprocess.run([node, "-e", js, str(SITE / "filters.js")], capture_output=True, text=True, timeout=60)
    if out.returncode: errors.append(f"filters.js failed under node: {out.stderr.strip()[:200]}"); return
    errors.extend(f"filters.js: {l}" for l in out.stdout.splitlines() if l.strip())

try: check_chart()
except Exception as e: errors.append(f"chart check crashed ({e})")
try: check_filters()
except Exception as e: errors.append(f"filters check crashed ({e})")
try: check_projection()
except Exception as e: errors.append(f"projection check crashed ({e})")
numbers_checked = 0
try: numbers_checked = check_numbers()
except Exception as e: errors.append(f"number check crashed ({e})")
# Every destination must reach the main page through generated blocks: one profile card and one official-links row
_w = (SITE / "winter-2027.html").read_text(encoding="utf-8")
_n = len(build_pages.load()["destinations"])
cards = len(re.findall(r'<article class="card profile" id=', _w))
link_rows = len(re.findall(r'<tr><th scope="row" style="--dest', _w.split("<!--gen:links-->", 1)[-1].split("<!--/gen-->", 1)[0]))
if cards != _n: errors.append(f"winter-2027.html: {cards} profile cards for {_n} destinations (every destination needs a profile)")
if link_rows != _n: errors.append(f"winter-2027.html: {link_rows} official-links rows for {_n} destinations")

# --- Visa pack: every checklist complete and sourced; every entry.<passport>.pack points at one -------------
vp = SITE / "data" / "visa-pack.json"
if vp.exists():
    packs = json.loads(vp.read_text(encoding="utf-8")).get("packs", [])
    ids = [p.get("id") for p in packs]
    if len(set(ids)) != len(ids): errors.append("visa-pack.json: duplicate pack id")
    for pk in packs:
        for k in ("id", "title", "steps", "sources"):
            if not pk.get(k): errors.append(f"visa-pack.json: {pk.get('id', '?')} has no {k}")
        if len(pk.get("steps", [])) < 3: errors.append(f"visa-pack.json: {pk.get('id')} has fewer than 3 steps")
        for s in pk.get("sources", []):
            if not str(s.get("url", "")).startswith("https://"): errors.append(f"visa-pack.json: {pk.get('id')} source without an https link")
    for did, p, ref in pack_refs:
        if ref not in ids: errors.append(f"winter-2027.json: {did} entry.{p}.pack '{ref}' is not in visa-pack.json")
else:
    errors.append("data/visa-pack.json: missing")

# --- Top 50: ranked shortlist; every place sourced, plan ids exist, every costed destination listed ----------
t5 = SITE / "data" / "ranking.json"
if t5.exists():
    places = json.loads(t5.read_text(encoding="utf-8")).get("places", [])
    _dests = json.loads((SITE / "data" / "winter-2027.json").read_text(encoding="utf-8"))["destinations"]
    trip_ids = {d["id"] for d in _dests}
    trip_region = {d["id"]: d.get("region") for d in _dests}
    # every "more" link must land on a real anchor
    for d in _dests:
        page, _, frag = d.get("more", "").partition("#")
        if not (SITE / page).exists() or (frag and f'id="{frag}"' not in (SITE / page).read_text(encoding="utf-8")):
            errors.append(f"winter-2027.json: {d['id']} more link {d.get('more')} has no target")
    names = [p.get("name") for p in places]
    if len(places) < 40: errors.append(f"ranking.json: only {len(places)} places (aim is about 50)")
    if len(set(names)) != len(names): errors.append("ranking.json: duplicate place name")
    planned = set()
    for p in places:
        n = p.get("name", "?")
        for k in ("name", "region", "verdict", "why", "source"):
            if not p.get(k): errors.append(f"ranking.json: {n} has no {k}")
        if p.get("verdict") not in ("Strong", "Possible"): errors.append(f"ranking.json: {n} verdict must be Strong or Possible")
        if not str(p.get("source", "")).startswith("https://"): errors.append(f"ranking.json: {n} source is not an https link")
        # Every ranked place is fully costed in the trip data (since 2026-11-29), so the planner covers all of them
        if not p.get("plan"): errors.append(f"ranking.json: {n} has no plan id (add it to winter-2027.json first)")
        elif p["plan"] not in trip_ids: errors.append(f"ranking.json: {n} plan '{p['plan']}' is not in winter-2027.json")
        else:
            if p["plan"] in planned: errors.append(f"ranking.json: {n} repeats plan '{p['plan']}' (two ranking rows for one place)")
            planned.add(p["plan"])
            if trip_region.get(p["plan"]) != p.get("region"): errors.append(f"ranking.json: {n} region differs from winter-2027.json")
        for k in ("us", "ng", "ngKind", "weather", "total"):
            if k in p: errors.append(f"ranking.json: {n} still has screened field '{k}' (the trip data is the source now)")
    for i in sorted(trip_ids - planned): errors.append(f"ranking.json: costed destination {i} is missing from the ranking")
else:
    errors.append("data/ranking.json: missing")

# --- Offline: every file sw.js precaches must exist, and every page must link the manifest ------------------
sw = (SITE / "sw.js").read_text(encoding="utf-8") if (SITE / "sw.js").exists() else ""
pre = re.search(r"PRECACHE = \[(.*?)\]", sw, re.S)
if not pre: errors.append("sw.js: no PRECACHE list")
else:
    for f in re.findall(r"'([^']+)'", pre.group(1)):
        if f != "./" and not (SITE / f).exists(): errors.append(f"sw.js: precaches missing file {f}")
    for f in SITE.glob("*.html"):
        if f.name not in pre.group(1): errors.append(f"sw.js: {f.name} is not precached, so it won't open offline")
for f in SITE.glob("*.html"):
    if 'rel="manifest"' not in f.read_text(encoding="utf-8"): errors.append(f"{f.name}: no manifest link")

# --- Menus: every page's header nav and footer list the same links in the same order, with balanced <li> --
def links(block):
    return [re.sub(r"^/TravelPlans/", "", h) or "./" for h in re.findall(r'href="([^"]+)"', block)]
navs, foots = {}, {}
for f in SITE.glob("*.html"):
    t = f.read_text(encoding="utf-8")
    n = re.search(r'<nav class="hub-nav".*?</nav>', t, re.S)
    ft = re.search(r'<ul class="foot-links">(.*?)</ul>', t, re.S)
    if n: navs[f.name] = links(n.group(0))
    if ft:
        if ft.group(1).count("<li>") != ft.group(1).count("</li>"): errors.append(f"{f.name}: footer list items are not closed properly")
        foots[f.name] = [l for l in links(ft.group(1)) if not l.startswith("https://")]
for name, got in (("menu", navs), ("footer", foots)):
    want = got.get("index.html")
    for page, l in got.items():
        if l != want: errors.append(f"{page}: {name} links {l} differ from index.html {want}")

pages = sorted(SITE.glob("*.html"))
for need in ("index.html", "changes.html", "404.html"):
    if not (SITE / need).exists(): errors.append(f"{need}: missing")
for p in pages: check_page(p)

# --- Consistency rules across the data (2026-11-29): claims in prose, verdicts, ranking order, colours, fees ---
try:
    import claims
    _trip = build_pages.load()
    _dests = _trip["destinations"]
    _F = {d["id"]: build_pages.figures(d) for d in _dests}
    errors.extend(claims.check(SITE, _dests, _F))
    _by = {d["id"]: d for d in _dests}
    _places = json.loads((SITE / "data" / "ranking.json").read_text(encoding="utf-8"))["places"]
    seen_possible = None
    for rank, pl in enumerate(_places, 1):
        d = _by.get(pl.get("plan"))
        if not d: continue
        heavy = [p for p in ("us", "ng") if d["entry"][p]["kind"] == "consulate"]
        if pl.get("verdict") == "Strong" and heavy:
            errors.append(f"ranking.json: {pl['name']} is Strong but needs an embassy visa ({'/'.join(heavy)}): make it Possible")
        if pl.get("verdict") == "Possible" and not seen_possible: seen_possible = pl["name"]
        if pl.get("verdict") == "Strong" and seen_possible:
            errors.append(f"ranking.json: Strong {pl['name']} (#{rank}) ranks below Possible {seen_possible}: Strong places come first")
    _cols = {}
    for d in _dests: _cols.setdefault(d["color"].lower(), []).append(d["id"])
    for c, ids in _cols.items():
        if len(ids) > 1: errors.append(f"winter-2027.json: colour {c} is shared by {', '.join(ids)} (each destination needs its own)")
    for d in _dests:
        for ev in d.get("events", []):
            if ev.get("kind") not in ("good", "bad", "warn"): errors.append(f"winter-2027.json: {d['id']} event kind '{ev.get('kind')}' (good, bad or warn)")
    # A visa-pack fee quoted in dollars must fit inside the visa range of every destination that uses the pack
    for pk in json.loads((SITE / "data" / "visa-pack.json").read_text(encoding="utf-8")).get("packs", []):
        users = [d for d in _dests if d["entry"]["ng"].get("pack") == pk["id"]]
        nums = [int(n.replace(",", "")) for n in re.findall(r"(?:US\$|USD ?|(?<![A-Za-z])\$)\s?(\d[\d,]*)", pk.get("fee", ""))]
        if len(users) == 1 and nums and max(nums) > users[0]["visa"][1]:
            errors.append(f"visa-pack.json: {pk['id']} fee mentions ${max(nums)}, above {users[0]['id']}'s visa range {users[0]['visa']}")
except Exception as e:
    errors.append(f"consistency checks crashed ({type(e).__name__}: {e})")

# Stale data is a warning, not a failure: dates pass on their own, and the pages show it (fresh.js)
if stale_parts:
    print(f"check_site WARN: {len(stale_parts)} stale part(s), refresh with the travel-planner skill: "
          + ", ".join(stale_parts[:12]) + (" ..." if len(stale_parts) > 12 else ""))
if errors:
    print("check_site FAILED:\n  " + "\n  ".join(errors)); sys.exit(1)
print(f"check_site OK ({len(pages)} pages, {cards} profile cards and {numbers_checked} figures generated from the trip data, all pages up to date)")
