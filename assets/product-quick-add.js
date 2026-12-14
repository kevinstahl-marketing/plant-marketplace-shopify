(() => {
  if (window.__plantMarketplaceQuickAdd) return;
  window.__plantMarketplaceQuickAdd = true;

  document.addEventListener('submit', async event => {
    const form = event.target.closest?.('[data-product-quick-add]');
    if (!form) return;

    event.preventDefault();

    const button = form.querySelector('button[type="submit"]');
    const label = form.querySelector('[data-quick-add-label]');
    const feedback = form.querySelector('[data-quick-add-feedback]');

    if (!button || !label || !feedback || button.disabled) return;

    button.disabled = true;
    button.setAttribute('aria-busy', 'true');
    label.textContent = 'Adding…';
    feedback.hidden = true;
    feedback.textContent = '';

    try {
      await window.MarketplaceCart.add(
        new FormData(form)
      );

      label.textContent = 'Added ✓';
      feedback.textContent = 'Added to your cart.';
      feedback.hidden = false;

      // Dismiss successful add feedback automatically.
      const successMessage = feedback.textContent;
      window.setTimeout(() => {
        if (
          !button.hasAttribute('aria-busy') &&
          feedback.textContent === successMessage
        ) {
          feedback.hidden = true;
          feedback.textContent = '';
          label.textContent = 'Add to cart';
        }
      }, 2500);
    } catch (error) {
      label.textContent = 'Add to cart';
      feedback.textContent = error.message || 'Something went wrong.';
      feedback.hidden = false;
    } finally {
      button.disabled = false;
      button.removeAttribute('aria-busy');
    }
  });
})();
