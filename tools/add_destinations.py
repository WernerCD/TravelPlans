"""TravelPlans add/refresh destinations v1: merge researched entries into the trip data.

Input: one or more JSON files, each an array of entries in the shape described in tools/research-brief.md
(a full winter-2027.json destination plus "top50": {verdict, why, source, rank?} and an optional "visaPack").

  python tools/add_destinations.py research/*.json --dry      validate only, change nothing
  python tools/add_destinations.py research/*.json            add new places (Top 50 row + trip entry + visa pack)
  python tools/add_destinations.py research/*.json --refresh  also REPLACE places that already exist (re-research)

A new place goes into data/ranking.json at top50.rank (1-based; default: the end), and into winter-2027.json with
more = winter-2027.html#<id> (its generated profile). Each merged entry gets checked = today for visa, costs and events (override with a "checked" object in the
batch, e.g. only {"visa": "..."} when only visas were re-checked). On --refresh an existing entry is replaced field by field;
its "more" link and profile css are kept. Afterwards run: python tools/build_pages.py; python tools/make_gif.py;
python tools/check_site.py.
"""
import datetime, json, re, sys
from pathlib import Path

R = Path(__file__).resolve().parents[1] / "site" / "data"
KEYS = ['id', 'name', 'region', 'checked', 'more', 'color', 'flightUS', 'flightNG', 'hotel', 'daily', 'extras', 'package', 'visa', 'scores',
        'leadDays', 'leadWhy', 'events', 'flags', 'entry', 'season', 'route', 'chartNote', 'profile']


def rng(x, k, n, probs):
    v = x.get(k)
    if not (isinstance(v, list) and len(v) == 2 and all(isinstance(a, (int, float)) for a in v) and 0 <= v[0] <= v[1]):
        probs.append(f'{n}: bad {k} {v}')


def check(x, n, probs):
    for k in ('flightUS', 'flightNG', 'hotel', 'daily', 'extras', 'visa'):
        if k == 'flightNG' and x.get(k) is None: continue  # priced elsewhere on purpose (Barbados; build_pages handles None)
        rng(x, k, n, probs)
    if x.get('package'):
        pk = x['package']
        if not (0 < pk.get('nights', 0) < 14 and pk.get('what')): probs.append(f'{n}: bad package')
        rng(pk, 'cost', n, probs)
    sc = x.get('scores', {})
    if sorted(sc) != ['travel', 'variety', 'visa', 'weather'] or not all(1 <= v <= 5 for v in sc.values()): probs.append(f'{n}: bad scores {sc}')
    for p in ('us', 'ng'):
        e = x.get('entry', {}).get(p)
        if not e: probs.append(f'{n}: no entry.{p}'); continue
        if e.get('kind') not in ('none', 'arrival', 'online', 'consulate'): probs.append(f'{n}: {p} kind {e.get("kind")}')
        if e.get('days', 0) > x.get('leadDays', 0): probs.append(f'{n}: leadDays < entry.{p}.days')
        if not e.get('need') or not e.get('short'): probs.append(f'{n}: entry.{p} needs need and short')
        elif len(e['short']) > 80: probs.append(f'{n}: {p} short is {len(e["short"])} chars (max 80)')
        if e.get('link') and not e['link'].startswith('https://'): probs.append(f'{n}: {p} link not https')
    prof = x.get('profile') or {}
    for k in ('why', 'route', 'sources'):
        if not prof.get(k): probs.append(f'{n}: profile has no {k}')
    for s in prof.get('sources', []):
        if not str(s.get('url', '')).startswith('https://'): probs.append(f'{n}: source not https {s.get("url")}')
    if len(x.get('chartNote', '')) > 40: probs.append(f'{n}: chartNote over 40 chars')
    if not re.fullmatch(r'#[0-9a-fA-F]{6}', x.get('color', '')): probs.append(f'{n}: colour must be #rrggbb')
    extra = set(x) - set(KEYS)
    if extra: probs.append(f'{n}: unexpected keys {sorted(extra)}')


