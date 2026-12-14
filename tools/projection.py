"""TravelPlans projection v1: what is still possible from a given day, the Python twin of site/today.js.

Chris, 2026-12-14: "update information and projections". The ranking (rank.py) is fixed by the data; this
adds the calendar. For each destination, from TODAY:
  earliest  = the later of the trip's first possible night and TODAY + leadDays (paperwork time)
  closes    = the trip's last first night - leadDays (the last day the paperwork can still start)
  status    = "open" (any first night in the window), "later" (only from `earliest`), "late" (closes < TODAY)
The trip window is winter-2027.json "window": {firstNight, lastFirstNight}.

  python tools/projection.py                    today's summary (closing soon, too late)
  python tools/projection.py --today 2026-12-14 --json   one line per place as JSON (check_site compares it
                                                with site/today.js run under node, so the two never drift)
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "site" / "data"


def window(trip):
    w = trip["window"]
    return dt.date.fromisoformat(w["firstNight"]), dt.date.fromisoformat(w["lastFirstNight"])


def status(d, today, win):
    first, last = win
    lead = dt.timedelta(days=d["leadDays"])
    earliest = max(first, today + lead)
    closes = last - lead
    code = "late" if closes < today else ("open" if earliest == first else "later")
    return {"id": d["id"], "code": code, "earliest": earliest.isoformat(), "closes": closes.isoformat(),
            "daysToClose": (closes - today).days}


def project(trip, today):
    win = window(trip)
    return [status(d, today, win) for d in trip["destinations"]]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--today", default=dt.date.today().isoformat())
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--soon", type=int, default=14, help="closing within this many days counts as soon")
    a = ap.parse_args(argv)
    trip = json.loads((DATA / "winter-2027.json").read_text(encoding="utf-8"))
    today = dt.date.fromisoformat(a.today)
    rows = project(trip, today)
    if a.json:
        for r in rows: print(json.dumps(r, sort_keys=True))
        return 0
    names = {d["id"]: d["name"] for d in trip["destinations"]}
    order = [p["plan"] for p in json.loads((DATA / "ranking.json").read_text(encoding="utf-8"))["places"]]
    rows.sort(key=lambda r: order.index(r["id"]) if r["id"] in order else 999)
    n = {c: sum(1 for r in rows if r["code"] == c) for c in ("open", "later", "late")}
    print(f"From {today}: {n['open']} open for any first night, {n['later']} only later, {n['late']} too late (of {len(rows)})")
    soon = [r for r in rows if r["code"] != "late" and r["daysToClose"] <= a.soon]
    for r in sorted(soon, key=lambda r: r["closes"]):
        print(f"  closes {r['closes']} ({r['daysToClose']:>2} days)  {names[r['id']]}")
    print("  too late: " + ", ".join(names[r["id"]] for r in rows if r["code"] == "late"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
