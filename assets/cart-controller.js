/*
 * Shared cart interaction controller.
 *
 * MarketplaceCart owns API operations.
 * Shopify sections own rendered cart state.
 * This controller owns interaction and rendering lifecycle.
 */

(() => {
  if (window.MarketplaceCartController) return;

  class CartController {
    constructor(root) {
      this.root = root;
      this.busy = false;
      this.stale = false;
      this.needsRefresh = false;

      this.lifecycle = new AbortController();

      const options = {
        signal: this.lifecycle.signal
      };

      root.addEventListener(
        'change',
        event => this.onChange(event),
        options
      );

      root.addEventListener(
        'click',
        event => this.onClick(event),
        options
      );

      root.addEventListener(
        'submit',
        event => this.onSubmit(event),
        options
      );

      document.addEventListener(
        'cart:updated',
        () => this.onCartUpdated(),
        options
      );
    }

    get content() {
      return this.root.querySelector('[data-cart-content]');
    }

    get form() {
      return this.root.querySelector('[data-cart-form]');
    }

    showError(message, reload = false) {
      const feedback = this.root.querySelector(
        '[data-cart-feedback]'
      );

      const text = this.root.querySelector(
        '[data-cart-message]'
      );

      const link = this.root.querySelector(
        '[data-cart-reload]'
      );

      if (!feedback || !text) return;

      text.textContent = message || '';
      feedback.hidden = !message;

      if (link) link.hidden = !reload;
    }

    setBusy(value) {
      this.busy = value;

      if (value) {
        this.root.setAttribute('aria-busy', 'true');
      } else {
        this.root.removeAttribute('aria-busy');
      }

      if (this.content) {
        this.content.inert = value || this.stale;
      }
    }

    onChange(event) {
      const input = event.target;

      if (!input.matches('input[name="updates[]"]')) {
        return;
      }

      if (this.busy || this.stale) return;

      const line = input.closest('[data-cart-line]');

      if (!line || !input.reportValidity()) return;

      const quantity = input.valueAsNumber;

      if (!Number.isInteger(quantity) || quantity < 0) {
        return;
      }

      this.change(line.dataset.lineKey, quantity);
    }

    onClick(event) {
      const remove = event.target.closest('[data-cart-remove]');

      if (!remove) return;

      if (
        event.button !== 0 ||
        event.metaKey ||
        event.ctrlKey ||
        event.shiftKey ||
        event.altKey
      ) return;

      const line = remove.closest('[data-cart-line]');

      if (!line) return;

      event.preventDefault();

      if (this.busy || this.stale) return;

      this.change(line.dataset.lineKey, 0);
    }

    onSubmit(event) {
      if (!event.target.matches('[data-cart-form]')) {
        return;
      }

      // Preserve native form submission and checkout.
      // Never submit an outdated cart while refreshing.

      if (this.busy || this.stale) {
        event.preventDefault();
      }
    }

    onCartUpdated() {
      this.needsRefresh = true;

      if (!this.busy) {
        this.stale = false;
        this.synchronize();
      }
    }

    async render() {
      const url = new URL(
        this.root.dataset.cartUrl,
        window.location.origin
      );

      url.searchParams.set(
        'section_id',
        this.root.dataset.sectionId
      );

      const response = await fetch(url, {
        cache: 'no-store',
        signal: this.lifecycle.signal
      });

      if (!response.ok) {
        throw new Error(`Cart render failed: ${response.status}`);
      }

      const html = new DOMParser().parseFromString(
        await response.text(),
        'text/html'
      );

      const incoming = html.querySelector('[data-cart-content]');

      if (!incoming || !this.content) {
        throw new Error('Missing cart content');
      }

      // Preserve unsaved customer notes.
      const note = this.form?.querySelector('[name="note"]');

      const incomingNote = incoming.querySelector('[name="note"]');

      if (note && incomingNote) {
        incomingNote.value = note.value;
      }

      this.content.replaceChildren(...incoming.childNodes);
    }

    async renderLatest() {
      do {
        this.needsRefresh = false;
        await this.render();
      } while (this.needsRefresh);
    }

    getFocusState() {
      const active = document.activeElement;

      if (!active || !this.root.contains(active)) {
        return null;
      }

      const line = active.closest('[data-cart-line]');

      return {
        id: line ? null : active.id,
        lineKey: line?.dataset.lineKey,
        increase: active.hasAttribute('data-quantity-increase'),
        decrease: active.hasAttribute('data-quantity-decrease'),
        remove: active.hasAttribute('data-cart-remove'),
        index: line
          ? Array.from(
              this.root.querySelectorAll('[data-cart-line]')
            ).indexOf(line)
          : -1
      };
    }

    restoreFocus(state) {
      if (!state) return;

      // Do not steal focus from another active component.
      if (
        document.activeElement !== document.body &&
        !this.root.contains(document.activeElement)
      ) return;

      if (this.stale) {
        this.root.querySelector('[data-cart-reload]')
          ?.focus({ preventScroll: true });
        return;
      }

      const lines = Array.from(
        this.root.querySelectorAll('[data-cart-line]')
      );

      const line = lines.find(
        item => item.dataset.lineKey === state.lineKey
      );

      if (line) {
        const selector = state.increase
          ? '[data-quantity-increase]:not(:disabled)'
          : state.decrease
            ? '[data-quantity-decrease]:not(:disabled)'
            : state.remove
              ? '[data-cart-remove]'
              : 'input[name="updates[]"]';

        const target =
          line.querySelector(selector) ||
          line.querySelector('input[name="updates[]"]');

        target?.focus({ preventScroll: true });

        return;
      }

      if (state.id) {
        const target = document.getElementById(state.id);

        if (target && this.root.contains(target)) {
          target.focus({ preventScroll: true });
          return;
        }
      }

      // If a removed item no longer exists, focus a nearby
      // item or an appropriate remaining action.
      const nearby = lines[Math.min(state.index, lines.length - 1)];

      const target =
        nearby?.querySelector('[data-cart-remove]') ||
        this.content?.querySelector('a, button');

      target?.focus({ preventScroll: true });
    }

    async change(lineKey, quantity) {
      if (!lineKey || this.busy || this.stale) return;

      const focus = this.getFocusState();

      this.setBusy(true);
      this.showError('');

      try {
        let updateError = '';

        try {
          const result = await window.MarketplaceCart.change(
            lineKey,
            quantity
          );

          if (!result.cart) {
            await window.MarketplaceCart.get();
          }
        } catch (error) {
          updateError =
            error.message ||
            this.root.dataset.cartUpdateError;

          // A failed request may still have changed cart state.
          await window.MarketplaceCart.get();
        }

        await this.renderLatest();

        if (updateError) {
          this.showError(updateError);
        }
      } catch (error) {
        if (this.lifecycle.signal.aborted) return;

        this.stale = true;

        this.showError(
          this.root.dataset.cartRefreshError,
          true
        );

        console.error('Cart synchronization failed:', error);
      } finally {
        this.setBusy(false);

        if (!this.lifecycle.signal.aborted) {
          this.restoreFocus(focus);
        }
      }
    }

    async synchronize() {
      if (this.busy || this.stale) return;

      const focus = this.getFocusState();

      this.setBusy(true);

      try {
        await this.renderLatest();
        this.showError('');
      } catch (error) {
        if (this.lifecycle.signal.aborted) return;

        this.stale = true;

        this.showError(
          this.root.dataset.cartRefreshError,
          true
        );

        console.error('Cart rendering failed:', error);
      } finally {
        this.setBusy(false);

        if (!this.lifecycle.signal.aborted) {
          this.restoreFocus(focus);
        }
      }
    }

    destroy() {
      this.lifecycle.abort();
    }
  }

  const instances = new WeakMap();

  window.MarketplaceCartController = Object.freeze({
    initialize(root) {
      if (!window.MarketplaceCart || !root) return;

      if (instances.has(root)) return;

      instances.set(root, new CartController(root));
    },

    dispose(root) {
      instances.get(root)?.destroy();
      instances.delete(root);
    }
  });
})();
