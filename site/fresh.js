/* TravelPlans freshness v1: how old each destination's research is, and a "stale" warning once a part passes
   its limit. Each destination in data/<trip>.json has checked: {visa, costs, events} (YYYY-MM-DD) and the file
   has staleAfter: {visa: days, ...}. Worked out in the browser from today's date, so a warning appears on its
   own as time passes, without a redeploy. Refresh the data with the travel-planner skill.
   Use: TravelFresh.limits(trip)  once, then TravelFresh.state(d), .chip(d), .mark(d), .summary(list).        */
(function () {
  var DAY = 86400000, LIMITS = { visa: 30, costs: 45, events: 60 };
  var LABEL = { visa: 'visa rules', costs: 'prices', events: 'dates and events' };
  var MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function utc(s) { var p = String(s).split('-'); return Date.UTC(+p[0], +p[1] - 1, +p[2]); }
  function today() { var n = new Date(); return Date.UTC(n.getFullYear(), n.getMonth(), n.getDate()); }
  function fmt(s) { var t = new Date(utc(s)); return t.getUTCDate() + ' ' + MON[t.getUTCMonth()] + ' ' + t.getUTCFullYear(); }

  var F = {
    limits: function (trip) { if (trip && trip.staleAfter) Object.keys(trip.staleAfter).forEach(function (k) { LIMITS[k] = +trip.staleAfter[k]; }); return LIMITS; },
    // One record per part: { key, label, date, days, limit, stale }; missing dates count as stale
    state: function (d, only) {
      var c = d.checked || {}, now = today();
      return Object.keys(LIMITS).filter(function (k) { return !only || only.indexOf(k) >= 0; }).map(function (k) {
        var days = c[k] ? Math.floor((now - utc(c[k])) / DAY) : Infinity;
        return { key: k, label: LABEL[k], date: c[k] || null, days: days, limit: LIMITS[k], stale: days > LIMITS[k] };
      });
    },
    stale: function (d, only) { return F.state(d, only).filter(function (s) { return s.stale; }); },
    oldest: function (d, only) { var o = null; F.state(d, only).forEach(function (s) { if (s.date && (!o || s.date < o)) o = s.date; }); return o; },
    text: function (d, only) {
      var st = F.stale(d, only);
      if (st.length) return 'Stale: ' + st.map(function (s) { return s.label + (s.date ? ' ' + s.days + ' days old' : ' never checked'); }).join(', ') + '. Re-check before relying on it.';
      return 'Checked ' + fmt(F.oldest(d, only));
    },
    // A chip: amber warning when stale, a quiet "Checked <date>" otherwise
    chip: function (d, only) {
      var st = F.stale(d, only), c = el('span', st.length ? 'chip w fresh-stale' : 'fresh-ok small', (st.length ? '⚠ ' : '') + F.text(d, only));
      c.title = F.state(d, only).map(function (s) { return s.label + ': ' + (s.date ? fmt(s.date) + ' (' + s.days + ' days ago, limit ' + s.limit + ')' : 'not recorded'); }).join('\n');
      return c;
    },
    // A small marker for compact tables: only shown when stale
    mark: function (d, only) {
      if (!F.stale(d, only).length) return null;
      var m = el('span', 'chip w fresh-mark', '⚠ stale'); m.title = F.text(d, only); return m;
    },
    summary: function (list, only) {
      var n = list.filter(function (d) { return F.stale(d, only).length; }).length;
      return n ? n + ' of ' + list.length + ' need re-checking (data older than the limit).' : 'All data checked within its limit.';
    },
    fmt: fmt
  };
  window.TravelFresh = F;
})();
