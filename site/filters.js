/* TravelPlans include/exclude filters v1 (2026-12-14, Chris: "add exclusions/inclusions to the list. IE: Include no
   visa needed and/or exclude 'too late to start'"). Each filter is a chip with three states: off, include (✓), exclude (✕);
   a click moves to the next state. Within a group, included chips are alternatives (No visa OR On arrival); an excluded
   chip removes every place carrying it; groups combine with AND. A place gives one or more tags per group.
   State is {group: {tag: 1 | -1}}, saved as ?f=+ng:none,-when:late in the address (shareable) and in localStorage.
   Pure parts (match, cycle, encode, decode) run under node too: check_site.py tests them.
   Use: TravelFilters.ui(box, groups, state, onChange)  ->  re-renders the chips; onChange(state) after each click. */
(function (root) {
  var F = {
    match: function (tags, state) { // tags: {group: [tag, ...]}
      for (var g in state) {
        var s = state[g], have = tags[g] || [], inc = [], hit = false;
        for (var t in s) {
          if (s[t] === -1 && have.indexOf(t) >= 0) return false;
          if (s[t] === 1) { inc.push(t); if (have.indexOf(t) >= 0) hit = true; }
        }
        if (inc.length && !hit) return false;
      }
      return true;
    },
    cycle: function (state, g, t) { // off -> include -> exclude -> off; returns a new state
      var out = F.decode(F.encode(state)), cur = (out[g] || {})[t] || 0, next = cur === 0 ? 1 : (cur === 1 ? -1 : 0);
      out[g] = out[g] || {};
      if (next) out[g][t] = next; else delete out[g][t];
      if (!Object.keys(out[g]).length) delete out[g];
      return out;
    },
    encode: function (state) {
      var out = [];
      Object.keys(state).sort().forEach(function (g) {
        Object.keys(state[g]).sort().forEach(function (t) { out.push((state[g][t] === 1 ? '+' : '-') + g + ':' + encodeURIComponent(t)); });
      });
      return out.join(',');
    },
    decode: function (s) {
      var out = {};
      String(s || '').split(',').forEach(function (tok) {
        var m = /^([+-])([a-z]+):(.+)$/.exec(tok.trim());
        if (!m) return;
        var t; try { t = decodeURIComponent(m[3]); } catch (e) { return; }
        (out[m[2]] = out[m[2]] || {})[t] = m[1] === '+' ? 1 : -1;
      });
      return out;
    },
    // Plain-words summary: "Including No visa (Nigerian passport); excluding Too late"
    describe: function (state, groups) {
      var inc = [], exc = [], label = {};
      groups.forEach(function (g) { g.opts.forEach(function (o) { label[g.key + ':' + o[0]] = o[1] + (g.short ? ' (' + g.short + ')' : ''); }); });
      Object.keys(state).forEach(function (g) { Object.keys(state[g]).forEach(function (t) {
        (state[g][t] === 1 ? inc : exc).push(label[g + ':' + t] || t);
      }); });
      return [inc.length ? 'including ' + inc.join(', ') : '', exc.length ? 'excluding ' + exc.join(', ') : ''].filter(Boolean).join('; ');
    },
    ui: function (box, groups, state, onChange, counts) {
      if (typeof document === 'undefined') return;
      box.textContent = '';
      groups.forEach(function (g) {
        var wrap = document.createElement(g.collapse ? 'details' : 'div'), head;
        wrap.className = 'flt-group';
        var on = Object.keys(state[g.key] || {}).length;
        if (g.collapse) { head = document.createElement('summary'); head.textContent = g.label + (on ? ' (' + on + ' set)' : ''); if (on) wrap.open = true; }
        else { head = document.createElement('span'); head.className = 'flt-label'; head.textContent = g.label; }
        wrap.appendChild(head);
        var row = document.createElement('div'); row.className = 'flt-chips'; row.setAttribute('role', 'group'); row.setAttribute('aria-label', g.label);
        g.opts.forEach(function (o) {
          var st = (state[g.key] || {})[o[0]] || 0, b = document.createElement('button'), n = counts ? counts[g.key + ':' + o[0]] || 0 : null;
          b.type = 'button';
          b.className = 'flt-chip' + (st === 1 ? ' inc' : st === -1 ? ' exc' : '');
          b.textContent = (st === 1 ? '✓ ' : st === -1 ? '✕ ' : '') + o[1] + (n != null ? ' ' : '');
          if (n != null) { var c = document.createElement('span'); c.className = 'flt-n'; c.textContent = n; b.appendChild(c); }
          var word = st === 1 ? 'included' : st === -1 ? 'excluded' : 'not filtered';
          b.setAttribute('aria-label', g.label + ': ' + o[1] + ', ' + word + (n != null ? ', ' + n + ' places' : '') + '. Click to ' + (st === 0 ? 'include' : st === 1 ? 'exclude' : 'clear') + '.');
          b.title = st === 0 ? 'Click to show only these (include)' : st === 1 ? 'Click to hide these instead (exclude)' : 'Click to clear';
          b.addEventListener('click', function () {
            var key = g.key + ':' + o[0];
            onChange(F.cycle(state, g.key, o[0]), key);
          });
          b.dataset.key = g.key + ':' + o[0];
          row.appendChild(b);
        });
        wrap.appendChild(row);
        box.appendChild(wrap);
      });
    }
  };
  root.TravelFilters = F;
  if (typeof module !== 'undefined' && module.exports) module.exports = F;
})(typeof window !== 'undefined' ? window : this);
