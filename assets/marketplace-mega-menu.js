
(() => {
  const activeControllers = new WeakMap();

  function init(header) {
    activeControllers.get(header)?.abort();
    const controller = new AbortController();
    activeControllers.set(header, controller);
    const signal = controller.signal;

    const dropdowns = [...header.querySelectorAll('.header__dropdown')];
    const mobile = header.querySelector('.botanical-mobile');
    const toggle = header.querySelector('.botanical-mobile-toggle');
    const stack = [];

    function showPage(id) {
      if (!mobile) return;
      const page = [...mobile.querySelectorAll('[data-page]')]
        .find(el => el.dataset.page === id);
      if (!page) return;

      mobile.querySelectorAll('[data-page]').forEach(el => {
        el.hidden = el !== page;
      });
      const back = mobile.querySelector('.botanical-mobile__back');
      back.hidden = stack.length <= 1;
      mobile.querySelector('.botanical-mobile__location').textContent =
        stack.length <= 1 ? 'Navigation' : 'Discover';
      mobile.scrollTop = 0;
      page.querySelector('h2')?.setAttribute('tabindex', '-1');
      page.querySelector('h2')?.focus({ preventScroll: true });
    }

    function resetMobile() {
      stack.length = 0;
      stack.push('root');
      showPage('root');
    }

    toggle?.addEventListener('click', () => {
      if (!mobile) return;
      resetMobile();
      mobile.showModal();
      toggle.setAttribute('aria-expanded', 'true');
    }, { signal });

    mobile?.addEventListener('click', event => {
      const destination = event.target.closest('a[href]');
      if (destination && !destination.hasAttribute('target')) {
        mobile.close();
        return;
      }

      if (event.target.closest('.botanical-mobile__close')) {
        mobile.close();
      }
      const go = event.target.closest('[data-go]');
      if (go) {
        stack.push(go.dataset.go);
        showPage(go.dataset.go);
      }
      if (event.target.closest('.botanical-mobile__back') &&
          stack.length > 1) {
        stack.pop();
        showPage(stack[stack.length - 1]);
      }
    }, { signal });

    mobile?.addEventListener('close', () => {
      toggle?.setAttribute('aria-expanded', 'false');
      toggle?.focus();
    }, { signal });

    dropdowns.forEach(dropdown => {
      dropdown.addEventListener('toggle', () => {
        if (dropdown.open) {
          dropdowns.forEach(other => {
            if (other !== dropdown) other.open = false;
          });
        }
      }, { signal });
    });

    document.addEventListener('pointerdown', event => {
      dropdowns.forEach(dropdown => {
        if (!dropdown.contains(event.target)) dropdown.open = false;
      });
    }, { signal });

    document.addEventListener('keydown', event => {
      if (event.key !== 'Escape') return;
      dropdowns.forEach(dropdown => {
        if (dropdown.open) {
          dropdown.open = false;
          dropdown.querySelector('summary')?.focus();
        }
      });
    }, { signal });

    const section = header.closest('.shopify-section');
    section?.addEventListener('shopify:section:unload', () => {
      if (mobile?.open) mobile.close();
      controller.abort();
    }, { signal });
  }

  function boot() {
    document.querySelectorAll('.marketplace-header').forEach(init);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot, { once: true });
  } else {
    boot();
  }

  document.addEventListener('shopify:section:load', boot);
})();
