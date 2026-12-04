"""TravelPlans page builder v1: keeps the trip data (site/data/*.json) and the pages (site/*.html) separate.

The JSON is the only place a number, count or destination profile is written. The pages hold presentation
(layout and prose) plus markers that this script fills from the JSON:

  <!--fig:japan.total-->$6,500 to $9,900<!--/fig-->   a figure; keys: total, flightUS, flightNG, extras, visa,
                                                      package, hotel14, daily14 (14 nights), hotelN, dailyN (per night/day)
  <!--fig:count-->fourteen<!--/fig-->                 how many costed destinations (Count = capitalised, num = digits)
  <!--gen:chart-->...<!--/gen-->                      the cost-chart <img> with alt text listing every total
  <!--gen:profiles-->...<!--/gen-->                   a profile card for each destination with a "profile" object
  <!--gen:links-->...<!--/gen-->                      official visa sites for every destination (entry.*.link)

Run after changing the JSON:   python tools/build_pages.py          (rewrites the marked parts in place)
CI and check_site.py run:      python tools/build_pages.py --check  (exit 1 if any page is out of date)
Totals use the planner's arithmetic (planner.js cost()) at 14 nights, mid-range hotels.
"""
import html as H
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
TRIP = SITE / "data" / "winter-2027.json"
NIGHTS = 14
WORDS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
CHART_MAX = 20  # the cost chart shows the cheapest 20; the tables and Top 50 show every destination


