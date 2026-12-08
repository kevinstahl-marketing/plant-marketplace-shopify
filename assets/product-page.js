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

    let frame = 0;

    const measure = () => {
      frame = 0;
      if (!root.isConnected) return;

      const styles = getComputedStyle(document.documentElement);

      const stackHeight = parseFloat(
        styles.getPropertyValue('--marketplace-sticky-stack-height')
      ) || 0;

      const gap = parseFloat(
        styles.getPropertyValue('--space-4')
      ) * parseFloat(styles.fontSize) || 16;

      const desktop = window.matchMedia('(min-width: 750px)').matches;

      // Fit against the full header height so hiding the header
      // doesn't repeatedly enable and disable sticky positioning.
      const fits =
        galleryFrame.scrollHeight + stackHeight + gap * 2
        <= window.innerHeight;

      galleryFrame.dataset.stickyDisabled = String(!desktop || !fits);
    };

    const schedule = () => {
      if (frame) cancelAnimationFrame(frame);
      frame = requestAnimationFrame(measure);
    };

    const observer = new ResizeObserver(schedule);
    observer.observe(galleryFrame);

    window.addEventListener('resize', schedule, { passive: true });
    document.addEventListener('marketplace:sticky-measured', schedule);

    stickyInstances.set(root, () => {
      observer.disconnect();
      window.removeEventListener('resize', schedule);
      document.removeEventListener('marketplace:sticky-measured', schedule);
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
