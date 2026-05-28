/* ============================================================
   md2pre — Presentation Navigation
   ============================================================ */
(function () {
  'use strict';

  var frame = document.getElementById('slide-frame');
  var counter = document.getElementById('slide-counter');
  var slides = window.__slides || [];
  var current = 0;
  var currentTheme = 'light';

  /* --- Build slide URL with theme param --- */
  function slideUrl(index) {
    return slides[index] + '?theme=' + currentTheme;
  }

  /* --- Navigate to slide index --- */
  function goTo(index) {
    if (index < 0 || index >= slides.length) return;
    current = index;
    frame.src = slideUrl(current);
    counter.textContent = (current + 1) + ' / ' + slides.length;
    history.replaceState(null, '', '#slide-' + String(current).padStart(3, '0'));
    frame.addEventListener('load', function focusBack() {
      window.focus();
      frame.removeEventListener('load', focusBack);
    });
  }

  /* --- Keyboard --- */
  document.addEventListener('keydown', function (e) {
    if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') return;

    switch (e.key) {
      case 'ArrowRight':
      case 'ArrowDown':
      case ' ':
      case 'PageDown':
        e.preventDefault();
        goTo(current + 1);
        break;
      case 'ArrowLeft':
      case 'ArrowUp':
      case 'PageUp':
        e.preventDefault();
        goTo(current - 1);
        break;
      case 'Home':
        e.preventDefault();
        goTo(0);
        break;
      case 'End':
        e.preventDefault();
        goTo(slides.length - 1);
        break;
      case 'f':
      case 'F':
        if (!e.ctrlKey && !e.metaKey) {
          e.preventDefault();
          toggleFullscreen();
        }
        break;
      case 'Escape':
        if (document.fullscreenElement) {
          document.exitFullscreen();
        }
        break;
    }
  });

  /* --- Keep keyboard focus on parent window --- */
  window.addEventListener('blur', function () {
    if (document.activeElement === frame) {
      setTimeout(function () { window.focus(); }, 0);
    }
  });

  /* --- Edge click zones --- */
  var prevZone = document.getElementById('nav-prev');
  var nextZone = document.getElementById('nav-next');
  if (prevZone) prevZone.addEventListener('click', function (e) {
    e.stopPropagation();
    goTo(current - 1);
  });
  if (nextZone) nextZone.addEventListener('click', function (e) {
    e.stopPropagation();
    goTo(current + 1);
  });

  /* --- Hash routing --- */
  function readHash() {
    var m = location.hash.match(/slide-(\d+)/);
    if (m) {
      var idx = parseInt(m[1], 10);
      if (idx >= 0 && idx < slides.length) {
        goTo(idx);
        return;
      }
    }
    goTo(0);
  }

  window.addEventListener('hashchange', readHash);

  /* --- Fullscreen --- */
  function toggleFullscreen() {
    if (document.fullscreenElement) {
      document.exitFullscreen();
    } else {
      document.documentElement.requestFullscreen();
    }
  }

  var fsBtn = document.getElementById('fs-toggle');
  if (fsBtn) {
    fsBtn.addEventListener('click', function (e) {
      e.stopPropagation();
      toggleFullscreen();
    });
  }

  /* --- Theme toggle --- */
  var themeBtn = document.getElementById('theme-toggle');
  if (themeBtn) {
    themeBtn.addEventListener('click', function (e) {
      e.stopPropagation();
      currentTheme = currentTheme === 'dark' ? 'light' : 'dark';
      document.documentElement.setAttribute('data-theme', currentTheme);
      localStorage.setItem('md2pre-theme', currentTheme);
      // reload current slide with new theme
      frame.src = slideUrl(current);
    });
  }

  /* --- Restore saved theme --- */
  var saved = localStorage.getItem('md2pre-theme');
  if (saved) {
    currentTheme = saved;
    document.documentElement.setAttribute('data-theme', saved);
  }

  /* --- Init --- */
  readHash();
})();
