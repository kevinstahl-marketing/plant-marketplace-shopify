(() => {
  if (window.MarketplaceProductForm) return;

  window.MarketplaceProductForm = {
    initialize(root, state) {
      const form = root.querySelector('[data-product-variant-id]')?.form;

      if (!form || !window.MarketplaceCart) return;

      const lifecycle = new AbortController();
      const signal = lifecycle.signal;

      let submitting = false;

      const showFeedback = (message, error = false) => {
        const feedback = root.querySelector('[data-product-feedback]');

        if (!feedback) return;

        feedback.textContent = message;
        feedback.dataset.status = error ? 'error' : 'success';
        feedback.hidden = !message;
      };

      const onSubmit = async event => {
        if (event.defaultPrevented) return;

        const button = root.querySelector('[data-product-add]');

        if (!button || event.submitter !== button) return;

        event.preventDefault();

        if (submitting || !state.canSubmit()) return;
        if (!form.reportValidity()) return;

        const data = new FormData(form);

        if (!data.get('id')) return;

        const label = button.querySelector('[data-product-add-label]');
        const originalLabel = label?.textContent.trim();

        submitting = true;
        state.setSubmitting(true);

        button.setAttribute('aria-busy', 'true');
        showFeedback('');

        if (label) {
          label.textContent = button.dataset.loadingLabel;
        }

        try {
          await window.MarketplaceCart.add(data);

          if (signal.aborted) return;

          showFeedback(button.dataset.successMessage);
        } catch (error) {
          if (signal.aborted) return;

          showFeedback(
            error.message || button.dataset.errorMessage,
            true
          );
        } finally {
          submitting = false;

          if (!signal.aborted) {
            if (label) label.textContent = originalLabel;

            button.removeAttribute('aria-busy');

            state.setSubmitting(false);
          }
        }
      };

      form.addEventListener('submit', onSubmit, { signal });

      root.addEventListener('change', event => {
        if (event.target.closest('[data-product-options]')) {
          showFeedback('');
        }
      }, { signal });

      root.addEventListener('product:dispose', () => {
        lifecycle.abort();
      }, { once: true });
    }
  };
})();
