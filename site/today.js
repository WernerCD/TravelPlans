/* TravelPlans projection v1: what is still possible from today, the browser twin of tools/projection.py.
   For each destination: earliest = the later of the trip's first possible night and today + leadDays;
   closes = the trip's last first night - leadDays (the last day its paperwork can start); status is "open"
   (any first night), "later" (only from earliest) or "late" (closes before today). The window comes from
   data/<trip>.json "window": {firstNight, lastFirstNight}. Worked out from today's date in the browser, so it
   moves on its own every day without a redeploy. check_site.py runs this file under node and compares it with
   the Python twin for fixed dates.
   Use: TravelToday.status(d, trip[, todayMs]) -> {id, code, earliest, closes, daysToClose}
        TravelToday.chip(st), TravelToday.fmt(iso), TravelToday.todayIso()                                  */
(function (root) {
  var DAY = 86400000, MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  function utc(s) { var p = String(s).split('-'); return Date.UTC(+p[0], +p[1] - 1, +p[2]); }
  function iso(t) { return new Date(t).toISOString().slice(0, 10); }
  function now() { var n = new Date(); return Date.UTC(n.getFullYear(), n.getMonth(), n.getDate()); }

  var T = {
    todayIso: function () { return iso(now()); },
    fmt: function (s, year) { var t = new Date(utc(s)); return t.getUTCDate() + ' ' + MON[t.getUTCMonth()] + (year ? ' ' + t.getUTCFullYear() : ''); },
    status: function (d, trip, today) {
      var w = trip.window, first = utc(w.firstNight), last = utc(w.lastFirstNight), lead = d.leadDays * DAY;
      today = today == null ? now() : today;
      var earliest = Math.max(first, today + lead), closes = last - lead;
      return { id: d.id, code: closes < today ? 'late' : (earliest === first ? 'open' : 'later'),
               earliest: iso(earliest), closes: iso(closes), daysToClose: Math.round((closes - today) / DAY) };
    },
    // A chip for tables: green any date, amber from a later date (or closing within `soon` days), red too late
    chip: function (st, soon) {
      var c = document.createElement('span'), close = 'paperwork must start by ' + T.fmt(st.closes, true);
      soon = soon == null ? 14 : soon;
      if (st.code === 'late') { c.className = 'chip b'; c.textContent = 'Too late'; c.title = 'For a first night by the end of the window the ' + close.replace('must', 'had to'); }
      else if (st.daysToClose <= soon) { c.className = 'chip w'; c.textContent = 'Start by ' + T.fmt(st.closes); c.title = 'Any first night from ' + T.fmt(st.earliest) + '; ' + close + ' or it is out'; }
      else if (st.code === 'open') { c.className = 'chip g'; c.textContent = 'Any date'; c.title = 'Every first night in the window still leaves time; ' + close + ' for the latest one'; }
      else { c.className = 'chip w'; c.textContent = 'From ' + T.fmt(st.earliest); c.title = 'Paperwork takes about ' + Math.round((utc(st.earliest) - now()) / DAY) + ' days from today; ' + close + ' for the latest first night'; }
      return c;
    }
  };
  root.TravelToday = T;
  if (typeof module !== 'undefined' && module.exports) module.exports = T;
})(typeof window !== 'undefined' ? window : this);
