/*
 * Cart drawer lifecycle and external triggers.
 * Shared cart interactions belong to cart-controller.js.
 * API operations belong to cart-service.js.
 */

(() => {
  if (window.__marketplaceCartDrawer) return;
  window.__marketplaceCartDrawer = true;

  const root = document.querySelector('[data-cart-drawer]');
  const drawer = root?.closest('ui-drawer');

  if (
    !root ||
    !drawer ||
    !drawer.hasAttribute('data-enhanced') ||
    typeof drawer.open !== 'function' ||
    !window.MarketplaceCartController ||
    !window.MarketplaceCart
  ) return;

  window.MarketplaceCartController.initialize(root);

  function open(trigger, { refresh = true } = {}) {
    if (drawer.dialog.open) return true;

    try {
      if (!drawer.open(trigger)) return false;
    } catch (error) {
      console.error('Unable to open cart drawer:', error);
      drawer.restoreInline();
      return false;
    }

    if (refresh) {
      window.MarketplaceCart.get().catch(error => {
        console.error('Cart drawer refresh failed:', error);
        window.location.assign(root.dataset.cartUrl);
      });
    }

    return true;
  }

  document.addEventListener('cart:added', async event => {
    if (root.dataset.cartAutoOpen !== 'true') return;
    if (drawer.dialog.open) return;

    let trigger = document.activeElement;

    if (window.MarketplaceQuickView?.isOpen) {
      trigger = await window.MarketplaceQuickView.dismiss();
    }

    const navigationDialog = document.getElementById(
      'category-mobile-drawer'
    );

    const navigationDrawer = navigationDialog?.closest('ui-drawer');

    if (navigationDialog?.open && navigationDrawer?.dismiss) {
      trigger = await navigationDrawer.dismiss() || trigger;
    }

    if (drawer.dialog.open) return;

    // The add operation already refreshed the cart when possible.
    // Only request another refresh if reconciliation failed.
    const opened = open(
      trigger || document.querySelector('[data-cart-link]'),
      {
        refresh: !event.detail?.cart
      }
    );

    if (!opened) {
      console.warn('Product added, but cart drawer did not open.');
    }
  });

  document.addEventListener('click', event => {
    const link = event.target.closest?.('[data-cart-link]');

    if (!link || event.defaultPrevented) return;

    if (
      event.button !== 0 ||
      event.metaKey ||
      event.ctrlKey ||
      event.shiftKey ||
      event.altKey
    ) return;

    if (open(link)) {
      event.preventDefault();
    }
  });
})();
