"""TravelPlans data validator v1: cross-checks the trip data against itself, so one field can't quietly contradict another.

Chris, 2026-12-09: "update and validate data". check_site.py checks shapes and pages; this checks MEANING:

  E pack-deadline   a visa pack's "startBy" range (e.g. "3 to 4 months") does not contain the place's leadDays
                    (10% slack), so the checklist and the Paperwork page give different start dates
  E kind-short      entry.kind and its short summary disagree (kind none must read "No visa"; an embassy visa
                    must not read "No visa", "e-Visa" or "Online")
  E fee-range       a fee written in the short summaries adds up to more than the place's visa range (both people)
  E event-date      an event date is not a real ISO date, ends before it starts, or misses Jan/Feb 2027
  E calendar        a shared date disagrees with the 2027 calendar: Lunar New Year 6 Feb, Ramadan begins 7-9 Feb,
                    a Carnival dated on 2026's 15-17 Feb instead of 2027's 8-9 Feb (Ash Wednesday 10 Feb 2027)
  E route-nights    the two-week route must give every stop its nights (arrival flight, day trips, dated events and
                    "instead of" options excepted) and they must add up to 14 (a stated "(13 nights in total)" overrides 14)

  python tools/validate_data.py          print every problem; exit 1 if any (check_site.py runs it)
"""
import datetime as dt
import json
import re
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "site" / "data"
TRIP_FROM, TRIP_TO = dt.date(2027, 1, 1), dt.date(2027, 2, 28)
LNY = dt.date(2027, 2, 6)
RAMADAN = (dt.date(2027, 2, 7), dt.date(2027, 2, 9))
SHROVE = (dt.date(2027, 2, 8), dt.date(2027, 2, 9))
FEE = re.compile(r"(?:US\$|USD ?|(?<![A-Za-z])\$)\s?(\d[\d,]*)")
UNIT = {"d": 1, "w": 7, "m": 30}
SIDE = re.compile(r"day trip|\(day|\bon \d+ (Jan|Feb)\b", re.I)  # a side trip or a dated event, not a stop
NIGHTS = re.compile(r"(\d+)\s+nights?\b(?! in total)")
CARNIVAL_2026 = (dt.date(2027, 2, 15), dt.date(2027, 2, 17))  # 2026's Carnival Mon/Tue fell on 16-17 Feb


def days_of(text):
    """(low, high) days of 'About 3 to 4 months', '6 weeks', '10 days'; None if none given or it points elsewhere."""
    if not text or text.startswith("See "): return None
    m = re.search(r"(\d+)(?:\s*(?:to|-)\s*(\d+))?\s*(days?|weeks?|months?)", text, re.I)
    if not m: return None
    u = UNIT[m.group(3)[0].lower()]
    return int(m.group(1)) * u, int(m.group(2) or m.group(1)) * u


def date(s):
    try: return dt.date.fromisoformat(s)
    except (TypeError, ValueError): return None


def check(trip, packs):
    errs = []
    for x in trip["destinations"]:
        i = x["id"]
        # Visa pack start date vs the Paperwork deadline
        pk = packs.get(x["entry"]["ng"].get("pack"))
        if pk:
            r = days_of(pk.get("startBy"))
            if r and not (r[0] * 0.9 <= x["leadDays"] <= r[1] * 1.1):
                errs.append(f"pack-deadline {i}: pack '{pk['id']}' says start {pk['startBy']!r} ({r[0]}-{r[1]} days) but leadDays is {x['leadDays']}")
        for p in ("us", "ng"):
            e = x["entry"][p]; s = e["short"]
            if e["kind"] == "none" and not s.startswith("No visa"):
                errs.append(f"kind-short {i}.{p}: kind none but short {s!r}")
            if e["kind"] == "consulate" and re.match(r"(No visa|e-?Visa|Online)", s, re.I):
                errs.append(f"kind-short {i}.{p}: embassy visa but short {s!r}")
        top = sum(max((int(n.replace(",", "")) for n in FEE.findall(x["entry"][p]["short"])), default=0) for p in ("us", "ng"))
        if top > x["visa"][1] * 1.05:
            errs.append(f"fee-range {i}: shorts mention ${top:,} in fees, above the visa range {x['visa']}")
        for ev in x.get("events", []):
            a, b = date(ev.get("from")), date(ev.get("to"))
            if not a or not b or a > b:
                errs.append(f"event-date {i}: bad dates {ev.get('from')}..{ev.get('to')} ({ev['text'][:40]})"); continue
            if b < TRIP_FROM or a > TRIP_TO:
                errs.append(f"event-date {i}: {ev['from']}..{ev['to']} is outside Jan/Feb 2027 ({ev['text'][:40]})")
            t = ev["text"].lower()
            if re.search(r"lunar new year|chinese new year|\btet\b|spring festival", t) and not (a <= LNY + dt.timedelta(days=1) and b >= LNY):
                errs.append(f"calendar {i}: Lunar New Year is 6 Feb 2027, event says {ev['from']}..{ev['to']}")
            if "ramadan" in t and not (RAMADAN[0] <= a <= RAMADAN[1]):
                errs.append(f"calendar {i}: Ramadan begins 7-9 Feb 2027, event says {ev['from']}")
            if "carnival" in t and a <= CARNIVAL_2026[1] and b >= CARNIVAL_2026[0] and not (a <= SHROVE[1] and b >= SHROVE[0]):
                errs.append(f"calendar {i}: {ev['from']}..{ev['to']} looks like 2026's Carnival; 2027's Monday/Tuesday is 8-9 Feb")
        route = [s for s in (x.get("profile") or {}).get("route", []) if "instead of" not in s]
        if route and re.match(r"fly\b", route[0], re.I) and not NIGHTS.search(route[0]): route = route[1:]  # arrival flight
        if route:
            m = re.search(r"\((\d+) nights in total\)", " ".join(route))
            want = int(m.group(1)) if m else 14
            got = sum(int(n) for s in route for n in NIGHTS.findall(s))
            unnamed = [s for s in route if not NIGHTS.search(s) and not SIDE.search(s)]
            if unnamed and got:
                errs.append(f"route-nights {i}: give every stop its nights ({unnamed[0][:45]!r} has none)")
            elif got and got != want:
                errs.append(f"route-nights {i}: the route adds up to {got} nights, not {want}")
    return errs


def main():
    trip = json.loads((DATA / "winter-2027.json").read_text(encoding="utf-8"))
    packs = {p["id"]: p for p in json.loads((DATA / "visa-pack.json").read_text(encoding="utf-8"))["packs"]}
    errs = check(trip, packs)
    for e in errs: print("validate_data:", e)
    if not errs: print(f"validate_data OK ({len(trip['destinations'])} destinations cross-checked)")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
