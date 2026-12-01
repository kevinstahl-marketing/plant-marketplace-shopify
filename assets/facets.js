(() => {
  if (window.MarketplaceFacets) return;
  window.MarketplaceFacets = true;

  const rootSelector = '[data-facets-root]';
  const desktop = window.matchMedia('(min-width: 990px)');
  const requests = new WeakMap();

  function syncPanel(panel) {
    const summary = panel.querySelector('summary');

    if (!summary) return;

    if (desktop.matches) {
      panel.open = true;
      panel.setAttribute('data-desktop-open', '');
      summary.setAttribute('tabindex', '-1');
    } else {
      panel.removeAttribute('data-desktop-open');
      summary.removeAttribute('tabindex');
    }
  }

  function syncApply(form) {
    const button = form.querySelector('[data-facets-apply]');

    if (!button) return;

    button.hidden = !form.querySelector('.facets__price input');
  }

  function initialize(scope = document) {
    scope.querySelectorAll('.facets__panel').forEach(syncPanel);
    scope.querySelectorAll('form.facets').forEach(syncApply);
  }

  function getFormUrl(form) {
    const url = new URL(form.action, window.location.origin);

    url.search = '';

    for (const [name, value] of new FormData(form)) {
      if (typeof value !== 'string' || value === '') continue;

      url.searchParams.append(name, value);
    }

    return url;
  }

  function captureState(root) {
    const active = document.activeElement;
    const panel = root.querySelector('.facets__panel');

    const groups = new Map(
      Array.from(root.querySelectorAll('[data-facet-key]'))
        .map(group => [group.dataset.facetKey, group.open])
    );

    return {
      groups,
      panelOpen: panel?.open,
      focusId: root.contains(active) ? active.id : null,
      focusGroup: root.contains(active)
        ? active.closest('[data-facet-key]')?.dataset.facetKey
        : null
    };
  }

  function restoreState(root, state, restoreFocus) {
    root.querySelectorAll('[data-facet-key]').forEach(group => {
      const key = group.dataset.facetKey;

      if (state.groups.has(key)) {
        group.open = state.groups.get(key);
      }
    });

    const panel = root.querySelector('.facets__panel');

    if (panel && state.panelOpen !== undefined) {
      panel.open = desktop.matches || state.panelOpen;
    }

    if (!restoreFocus) return;

    const target = state.focusId
      ? document.getElementById(state.focusId)
      : null;

    if (target && root.contains(target) && !target.disabled) {
      target.focus({ preventScroll: true });
      return;
    }

    if (state.focusGroup) {
      const group = Array.from(
        root.querySelectorAll('[data-facet-key]')
      ).find(item => item.dataset.facetKey === state.focusGroup);

      group?.querySelector('summary')?.focus({
        preventScroll: true
      });
    }
  }

  function setLoading(root, loading) {
    root.toggleAttribute('data-loading', loading);

    const content = root.querySelector('[data-facets-content]');
    const status = root.querySelector('[data-facets-status]');

    if (loading) {
      content?.setAttribute('aria-busy', 'true');

      if (status) {
        status.textContent = root.dataset.loadingMessage;
      }
    } else {
      content?.removeAttribute('aria-busy');
    }
  }

  async function render(root, url, options = {}) {
    const {
      history = true,
      scrollToResults = false
    } = options;

    requests.get(root)?.abort();

    const controller = new AbortController();
    requests.set(root, controller);

    const state = captureState(root);

    setLoading(root, true);

    const requestUrl = new URL(url);
    requestUrl.searchParams.set(
      'section_id',
      root.dataset.sectionId
    );

    try {
      const response = await fetch(requestUrl, {
        signal: controller.signal
      });

      if (!response.ok) {
        throw new Error(`Section request failed: ${response.status}`);
      }

      const html = new DOMParser().parseFromString(
        await response.text(),
        'text/html'
      );

      if (
        controller.signal.aborted ||
        requests.get(root) !== controller ||
        !root.isConnected
      ) return;

      const incomingRoot = html.getElementById(root.id);

      const incoming = incomingRoot?.querySelector(
        '[data-facets-content]'
      );

      const current = root.querySelector('[data-facets-content]');

      if (!incoming || !current) {
        throw new Error('Missing section content');
      }

      const restoreFocus = root.contains(document.activeElement);

      current.replaceWith(incoming);

      initialize(root);
      restoreState(root, state, restoreFocus);

      if (history && url.href !== window.location.href) {
        window.history.pushState(null, '', url.href);
      }

      const status = root.querySelector('[data-facets-status]');

      if (status) {
        status.textContent = root.dataset.updatedMessage;
      }

      if (scrollToResults) {
        root.scrollIntoView({
          behavior: 'instant',
          block: 'start'
        });
      }

    } catch (error) {
      if (
        controller.signal.aborted ||
        requests.get(root) !== controller ||
        !root.isConnected
      ) return;

      console.error('Storefront filtering failed:', error);

      // Native navigation remains the recovery path.
      window.location.assign(url.href);

    } finally {
      if (requests.get(root) === controller) {
        requests.delete(root);
        setLoading(root, false);
      }
    }
  }

  // Native form submission, progressively enhanced.
  document.addEventListener('submit', event => {
    const form = event.target;

    if (!form.matches('form.facets')) return;
    if (event.defaultPrevented) return;

    const root = form.closest(rootSelector);

    if (!root || window.Shopify?.designMode) return;

    event.preventDefault();

    render(root, getFormUrl(form));
  });

  // Automatically apply checkbox and sorting changes.
  document.addEventListener('change', event => {
    const control = event.target;

    if (!control.matches(
      '.facets input[type="checkbox"], select[name="sort_by"]'
    )) return;

    const form = control.form;

    if (!form?.matches('.facets')) return;

    form.requestSubmit();
  });

  // Active chips, filter resets and pagination.
  document.addEventListener('click', event => {
    const summary = event.target.closest('.facets__panel > summary');

    if (summary && desktop.matches) {
      event.preventDefault();
      return;
    }

    if (
      event.defaultPrevented ||
      event.button !== 0 ||
      event.metaKey ||
      event.ctrlKey ||
      event.shiftKey ||
      event.altKey
    ) return;

    const link = event.target.closest(
      '.facets__active a, .facets__reset, .ui-pagination a'
    );

    if (!link) return;

    const root = link.closest(rootSelector);

    if (!root || window.Shopify?.designMode) return;

    const url = new URL(link.href);

    if (
      url.origin !== window.location.origin ||
      url.pathname !== window.location.pathname ||
      link.hasAttribute('download') ||
      (link.target && link.target !== '_self')
    ) return;

    event.preventDefault();

    if (root.hasAttribute('data-loading')) return;

    render(root, url, {
      scrollToResults: Boolean(link.closest('.ui-pagination'))
    });
  });

  // Restore results during back and forward navigation.
  window.addEventListener('popstate', () => {
    if (window.Shopify?.designMode) return;

    document.querySelectorAll(rootSelector).forEach(root => {
      render(root, new URL(window.location.href), {
        history: false
      });
    });
  });

  desktop.addEventListener('change', () => {
    document.querySelectorAll('.facets__panel').forEach(syncPanel);
  });

  if (document.readyState === 'loading') {
    document.addEventListener(
      'DOMContentLoaded',
      () => initialize(),
      { once: true }
    );
  } else {
    initialize();
  }

  document.addEventListener('shopify:section:load', event => {
    initialize(event.target);
  });

  document.addEventListener('shopify:section:unload', event => {
    event.target.querySelectorAll(rootSelector).forEach(root => {
      requests.get(root)?.abort();
      requests.delete(root);
    });
  });
})();
