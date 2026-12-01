(() => {
  if (window.__marketplaceCartIndicator) return;
  window.__marketplaceCartIndicator = true;

  function render(cart) {
    if (!cart) return;

    const count = cart.item_count;

    document.querySelectorAll('[data-cart-link]').forEach(link => {
      const template = link.dataset.cartLabel || 'Cart: [count]';

      link.setAttribute(
        'aria-label',
        template.replace('[count]', String(count))
      );

      let badge = link.querySelector('[data-cart-count]');

      if (count > 0) {
        if (!badge) {
          badge = document.createElement('span');
          badge.className = 'header__cart-count';
          badge.dataset.cartCount = '';
          link.appendChild(badge);
        }

        badge.textContent = count;
      } else {
        badge?.remove();
      }
    });
  }

  document.addEventListener('cart:updated', event => {
    render(event.detail.cart);
  });
})();
