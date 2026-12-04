"""TravelPlans ranking v1: orders data/ranking.json by a realism score computed from the trip data.

Chris, 2026-12-04: "fine tune suggestions". Hand-ordering 100 places drifts, so the order is now arithmetic
that anyone can read on the page (winter-2027.html#ranking) and change here:

  Nigerian paperwork  35   none 35, on arrival 32, online 24 (20 if it needs 3+ weeks), embassy 10 (5 if 60+ days)
  US paperwork        10   none 10, on arrival 9, online 7, embassy 2
  Getting there       20   scores.travel x 4   (1 to 5, from the trip data: flights from St. Louis AND Port Harcourt)
  Jan/Feb weather     15   scores.weather x 3
  Cost                10   10 at a mid total of $5,000 or less, 0 at $15,000 or more, straight line between
  Variety             10   scores.variety x 2
  Judgement        +/-15   optional "adjust": {"points": -8, "why": "..."} on a ranking row (security, unreliable flights)

The verdict is computed too. Strong = no embassy visa for either passport, Jan/Feb weather at least 3 of 5, no
serious catch (an adjust of -10 or worse) and a score of 65 or more; everything else is Possible. Strong places
come first; inside each verdict the higher score ranks first (ties: lower cost, then name). The verdict, score
and its parts are written into each row so top50.js can show them.

  python tools/rank.py           rewrite data/ranking.json in score order
  python tools/rank.py --check   exit 1 if the order or a stored score is out of date (check_site.py runs this)
  python tools/rank.py --show    print the table without writing
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "site" / "data"
RANK = DATA / "ranking.json"
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_pages  # noqa: E402  (same cost arithmetic as the pages and planner)

NG = {"none": 35, "arrival": 32, "online": 24, "consulate": 10}
STRONG = 65
US = {"none": 10, "arrival": 9, "online": 7, "consulate": 2}


def kind(e):
    return "none" if e["short"].startswith("No visa") else e["kind"]


def parts(d, row):
    e, s = d["entry"], d["scores"]
    ng = NG[kind(e["ng"])]
    if kind(e["ng"]) == "online" and e["ng"].get("days", 0) >= 21: ng = 20
    if kind(e["ng"]) == "consulate" and e["ng"].get("days", 0) >= 60: ng = 5
    lo, hi = build_pages.figures(d)["total"]
    mid = (lo + hi) / 2
    cost = round(max(0.0, min(10.0, (15000 - mid) / 1000)), 1)
    p = {"ng": ng, "us": US[kind(e["us"])], "travel": s["travel"] * 4, "weather": s["weather"] * 3,
         "cost": cost, "variety": s["variety"] * 2, "adjust": int((row.get("adjust") or {}).get("points", 0))}
    return p, mid


def ranked(doc, trip):
    by = {d["id"]: d for d in trip["destinations"]}
    out = []
    for row in doc["places"]:
        d = by[row["plan"]]
        p, mid = parts(d, row)
        r = dict(row)
        r["score"] = round(sum(p.values()), 1)
        r["parts"] = p
        heavy = any(d["entry"][k]["kind"] == "consulate" for k in ("us", "ng"))
        strong = not heavy and d["scores"]["weather"] >= 3 and p["adjust"] > -10 and r["score"] >= STRONG
        r["verdict"] = "Strong" if strong else "Possible"
        out.append((0 if r["verdict"] == "Strong" else 1, -r["score"], mid, r["name"], r))
    out.sort(key=lambda t: t[:4])
    order = ("name", "region", "verdict", "plan", "score", "parts", "adjust", "why", "source")
    return [{k: t[4][k] for k in order if k in t[4]} for t in out]


def main(argv):
    doc = json.loads(RANK.read_text(encoding="utf-8"))
    trip = build_pages.load()
    for row in doc["places"]:
        a = row.get("adjust")
        if a and (not a.get("why") or abs(int(a.get("points", 0))) > 15):
            print(f"rank: {row['name']} adjust needs a why and at most 15 points"); return 1
    new = ranked(doc, trip)
    if "--show" in argv:
        for i, r in enumerate(new, 1):
            print(f"{i:3} {r['score']:5} {r['verdict']:8} {r['name']:28} {r['parts']}")
        return 0
    if "--check" in argv:
        if new != doc["places"]:
            print("rank: data/ranking.json order or scores are out of date, run python tools/rank.py"); return 1
        return 0
    doc["places"] = new
    RANK.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"ranked {len(new)} places")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
