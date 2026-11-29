/* TravelPlans pager v1: shared paging and region filter for every long destination list (planner results,
   paperwork, when grid, at-a-glance, Top 50, profiles). One page size for the whole site, remembered in this
   browser as travel.pagesize (10, 25 or all). Without script the lists simply aren't paged.
   Use:  var pg = TravelPager(hostElement, render, 'places');  ...  var p = pg.slice(list); p.items, p.offset
         TravelPager.regions(selectElement, list, getRegion)  fills a region <select> once from the data. */
(function () {
  var KEY = 'travel.pagesize', SIZES = [10, 25, 0]; // 0 = all
  function load() { // nothing saved (null) must mean 10, not "all": +null is 0
    try { var s = localStorage.getItem(KEY), v = +s; return s !== null && s !== '' && SIZES.indexOf(v) >= 0 ? v : 10; } catch (e) { return 10; }
  }
  function save(v) { try { localStorage.setItem(KEY, String(v)); } catch (e) { /* private window: fine */ } }
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  var all = [];

  function TravelPager(host, onChange, noun) {
    var page = 1, size = load(), total = 0;
    noun = noun || 'places';
    host.classList.add('pager');
    var info = el('span', 'small pager-info'); info.setAttribute('role', 'status');
    var prev = el('button', 'btn', '‹ Previous'), next = el('button', 'btn', 'Next ›');
    prev.type = next.type = 'button';
    var lab = el('label', 'small pager-size', 'Show '), sel = el('select');
    SIZES.forEach(function (s) { var o = el('option', null, s ? String(s) : 'all'); o.value = String(s); sel.appendChild(o); });
    sel.value = String(size); lab.appendChild(sel);
    host.appendChild(prev); host.appendChild(info); host.appendChild(next); host.appendChild(lab);
    function pages() { return size ? Math.max(1, Math.ceil(total / size)) : 1; }
    prev.addEventListener('click', function () { if (page > 1) { page--; onChange(); } });
    next.addEventListener('click', function () { if (page < pages()) { page++; onChange(); } });
    sel.addEventListener('change', function () { var v = +sel.value; save(v); all.forEach(function (p) { p.sync(v); p.redraw(); }); }); // every list on the page follows
    var api = {
      slice: function (list) {
        total = list.length;
        if (page > pages()) page = pages();
        var from = size ? (page - 1) * size : 0, to = size ? Math.min(total, from + size) : total;
        info.textContent = total ? 'Showing ' + (from + 1) + ' to ' + to + ' of ' + total + ' ' + noun : 'No ' + noun + ' match';
        prev.disabled = page <= 1; next.disabled = page >= pages();
        host.hidden = total <= SIZES[0]; // nothing to page
        return { items: list.slice(from, to), offset: from };
      },
      first: function () { page = 1; },
      goTo: function (index) { page = size ? Math.floor(index / size) + 1 : 1; }, // the page holding item <index>
      sync: function (s) { size = s; sel.value = String(s); page = 1; },
      redraw: function () { onChange(); }
    };
    all.push(api);
    return api;
  }

  TravelPager.regions = function (select, list, get) {
    var seen = [];
    list.forEach(function (x) { var r = get(x); if (r && seen.indexOf(r) < 0) seen.push(r); });
    seen.sort().forEach(function (r) { var o = el('option', null, r); o.value = r; select.appendChild(o); });
  };
  window.TravelPager = TravelPager;
})();
