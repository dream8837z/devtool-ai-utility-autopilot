/* ToolForge shared page script: theme toggle, nav scroll, copy + toast, GA4 events (plan 3.3, R-13). */
(function () {
  'use strict';
  var doc = document, root = doc.documentElement;
  function track(name, params) { if (typeof window.gtag === 'function') window.gtag('event', name, params || {}); }
  window.tfTrack = track;

  // theme: saved value > prefers-color-scheme > light (plan 3.3)
  var tb = doc.querySelector('.theme-toggle');
  if (tb) {
    var saved = null;
    try { saved = localStorage.getItem('ygg-theme'); } catch (e) {}
    var sys = window.matchMedia && matchMedia('(prefers-color-scheme:dark)').matches ? 'dark' : 'light';
    tb.setAttribute('aria-pressed', String((saved || sys) === 'dark'));
    tb.addEventListener('click', function () {
      var next = tb.getAttribute('aria-pressed') === 'true' ? 'light' : 'dark';
      root.setAttribute('data-theme', next);
      tb.setAttribute('aria-pressed', String(next === 'dark'));
      try { localStorage.setItem('ygg-theme', next); } catch (e) {}
    });
  }

  // header nav: current link into view, fade removed at the end
  var nav = doc.querySelector('.ygg-nav');
  if (nav) {
    var cur = nav.querySelector('a[aria-current]');
    if (cur && nav.scrollWidth > nav.clientWidth) {
      var nr = nav.getBoundingClientRect(), r = cur.getBoundingClientRect();
      nav.scrollLeft += (r.left - nr.left) - Math.max(0, (nr.width - r.width) / 2);
    }
    var endCheck = function () { nav.classList.toggle('is-end', nav.scrollLeft + nav.clientWidth >= nav.scrollWidth - 2); };
    nav.addEventListener('scroll', endCheck, { passive: true });
    endCheck();
  }

  // toast (role=status, 2 s)
  var toast = doc.getElementById('toast'), timer = 0;
  function say(msg) {
    if (!toast) return;
    toast.textContent = msg; toast.hidden = false;
    clearTimeout(timer); timer = setTimeout(function () { toast.hidden = true; }, 2000);
  }
  window.tfToast = say;

  function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text).then(function () { say('Copied.'); }, function () { say('Copy failed. Select the text and copy it manually.'); });
    }
    say('Copy failed. Select the text and copy it manually.');
    return Promise.resolve();
  }
  window.tfCopy = copyText;

  doc.addEventListener('click', function (ev) {
    var t = ev.target.closest ? ev.target.closest('[data-copy],[data-copy-text],a') : null;
    if (!t) return;
    if (t.hasAttribute('data-copy')) {
      var src = doc.getElementById(t.getAttribute('data-copy'));
      if (src) copyText('value' in src && src.tagName !== 'PRE' ? src.value : src.textContent);
      return;
    }
    if (t.hasAttribute('data-copy-text')) { copyText(t.getAttribute('data-copy-text')); return; }
    if (t.tagName === 'A') {
      if (t.closest('.ygg-nav,.ygg-subnav')) track('nav_click', { label: t.textContent.trim(), area: t.closest('.ygg-nav') ? 'header' : 'subnav' });
      else if (t.classList.contains('card')) track('card_click', { slug: (t.getAttribute('href') || '').replace(/\/$/, '').split('/').pop() });
      else if (t.closest('.aff-box')) track('aff_click', { placement: 'page', category: 'devtool', page_type: doc.body.getAttribute('data-page-type') || '' });
    }
  });

  // R-08 ad slot: mirror the unit's data-ad-status onto .ad-slot (filled -> label shown, related hidden)
  var slot = doc.querySelector('.ad-slot'), unit = slot && slot.querySelector('ins.adsbygoogle');
  if (unit && window.MutationObserver) {
    var sync = function () { var st = unit.getAttribute('data-ad-status'); if (st) slot.setAttribute('data-ad-status', st); };
    new MutationObserver(sync).observe(unit, { attributes: true, attributeFilter: ['data-ad-status'] });
    sync();
  }

  // R-08 anchor: a bottom-fixed ad (or the 100px test stub) never covers the focused control
  function anchorH() {
    var h = 0, els = doc.querySelectorAll('ins.adsbygoogle[data-anchor-status="displayed"],[data-ygg-stub="anchor"]');
    for (var i = 0; i < els.length; i++) {
      var r = els[i].getBoundingClientRect();
      if (r.height > 0 && r.bottom >= window.innerHeight - 1) h = Math.max(h, window.innerHeight - r.top);
    }
    return h;
  }
  doc.addEventListener('focusin', function (ev) {
    var el = ev.target; if (!el || !el.getBoundingClientRect || el === doc.body) return;
    var fix = function () {
      var h = anchorH(); if (!h) return;
      var r = el.getBoundingClientRect(), limit = window.innerHeight - h - 8;
      if (r.bottom > limit) window.scrollBy(0, r.bottom - limit);
    };
    fix(); (window.requestAnimationFrame || setTimeout)(fix);   // again after the browser's own focus scroll
  });

  // calc_complete: once per page, 600 ms after the last edit of a tool input
  var tool = doc.querySelector('[data-tool]');
  if (tool) {
    var done = false, t2 = 0;
    tool.addEventListener('input', function () {
      if (done) return;
      clearTimeout(t2);
      t2 = setTimeout(function () { done = true; track('calc_complete', { calc_id: tool.getAttribute('data-tool'), category: tool.getAttribute('data-section') || '' }); }, 600);
    });
  }
})();
