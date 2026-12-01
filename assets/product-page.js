(() => {
  if (window.__marketplaceProductPage) return;
  window.__marketplaceProductPage = true;

  const instances = new WeakSet();

  function initialize(root) {
    if (instances.has(root)) return;
    instances.add(root);

    const gallery = window.MarketplaceProductGallery.initialize(root);

    window.MarketplaceProductInfo.initialize(
      root,
      gallery.activateMedia
    );
  }


  // Product gallery sticks only when it fits comfortably in the viewport.
  const stickyInstances = new WeakMap();

  function initializeStickyInformation(root) {
    if (stickyInstances.has(root)) return;

    const galleryFrame = root.querySelector(
      '.product-page__gallery-frame--sticky'
    );
    if (!galleryFrame) return;

    const header = document.querySelector(
      '.shopify-section:has(> .site-header[data-sticky="true"])'
    );
    const categoryNavigation = document.querySelector(
      '.shopify-section:has(> category-navigation)'
    );
    const margin = 16;
    let frame = 0;

    const measure = () => {
      frame = 0;
      if (!root.isConnected) return;

      let headerBottom = 0;

      if (header) {
        const style = getComputedStyle(header);

        if (style.position === 'sticky' ||
            style.position === 'fixed') {
          const bounds = header.getBoundingClientRect();

          // Only reserve space for a header occupying the top viewport edge.
          if (bounds.top <= margin && bounds.bottom > 0) {
            headerBottom = bounds.bottom;
          }
        }
      }

      let navigationBottom = 0;

      if (categoryNavigation) {
        const style = getComputedStyle(categoryNavigation);

        if (style.position === 'sticky' ||
            style.position === 'fixed') {
          const bounds = categoryNavigation.getBoundingClientRect();

          // Reserve space only while navigation occupies the top stack.
          if (bounds.top <= headerBottom + margin &&
              bounds.bottom > headerBottom) {
            navigationBottom = bounds.bottom;
          }
        }
      }

      const occupiedBottom = Math.max(headerBottom, navigationBottom);
      const offset = Math.max(margin, occupiedBottom + margin);

      root.style.setProperty(
        '--product-sticky-top',
        `${Math.ceil(offset)}px`
      );

      const desktop = window.matchMedia('(min-width: 750px)').matches;
      const fits = galleryFrame.scrollHeight + offset + margin <= window.innerHeight;

      galleryFrame.dataset.stickyDisabled = String(!desktop || !fits);
    };

    const schedule = () => {
      if (frame) cancelAnimationFrame(frame);
      frame = requestAnimationFrame(measure);
    };

    const observer = new ResizeObserver(schedule);
    observer.observe(galleryFrame);
    if (header) observer.observe(header);
    if (categoryNavigation) observer.observe(categoryNavigation);

    window.addEventListener('resize', schedule, { passive: true });
    window.addEventListener('scroll', schedule, { passive: true });

    stickyInstances.set(root, () => {
      observer.disconnect();
      window.removeEventListener('resize', schedule);
      window.removeEventListener('scroll', schedule);
      if (frame) cancelAnimationFrame(frame);
      stickyInstances.delete(root);
    });

    schedule();
  }

  function initializeAll(scope = document) {
    if (scope.matches?.('[data-product-page]')) initialize(scope);
    scope.querySelectorAll('[data-product-page]').forEach(initialize);

    if (scope.matches?.('[data-product-page]')) {
      initializeStickyInformation(scope);
    }

    scope.querySelectorAll('[data-product-page]').forEach(
      initializeStickyInformation
    );
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => initializeAll());
  } else {
    initializeAll();
  }

  document.addEventListener('shopify:section:load', event => {
    initializeAll(event.target);
  });

  document.addEventListener('shopify:section:unload', event => {
    const scope = event.target;
    const roots = [
      ...(scope.matches?.('[data-product-page]') ? [scope] : []),
      ...scope.querySelectorAll('[data-product-page]')
    ];

    roots.forEach(root => {
      root.dispatchEvent(new Event('product:dispose'));
      stickyInstances.get(root)?.();
      instances.delete(root);
    });
  });
})();
