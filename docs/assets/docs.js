/* OpenXSI Offline Docs Shell Controller & Full-Text Search */
(function () {
  var frame = document.getElementById('docFrame');
  var links = Array.prototype.slice.call(document.querySelectorAll('.toc-list a'));
  var searchInput = document.getElementById('docSearch');
  var searchBox = document.getElementById('searchResults');

  function initialSlug() {
    if (location.hash && location.hash.length > 1) return location.hash;
    try {
      var m = (location.search || '').match(/[?&]topic=([^&]+)/);
      if (m && m[1]) return decodeURIComponent(m[1]);
    } catch (e) {}
    return 'welcome';
  }

  function loadTopic(slug, pushHash) {
    if (!slug) slug = 'welcome';
    slug = slug.replace(/^#/, '').replace(/^html\//, '').replace(/\.html$/, '');
    var target = links.find(function (a) { return a.getAttribute('data-slug') === slug; });
    if (!target) {
      slug = 'welcome';
      target = links[0];
    }
    frame.src = 'html/' + slug + '.html';
    links.forEach(function (a) { a.classList.toggle('active', a === target); });
    if (target) {
      var grp = target.closest('.toc-group');
      if (grp) grp.classList.remove('collapsed');
      target.scrollIntoView({ block: 'nearest' });
    }
    if (pushHash) {
      try { history.replaceState(null, '', '#' + slug); } catch (e) { location.hash = '#' + slug; }
    }
  }

  document.querySelectorAll('.toc-group-btn').forEach(function (btn) {
    btn.addEventListener('click', function () {
      btn.parentElement.classList.toggle('collapsed');
    });
  });

  links.forEach(function (a) {
    a.addEventListener('click', function (ev) {
      ev.preventDefault();
      loadTopic(a.getAttribute('data-slug'), true);
    });
  });

  window.addEventListener('hashchange', function () {
    loadTopic(location.hash, false);
  });

  // Sync sidebar when user navigates inside iframe
  frame.addEventListener('load', function () {
    try {
      var href = frame.contentWindow.location.href || '';
      if (!href || href === 'about:blank') return;
      var path = frame.contentWindow.location.pathname || '';
      var m = path.match(/\/([^\/]+)\.html$/);
      if (m) {
        var slug = m[1];
        links.forEach(function (a) {
          var hit = a.getAttribute('data-slug') === slug;
          a.classList.toggle('active', hit);
          if (hit) {
            var grp = a.closest('.toc-group');
            if (grp) grp.classList.remove('collapsed');
          }
        });
        try { history.replaceState(null, '', '#' + slug); } catch (e) {}
      }
    } catch (e) {}
  });

  // Instant offline full-text search
  function runSearch(q) {
    q = (q || '').trim().toLowerCase();
    if (!q) {
      searchBox.classList.remove('open');
      searchBox.innerHTML = '';
      return;
    }
    var terms = q.split(/\s+/).filter(Boolean);
    var idx = window.OPENXSI_SEARCH_INDEX || [];
    var scored = [];
    for (var i = 0; i < idx.length; i++) {
      var item = idx[i];
      var tLow = item.title.toLowerCase();
      var bLow = item.text.toLowerCase();
      var score = 0;
      var ok = true;
      for (var k = 0; k < terms.length; k++) {
        var w = terms[k];
        var inT = tLow.indexOf(w) !== -1;
        var inB = bLow.indexOf(w) !== -1;
        if (!inT && !inB) { ok = false; break; }
        if (inT) score += 10;
        if (inB) score += 2;
      }
      if (ok) {
        var pos = bLow.indexOf(terms[0]);
        var start = Math.max(0, pos - 40);
        var snip = item.text.slice(start, start + 140);
        if (start > 0) snip = '...' + snip;
        if (start + 140 < item.text.length) snip += '...';
        scored.push({ item: item, score: score, snip: snip });
      }
    }
    scored.sort(function (a, b) { return b.score - a.score; });
    if (!scored.length) {
      searchBox.innerHTML = '<div class="sr-empty">No matching topics for "' + q.replace(/</g, '&lt;') + '"</div>';
    } else {
      searchBox.innerHTML = scored.slice(0, 14).map(function (r) {
        return '<a class="sr-item" href="#' + r.item.slug + '" data-slug="' + r.item.slug + '">' +
          '<div><span class="sr-title">' + r.item.title + '</span><span class="sr-sec">' + r.item.section + '</span></div>' +
          '<div class="sr-snip">' + r.snip.replace(/</g, '&lt;') + '</div></a>';
      }).join('');
      searchBox.querySelectorAll('.sr-item').forEach(function (el) {
        el.addEventListener('click', function (ev) {
          ev.preventDefault();
          searchBox.classList.remove('open');
          loadTopic(el.getAttribute('data-slug'), true);
        });
      });
    }
    searchBox.classList.add('open');
  }

  searchInput.addEventListener('input', function () { runSearch(searchInput.value); });
  searchInput.addEventListener('keydown', function (ev) {
    if (ev.key === 'Escape') { searchBox.classList.remove('open'); searchInput.blur(); }
  });
  document.addEventListener('click', function (ev) {
    if (!searchBox.contains(ev.target) && ev.target !== searchInput) {
      searchBox.classList.remove('open');
    }
  });

  loadTopic(initialSlug(), false);
})();
