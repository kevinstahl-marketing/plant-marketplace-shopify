(() => {
  if (window.RareRootedDiscoveryGrid) return;
  window.RareRootedDiscoveryGrid = true;

  const selector = [
    '.greenhouse-directory .layout-grid',
    '.storefront-listing__results .layout-grid',
    '.featured-products [data-carousel-track]',
    '.featured-collections [data-carousel-track]',
    '.featured-articles [data-carousel-track]'
  ].join(',');

  const tracked = new Set();
  const pending = new Set();

  let frame = 0;

  function destination(grid) {
    const root = window.Shopify?.routes?.root || '/';

    if (grid.closest('.greenhouse-directory')) {
      return {
        title: 'Shop all plants',
        eyebrow: 'THE GREENHOUSE',
        url: root + 'collections/all'
      };
    }

    if (grid.closest('.featured-articles')) {
      return {
        title: 'Visit the journal',
        eyebrow: 'KEEP READING',
        url: root + 'blogs/the-growing-journal'
      };
    }

    if (grid.closest('.featured-collections')) {
      return {
        title: 'All collections',
        eyebrow: 'DISCOVER MORE',
        url: root + 'collections'
      };
    }

    if (grid.closest('[data-related-products-url]')) {
      return {
        title: 'Keep exploring',
        eyebrow: 'MORE TO GROW',
        url: root + 'collections'
      };
    }

    if (grid.closest('.featured-products')) {
      return {
        title: 'Shop all plants',
        eyebrow: 'EXPLORE MORE',
        url: root + 'collections/all'
      };
    }

    return {
      title: 'Explore collections',
      eyebrow: 'FIND SOMETHING NEW',
      url: root + 'collections'
    };
  }

  function createCard(grid) {
    const info = destination(grid);

    const card = document.createElement('a');

    card.className = 'discovery-grid-card';
    card.dataset.discoveryFiller = '';
    card.href = info.url;

    const copy = document.createElement('div');
    copy.className = 'discovery-grid-card__copy';

    const eyebrow = document.createElement('span');
    eyebrow.className = 'discovery-grid-card__eyebrow';
    eyebrow.textContent = info.eyebrow;

    const title = document.createElement('span');
    title.className = 'discovery-grid-card__title';
    title.textContent = info.title;

    const arrow = document.createElementNS(
      'http://www.w3.org/2000/svg',
      'svg'
    );

    arrow.setAttribute('viewBox', '0 0 24 24');
    arrow.setAttribute('fill', 'none');
    arrow.setAttribute('stroke', 'currentColor');
    arrow.setAttribute('stroke-width', '1.6');
    arrow.setAttribute('stroke-linecap', 'round');
    arrow.setAttribute('stroke-linejoin', 'round');
    arrow.setAttribute('aria-hidden', 'true');

    const path = document.createElementNS(
      'http://www.w3.org/2000/svg',
      'path'
    );

    path.setAttribute('d', 'M4 12h16m-7-7 7 7-7 7');

    arrow.append(path);
    copy.append(eyebrow, title, arrow);
    card.append(copy);

    return card;
  }

  function update(grid) {
    if (!grid.isConnected) return;

    const computed = getComputedStyle(grid);
    const existing = grid.querySelector(
      ':scope > [data-discovery-filler]'
    );

    if (computed.display !== 'grid') {
      existing?.remove();
      return;
    }

    // Reset previous discovery span before measuring
    // the responsive grid's explicit columns.
    if (existing) {
      existing.style.gridColumn = 'auto';
    }

    const tracks = computed.gridTemplateColumns;

    if (!tracks || tracks === 'none') {
      existing?.remove();
      return;
    }

    const columns = tracks.trim().split(/\s+/).length;

    const items = Array.from(grid.children).filter(item =>
      !item.hasAttribute('data-discovery-filler') &&
      !item.hidden &&
      getComputedStyle(item).display !== 'none'
    );

    const remainder = items.length % columns;

    if (
      columns < 2 ||
      !items.length ||
      remainder === 0
    ) {
      existing?.remove();
      return;
    }

    const missing = columns - remainder;
    const card = existing || createCard(grid);

    const span = `span ${missing}`;

    if (card.style.gridColumn !== span) {
      card.style.gridColumn = span;
    }

    card.dataset.span = String(missing);

    if (!existing) grid.append(card);
  }

  function schedule(grid) {
    pending.add(grid);

    if (frame) return;

    frame = requestAnimationFrame(() => {
      frame = 0;
      const grids = Array.from(pending);
      pending.clear();
      grids.forEach(update);
    });
  }

  const resize = new ResizeObserver(entries => {
    entries.forEach(entry => schedule(entry.target));
  });

  function register(grid) {
    if (!tracked.has(grid)) {
      tracked.add(grid);
      resize.observe(grid);
    }

    schedule(grid);
  }

  function scan(scope) {
    if (scope.nodeType !== 1 && scope !== document) return;

    if (scope.matches?.(selector)) register(scope);

    scope.querySelectorAll(selector).forEach(register);
  }

  function start() {
    scan(document);

    const observer = new MutationObserver(records => {
      for (const record of records) {
        if (tracked.has(record.target)) {
          schedule(record.target);
        }

        record.addedNodes.forEach(node => {
          if (
            node.nodeType === 1 &&
            !node.hasAttribute('data-discovery-filler')
          ) {
            scan(node);
          }
        });
      }

      for (const grid of tracked) {
        if (!grid.isConnected) {
          resize.unobserve(grid);
          tracked.delete(grid);
          pending.delete(grid);
        }
      }
    });

    observer.observe(document.body, {
      childList: true,
      subtree: true
    });

    window.addEventListener('resize', () => {
      tracked.forEach(schedule);
    }, { passive: true });

    document.addEventListener('shopify:section:load', event => {
      scan(event.target);
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', start, {
      once: true
    });
  } else {
    start();
  }
})();
