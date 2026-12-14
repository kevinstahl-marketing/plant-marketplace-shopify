(() => {
  const dialog = document.querySelector('[data-quick-view-dialog]');

  if (!dialog?.showModal || !window.MarketplaceProductInfo) return;

  const content = dialog.querySelector('[data-quick-view-content]');
  const status = dialog.querySelector('[data-quick-view-status]');
  const message = dialog.querySelector('[data-quick-view-message]');
  const fallback = dialog.querySelector('[data-quick-view-fallback]');
  const body = dialog.querySelector('[data-quick-view-body]');

  let request = null;
  let trigger = null;

  function disposeProduct() {
    content.querySelector('[data-product-quick-view]')
      ?.dispatchEvent(new Event('product:dispose'));

    content.replaceChildren();
  }

  async function open(link) {
    request?.abort();
    disposeProduct();

    const controller = new AbortController();
    request = controller;
    trigger = link;

    const sourceDrawer = link.closest('ui-drawer');

    if (sourceDrawer?.dialog?.open && sourceDrawer.dismiss) {
      const returnTarget = await sourceDrawer.dismiss();

      if (request !== controller) return;

      trigger = returnTarget || link;
    }

    fallback.href = link.href;
    fallback.hidden = true;

    status.hidden = false;
    message.textContent = message.dataset.loadingMessage;

    dialog.setAttribute('aria-busy', 'true');

    if (!dialog.open) dialog.showModal();

    body.scrollTop = 0;

    const url = new URL(link.href, window.location.origin);

    url.searchParams.set('section_id', 'product-quick-view');

    try {
      const response = await fetch(url, {
        signal: controller.signal
      });

      if (!response.ok) {
        throw new Error(`Quick view failed: ${response.status}`);
      }

      const html = new DOMParser().parseFromString(
        await response.text(),
        'text/html'
      );

      if (request !== controller || !dialog.open) return;

      const product = html.querySelector('[data-product-quick-view]');

      if (!product) throw new Error('Missing quick view product');

      content.replaceChildren(product);

      window.MarketplaceProductInfo.initialize(
        product,
        null,
        {
          rootSelector: '[data-product-quick-view]',
          updateUrl: false
        }
      );

      status.hidden = true;
      body.scrollTop = 0;
    } catch (error) {
      if (
        error.name === 'AbortError' ||
        request !== controller
      ) return;

      disposeProduct();

      message.textContent = message.dataset.errorMessage;
      fallback.hidden = false;
      status.hidden = false;

      console.error(error);
    } finally {
      if (request === controller) {
        dialog.removeAttribute('aria-busy');
      }
    }
  }

  document.addEventListener('click', event => {
    const link = event.target.closest?.('[data-quick-view-open]');

    if (!link || event.defaultPrevented) return;

    // Preserve opening in a new tab and other native link behavior.
    if (
      event.button !== 0 ||
      event.metaKey ||
      event.ctrlKey ||
      event.shiftKey ||
      event.altKey
    ) return;

    event.preventDefault();
    open(link);
  });

  dialog.addEventListener('click', event => {
    if (event.target.closest('[data-quick-view-close]')) {
      dialog.close();
      return;
    }

    if (event.target !== dialog) return;

    const rect = dialog.getBoundingClientRect();

    if (
      event.clientX < rect.left ||
      event.clientX > rect.right ||
      event.clientY < rect.top ||
      event.clientY > rect.bottom
    ) {
      dialog.close();
    }
  });

  window.MarketplaceQuickView = Object.freeze({
    get isOpen() {
      return dialog.open;
    },

    dismiss() {
      if (!dialog.open) {
        return Promise.resolve(null);
      }

      const returnTarget = trigger;

      return new Promise(resolve => {
        dialog.addEventListener('close', () => {
          resolve(returnTarget);
        }, { once: true });

        dialog.close();
      });
    }
  });

  dialog.addEventListener('close', () => {
    if (dialog.open) return;

    request?.abort();
    request = null;

    disposeProduct();

    dialog.removeAttribute('aria-busy');

    if (trigger?.isConnected) {
      trigger.focus({ preventScroll: true });
    }

    trigger = null;
  });
})();
