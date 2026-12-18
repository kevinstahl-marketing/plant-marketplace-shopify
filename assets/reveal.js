(() => {
  if (window.__marketplaceReveal) return;
  window.__marketplaceReveal = true;

  const selector = '[data-reveal]';
  const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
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
          const rect = element.getBoundingClientRect();

          // Animate content entering the screen, not content
          // someone is already looking at after a fast scroll.
          const entering =
            rect.top >= window.innerHeight - 120 ||
            rect.bottom <= 120 ||
            rect.left >= window.innerWidth - 80 ||
            rect.right <= 80;

          if (
            enabled() &&
            entering &&
            rect.width > 0 &&
            rect.height > 0 &&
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
      rootMargin: '0px 0px 24px 0px'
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

  const textTargets = [
    '.theme-heading',
    '.theme-text',
    '.showcase-heading__eyebrow',
    '.showcase-heading__title',
    '.showcase-heading__description',
    '.editorial-heading__eyebrow',
    '.editorial-heading__title',
    '.editorial-heading__description',
    '.collection-banner__eyebrow',
    '.collection-banner__title',
    '.collection-banner__description',
    '.product-card__title',
    '.product-card__description',
    '.botanical-collection-card__title',
    '.botanical-collection-card__subtitle',
    '.article-card__category',
    '.article-card__title',
    '.article-card__excerpt',
    '.article-publication',
    '.article-body > p',
    '.article-body > h2',
    '.article-body > h3',
    '.article-body > ul',
    '.article-body > ol',
    '.editorial-richtext > p',
    '.editorial-richtext > h2',
    '.editorial-richtext > h3',
    '.product-page__title',
    '.product-page__scientific-name',
    '.rr-product-subtitle',
    '.product-page__editorial-heading',
    '.product-page__editorial-text',
    '.product-page__description-heading',
    '.product-page__description',
    '.product-grower__name',
    '.product-grower__location',
    '.product-grower__biography',
    '.species-care__title',
    '.species-care__content',
    '.marketplace-search__intro > h1',
    '.marketplace-search__content-copy > h3',
    '.marketplace-search__content-copy > p'
  ].join(',');

  function prepareGroups(scope) {
    const targets = [
      ...(scope.matches?.(textTargets) ? [scope] : []),
      ...scope.querySelectorAll(textTargets)
    ];

    const indices = new Map();

    for (const target of targets) {
      if (!target.closest('#MainContent')) continue;

      if (target.closest(
        'dialog, [hidden], .visually-hidden, [aria-hidden="true"], .site-search'
      )) continue;

      if (target.hasAttribute('data-reveal')) continue;

      const policy = target.closest(
        '[data-reveal-group], [data-reveal-children]'
      );

      const style = policy?.dataset.revealGroup
        || policy?.dataset.revealChildren
        || 'inherit';

      if (style === 'none') continue;

      const outerOptOut = target.closest(
        '[data-reveal-group="none"], [data-reveal-children="none"]'
      );

      if (outerOptOut) continue;

      const cluster = target.closest(
        '.product-card, .article-card, .botanical-collection-card, .showcase-heading, .editorial-heading, .collection-banner__content'
      ) || policy || target.closest('.shopify-section') || target;

      const index = indices.get(cluster) || 0;

      mark(target, style, index % 4);
      indices.set(cluster, index + 1);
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
      if (element.dataset.reveal === 'none' || pending.has(element) || revealed.has(element)) continue;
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
