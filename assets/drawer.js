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

      this.desktop = window.matchMedia('(min-width: 990px)');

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

      this.dialog.addEventListener('close', () => {
        if (!this.dialog.open) this.restoreInline();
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

    syncLayout() {
      if (this.isInline) this.close();

      this.trigger.hidden = this.isInline;
      this.inline.hidden = !this.isInline;
    }

    open() {
      if (this.isInline || this.dialog.open) return;

      this.body.append(this.content);
      this.dialog.showModal();
    }

    close() {
      if (this.dialog?.open) this.dialog.close();

      this.restoreInline();
    }

    restoreInline() {
      if (this.content && this.inline) {
        this.inline.append(this.content);
      }

      if (this.inline && this.desktop) {
        this.inline.hidden = !this.isInline;
      }
    }

    disconnectedCallback() {
      if (this.dialog?.open) this.dialog.close();

      this.restoreInline();
      this.lifecycle?.abort();
    }
  }

  customElements.define('ui-drawer', UIDrawer);
})();
