(() => {
  if (window.MarketplaceProductInfo) return;

  window.MarketplaceProductInfo = {
    initialize(root, activateMedia, {
      rootSelector = '[data-product-page]',
      updateUrl = true
    } = {}) {
      const form = root.querySelector('[data-product-variant-id]')?.form;
      const hiddenId = root.querySelector('[data-product-variant-id]');
      const selectedVariant = root.querySelector('[data-selected-variant]');

      if (!form || !hiddenId || !selectedVariant) return;

      const lifecycle = new AbortController();
      const signal = lifecycle.signal;

      let requestController = null;
      let requestVersion = 0;
      let pending = false;
      let submitting = false;
      let canPurchase = false;

      const readVariant = element => {
        try {
          return JSON.parse(element.textContent);
        } catch {
          return null;
        }
      };

      const initialVariant = readVariant(selectedVariant);
      canPurchase = Boolean(initialVariant?.available);

      const setPurchaseState = () => {
        const button = root.querySelector('[data-product-add]');
        const checkout = root.querySelector('[data-product-dynamic-checkout]');

        if (button) button.disabled = pending || submitting || !canPurchase;

        if (checkout) {
          checkout.hidden = pending || submitting || !canPurchase;
        }

        root.querySelectorAll('[data-product-option]').forEach(group => {
          group.disabled = submitting;
        });

        const quantity = root.querySelector(
          '[data-product-quantity-region] input'
        );

        if (quantity) {
          quantity.disabled = submitting || pending || !canPurchase;
        }
      };

      const getOptionIds = () => {
        return Array.from(root.querySelectorAll('[data-product-option]'))
          .sort((a, b) => Number(a.dataset.optionPosition) -
                          Number(b.dataset.optionPosition))
          .map(group => {
            const selected = group.querySelector('input:checked') ||
              group.querySelector('select')?.selectedOptions[0];

            return selected?.dataset.optionValueId;
          });
      };

      const showError = message => {
        const error = root.querySelector('[data-product-option-error]');

        if (!error) return;

        error.textContent = message;
        error.hidden = !message;
      };

      const synchronize = async event => {
        if (
          submitting ||
          !event.target.closest('[data-product-options]')
        ) return;

        const optionIds = getOptionIds();

        if (!optionIds.length || optionIds.some(id => !id)) return;

        requestController?.abort();

        const controller = new AbortController();
        requestController = controller;

        const version = ++requestVersion;

        pending = true;
        canPurchase = false;
        hiddenId.disabled = true;
        setPurchaseState();

        root.setAttribute('aria-busy', 'true');
        showError('');

        const requestUrl = new URL(
          root.dataset.productUrl,
          window.location.origin
        );

        requestUrl.searchParams.delete('variant');
        requestUrl.searchParams.delete('option_values');
        requestUrl.searchParams.set('section_id', root.dataset.sectionId);
        requestUrl.searchParams.set('option_values', optionIds.join(','));

        const focusedControl = document.activeElement;
        const focusedId = focusedControl?.id;
        const focusedPosition = document.activeElement
          ?.closest('[data-product-option]')?.dataset.optionPosition;

        try {
          const response = await fetch(requestUrl, {
            signal: controller.signal
          });

          if (!response.ok) {
            throw new Error(`Product request failed: ${response.status}`);
          }

          const html = new DOMParser().parseFromString(
            await response.text(),
            'text/html'
          );

          if (version !== requestVersion || !root.isConnected) return;

          const incoming = html.querySelector(rootSelector);
          const incomingState = incoming?.querySelector('[data-selected-variant]');

          if (!incomingState) {
            throw new Error('Missing product state');
          }

          const variant = JSON.parse(incomingState.textContent);

          if (
            variant !== null &&
            (
              typeof variant !== 'object' ||
              !variant.id ||
              typeof variant.available !== 'boolean'
            )
          ) {
            throw new Error('Invalid product state');
          }

          const selectors = [
            '[data-product-options]',
            '[data-product-price-region]',
            '[data-product-inventory-region]',
            '[data-product-quantity-region]',
            '[data-product-buy-region]',
            '[data-product-media-region]',
            '[data-product-detail-region]'
          ];

          const regions = selectors.map(selector => ({
            selector,
            current: root.querySelector(selector),
            next: incoming.querySelector(selector)
          }));

          for (const { selector, current, next } of regions) {
            if (current && !next) {
              throw new Error(`Missing product region: ${selector}`);
            }
          }

          const restoreFocus =
            document.activeElement === focusedControl &&
            root.contains(focusedControl);

          for (const { current, next } of regions) {
            if (current && next) {
              current.replaceWith(next);
            }
          }

          selectedVariant.textContent = incomingState.textContent;

          hiddenId.value = variant?.id || '';
          hiddenId.disabled = !variant;
          hiddenId.dispatchEvent(new Event('change', { bubbles: true }));

          canPurchase = Boolean(variant?.available);

          if (variant?.featured_media?.id) {
            activateMedia?.(variant.featured_media.id);
          }

          if (updateUrl && !window.Shopify?.designMode) {
            const url = new URL(window.location.href);

            url.searchParams.delete('variant');
            url.searchParams.delete('option_values');

            if (variant?.id) {
              url.searchParams.set('variant', variant.id);
            } else {
              url.searchParams.set('option_values', optionIds.join(','));
            }

            window.history.replaceState(window.history.state, '', url);
          }

          if (restoreFocus && focusedId) {
            const target = document.getElementById(focusedId);

            if (target && root.contains(target)) {
              target.focus({ preventScroll: true });
            }
          } else if (restoreFocus && focusedPosition) {
            const group = Array.from(
              root.querySelectorAll('[data-product-option]')
            ).find(item => item.dataset.optionPosition === focusedPosition);

            group?.querySelector('select, input:checked')
              ?.focus({ preventScroll: true });
          }
        } catch (error) {
          if (error.name === 'AbortError' || version !== requestVersion) return;

          console.error('Product option update failed:', error);

          showError(
            root.querySelector('[data-product-option-error]')?.dataset.message || ''
          );
        } finally {
          if (version === requestVersion) {
            pending = false;
            root.removeAttribute('aria-busy');
            setPurchaseState();
          }
        }
      };

      root.addEventListener('change', synchronize, { signal });

      form.addEventListener('submit', event => {
        if (
          pending ||
          submitting ||
          !canPurchase ||
          !hiddenId.value ||
          hiddenId.disabled
        ) {
          event.preventDefault();
        }
      }, { signal });

      root.addEventListener('product:dispose', () => {
        requestVersion++;
        requestController?.abort();
        lifecycle.abort();
      }, { once: true });

      if (initialVariant?.featured_media?.id) {
        activateMedia?.(initialVariant.featured_media.id);
      }

      setPurchaseState();

      window.MarketplaceProductForm?.initialize(root, {
        canSubmit() {
          return !pending &&
            !submitting &&
            canPurchase &&
            Boolean(hiddenId.value) &&
            !hiddenId.disabled;
        },

        setSubmitting(value) {
          submitting = value;
          setPurchaseState();
        }
      });
    }
  };
})();