def main(argv):
    dry, refresh = '--dry' in argv, '--refresh' in argv
    files = [Path(a) for a in argv if not a.startswith('--')]
    if not files: print(__doc__); return 2
    trip = json.loads((R / 'winter-2027.json').read_text(encoding='utf-8'))
    top = json.loads((R / 'ranking.json').read_text(encoding='utf-8'))
    vp = json.loads((R / 'visa-pack.json').read_text(encoding='utf-8'))
    dests = {d['id']: d for d in trip['destinations']}
    places = {p['name']: p for p in top['places']}
    by_plan = {p['plan']: p for p in top['places'] if p.get('plan')}  # match ranking rows by id first: names differ ('Tanzania and Zanzibar')
    packs = {p['id']: p for p in vp['packs']}
    probs, todo = [], []
    for f in files:
        for x in json.loads(f.read_text(encoding='utf-8')):
            n = x.get('name', '?')
            x['id'] = re.sub(r'[^a-z]', '', str(x.get('id', '')).lower())
            t5, pack = x.pop('top50', None) or {}, x.pop('visaPack', None)
            place = by_plan.get(x.get('id')) or places.get(n)
            old = dests.get(x['id']) or (dests.get(place.get('plan')) if place and place.get('plan') else None)
            if old and not refresh: probs.append(f'{n}: already costed (use --refresh to replace)'); continue
            if old and old['id'] != x['id']: probs.append(f'{n}: id {x["id"]} differs from existing {old["id"]}'); continue
            if any(t[0]['id'] == x['id'] for t in todo): probs.append(f'{n}: duplicate id {x["id"]} in the input'); continue
            if not x.get('region'): x['region'] = place['region'] if place else ''
            if not x['region']: probs.append(f'{n}: no region')
            x['more'] = old['more'] if old else f"winter-2027.html#{x['id']}"
            if x.get('profile'):
                x['profile'].pop('css', None)
                if old and (old.get('profile') or {}).get('css'): x['profile']['css'] = old['profile']['css']
            x.setdefault('events', []); x.setdefault('flags', []); x.setdefault('package', None)
            # Freshness: a researched entry is checked today unless the batch says otherwise (fresh.js, check_site)
            today = datetime.date.today().isoformat()
            if x.get('checked'):  # only the parts the batch names were re-checked; the rest keep their old dates
                x['checked'] = {**((old or {}).get('checked') or {}), **x['checked']}
            else:
                x['checked'] = {k: today for k in ('visa', 'costs', 'events')}
            if old and not x.get('profile') and old.get('profile'): x['profile'] = old['profile']
            if not old or x.get('profile') or old.get('profile'): check(x, n, probs)
            if pack:
                if x['entry']['ng'].get('pack') != pack.get('id'): probs.append(f'{n}: visaPack id is not entry.ng.pack')
                for k in ('id', 'short', 'title', 'where', 'startBy', 'steps', 'sources'):
                    if not pack.get(k): probs.append(f'{n}: visaPack has no {k}')
                if pack.get('id') in packs and not refresh: probs.append(f'{n}: visa pack {pack.get("id")} exists')
            elif x['entry']['ng'].get('pack') and x['entry']['ng']['pack'] not in packs:
                probs.append(f'{n}: entry.ng.pack {x["entry"]["ng"]["pack"]} has no visaPack')
            if not old or t5:
                if t5.get('verdict') not in ('Strong', 'Possible') or not t5.get('why') or not str(t5.get('source', '')).startswith('https://'):
                    probs.append(f'{n}: top50 needs verdict Strong/Possible, why and an https source')
            todo.append(({k: x.get(k) for k in KEYS if k in x or k in ('package',)}, t5, pack, old, place))
    for p in probs: print('PROBLEM', p)
    print(f'{len(todo)} entr{"y" if len(todo) == 1 else "ies"} ok' + (', nothing written (--dry)' if dry else ''))
    if probs: return 1
    if dry: return 0
    for d, t5, pack, old, place in todo:
        if old:
            trip['destinations'][trip['destinations'].index(old)] = d
        else:
            trip['destinations'].append(d)
        row = place or {'name': d['name']}
        for k in ('us', 'ng', 'ngKind', 'weather', 'total'): row.pop(k, None)  # retired screened fields
        row.update({'region': d['region'], 'plan': d['id']})
        if t5: row.update({k: t5[k] for k in ('verdict', 'why', 'source', 'adjust') if t5.get(k)})
        # keep every ranking field (adjust, score, parts): dropping adjust silently promoted 10 places on 2026-12-17
        ordered = {k: row[k] for k in ('name', 'region', 'verdict', 'plan', 'why', 'source', 'adjust', 'score', 'parts') if k in row}
        if place:
            top['places'][top['places'].index(place)] = ordered
        else:
            rank = int(t5.get('rank') or len(top['places']) + 1)
            top['places'].insert(max(0, min(len(top['places']), rank - 1)), ordered)
        if pack:
            if pack['id'] in packs: vp['packs'][vp['packs'].index(packs[pack['id']])] = pack
            else: vp['packs'].insert(max(0, len(vp['packs']) - 1), pack)  # before the generic "easy" pack
            packs[pack['id']] = pack
    (R / 'winter-2027.json').write_text(json.dumps(trip, indent=2, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
    (R / 'ranking.json').write_text(json.dumps(top, indent=1, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
    (R / 'visa-pack.json').write_text(json.dumps(vp, indent=2, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
    print(f'written: {len(trip["destinations"])} destinations, {len(top["places"])} ranked, {len(vp["packs"])} visa packs')
    print('next: python tools/rank.py && python tools/build_pages.py && python tools/make_gif.py && python tools/check_site.py')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
