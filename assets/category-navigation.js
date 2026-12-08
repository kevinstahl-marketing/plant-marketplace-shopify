/**
 * Botanical category navigation.
 * Liquid owns the menu, CSS owns appearance, JS owns behavior.
 */
if (!customElements.get('category-navigation')) {
  customElements.define('category-navigation', class extends HTMLElement {
    connectedCallback() {
      this.lifecycle?.abort();
      this.lifecycle = new AbortController();

      const { signal } = this.lifecycle;

      this.drawer = this.querySelector('ui-drawer');
      this.items = [...this.querySelectorAll('.category-navigation__item')];

      document.addEventListener('click', event => {
        const trigger = event.target.closest('[data-category-open]');

        if (!trigger || !this.drawer?.open) return;

        if (this.drawer.dialog?.open) return;

        this.closeDesktopMenus();
        this.showView('root', false);

        if (this.drawer.open(trigger)) {
          event.preventDefault();
        }
      }, { signal });

      this.addEventListener('click', event => {
        const desktop = event.target.closest('[data-desktop-next]');

        if (desktop) {
          const panel = desktop.closest('.category-navigation__panel');

          if (panel) {
            this.showDesktopView(panel, desktop.dataset.desktopNext);
          }
          return;
        }

        const next = event.target.closest('[data-nav-next]');
        const back = event.target.closest('[data-nav-back]');

        if (next) this.showView(next.dataset.navNext, true, false);
        if (back) this.showView(back.dataset.navBack, true, true);
      }, { signal });

      document.addEventListener('keydown', event => {
        if (event.key === 'Escape') {
          this.closeDesktopMenus();
        }
      }, { signal });

      document.addEventListener('pointerdown', event => {
        if (!this.contains(event.target)) {
          this.closeDesktopMenus();
        }
      }, { signal });

      this.items.forEach(item => {
        item.addEventListener('toggle', () => {
          if (!item.open) {
            this.resetDesktopView(item);
            return;
          }

          this.items.forEach(other => {
            if (other !== item) other.open = false;
          });
        }, { signal });
      });
    }

    disconnectedCallback() {
      this.lifecycle?.abort();
    }

    showDesktopView(panel, name) {
      const views = [...panel.querySelectorAll('[data-desktop-view]')];
      const target = views.find(view => view.dataset.desktopView === name);
      if (!target) return;

      views.forEach(view => {
        view.getAnimations({ subtree: true }).forEach(animation => animation.cancel());
        const active = view === target;
        view.hidden = !active;
        view.classList.toggle('is-active', active);
      });

      panel.scrollTop = 0;

      const reducedMotion = window.matchMedia(
        '(prefers-reduced-motion: reduce)'
      ).matches;

      if (!reducedMotion) {
        const duration = 240;
        const easing = 'cubic-bezier(.22, 1, .36, 1)';

        target.animate(
          [
            { opacity: 0, transform: 'translateX(14px)' },
            { opacity: 1, transform: 'translateX(0)' }
          ],
          { duration, easing }
        );

        const image = target.querySelector('.category-navigation__feature');
        image?.animate(
          [
            { opacity: 0, transform: 'translateX(20px)' },
            { opacity: 1, transform: 'translateX(0)' }
          ],
          { duration: 320, easing }
        );
      }

      target.querySelector('[data-desktop-next], a, button')?.focus({
        preventScroll: true
      });
    }

    resetDesktopView(item) {
      const views = [...item.querySelectorAll('[data-desktop-view]')];

      views.forEach((view, index) => {
        view.getAnimations({ subtree: true }).forEach(animation => {
          animation.cancel();
        });

        const active = index === 0;
        view.hidden = !active;
        view.classList.toggle('is-active', active);
      });
    }

    closeDesktopMenus() {
      this.items?.forEach(item => {
        item.open = false;
        this.resetDesktopView(item);
      });
    }

    showView(name, focus = true, backwards = false) {
      const views = [...this.drawer.querySelectorAll('[data-nav-view]')];
      const target = views.find(view => view.dataset.navView === name);
      if (!target) return;

      const previous = views.find(view => !view.hidden);
      views.forEach(view => {
        view.getAnimations().forEach(animation => animation.cancel());
        const active = view === target;
        view.hidden = !active;
        view.classList.toggle('is-active', active);
      });

      if (
        previous !== target &&
        !window.matchMedia('(prefers-reduced-motion: reduce)').matches
      ) {
        target.animate(
          [
            { opacity: 0, transform: `translateX(${backwards ? '-22px' : '22px'})` },
            { opacity: 1, transform: 'translateX(0)' }
          ],
          {
            duration: 260,
            easing: 'cubic-bezier(.22, 1, .36, 1)'
          }
        );
      }

      const body = this.drawer.querySelector('[data-drawer-body]');
      if (body) body.scrollTop = 0;

      if (focus && this.drawer.dialog?.open) {
        target.querySelector('button, a')?.focus({
          preventScroll: true
        });
      }
    }
  });
}
