(() => {
  const root = document.documentElement;
  let frame = 0;

  const observer = new ResizeObserver(schedule);

  function stickyHeight(element) {
    if (!element) return 0;

    const style = getComputedStyle(element);

    if (
      style.position !== 'sticky' &&
      style.position !== 'fixed'
    ) {
      return 0;
    }

    return Math.ceil(element.getBoundingClientRect().height);
  }

  function measure() {
    const header = document.querySelector(
      '.shopify-section:has(> .site-header)'
    );

    const navigation = document.querySelector(
      '.shopify-section:has(> category-navigation)'
    );

    const headerHeight = stickyHeight(header);
    const navigationHeight = stickyHeight(navigation);

    root.style.setProperty(
      '--marketplace-sticky-header-height',
      `${headerHeight}px`
    );

    root.style.setProperty(
      '--marketplace-sticky-stack-height',
      `${headerHeight + navigationHeight}px`
    );
  }

  function schedule() {
    if (frame) return;

    frame = requestAnimationFrame(() => {
      frame = 0;
      measure();
    });
  }

  function observe() {
    observer.disconnect();

    document.querySelectorAll(
      '.shopify-section:has(> .site-header), ' +
      '.shopify-section:has(> category-navigation)'
    ).forEach(element => observer.observe(element));

    schedule();
  }

  window.addEventListener('resize', schedule, {
    passive: true
  });

  [
    'shopify:section:load',
    'shopify:section:unload',
    'shopify:section:reorder'
  ].forEach(event => {
    document.addEventListener(event, () => {
      requestAnimationFrame(observe);
    });
  });

  observe();
})();
