// Small enhancements only: without this file every section still reads and both popovers still work.
(() => {
  'use strict';

  const still = window.matchMedia('(prefers-reduced-motion: reduce)');

  // Animate between two states where the browser can; otherwise just apply the change.
  function swap(update) {
    if (!document.startViewTransition || still.matches) {
      update();
      return;
    }
    document.startViewTransition(update);
  }

  // Colour scheme: light-dark() follows color-scheme, so one property switches every token.
  const scheme = document.querySelector('.scheme');
  if (scheme && CSS.supports('color', 'light-dark(#000, #fff)')) {
    scheme.hidden = false;
    scheme.addEventListener('change', (event) => {
      const value = event.target.value;
      swap(() => {
        document.documentElement.style.colorScheme = value === 'auto' ? '' : value;
      });
    });
  }

  const tiles = document.getElementById('tiles');
  const rearrange = document.getElementById('rearrange');
  rearrange.hidden = false;
  rearrange.addEventListener('click', () => {
    swap(() => {
      const rows = tiles.classList.toggle('rows');
      rearrange.textContent = rows ? 'Show as a grid' : 'Show as rows';
    });
  });

  const box = document.getElementById('box');
  const width = document.getElementById('box-width');
  width.parentElement.hidden = false;
  width.addEventListener('input', () => {
    box.style.width = `${width.value}%`;
  });

  // A link in the contents menu should close it.
  const contents = document.getElementById('contents');
  contents.addEventListener('click', (event) => {
    if (event.target.closest('a') && contents.matches(':popover-open')) {
      contents.hidePopover();
    }
  });
})();
