"""TravelPlans claims v1: hand-written ranking words must be backed by the data.

As the list grows, prose like "the cheapest overall" or "the only place with no visa" quietly becomes false.
check_site.py therefore fails on a ranking superlative in hand-written text unless it sits in a checked claim:

  <span class="claim" data-claim="cheapest:germany:germany,barbados,japan">the cheapest of the first three</span>

data-claim = <rule>:<id>[:<scope>]   scope = comma-separated ids, or a region name ("Southeast Asia"); none = all
  cheapest   lowest total (low end, 14 nights mid-range, same sums as the planner) in the scope
  priciest   highest total (high end) in the scope
  nearest    lowest Nigerian fare (flightNG low end) in the scope
  cheaper    the id costs less than every id in the scope (low end and high end)
  novisa     neither passport needs a visa ("No visa..." or kind none for both)
  onlynovisa the id is the only no-visa-for-both place in the scope

Ranking words in the JSON (top-50 "why", flags, profiles, notes) are not allowed at all: say it plainly or
put the claim in a page. Soft phrases ("one of the ...", "among the ...") and fixed uses ("cheapest first",
"cheapest fares", "nearest embassy", "cheapest tier") are fine. Changes.html is history and is skipped.
"""
import re

RANK = re.compile(
    r"(?<!one of the )(?<!among the )(?<!one of Africa's )\b(?:the (?:single )?)?"
    r"(?:cheapest|priciest|most expensive|lowest total|shortest flight|closest|nearest|easiest)\b"
    r"(?!\s+(?:first|fares?|tier|embassy|mission|mozambican|gabon|alternative|\d))"
    r"|\bthe only (?:place|destination|country)\b|\b(?:strongest|top|best) pick\b", re.I)


def no_visa(e):
    return e["kind"] == "none" or e["short"].startswith("No visa")


def verify(claim, dests, figures):
    """Return None if the claim holds, else a reason."""
    parts = claim.split(":", 2)
    if len(parts) < 2: return f"bad claim '{claim}' (rule:id[:scope])"
    rule, did = parts[0], parts[1]
    by = {d["id"]: d for d in dests}
    if did not in by: return f"claim '{claim}': no destination '{did}'"
    scope = parts[2] if len(parts) > 2 else ""
    if not scope: pool = list(by)
    elif "," in scope or scope in by: pool = scope.split(",")
    else: pool = [d["id"] for d in dests if d.get("region") == scope]
    missing = [p for p in pool if p not in by]
    if missing or not pool: return f"claim '{claim}': scope has unknown ids {missing}" if missing else f"claim '{claim}': empty scope"
    tot = lambda i: figures[i]["total"]
    others = [p for p in pool if p != did]
    if rule == "cheapest": bad = [p for p in others if tot(p)[0] < tot(did)[0]]
    elif rule == "priciest": bad = [p for p in others if tot(p)[1] > tot(did)[1]]
    elif rule == "nearest": bad = [p for p in others if by[p].get("flightNG") and by[did].get("flightNG") and by[p]["flightNG"][0] < by[did]["flightNG"][0]]
    elif rule == "cheaper": bad = [p for p in others if not (tot(did)[0] < tot(p)[0] and tot(did)[1] < tot(p)[1])]
    elif rule == "novisa": bad = [] if all(no_visa(by[did]["entry"][x]) for x in ("us", "ng")) else [did]
    elif rule == "onlynovisa": bad = [p for p in pool if p == did and not all(no_visa(by[p]["entry"][x]) for x in ("us", "ng"))] + \
            [p for p in others if all(no_visa(by[p]["entry"][x]) for x in ("us", "ng"))]
    else: return f"claim '{claim}': unknown rule '{rule}'"
    return f"claim '{claim}' is false now (counter-examples: {', '.join(bad)})" if bad else None


def page_text(html):
    """Hand-written text only: drop generated blocks, scripts, styles, UI labels, checked claims, then tags."""
    t = re.sub(r"<!--gen:.*?<!--/gen-->|<!--fig:.*?<!--/fig-->", " ", html, flags=re.S)
    t = re.sub(r"<(script|style|option|th|label|select|button)\b.*?</\1>", " ", t, flags=re.S)
    t = re.sub(r'<span class="[^"]*\bclaim\b[^"]*" data-claim="[^"]*">.*?</span>', " ", t, flags=re.S)
    return re.sub(r"<[^>]+>", " ", t)


def check(site, dests, figures):
    errors = []
    for page in sorted(site.glob("*.html")):
        if page.name == "changes.html": continue
        html = page.read_text(encoding="utf-8")
        for c in re.findall(r'data-claim="([^"]*)"', html):
            why = verify(c, dests, figures)
            if why: errors.append(f"{page.name}: {why}")
        for m in RANK.finditer(page_text(html)):
            errors.append(f"{page.name}: unchecked ranking claim '{m.group(0)}' (wrap it in a data-claim span or reword; see tools/claims.py)")
    for name in ("winter-2027.json", "ranking.json", "visa-pack.json"):
        s = (site / "data" / name).read_text(encoding="utf-8")
        for m in RANK.finditer(s):
            errors.append(f"data/{name}: ranking claim '{s[max(0, m.start() - 40):m.end() + 10].strip()}' can't be checked in data: reword it")
    return errors
