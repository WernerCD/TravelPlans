"""TravelPlans stale report v1: which destinations need re-research, oldest first.

  python tools/stale_report.py            stale parts and parts going stale within 7 days
  python tools/stale_report.py --soon 14  look further ahead
  python tools/stale_report.py --ids      just the ids of stale places (to feed a refresh batch)

Limits come from staleAfter in site/data/winter-2027.json; dates from each destination's "checked".
The pages show the same warnings in the browser (site/fresh.js).
"""
import datetime, json, sys
from pathlib import Path

TRIP = Path(__file__).resolve().parents[1] / "site" / "data" / "winter-2027.json"


def main(argv):
    soon = int(argv[argv.index("--soon") + 1]) if "--soon" in argv else 7
    doc = json.loads(TRIP.read_text(encoding="utf-8"))
    limits, today = doc.get("staleAfter", {}), datetime.date.today()
    rows = []
    for d in doc["destinations"]:
        for part, limit in limits.items():
            s = (d.get("checked") or {}).get(part)
            age = (today - datetime.date.fromisoformat(s)).days if s else 10**6
            if age > limit - soon:
                rows.append((age - limit, d["id"], d["name"], part, s or "never", age, limit))
    rows.sort(reverse=True)
    if "--ids" in argv:
        print(" ".join(sorted({r[1] for r in rows if r[0] > 0}))); return 0
    stale = [r for r in rows if r[0] > 0]
    print(f"{len(stale)} stale part(s), {len(rows) - len(stale)} going stale within {soon} days "
          f"(limits: {', '.join(f'{k} {v}d' for k, v in limits.items())})")
    for over, i, name, part, s, age, limit in rows:
        print(f"  {'STALE' if over > 0 else 'soon '}  {name:28} {part:7} checked {s}  ({age} days, limit {limit})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
