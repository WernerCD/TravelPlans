"""TravelPlans link check v1: every external link in the data and pages, fetched once each (16 at a time).

  python tools/check_links.py      prints each link that did not answer 200, with where it is used

On demand, not in CI: many official sites (travel.state.gov, some e-visa portals, airlines) refuse scripts with
403/429 but work in a browser, so treat 403/429/202 as "check by hand" and 404/410/DNS errors as dead.
Used by the travel-planner skill during a refresh.
"""
import json, re, urllib.request, concurrent.futures, ssl, glob
from pathlib import Path
R = str(Path(__file__).resolve().parents[1] / 'site') + '/'
urls = {}
def add(u, where):
    if u.startswith('https://') or u.startswith('http://'): urls.setdefault(u, set()).add(where)
d = json.load(open(R + 'data/winter-2027.json', encoding='utf-8'))
for x in d['destinations']:
    for p in ('us', 'ng'):
        if x['entry'][p].get('link'): add(x['entry'][p]['link'], f'{x["id"]}.entry.{p}')
    for s in (x.get('profile') or {}).get('sources', []): add(s['url'], f'{x["id"]}.profile')
for p in json.load(open(R + 'data/ranking.json', encoding='utf-8'))['places']: add(p['source'], f'top50.{p["name"]}')
for pk in json.load(open(R + 'data/visa-pack.json', encoding='utf-8'))['packs']:
    for s in pk.get('sources', []): add(s['url'], f'pack.{pk["id"]}')
for f in glob.glob(R + '*.html'):
    h = open(f, encoding='utf-8').read()
    h = re.sub(r'<!--gen:.*?<!--/gen-->', '', h, flags=re.S)
    for u in re.findall(r'<a [^>]*href="(https?://[^"]+)"', h): add(u.replace('&amp;', '&'), f.split('/')[-1].split('\\')[-1])
ctx = ssl.create_default_context()
def get(u):
    for method in ('HEAD', 'GET'):
        try:
            rq = urllib.request.Request(u, method=method, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130 Safari/537.36', 'Accept': 'text/html,*/*'})
            with urllib.request.urlopen(rq, timeout=20, context=ctx) as r: return r.status
        except urllib.error.HTTPError as e:
            if method == 'GET' or e.code not in (403, 405, 400, 404, 501): return e.code
        except Exception as e:
            if method == 'GET': return type(e).__name__ + ':' + str(e)[:60]
    return '?'
with concurrent.futures.ThreadPoolExecutor(16) as ex:
    res = dict(zip(urls, ex.map(get, urls)))
bad = {u: s for u, s in res.items() if s != 200}
print(len(urls), 'urls,', len(bad), 'not 200')
for u, s in sorted(bad.items(), key=lambda kv: str(kv[1])):
    print(s, u, '|', ', '.join(sorted(urls[u]))[:90])
