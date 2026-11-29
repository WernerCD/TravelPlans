/* TravelPlans profiles v1: pages the destination profile cards on winter-2027.html#profiles (written by
   tools/build_pages.py, each with data-region), with a region filter and a name search. Without script every
   card shows. A link to #<id> always opens the page holding that card. */
(function () {
  var tools = document.getElementById('prTools'), host = document.getElementById('prPager');
  if (!tools || !host || !window.TravelPager) return;
  var cards = [].slice.call(document.querySelectorAll('#profiles article.profile'));
  if (!cards.length) return;
  var region = document.getElementById('prRegion'), find = document.getElementById('prFind');
  var jump = null;
  var pager = TravelPager(host, render, 'profiles');
  TravelPager.regions(region, cards, function (c) { return c.dataset.region; });

  function matches(c) {
    var q = find.value.trim().toLowerCase();
    return (region.value === 'all' || c.dataset.region === region.value) &&
      (!q || c.querySelector('h3').textContent.toLowerCase().indexOf(q) >= 0);
  }
  function render() {
    var list = cards.filter(matches);
    if (jump && list.indexOf(jump) >= 0) pager.goTo(list.indexOf(jump)); // show the page holding a linked card
    var shown = pager.slice(list).items;
    cards.forEach(function (c) { c.hidden = shown.indexOf(c) < 0; });
  }
  function fromHash() {
    var id = decodeURIComponent(location.hash.slice(1)), c = id && document.getElementById(id);
    if (c && cards.indexOf(c) >= 0) {
      region.value = 'all'; find.value = ''; jump = c; render(); jump = null;
      c.scrollIntoView();
    }
  }
  region.addEventListener('change', function () { pager.first(); render(); });
  find.addEventListener('input', function () { pager.first(); render(); });
  window.addEventListener('hashchange', fromHash);
  // Stale warnings on the generated "Checked" line of each card (dates and limits written by build_pages.py)
  if (window.TravelFresh) [].forEach.call(document.querySelectorAll('#profiles .fresh-line'), function (p) {
    try {
      TravelFresh.limits({ staleAfter: JSON.parse(p.dataset.limits) });
      var d = { checked: JSON.parse(p.dataset.checked) };
      if (TravelFresh.stale(d).length) { p.insertBefore(document.createTextNode(' '), p.firstChild); p.insertBefore(TravelFresh.chip(d), p.firstChild); }
    } catch (e) { /* malformed attribute: leave the plain dates */ }
  });
  tools.hidden = false;
  render();
  fromHash();
})();