def words(n):
    if n < 20: return WORDS[n]
    if n < 100: return TENS[n // 10 - 2] + ("-" + WORDS[n % 10] if n % 10 else "")
    return str(n)
KIND = {"none": ("g", "No visa"), "arrival": ("g", "On arrival"), "online": ("w", "Online"), "consulate": ("b", "Embassy visa")}


def load():
    return json.loads(TRIP.read_text(encoding="utf-8"))


def figures(d):
    """Every figure a page may quote for one destination. Same sums as planner.js cost()."""
    pkg = d.get("package")
    paid = NIGHTS - (pkg["nights"] if pkg else 0)
    f = {"hotelN": tuple(d["hotel"]), "dailyN": tuple(d["daily"]),
         "hotel14": (d["hotel"][0] * NIGHTS, d["hotel"][1] * NIGHTS), "daily14": (d["daily"][0] * NIGHTS, d["daily"][1] * NIGHTS)}
    lo = hi = 0
    for k in ("flightUS", "flightNG", "extras", "visa"):
        if d.get(k):
            f[k] = tuple(d[k]); lo += d[k][0]; hi += d[k][1]
    lo += (d["hotel"][0] + d["daily"][0]) * paid
    hi += (d["hotel"][1] + d["daily"][1]) * paid
    if pkg:
        f["package"] = tuple(pkg["cost"]); lo += pkg["cost"][0]; hi += pkg["cost"][1]
    f["total"] = (lo, hi)
    return f


def rnd(v):  # planner.js money(): nearest $10 under $1,000, else nearest $100; halves round UP like Math.round
    import math
    step = 10 if v < 1000 else 100
    return int(math.floor(v / step + 0.5) * step)


def money(r, exact=False):
    a, b = (r if exact else (rnd(r[0]), rnd(r[1])))
    return f"${a:,} to ${b:,}"


def fig_text(key, doc, F):
    n = len(doc["destinations"])
    if key in ("count", "Count"):
        w = words(n)
        return w.capitalize() if key == "Count" else w
    if key == "num":  # the same count in digits, e.g. "Top 100"
        return str(n)
    did, part = key.split(".", 1)
    if did not in F:
        raise KeyError(f"no destination '{did}'")
    if part not in F[did]:
        raise KeyError(f"{did} has no figure '{part}'")
    return money(F[did][part], exact=part != "total")  # only computed totals are rounded; typed fares stay exact


def chart_rows(doc):
    """The cost chart's rows, cheapest first: (name, low, high, colour, US kind, NG kind, note, fare missing).
    make_gif.py draws these; chart_stamp() lets check_site.py spot a GIF that wasn't redrawn."""
    def kind(e):
        return "none" if e["short"].startswith("No visa") else e["kind"]
    rows = []
    for d in doc["destinations"]:
        t = figures(d)["total"]
        rows.append((d["name"], rnd(t[0]), rnd(t[1]), d["color"], kind(d["entry"]["us"]), kind(d["entry"]["ng"]),
                     d["chartNote"], d.get("flightNG") is None))
    return sorted(rows, key=lambda r: (r[1], r[2]))[:CHART_MAX]


def chart_stamp(doc):
    import hashlib
    return hashlib.sha256(repr(chart_rows(doc)).encode()).hexdigest()[:16]


def chart_img(doc, F):
    rows = sorted(doc["destinations"], key=lambda d: (F[d["id"]]["total"][0], F[d["id"]]["total"][1]))[:CHART_MAX]
    parts = []
    for d in rows:
        t = money(F[d["id"]]["total"])
        if d.get("flightNG") is None:
            t += " plus the Nigerian traveller's fare"
        parts.append(f"{d['name']} {t}")
    h = 150 + 64 * len(rows) + 86  # tools/make_gif.py layout
    some = f"the {words(len(rows))} cheapest of {words(len(doc['destinations']))} destinations, " if len(rows) < len(doc["destinations"]) else ""
    alt = "Animated bar chart of rough 14-night totals for two people, " + some + "cheapest first: " + ", ".join(parts) + "."
    return f'<img src="winter-trip-costs.gif" width="1000" height="{h}" alt="{H.escape(alt, quote=True)}">'


def checked_text(d):
    """The static "Checked" line on a profile; profiles.js adds the stale warning in the browser."""
    import datetime as dt
    c = d.get("checked", {})
    def f(s):
        x = dt.date.fromisoformat(s); return f"{x.day} {x:%b %Y}"
    parts = [f"{lab} {f(c[k])}" for k, lab in (("visa", "visa rules"), ("costs", "prices"), ("events", "dates and events")) if c.get(k)]
    return "Last checked: " + " · ".join(parts) if parts else "Last checked: not recorded"


def profiles(doc, F):
    out = []
    # Cards follow the Top 50 realism rank (data/ranking.json order), so the profiles read like the ranking
    try:
        order = [p.get("plan") for p in json.loads((SITE / "data" / "ranking.json").read_text(encoding="utf-8"))["places"]]
    except (OSError, ValueError, KeyError):
        order = []
    rank = {i: n for n, i in enumerate(order)}
    for d in sorted(doc["destinations"], key=lambda d: rank.get(d["id"], len(rank))):
        p = d.get("profile")
        if not p:
            continue
        f = F[d["id"]]
        e = d["entry"]
        def visa(who, x):
            c, lab = KIND.get(x["kind"], KIND["online"])
            if x["short"].startswith("No visa"):
                c, lab = "g", "No visa"
            link = f' <a href="{H.escape(x["link"])}" rel="noopener">Official site</a>' if x.get("link") else ""
            return f'<li><b>{who}:</b> <span class="chip {c}">{lab}</span> {H.escape(x["need"])}{link}</li>'
        events = "".join(f"<li>{H.escape(ev['text'])}</li>" for ev in d.get("events", []))
        flags = "".join(f"<li>{H.escape(x)}</li>" for x in d.get("flags", []))
        ng_fare = money(f['flightNG'], True) if f.get("flightNG") else "fare not published (not in the total)"
        cost = [f"<li>Flights: St. Louis {money(f['flightUS'], True)}; Port Harcourt {ng_fare}</li>"]
        pkg = d.get("package")
        paid = NIGHTS - (pkg["nights"] if pkg else 0)  # nights not covered by the package (same sums as figures())
        hp, dp = (d["hotel"][0] * paid, d["hotel"][1] * paid), (d["daily"][0] * paid, d["daily"][1] * paid)
        cost.append(f"<li>Hotels: {money(f['hotelN'], True)} a night{f' for {paid} nights' if pkg else ''}, <b>{money(hp, True)}</b></li>")
        cost.append(f"<li>Food, local transport, sights: {money(f['dailyN'], True)} a day{f' for {paid} days' if pkg else ''}, <b>{money(dp, True)}</b></li>")
        if pkg:
            cost.append(f"<li>{H.escape(pkg['what'][:1].upper() + pkg['what'][1:])}: <b>{money(f['package'], True)}</b></li>")
        if f.get("extras"):
            cost.append(f"<li>{H.escape(p.get('extrasWhat', 'Domestic travel').rstrip('. '))}: <b>{money(f['extras'], True)}</b></li>")
        if f.get("visa") and f["visa"] != (0, 0):
            cost.append(f"<li>Visas and fees: {money(f['visa'], True)}</li>")
        cost.append(f"<li><b>Total: about {money(f['total'])}</b> (estimate, both travellers)</li>")
        route = "".join(f"<li>{H.escape(s)}</li>" for s in p["route"])
        notes = "".join(f"<li>{H.escape(s)}</li>" for s in p.get("notes", []))
        h3 = f' class="c-{p["css"]}"' if p.get("css") else ""
        out.append(f'''    <article class="card profile" id="{d['id']}" data-region="{H.escape(d.get('region', ''))}" style="--dest: {d['color']}">
      <h3{h3}>{H.escape(d['name'])}</h3>
      <p class="small">{H.escape(p['why'])}</p>
      <div class="cards-2 cards">
        <div class="stack"><h4>Visas</h4><ul class="small">{visa('US passport', e['us'])}{visa('Nigerian passport', e['ng'])}</ul>
          <h4>Getting there</h4><p class="small">{H.escape(d['route'])}</p>
          <h4>January and February</h4><p class="small">{H.escape(d['season'])}</p>{('<ul class="small">' + events + '</ul>') if events else ''}</div>
        <div class="stack"><h4>Costs for 2, 14 nights</h4><ul class="small">{''.join(cost)}</ul>
          <h4>Two-week route</h4><ol class="small">{route}</ol>{('<h4>Watch out</h4><ul class="small">' + flags + '</ul>') if flags else ''}{('<h4>Good to know</h4><ul class="small">' + notes + '</ul>') if notes else ''}</div>
      </div>
      <p class="small fresh-line" data-checked="{H.escape(json.dumps(d.get('checked', {})))}" data-limits="{H.escape(json.dumps(doc.get('staleAfter', {})))}">{checked_text(d)}</p>
      <p class="small sources">Sources: {' · '.join(f'<a href="{H.escape(s["url"])}" rel="noopener">{H.escape(s["label"])}</a>' for s in p.get('sources', []))}</p>
    </article>''')
    return "\n" + "\n".join(out) + "\n    " if out else "\n    "


def links(doc):
    """Official visa sites for every destination, one row each (entry.us.link / entry.ng.link), A to Z."""
    def a(e):
        return f'<a href="{H.escape(e["link"])}" rel="noopener">{H.escape(e["short"])}</a>' if e.get("link") else H.escape(e["short"])
    rows = "".join(
        f'\n        <tr><th scope="row" style="--dest: {d["color"]}"><a href="{H.escape(d["more"])}">{H.escape(d["name"])}</a></th>'
        f'<td data-label="US passport">{a(d["entry"]["us"])}</td><td data-label="Nigerian passport">{a(d["entry"]["ng"])}</td></tr>'
        for d in sorted(doc["destinations"], key=lambda d: d["name"]))
    return (f'\n    <div class="tablewrap"><table class="glance"><caption class="sr">Official visa sites for each destination</caption>'
            f'\n      <thead><tr><th scope="col">Destination</th><th scope="col">US passport</th><th scope="col">Nigerian passport</th></tr></thead>'
            f'\n      <tbody>{rows}\n      </tbody></table></div>\n    ')


def build(text, doc, F):
    def fig(m):
        return f"<!--fig:{m[1]}-->{fig_text(m[1], doc, F)}<!--/fig-->"
    text = re.sub(r"<!--fig:([A-Za-z0-9.]+)-->.*?<!--/fig-->", fig, text, flags=re.S)
    text = re.sub(r"<!--gen:chart-->.*?<!--/gen-->", lambda m: "<!--gen:chart-->" + chart_img(doc, F) + "<!--/gen-->", text, flags=re.S)
    text = re.sub(r"<!--gen:links-->.*?<!--/gen-->", lambda m: "<!--gen:links-->" + links(doc) + "<!--/gen-->", text, flags=re.S)
    text = re.sub(r"<!--gen:profiles-->.*?<!--/gen-->", lambda m: "<!--gen:profiles-->" + profiles(doc, F) + "<!--/gen-->", text, flags=re.S)
    return text


def main(check):
    doc = load()
    F = {d["id"]: figures(d) for d in doc["destinations"]}
    stale, errors = [], []
    for page in sorted(SITE.glob("*.html")):
        old = page.read_text(encoding="utf-8")
        try:
            new = build(old, doc, F)
        except KeyError as e:
            errors.append(f"{page.name}: {e}"); continue
        if new != old:
            if check:
                stale.append(page.name)
            else:
                page.write_text(new, encoding="utf-8", newline="\n"); print("updated", page.name)
    for e in errors:
        print("build_pages:", e)
    if check and stale:
        print("build_pages: out of date, run python tools/build_pages.py:", ", ".join(stale))
    return 1 if errors or (check and stale) else 0


if __name__ == "__main__":
    sys.exit(main("--check" in sys.argv))
