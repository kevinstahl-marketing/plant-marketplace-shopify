(() => {
  if (window.__marketplaceReveal) return;
  window.__marketplaceReveal = true;

  if (!('IntersectionObserver' in window)) return;

  const selector = '[data-reveal]';
  const motion = window.matchMedia(
    '(prefers-reduced-motion: reduce)'
  );

  const observed = new Set();
  const revealed = new WeakSet();
  let observer = null;

  function enabled() {
    return (
      document.body?.dataset.revealEnabled === 'true' &&
      !motion.matches
    );
  }

  function stop() {
    observer?.disconnect();
    observer = null;

    observed.clear();

    document.querySelectorAll('.is-revealing')
      .forEach(element => {
        element.classList.remove('is-revealing');
      });
  }

  function getObserver() {
    if (observer) return observer;

    observer = new IntersectionObserver(entries => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        if (revealed.has(entry.target)) continue;

        const element = entry.target;

        observer.unobserve(element);
        observed.delete(element);
        revealed.add(element);

        if (enabled() && !element.matches(':focus-within')) {
          element.classList.add('is-revealing');
        }
      }
    }, {
      threshold: 0.01,
      rootMargin: '0px 0px 24px 0px'
    });

    return observer;
  }

  function prepareGroups(scope) {
    const groupSelector =
      '[data-reveal-group], [data-reveal-children]';

    const groups = [
      ...(scope.matches?.(groupSelector) ? [scope] : []),
      ...scope.querySelectorAll(groupSelector)
    ];

    for (const group of groups) {
      const isComposition = group.hasAttribute(
        'data-reveal-children'
      );

      const style = isComposition
        ? group.dataset.revealChildren
        : group.dataset.revealGroup;

      if (style === 'none') continue;

      // Fade the rail once instead of animating cards during a swipe.
      if (!isComposition && group.matches('[data-carousel]')) {
        const track = group.querySelector('[data-carousel-track]');
        const mobile = window.matchMedia('(max-width: 749px)').matches;
        const layout = mobile ? group.dataset.mobileLayout : group.dataset.desktopLayout;

        if (track && layout === 'carousel') {
          if (!track.closest('[data-reveal]')) {
            track.dataset.reveal = 'fade';
          }

          continue;
        }
      }

      const targets = isComposition
        ? Array.from(group.children)
        : Array.from(
            group.querySelectorAll('[data-carousel-item]')
          );

      targets
        .filter(item => !item.matches('script, style, template, [hidden]'))
        .forEach((item, index) => {
          if (
            item.parentElement?.closest('[data-reveal]')
          ) return;

          item.dataset.reveal = style;
          item.style.setProperty(
            '--reveal-delay',
            `calc(min(var(--reveal-stagger, 0ms), 35ms) * ${Math.min(index, 2)})`
          );
        });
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
      if (
        element.dataset.reveal === 'none' ||
        observed.has(element) ||
        revealed.has(element)
      ) continue;

      const rect = element.getBoundingClientRect();

      // Above-the-fold content should not flash
      // or animate after the initial page render.
      if (
        !animateVisible &&
        rect.top < window.innerHeight &&
        rect.height > 0
      ) {
        revealed.add(element);
        continue;
      }

      observed.add(element);
      getObserver().observe(element);
    }
  }

  function dispose(scope) {
    for (const element of observed) {
      if (scope === element || scope.contains(element)) {
        observer?.unobserve(element);
        observed.delete(element);
      }
    }
  }

  window.MarketplaceReveal = Object.freeze({
    refresh(scope = document, options = {}) {
      initialize(scope, options);
    },
    dispose(scope) {
      dispose(scope);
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
    stop();
    initialize();
  });

  document.addEventListener(
    'shopify:section:load',
    event => initialize(event.target)
  );

  document.addEventListener(
    'shopify:section:unload',
    event => dispose(event.target)
  );

  if (document.readyState === 'loading') {
    document.addEventListener(
      'DOMContentLoaded',
      () => initialize(),
      { once: true }
    );
  } else {
    initialize();
  }
})();
