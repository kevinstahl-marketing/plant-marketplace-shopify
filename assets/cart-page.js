/*
 * Cart page lifecycle.
 * Shared behavior belongs to cart-controller.js.
 */

(() => {
  if (window.__marketplaceCartPage) return;
  window.__marketplaceCartPage = true;

  function initialize(container = document) {
    container.querySelectorAll('[data-cart-page]')
      .forEach(root => {
        window.MarketplaceCartController?.initialize(root);
      });
  }

  initialize();

  document.addEventListener('shopify:section:load', event => {
    initialize(event.target);
  });

  document.addEventListener('shopify:section:unload', event => {
    event.target.querySelectorAll('[data-cart-page]')
      .forEach(root => {
        window.MarketplaceCartController?.dispose(root);
      });
  });
})();
