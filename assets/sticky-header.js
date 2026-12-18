/**
 * Marketplace header stack.
 *
 * CSS owns sticky positioning and transitions.
 * This controller owns measurement and scroll visibility.
 */
(() => {
  const root = document.documentElement;
  const threshold = 12;
  const compact = window.matchMedia(
    '(max-width: 749px), (pointer: coarse)'
  );

  let header;
  let navigation;
  let frame = 0;
  let headerHeight = 0;
  let stackHeight = 0;
  let lastY = getScrollY();
  let movement = 0;
  let direction = 0;
  let measurementPending = true;

  const observer = new ResizeObserver(() => schedule(true));

  function getScrollY() {
    const max = Math.max(
      0,
      root.scrollHeight - window.innerHeight
    );

    return Math.min(max, Math.max(0, window.scrollY));
  }

  function getMode() {
    return header?.querySelector('.site-header')
      ?.dataset.scrollBehavior || 'none';
  }

  function stickyHeight(element) {
    if (!element) return 0;

    const position = getComputedStyle(element).position;

    if (position !== 'sticky' && position !== 'fixed') {
      return 0;
    }

    return Math.ceil(element.getBoundingClientRect().height);
  }

  function publishVisibleHeight() {
    const hidden = root.hasAttribute('data-header-hidden');

    root.style.setProperty(
      '--marketplace-visible-sticky-height',
      `${hidden ? 0 : stackHeight}px`
    );
  }

  function measure() {
    headerHeight = stickyHeight(header);
    stackHeight = headerHeight + stickyHeight(navigation);

    root.style.setProperty(
      '--marketplace-sticky-header-height',
      `${headerHeight}px`
    );

    root.style.setProperty(
      '--marketplace-sticky-stack-height',
      `${stackHeight}px`
    );

    publishVisibleHeight();

    document.dispatchEvent(
      new Event('marketplace:sticky-measured')
    );
  }

  function setHidden(hidden) {
    if (root.hasAttribute('data-header-hidden') === hidden) return;

    root.toggleAttribute('data-header-hidden', hidden);
    publishVisibleHeight();
  }

  function interactionActive() {
    return Boolean(
      header?.querySelector(':focus-visible') ||
      navigation?.querySelector(':focus-visible') ||
      header?.querySelector('input:focus, textarea:focus') ||
      header?.querySelector('[aria-expanded="true"]') ||
      navigation?.querySelector('[data-category-panel][aria-expanded="true"]') ||
      document.querySelector('#category-mobile-drawer[open]')
    );
  }

  function update() {
    const y = getScrollY();
    const delta = y - lastY;

    lastY = y;

    if (
      getMode() !== 'reveal' ||
      y <= stackHeight ||
      interactionActive()
    ) {
      movement = 0;
      direction = 0;
      setHidden(false);
      return;
    }

    const nextDirection = Math.sign(delta);

    if (!nextDirection) return;

    if (nextDirection !== direction) {
      direction = nextDirection;
      movement = 0;
    }

    movement += Math.abs(delta);

    const travel = compact.matches
      ? (direction > 0 ? 48 : 28)
      : threshold;

    if (movement >= travel) {
      setHidden(direction > 0);
      movement = 0;
    }
  }

  function schedule(shouldMeasure = false) {
    measurementPending ||= shouldMeasure;

    if (frame) return;

    frame = requestAnimationFrame(() => {
      frame = 0;

      if (measurementPending) {
        measurementPending = false;
        measure();
      }

      update();
    });
  }

  function observe() {
    observer.disconnect();

    header = document.querySelector(
      '.shopify-section:has(> .site-header)'
    );

    navigation = document.querySelector(
      '.shopify-section:has(> category-navigation)'
    );

    [header, navigation]
      .filter(Boolean)
      .forEach(element => observer.observe(element));

    lastY = getScrollY();
    movement = 0;
    direction = 0;

    setHidden(false);
    schedule(true);
  }

  window.addEventListener(
    'scroll',
    () => schedule(),
    { passive: true }
  );

  window.addEventListener(
    'resize',
    () => schedule(true),
    { passive: true }
  );

  document.addEventListener('focusin', () => {
    if (interactionActive()) setHidden(false);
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
