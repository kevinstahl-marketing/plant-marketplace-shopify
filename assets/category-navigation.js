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
      this.triggers = [...this.querySelectorAll('[data-category-panel]')];
      this.panels = [...this.querySelectorAll('[data-category-panel-content]')];

      this.rail = this.querySelector('[data-category-rail]');
      this.prev = this.querySelector('[data-category-prev]');
      this.next = this.querySelector('[data-category-next]');

      this.initializeRail(signal);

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
        const close = event.target.closest('[data-menu-close]');

        if (close) {
          const opener = this.triggers.find(
            trigger => trigger.getAttribute('aria-expanded') === 'true'
          );

          this.closeDesktopMenus();
          opener?.focus({ preventScroll: true });
          return;
        }

        const trigger = event.target.closest('[data-category-panel]');

        if (trigger) {
          this.toggleDesktopPanel(trigger);
          return;
        }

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

        if (next) {
          next.closest('[data-nav-view]')?.querySelector('[data-return-focus]')?.removeAttribute('data-return-focus');
          next.setAttribute('data-return-focus', '');
          this.showView(next.dataset.navNext);
        }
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

      const desktop = window.matchMedia('(min-width: 750px)');

      desktop.addEventListener('change', () => {
        this.closeDesktopMenus();
        this.updateRail?.();
      }, { signal });
    }

    disconnectedCallback() {
      this.lifecycle?.abort();
      this.railObserver?.disconnect();
    }

    initializeRail(signal) {
      if (!this.rail || !this.prev || !this.next) return;

      const update = () => {
        const shell = this.rail.parentElement;

        // Measure overflow against available shell space,
        // excluding any currently visible arrow controls.
        const style = getComputedStyle(shell);
        const available = shell.clientWidth
          - parseFloat(style.paddingLeft)
          - parseFloat(style.paddingRight);

        const overflow = this.rail.scrollWidth > available + 2;

        this.prev.hidden = !overflow;
        this.next.hidden = !overflow;

        const actualMax = Math.max(
          0,
          this.rail.scrollWidth - this.rail.clientWidth
        );

        const position = Math.abs(this.rail.scrollLeft);

        this.prev.disabled = position <= 2;
        this.next.disabled = position >= actualMax - 2;
      };

      const move = direction => {
        const rtl = getComputedStyle(this.rail).direction === 'rtl';

        this.rail.scrollBy({
          left: direction * (rtl ? -1 : 1) * this.rail.clientWidth * .65,
          behavior: window.matchMedia(
            '(prefers-reduced-motion: reduce)'
          ).matches ? 'auto' : 'smooth'
        });
      };

      this.prev.addEventListener('click', () => move(-1), { signal });
      this.next.addEventListener('click', () => move(1), { signal });

      this.rail.addEventListener('scroll', update, {
        passive: true,
        signal
      });

      this.railObserver?.disconnect();
      this.railObserver = new ResizeObserver(update);
      this.railObserver.observe(this.rail);
      this.railObserver.observe(this.rail.parentElement);

      this.updateRail = update;
      update();
    }

    toggleDesktopPanel(trigger) {
      const wasOpen = trigger.getAttribute('aria-expanded') === 'true';
      const name = trigger.dataset.categoryPanel;

      this.closeDesktopMenus();

      if (wasOpen) return;

      const panel = this.panels.find(
        item => item.dataset.categoryPanelContent === name
      );

      if (!panel) return;

      trigger.setAttribute('aria-expanded', 'true');
      panel.hidden = false;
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

    resetDesktopView(panel) {
      const views = [...panel.querySelectorAll('[data-desktop-view]')];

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
      this.triggers?.forEach(trigger => {
        trigger.setAttribute('aria-expanded', 'false');
      });

      this.panels?.forEach(panel => {
        panel.hidden = true;
        this.resetDesktopView(panel);
      });
    }

    showView(name, focus = true, backwards = false) {
      const views = [...this.drawer.querySelectorAll('[data-nav-view]')];
      const target = views.find(view => view.dataset.navView === name);
      if (!target) return;

      const body = this.drawer.querySelector('[data-drawer-body]');
      const prior = views.find(view => !view.hidden);

      if (prior && body) {
        prior.dataset.offset = body.scrollTop;
      }

      views.forEach(view => {
        view.getAnimations().forEach(animation => animation.cancel());
        const active = view === target;
        view.hidden = !active;
        view.classList.toggle('is-active', active);
      });

      const title = this.drawer.querySelector('.ui-drawer__title');
      const toolbar = target.querySelector('[data-view-title]');

      if (title && toolbar) {
        title.textContent = toolbar.dataset.viewTitle;
      }

      if (body) {
        body.scrollTop = backwards
          ? Number(target.dataset.offset || 0)
          : 0;
      }

      if (
        prior &&
        prior !== target &&
        focus &&
        this.drawer.dialog?.open &&
        !window.matchMedia('(prefers-reduced-motion: reduce)').matches
      ) {
        const rtl = getComputedStyle(target).direction === 'rtl';
        const direction = (backwards ? -1 : 1) * (rtl ? -1 : 1);

        target.animate(
          [
            { transform: `translateX(${direction * 32}%)`, opacity: 1 },
            { transform: 'translateX(0)', opacity: 1 }
          ],
          {
            duration: 340,
            easing: 'cubic-bezier(.22, 1, .36, 1)'
          }
        );
      }

      if (focus && this.drawer.dialog?.open) {
        const previousLink = backwards && target.querySelector('[data-nav-next][data-return-focus]');
        (previousLink || target.querySelector('button, a'))?.focus({
          preventScroll: true
        });
      }
    }
  });
}
