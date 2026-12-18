(() => {
  if (window.__marketplaceCarousel) return;
  window.__marketplaceCarousel = true;

  const instances = new WeakMap();

  document.addEventListener('dragstart', event => {
    if (event.target.closest?.('[data-carousel-track] :is(img, a)')) {
      event.preventDefault();
    }
  });
  const selector = '[data-carousel]';

  function initialize(root) {
    if (instances.has(root)) return;

    const track = root.querySelector('[data-carousel-track]');
    if (!track) return;

    const prev = root.querySelector('[data-carousel-prev]');
    const next = root.querySelector('[data-carousel-next]');
    const controls = root.querySelector('[data-carousel-controls]');

    const isCarousel = () => {
      const mobile = window.matchMedia('(max-width: 749px)').matches;
      return mobile
        ? root.dataset.mobileLayout === 'carousel'
        : root.dataset.desktopLayout === 'carousel';
    };

    const update = () => {
      const active = isCarousel();
      const max = Math.max(0, track.scrollWidth - track.clientWidth);
      const scrollable = active && max > 2;
      const left = Math.max(0, track.scrollLeft);

      if (controls && controls.hidden === scrollable) controls.hidden = !scrollable;
      const atStart = !scrollable || left <= 2;
      const atEnd = !scrollable || left >= max - 2;
      if (prev && prev.disabled !== atStart) prev.disabled = atStart;
      if (next && next.disabled !== atEnd) next.disabled = atEnd;
    };

    // Coalesce scroll and resize reads; do not repaint controls for every event.
    let frame = 0;
    const scheduleUpdate = () => {
      if (frame) return;
      frame = requestAnimationFrame(() => {
        frame = 0;
        update();
      });
    };

    const move = (direction) => {
      if (!isCarousel()) return;

      const card = track.querySelector('[data-carousel-item]');
      if (!card) return;

      const gap = parseFloat(getComputedStyle(track).columnGap) || 0;
      const distance = card.getBoundingClientRect().width + gap;

      track.scrollBy({
        left: distance * direction,
        behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches
          ? 'auto'
          : 'smooth'
      });
    };

    const onPrev = () => move(-1);
    const onNext = () => move(1);

    prev?.addEventListener('click', onPrev);
    next?.addEventListener('click', onNext);
    track.addEventListener('scroll', scheduleUpdate, { passive: true });
    window.addEventListener('resize', scheduleUpdate, { passive: true });

    const observer = new ResizeObserver(scheduleUpdate);
    observer.observe(track);

    instances.set(root, () => {
      prev?.removeEventListener('click', onPrev);
      next?.removeEventListener('click', onNext);
      track.removeEventListener('scroll', scheduleUpdate);
      window.removeEventListener('resize', scheduleUpdate);
      cancelAnimationFrame(frame);
      window.removeEventListener('pageshow', onShow);
      events.forEach(type => root.removeEventListener(type, interact));
      observer.disconnect();
      instances.delete(root);
    });

    track.scrollTo({
      left: 0,
      behavior: 'instant'
    });

    scheduleUpdate();

    // Restore the start after history navigation without interrupting an early swipe.
    let touched = false;
    const interact = () => { touched = true; };
    const events = ['pointerdown', 'wheel', 'keydown'];
    events.forEach(type => root.addEventListener(type, interact, { passive: true }));
    const onShow = event => {
      if (event.persisted) touched = false;
      requestAnimationFrame(() => {
        if (!touched && track.isConnected && isCarousel()) {
          track.scrollTo({ left: 0, behavior: 'instant' });
          update();
        }
      });
    };
    window.addEventListener('pageshow', onShow);
  }

  function initializeAll(scope = document) {
    if (scope.matches?.(selector)) initialize(scope);
    scope.querySelectorAll(selector).forEach(initialize);
  }

  function destroyAll(scope) {
    const roots = [
      ...(scope.matches?.(selector) ? [scope] : []),
      ...scope.querySelectorAll(selector)
    ];
    roots.forEach(root => instances.get(root)?.());
  }

  window.MarketplaceCarousel = {
    refresh(scope = document) {
      destroyAll(scope);
      initializeAll(scope);
    }
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => initializeAll());
  } else {
    initializeAll();
  }

  document.addEventListener('shopify:section:unload', event => {
    destroyAll(event.target);
  });

  document.addEventListener('shopify:section:load', event => {
    initializeAll(event.target);
  });
})();
