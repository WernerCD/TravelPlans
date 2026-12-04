/* TravelPlans ranking v2: every costed destination, ranked for this couple, from data/ranking.json.
   Order in the file is the realism rank, and verdict, score and its parts are computed by tools/rank.py. A place with "plan": "<id>" is fully costed in data/<trip>.json: its
   visa summaries, season and total come from there (same arithmetic as the planner), so nothing is typed twice.
   The rest carry their own screened rules and an estimated total. Filter by verdict, region and Nigerian visa type. */
(function () {
  var root = document.getElementById('top50');
  if (!root) return;
  var TRIP = root.dataset.trip, NIGHTS = 14;
  var KIND = { none: ['g', '✓', 'No visa'], arrival: ['g', '✓', 'On arrival'], online: ['w', '⚠', 'Online'], consulate: ['b', '✕', 'Embassy visa'] };
  var trip = null, top = null, pager = null;

  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function round(v) { return v < 1000 ? Math.round(v / 10) * 10 : Math.round(v / 100) * 100; }
  function money(r) { return '$' + round(r[0]).toLocaleString('en-US') + ' to $' + round(r[1]).toLocaleString('en-US'); }
  function add(a, b) { return b ? [a[0] + b[0], a[1] + b[1]] : a; }
  function total(d) { // same sums as planner.js / glance.js / check_site.py at mid-range, 14 nights
    var pkg = d.package, paid = NIGHTS - (pkg ? pkg.nights : 0);
    var t = [(d.hotel[0] + d.daily[0]) * paid, (d.hotel[1] + d.daily[1]) * paid];
    if (pkg) t = add(t, pkg.cost);
    return add(add(add(add(t, d.extras), d.visa), d.flightUS), d.flightNG);
  }

  // One flat row per place, whether it comes from the trip file or the screen
  function merge() {
    var byId = {};
    trip.destinations.forEach(function (d) { byId[d.id] = d; });
    return top.places.map(function (p, i) {
      var r = { rank: i + 1, name: p.name, region: p.region, verdict: p.verdict, why: p.why, source: p.source, score: p.score, parts: p.parts, adjust: p.adjust };
      var d = p.plan && byId[p.plan];
      if (d) {
        r.d = d; r.color = d.color; r.link = d.more; r.us = d.entry.us.short; r.ng = d.entry.ng.short; r.kind = d.entry.ng.kind;
        r.weather = d.season; r.total = total(d); r.costed = true;
        if (/^No visa/.test(r.ng)) r.kind = 'none';
      } else {
        r.us = p.us; r.ng = p.ng; r.kind = p.ngKind; r.weather = p.weather; r.total = p.total; r.costed = false;
      }
      return r;
    });
  }

  function cell(text, cls) { var td = el('td', cls); td.textContent = text; return td; }
  function render() {
    var verdict = document.getElementById('t5Verdict').value, region = document.getElementById('t5Region').value;
    var sort = document.getElementById('t5Sort').value, noEmbassy = document.getElementById('t5NoEmbassy').checked;
    var list = merge().filter(function (r) {
      return (verdict === 'all' || r.verdict === verdict) && (region === 'all' || r.region === region) &&
        (!noEmbassy || r.kind !== 'consulate');
    });
    list.sort(function (a, b) {
      if (sort === 'cost') return a.total[0] - b.total[0] || a.rank - b.rank;
      if (sort === 'name') return a.name.localeCompare(b.name);
      if (sort === 'score') return (b.score || 0) - (a.score || 0) || a.rank - b.rank;
      return a.rank - b.rank;
    });
    var table = document.getElementById('t5Table');
    table.textContent = '';
    table.appendChild(el('caption', 'sr', 'Destinations ranked by a realism score for a US and a Nigerian passport'));
    var hr = el('tr');
    var COLS = ['#', 'Score', 'Destination', 'Nigerian passport', 'US passport', 'Jan / Feb', 'Rough total for 2 (estimate)', 'Verdict'];
    COLS.forEach(function (c) {
      var th = el('th', null, c); th.scope = 'col'; hr.appendChild(th);
    });
    var thead = el('thead'); thead.appendChild(hr); table.appendChild(thead);
    var tb = el('tbody');
    pager.slice(list).items.forEach(function (r) {
      var tr = el('tr');
      tr.appendChild(cell(String(r.rank), 't5-rank'));
      var sc = cell(r.score != null ? String(Math.round(r.score)) : '', 't5-score');
      if (r.parts) sc.title = 'Nigerian paperwork ' + r.parts.ng + '/35, US ' + r.parts.us + '/10, getting there ' + r.parts.travel + '/20, weather ' + r.parts.weather + '/15, cost ' + r.parts.cost + '/10, variety ' + r.parts.variety + '/10' + (r.parts.adjust ? ', judgement ' + r.parts.adjust : '');
      tr.appendChild(sc);
      var th = el('th'); th.scope = 'row';
      if (r.color) th.style.setProperty('--dest', r.color);
      var name = r.link ? el('a', null, r.name) : el('span', null, r.name);
      if (r.link) name.href = r.link;
      th.appendChild(name);
      var mk = r.d && TravelFresh.mark(r.d); if (mk) { th.appendChild(document.createTextNode(' ')); th.appendChild(mk); }
      th.appendChild(el('span', 't5-region', r.region));
      tr.appendChild(th);
      var ng = el('td'), k = KIND[r.kind] || KIND.online;
      var chip = el('span', 'chip ' + k[0], k[1]); chip.title = k[2]; chip.setAttribute('aria-label', k[2]);
      ng.appendChild(chip); ng.appendChild(document.createTextNode(r.ng));
      tr.appendChild(ng);
      tr.appendChild(cell(r.us));
      tr.appendChild(cell(r.weather));
      var t = el('td'); t.appendChild(el('b', null, money(r.total))); tr.appendChild(t);
      var v = el('td');
      v.appendChild(el('span', 'chip ' + (r.verdict === 'Strong' ? 'g' : 'w'), r.verdict));
      v.appendChild(el('span', 't5-why', r.why + ' '));
      if (r.adjust) v.appendChild(el('span', 't5-adj', 'Judgement ' + r.adjust.points + ': ' + r.adjust.why + '. '));
      if (r.source) { var a = el('a', null, 'Source'); a.href = r.source; a.rel = 'noopener'; v.appendChild(a); }
      tr.appendChild(v);
      [].forEach.call(tr.children, function (c, i) { if (c.tagName === 'TD') c.setAttribute('data-label', COLS[i]); }); // phone layout labels
      tb.appendChild(tr);
    });
    table.appendChild(tb);
    document.getElementById('t5Count').textContent = list.length + ' of ' + top.places.length + ' match.';
  }

  Promise.all([
    fetch('data/' + TRIP + '.json?v=dev').then(function (r) { return r.json(); }),
    fetch('data/ranking.json?v=dev').then(function (r) { return r.json(); })
  ]).then(function (res) {
    trip = res[0]; top = res[1];
    var regions = [];
    top.places.forEach(function (p) { if (regions.indexOf(p.region) < 0) regions.push(p.region); });
    var sel = document.getElementById('t5Region');
    regions.sort().forEach(function (g) { var o = el('option', null, g); o.value = g; sel.appendChild(o); });
    TravelFresh.limits(trip);
    pager = TravelPager(document.getElementById('t5Pager'), render, 'places');
    ['t5Verdict', 't5Region', 't5Sort', 't5NoEmbassy'].forEach(function (id) {
      document.getElementById(id).addEventListener('change', function () { pager.first(); render(); });
    });
    document.getElementById('t5Checked').textContent = top.checked;
    document.getElementById('t5Fallback').hidden = true;
    root.hidden = false;
    render();
  }).catch(function () {
    document.getElementById('t5Fallback').textContent = 'The ranking could not load. The tables above cover the fully costed destinations.';
  });
})();
