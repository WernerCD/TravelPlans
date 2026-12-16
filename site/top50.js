/* TravelPlans ranking v4: every costed destination, ranked for this couple, from data/ranking.json.
   Order in the file is the realism rank, and verdict, score and its parts are computed by tools/rank.py. A place with "plan": "<id>" is fully costed in data/<trip>.json: its
   visa summaries, season and total come from there (same arithmetic as the planner), so nothing is typed twice.
   The rest carry their own screened rules and an estimated total. Filter by verdict, region and Nigerian visa type.
   v3 (2026-12-14): an "Earliest start" column and a projection summary from today's date (today.js), with a filter
   that hides places whose paperwork can no longer be done in time.
   v4 (2026-12-16): include/exclude filter chips (filters.js) replace the verdict/region menus and the two checkboxes;
   the set-up is kept in ?f= (shareable) and localStorage travel.rankfilters. Default: exclude Too late. */
(function () {
  var root = document.getElementById('top50');
  if (!root) return;
  var TRIP = root.dataset.trip, NIGHTS = 14;
  var KIND = { none: ['g', '✓', 'No visa'], arrival: ['g', '✓', 'On arrival'], online: ['w', '⚠', 'Online'], consulate: ['b', '✕', 'Embassy visa'] };
  var trip = null, top = null, pager = null, groups = null, state = null;
  var DEFAULT = { when: { late: -1 } }, STORE = 'travel.rankfilters';
  var VISA = [['none', 'No visa'], ['arrival', 'On arrival'], ['online', 'Online'], ['consulate', 'Embassy visa']];

  // The tags a row carries in each filter group (filters.js matches them against the chip state)
  function tags(r) {
    var d = r.d, t = { ng: [r.kind], verdict: [r.verdict], region: [r.region], extra: [] };
    if (d) {
      t.us = [/^No visa/.test(d.entry.us.short) ? 'none' : d.entry.us.kind];
      var w = d.scores.weather; t.weather = [w >= 4 ? 'good' : w === 3 ? 'fair' : 'poor'];
      if (/yellow fever/i.test(d.entry.ng.need + ' ' + d.entry.ng.short + ' ' + d.entry.us.need)) t.extra.push('yf');
      if ((d.events || []).some(function (e) { return e.kind === 'good'; })) t.extra.push('events');
      if (TravelFresh.stale(d).length) t.extra.push('stale');
    }
    if (r.st) t.when = [r.st.code === 'late' ? 'late' : r.st.daysToClose <= 14 ? 'soon' : r.st.code];
    var mid = (r.total[0] + r.total[1]) / 2; t.cost = [mid < 6000 ? 'low' : mid <= 10000 ? 'mid' : 'high'];
    return t;
  }
  function buildGroups(rows) {
    var regions = [];
    rows.forEach(function (r) { if (regions.indexOf(r.region) < 0) regions.push(r.region); });
    return [
      { key: 'ng', label: 'Nigerian passport', short: 'Nigerian', opts: VISA },
      { key: 'us', label: 'US passport', short: 'US', opts: VISA },
      { key: 'when', label: 'From today', opts: [['open', 'Any date'], ['later', 'Later start'], ['soon', 'Closing in 2 weeks'], ['late', 'Too late']] },
      { key: 'verdict', label: 'Verdict', opts: [['Strong', 'Strong'], ['Possible', 'Possible']] },
      { key: 'weather', label: 'Jan / Feb weather', short: 'weather', opts: [['good', 'Good (4-5)'], ['fair', 'Fair (3)'], ['poor', 'Poor (1-2)']] },
      { key: 'cost', label: 'Rough total for 2', opts: [['low', 'Under $6,000'], ['mid', '$6,000 to $10,000'], ['high', 'Over $10,000']] },
      { key: 'extra', label: 'Other', opts: [['yf', 'Yellow fever card'], ['events', 'Festival in Jan/Feb'], ['stale', 'Data to re-check']] },
      { key: 'region', label: 'Regions', collapse: true, opts: regions.sort().map(function (g) { return [g, g]; }) }
    ];
  }
  function initialState() {
    var q = new URLSearchParams(location.search).get('f');
    if (q != null) return TravelFilters.decode(q);
    try { var s = localStorage.getItem(STORE); if (s != null) return TravelFilters.decode(s); } catch (e) {}
    return JSON.parse(JSON.stringify(DEFAULT));
  }
  function setState(s) {
    state = s;
    var enc = TravelFilters.encode(s);
    try { localStorage.setItem(STORE, enc); } catch (e) {}
    var u = new URL(location.href);
    if (enc) u.searchParams.set('f', enc); else u.searchParams.delete('f');
    history.replaceState(null, '', u.pathname + u.search + u.hash);
    pager.first(); render();
  }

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
        r.weather = d.season; r.total = total(d); r.costed = true; r.st = TravelToday.status(d, trip);
        if (/^No visa/.test(r.ng)) r.kind = 'none';
      } else {
        r.us = p.us; r.ng = p.ng; r.kind = p.ngKind; r.weather = p.weather; r.total = p.total; r.costed = false;
      }
      return r;
    });
  }

  function cell(text, cls) { var td = el('td', cls); td.textContent = text; return td; }
  function render() {
    var sort = document.getElementById('t5Sort').value, all = merge();
    summary(all);
    var counts = {};
    all.forEach(function (r) { r.tags = tags(r); Object.keys(r.tags).forEach(function (g) { r.tags[g].forEach(function (t) { counts[g + ':' + t] = (counts[g + ':' + t] || 0) + 1; }); }); });
    var focus = document.activeElement && document.activeElement.dataset && document.activeElement.dataset.key;
    TravelFilters.ui(document.getElementById('t5Filters'), groups, state, setState, counts);
    if (focus) { var again = document.querySelector('#t5Filters [data-key="' + focus.replace(/"/g, '\\"') + '"]'); if (again) again.focus(); }
    var list = all.filter(function (r) { return TravelFilters.match(r.tags, state); });
    list.sort(function (a, b) {
      if (sort === 'cost') return a.total[0] - b.total[0] || a.rank - b.rank;
      if (sort === 'name') return a.name.localeCompare(b.name);
      if (sort === 'earliest') return ((a.st && a.st.code === 'late') - (b.st && b.st.code === 'late')) || (a.st ? a.st.earliest : 'z').localeCompare(b.st ? b.st.earliest : 'z') || a.rank - b.rank;
      if (sort === 'score') return (b.score || 0) - (a.score || 0) || a.rank - b.rank;
      return a.rank - b.rank;
    });
    var table = document.getElementById('t5Table');
    table.textContent = '';
    table.appendChild(el('caption', 'sr', 'Destinations ranked by a realism score for a US and a Nigerian passport'));
    var hr = el('tr');
    var COLS = ['#', 'Score', 'Destination', 'Nigerian passport', 'US passport', 'Earliest start', 'Jan / Feb', 'Rough total for 2 (estimate)', 'Verdict'];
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
      var es = el('td', 't5-start'); if (r.st) es.appendChild(TravelToday.chip(r.st)); tr.appendChild(es);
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
    var desc = TravelFilters.describe(state, groups);
    document.getElementById('t5Count').textContent = list.length + ' of ' + top.places.length + ' shown' + (desc ? ', ' + desc : '') + '.';
    document.getElementById('t5Reset').hidden = TravelFilters.encode(state) === TravelFilters.encode(DEFAULT);
    document.getElementById('t5Clear').hidden = !TravelFilters.encode(state);
  }

  // "Projection from today": counts, what closes in the next two weeks (in rank order), what is already too late
  function summary(all) {
    var box = document.getElementById('t5Today'); if (!box) return;
    var rows = all.filter(function (r) { return r.st; }), n = { open: 0, later: 0, late: 0 }, strong = 0;
    rows.forEach(function (r) { n[r.st.code]++; if (r.st.code !== 'late' && r.verdict === 'Strong') strong++; });
    var soon = rows.filter(function (r) { return r.st.code !== 'late' && r.st.daysToClose <= 14; });
    var byDay = {};
    soon.forEach(function (r) { (byDay[r.st.closes] = byDay[r.st.closes] || []).push(r.name); });
    box.textContent = '';
    box.appendChild(el('h3', null, 'Projection from today, ' + TravelToday.fmt(TravelToday.todayIso(), true)));
    var p = el('p');
    p.appendChild(el('b', null, (n.open + n.later) + ' of ' + rows.length + ' places are still possible'));
    p.appendChild(document.createTextNode(': ' + n.open + ' for any first night from ' + TravelToday.fmt(trip.window.firstNight) + ', ' + n.later +
      ' only from a later date, as the paperwork needs time. ' + strong + ' of them are Strong. ' + n.late + ' are too late for a first night by ' +
      TravelToday.fmt(trip.window.lastFirstNight) + '.'));
    box.appendChild(p);
    var days = Object.keys(byDay).sort();
    if (days.length) {
      var ul = el('ul');
      days.forEach(function (k) {
        var li = el('li'), d = Math.round((Date.UTC(+k.slice(0, 4), +k.slice(5, 7) - 1, +k.slice(8)) - Date.parse(TravelToday.todayIso())) / 86400000);
        li.appendChild(el('b', null, 'Start paperwork by ' + TravelToday.fmt(k) + (d === 0 ? ' (today)' : ' (' + d + ' day' + (d === 1 ? '' : 's') + ')') + ': '));
        li.appendChild(document.createTextNode(byDay[k].join(', ') + '.'));
        ul.appendChild(li);
      });
      box.appendChild(el('p', 'small', 'Closing in the next two weeks, in rank order:'));
      box.appendChild(ul);
    }
    box.appendChild(el('p', 'small', 'Worked out from today\'s date and each place\'s paperwork time, so it moves on its own. Fares are not projected: Expedia\'s 2026 booking data found international fares no dearer 2 to 6 weeks out than months ahead, so the researched ranges stand.'));
    box.hidden = false;
  }

  Promise.all([
    fetch('data/' + TRIP + '.json?v=dev').then(function (r) { return r.json(); }),
    fetch('data/ranking.json?v=dev').then(function (r) { return r.json(); })
  ]).then(function (res) {
    trip = res[0]; top = res[1];
    TravelFresh.limits(trip);
    pager = TravelPager(document.getElementById('t5Pager'), render, 'places');
    groups = buildGroups(top.places); state = initialState();
    document.getElementById('t5Sort').addEventListener('change', function () { pager.first(); render(); });
    document.getElementById('t5Reset').addEventListener('click', function () { setState(JSON.parse(JSON.stringify(DEFAULT))); });
    document.getElementById('t5Clear').addEventListener('click', function () { setState({}); });
    document.getElementById('t5Checked').textContent = top.checked;
    document.getElementById('t5Fallback').hidden = true;
    root.hidden = false;
    render();
  }).catch(function () {
    document.getElementById('t5Fallback').textContent = 'The ranking could not load. The tables above cover the fully costed destinations.';
  });
})();
