/* ZPD·DAILY — 首页频道筛选（全部 / 系列一六问 / 系列二十八源） */
(function () {
  'use strict';
  var chips = Array.prototype.slice.call(document.querySelectorAll('.channelbar .chip'));
  var notes = Array.prototype.slice.call(document.querySelectorAll('.waterfall .note'));
  if (!chips.length || !notes.length) return;

  function apply(f) {
    if (f !== 's36' && f !== 'rss') f = 'all';
    chips.forEach(function (b) {
      var on = b.getAttribute('data-filter') === f;
      b.classList.toggle('on', on);
      b.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    notes.forEach(function (n) {
      n.classList.toggle('hide', f !== 'all' && n.getAttribute('data-kind') !== f);
    });
  }

  function fromHash(scroll) {
    var h = (location.hash || '').replace('#', '');
    if (h === 's36' || h === 'rss') {
      apply(h);
      if (scroll) {
        var el = document.getElementById('feed');
        if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    }
  }

  chips.forEach(function (b) {
    b.addEventListener('click', function () {
      var f = b.getAttribute('data-filter');
      apply(f);
      try {
        history.replaceState(null, '', f === 'all' ? location.pathname + location.search : '#' + f);
      } catch (e) {}
      var el = document.getElementById('feed');
      if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
  });

  window.addEventListener('hashchange', function () { fromHash(true); });
  fromHash(false);
})();
