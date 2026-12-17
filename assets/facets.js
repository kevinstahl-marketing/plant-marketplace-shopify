(() => {
  if (window.MarketplaceFacets) return;
  window.MarketplaceFacets = true;

  const ROOT = '[data-facets-root]';
  const FORM = '[data-facets-form]';
  const RESULTS = '[data-facets-results]';

  const requests = new WeakMap();

  function initialize(scope = document, locationUrl = window.location.href) {
    scope.querySelectorAll('.quick-filters [data-price-cap]').forEach(link => {
      const url = new URL(locationUrl);
      url.searchParams.delete('page');
      url.searchParams.delete(link.dataset.min);
      url.searchParams.set(link.dataset.max, link.dataset.priceCap);
      link.href = url.href;
      link.hidden = false;
    });

    scope.querySelectorAll(FORM).forEach(form => {
      const button = form.querySelector('[data-facets-apply]');

      if (button) {
        button.hidden = !form.querySelector('.facets__price input');
      }
    });
  }

  function getFormUrl(form) {
    const url = new URL(form.action, window.location.origin);
    const current = new URL(window.location.href);

    url.search = '';

    // Preserve storefront preview parameters and native
    // search options without retaining stale filters or pagination.
    const previewParams = new Set([
      'preview_theme_id',
      '_ab',
      '_fd',
      '_sc'
    ]);

    const formData = new FormData(form);
    const isSearch = formData.has('q');

    for (const [name, value] of current.searchParams) {
      if (
        previewParams.has(name) ||
        (isSearch && name.startsWith('options['))
      ) {
        url.searchParams.append(name, value);
      }
    }

    for (const name of new Set(formData.keys())) {
      url.searchParams.delete(name);
    }

    for (const [name, value] of formData) {
      if (typeof value !== 'string' || value === '') continue;

      url.searchParams.append(name, value);
    }

    return url;
  }

  function captureState(root) {
    const active = document.activeElement;
    const focused = root.contains(active);

    return {
      groups: new Map(
        Array.from(root.querySelectorAll('[data-facet-key]'))
          .map(group => [
            group.dataset.facetKey,
            group.open
          ])
      ),

      focused,

      focusId: focused ? active.id : null,

      focusName: focused ? active.name : null,

      focusValue: focused ? active.value : null,

      focusGroup: focused
        ? active.closest('[data-facet-key]')?.dataset.facetKey
        : null
    };
  }

  function restoreState(root, state) {
    root.querySelectorAll('[data-facet-key]').forEach(group => {
      const key = group.dataset.facetKey;

      if (state.groups.has(key)) {
        group.open = state.groups.get(key);
      }
    });

    if (!state.focused) return;

    // Don't steal focus from persistent drawer controls.
    if (root.contains(document.activeElement)) return;

    let target;

    if (state.focusName) {
      target = Array.from(
        root.querySelectorAll('input, select, button')
      ).find(control =>
        control.name === state.focusName &&
        (
          control.type !== 'checkbox' ||
          control.value === state.focusValue
        ) &&
        !control.disabled
      );
    }

    if (!target && state.focusId && !state.focusName) {
      target = document.getElementById(state.focusId);
    }

    if (
      target &&
      root.contains(target) &&
      !target.disabled &&
      target.getClientRects().length
    ) {
      target.focus({ preventScroll: true });
      return;
    }

    if (state.focusGroup) {
      const group = Array.from(
        root.querySelectorAll('[data-facet-key]')
      ).find(item =>
        item.dataset.facetKey === state.focusGroup
      );

      const summary = group?.querySelector('summary');

      if (summary?.getClientRects().length) {
        summary.focus({ preventScroll: true });
        return;
      }
    }

    const results = root.querySelector(RESULTS);

    // A removed chip or pagination link needs a stable
    // focus destination.
    if (results?.getClientRects().length &&
        !root.querySelector('dialog[open]')) {
      results.setAttribute('tabindex', '-1');
      results.focus({ preventScroll: true });
    }
  }

  function setLoading(root, loading) {
    root.toggleAttribute('data-loading', loading);

    const results = root.querySelector(RESULTS);
    const status = root.querySelector('[data-facets-status]');

    if (loading) {
      results?.setAttribute('aria-busy', 'true');
    } else {
      results?.removeAttribute('aria-busy');
    }

    if (loading && status) {
      status.textContent = root.dataset.loadingMessage;
    }
  }

  function updateRegions(root, incomingRoot, url) {
    const currentForm = root.querySelector(FORM);
    const incomingForm = incomingRoot.querySelector(FORM);

    const currentResults = root.querySelector(RESULTS);
    const incomingResults = incomingRoot.querySelector(RESULTS);

    if (!currentResults || !incomingResults) {
      throw new Error('Missing storefront results');
    }

    // A change to the available filter structure can
    // require a native navigation to rebuild the layout.
    if (Boolean(currentForm) !== Boolean(incomingForm)) {
      throw new Error('Filter layout changed');
    }

    const currentDrawer = root.querySelector('ui-drawer');
    const incomingDrawer = incomingRoot.querySelector('ui-drawer');

    if (Boolean(currentDrawer) !== Boolean(incomingDrawer)) {
      throw new Error('Drawer layout changed');
    }

    const state = captureState(root);

    // Preserve the actual dialog and its top-layer state.
    // Only refresh its server-rendered form.
    if (currentForm && incomingForm) {
      currentForm.replaceWith(incomingForm);
    }

    if (root.hasAttribute('data-loading')) {
      incomingResults.setAttribute('aria-busy', 'true');
    }

    window.MarketplaceReveal?.dispose(currentResults);
    currentResults.replaceWith(incomingResults);
    window.MarketplaceReveal?.refresh(incomingResults);

    initialize(root, url);
    restoreState(root, state);
  }

  async function render(root, url, options = {}) {
    const {
      history = true,
      scrollToResults = false
    } = options;

    requests.get(root)?.abort();

    const controller = new AbortController();

    requests.set(root, controller);
    setLoading(root, true);

    const requestUrl = new URL(url);

    requestUrl.searchParams.set(
      'section_id',
      root.dataset.sectionId
    );

    try {
      const response = await fetch(requestUrl, {
        signal: controller.signal,
        credentials: 'same-origin'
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

      if (!incomingRoot) {
        throw new Error('Missing storefront section');
      }

      updateRegions(root, incomingRoot, url);

      if (history && url.href !== window.location.href) {
        window.history.pushState(null, '', url.href);
      }

      const status = root.querySelector('[data-facets-status]');

      if (status) {
        status.textContent = root.dataset.updatedMessage;
      }

      if (scrollToResults) {
        root.querySelector(RESULTS)?.scrollIntoView({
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

      // Only navigate when the AJAX request cannot
      // safely produce a valid storefront state.
      window.location.assign(url.href);
    } finally {
      if (requests.get(root) === controller) {
        requests.delete(root);
        setLoading(root, false);
      }
    }
  }

  document.addEventListener('submit', event => {
    const form = event.target;

    if (!form.matches(FORM) || event.defaultPrevented) return;

    const root = form.closest(ROOT);

    if (!root) return;

    event.preventDefault();

    render(root, getFormUrl(form));
  });

  document.addEventListener('change', event => {
    const control = event.target;

    if (!control.matches(
      'input[type="checkbox"], select[name="sort_by"]'
    )) return;

    const form = control.form;

    if (!form?.matches(FORM)) return;

    form.requestSubmit();
  });

  document.addEventListener('click', event => {
    if (
      event.defaultPrevented ||
      event.button !== 0 ||
      event.metaKey ||
      event.ctrlKey ||
      event.shiftKey ||
      event.altKey
    ) return;

    const link = event.target.closest(
      '.quick-filters a, .facets__active a, .facets__reset, .ui-pagination a'
    );

    if (!link) return;

    const root = link.closest(ROOT);

    if (!root) return;

    const url = new URL(link.href);

    if (
      url.origin !== window.location.origin ||
      url.pathname !== window.location.pathname ||
      link.hasAttribute('download') ||
      (link.target && link.target !== '_self')
    ) return;

    event.preventDefault();

    if (requests.has(root)) return;

    render(root, url, {
      scrollToResults: Boolean(link.closest('.ui-pagination'))
    });
  });

  window.addEventListener('popstate', () => {
    document.querySelectorAll(ROOT).forEach(root => {
      render(root, new URL(window.location.href), {
        history: false
      });
    });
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
    event.target.querySelectorAll(ROOT).forEach(root => {
      requests.get(root)?.abort();
      requests.delete(root);
    });
  });
})();
