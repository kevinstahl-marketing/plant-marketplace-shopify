(() => {
  if (customElements.get('ui-drawer')) return;

  class UIDrawer extends HTMLElement {
    connectedCallback() {
      this.lifecycle?.abort();
      this.lifecycle = new AbortController();

      const { signal } = this.lifecycle;

      this.dialog = this.querySelector('dialog');
      this.trigger = this.querySelector('[data-drawer-open]');
      this.inline = this.querySelector('[data-drawer-inline]');
      this.content = this.querySelector('[data-drawer-content]');
      this.body = this.querySelector('[data-drawer-body]');

      if (
        !this.dialog?.showModal ||
        !this.trigger ||
        !this.inline ||
        !this.content ||
        !this.body
      ) return;

      this.desktop = window.matchMedia(
        this.hasAttribute('data-mobile-only')
          ? '(min-width: 750px)'
          : '(min-width: 990px)'
      );

      this.trigger.addEventListener(
        'click', () => this.open(), { signal }
      );

      this.dialog.addEventListener('click', event => {
        if (event.target.closest('[data-drawer-close]')) {
          this.close();
          return;
        }

        if (event.target === this.dialog) {
          const rect = this.dialog.getBoundingClientRect();

          if (
            event.clientX < rect.left ||
            event.clientX > rect.right ||
            event.clientY < rect.top ||
            event.clientY > rect.bottom
          ) {
            this.close();
          }
        }
      }, { signal });

      this.dialog.addEventListener('cancel', event => {
        event.preventDefault();
        this.close();
      }, { signal });

      this.dialog.addEventListener('close', () => {
        if (this.dialog.open) return;

        this.dialog.removeAttribute('data-closing');
        this.restoreInline();

        if (this.returnFocus?.isConnected) {
          if (this.returnFocus.hasAttribute('aria-expanded')) {
            this.returnFocus.setAttribute('aria-expanded', 'false');
          }

          if (this.returnFocus.getClientRects().length) {
            this.returnFocus.focus({ preventScroll: true });
          }
        }

        this.returnFocus = null;
      }, { signal });

      this.desktop.addEventListener(
        'change', () => this.syncLayout(), { signal }
      );

      this.setAttribute('data-enhanced', '');
      this.syncLayout();
    }

    get isInline() {
      return this.hasAttribute('data-responsive') &&
        this.desktop.matches;
    }

    get isUnavailable() {
      return this.hasAttribute('data-mobile-only') &&
        this.desktop.matches;
    }

    syncLayout() {
      if (this.isInline || this.isUnavailable) {
        this.close({ immediate: true });
      }

      this.trigger.hidden =
        this.isInline ||
        this.isUnavailable ||
        this.hasAttribute('data-external-trigger');
      this.inline.hidden = !this.isInline;
    }

    open(trigger = document.activeElement) {
      if (
        !this.dialog?.showModal ||
        this.isInline ||
        this.isUnavailable ||
        this.dialog.open
      ) {
        return false;
      }

      this.returnFocus = trigger;
      this.body.append(this.content);
      try {
        this.dialog.showModal();
      } catch (error) {
        this.restoreInline();
        this.returnFocus = null;
        throw error;
      }

      if (trigger?.hasAttribute?.('aria-expanded')) {
        trigger.setAttribute('aria-expanded', 'true');
      }

      return true;
    }

    dismiss() {
      if (!this.dialog?.open) {
        return Promise.resolve(null);
      }

      const returnTarget = this.returnFocus;

      return new Promise(resolve => {
        this.dialog.addEventListener('close', () => {
          resolve(returnTarget);
        }, { once: true });

        this.close({ immediate: true });
      });
    }

    close({ immediate = false } = {}) {
      const dialog = this.dialog;

      if (!dialog?.open) {
        this.restoreInline();
        return;
      }

      const finish = () => {
        if (!dialog.open) return;

        dialog.close();
        dialog.removeAttribute('data-closing');

        this.restoreInline();
      };

      if (
        immediate ||
        window.matchMedia('(prefers-reduced-motion: reduce)').matches
      ) {
        finish();
        return;
      }

      if (dialog.hasAttribute('data-closing')) return;

      dialog.setAttribute('data-closing', '');

      const animation = dialog.getAnimations?.().find(
        item => item.animationName === 'drawer-exit'
      );

      if (!animation) {
        finish();
        return;
      }

      animation.finished
        .catch(() => {})
        .then(() => {
          if (dialog.hasAttribute('data-closing')) {
            finish();
          }
        });
    }

    restoreInline() {
      if (
        this.content &&
        this.inline &&
        this.content.parentElement !== this.inline
      ) {
        this.inline.append(this.content);
      }

      if (this.inline && this.desktop) {
        this.inline.hidden = !this.isInline;
      }
    }

    disconnectedCallback() {
      this.lifecycle?.abort();

      if (this.dialog?.open) this.dialog.close();

      this.dialog?.removeAttribute('data-closing');

      if (this.returnFocus?.hasAttribute?.('aria-expanded')) {
        this.returnFocus.setAttribute('aria-expanded', 'false');
      }

      this.returnFocus = null;
      this.restoreInline();
    }
  }

  customElements.define('ui-drawer', UIDrawer);
})();
