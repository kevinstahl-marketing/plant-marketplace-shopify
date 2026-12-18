(() => {
  if (window.__marketplaceReveal) return;
  window.__marketplaceReveal = true;

  const selector = '[data-reveal]';
  const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
  const compact = window.matchMedia(
    '(max-width: 749px), (pointer: coarse)'
  );
  const observed = new Set();
  const revealed = new WeakSet();
  const entrances = new WeakMap();
  const pending = new WeakSet();
  let observer = null;

  function enabled() {
    return document.body?.dataset.revealEnabled === 'true' && !motion.matches;
  }

  function getObserver() {
    if (observer || !('IntersectionObserver' in window)) return observer;
    observer = new IntersectionObserver(entries => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        const element = entry.target;
        observer.unobserve(element);
        observed.delete(element);

        if (pending.has(element)) {
          pending.delete(element);
          revealed.add(element);
          // Never reset text that has already entered the screen.
          // Fast scrolling should simply bypass the animation.
          const rect = element.getBoundingClientRect();

          if (
            enabled() &&
            isEligible(element) &&
            rect.height > 0 &&
            rect.top > window.innerHeight + 8 &&
            !element.matches(':focus-within')
          ) {
            element.classList.add('is-revealing');
          }
        }

        const enter = entrances.get(element);
        entrances.delete(element);
        if (enter && element.isConnected) enter();
      }
    }, {
      // Begin just before entering the viewport, avoiding a visible reset.
      threshold: 0.01,
      rootMargin: '0px 0px 160px 0px'
    });
    return observer;
  }

  function observe(element) {
    const io = getObserver();
    if (!io) {
      const enter = entrances.get(element);
      entrances.delete(element);
      if (enter) enter();
      return;
    }
    if (observed.has(element)) return;
    observed.add(element);
    io.observe(element);
  }

  function mark(element, style, index) {
    if (!element || element.matches('script, style, template, [hidden]')) return;
    if (element.closest('[data-reveal="none"]')) return;
    if (element.parentElement?.closest(selector)) return;
    element.dataset.reveal = style;
    element.style.setProperty('--reveal-delay',
      `calc(var(--reveal-stagger, 90ms) * ${Math.min(index, 3)})`);
  }

  // Editorial headings only. Shopping information is never
  // hidden, staggered or animated during normal browsing.
  const textTargets = [
    '.theme-heading',
    '.showcase-heading__title',
    '.editorial-heading__title',
    '.product-page__editorial-heading',
    '.product-page__description-heading',
    '.species-care__title'
  ].join(',');

  const excluded = [
    'dialog',
    '[hidden]',
    '[aria-hidden="true"]',
    '.visually-hidden',
    '.site-search',
    '.product-card',
    '.article-card',
    '.botanical-collection-card',
    '[data-carousel-item]',
    '.product-purchase__form',
    '.product-page__gallery'
  ].join(',');

  function isEligible(element) {
    return Boolean(
      element.closest('#MainContent') &&
      element.matches(textTargets) &&
      !element.closest(excluded) &&
      !element.closest(
        '[data-reveal="none"], ' +
        '[data-reveal-group="none"], ' +
        '[data-reveal-children="none"]'
      )
    );
  }

  function prepareGroups(scope) {
    const targets = [
      ...(scope.matches?.(textTargets) ? [scope] : []),
      ...scope.querySelectorAll(textTargets)
    ];

    for (const target of targets) {
      if (!isEligible(target)) continue;
      if (target.hasAttribute('data-reveal')) continue;

      const section = target.closest('.shopify-section');

      // One heading per section on touch devices.
      if (
        compact.matches &&
        section?.querySelector('[data-reveal]:not([data-reveal="none"])')
      ) continue;

      const policy = target.closest(
        '[data-reveal-group], [data-reveal-children]'
      );

      const style = policy?.dataset.revealGroup
        || policy?.dataset.revealChildren
        || 'inherit';

      mark(target, style, 0);
    }
  }

  function initialize(scope = document, { animateVisible = false } = {}) {
    if (!enabled()) return;
    prepareGroups(scope);

    const elements = [
      ...(scope.matches?.(selector) ? [scope] : []),
      ...scope.querySelectorAll(selector)
    ];

    for (const element of elements) {
      if (!isEligible(element) || pending.has(element) || revealed.has(element)) continue;
      const rect = element.getBoundingClientRect();
      const alreadyVisible =
        rect.height > 0 &&
        rect.width > 0 &&
        rect.top < window.innerHeight &&
        rect.bottom > 0 &&
        rect.left < window.innerWidth &&
        rect.right > 0;

      if (!animateVisible && alreadyVisible) {
        revealed.add(element);
        continue;
      }
      if (!getObserver()) continue;
      pending.add(element);
      observe(element);
    }
  }

  function dispose(scope) {
    for (const element of observed) {
      if (scope === element || scope.contains(element)) {
        observer?.unobserve(element);
        observed.delete(element);
        pending.delete(element);
        entrances.delete(element);
      }
    }
  }

  window.MarketplaceReveal = Object.freeze({
    refresh: initialize,
    dispose,
    // Botanical accents and reveal targets share one entrance clock.
    onEntrance(element, callback) {
      entrances.set(element, callback);
      observe(element);
    }
  });

  function finishReveal(event) {
    if (event.animationName.startsWith('botanical-')) {
      event.target.classList.remove('is-revealing');
    }
  }

  document.addEventListener('animationend', finishReveal);
  document.addEventListener('animationcancel', finishReveal);
  motion.addEventListener('change', () => {
    document.querySelectorAll('.is-revealing').forEach(element => element.classList.remove('is-revealing'));
    initialize();
  });
  document.addEventListener('shopify:section:load', event => initialize(event.target));
  document.addEventListener('shopify:section:unload', event => dispose(event.target));

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => initialize(), { once: true });
  } else {
    initialize();
  }
})();
