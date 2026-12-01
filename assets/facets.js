(() => {
  if (window.MarketplaceFacets) return;
  window.MarketplaceFacets = true;

  const desktop = window.matchMedia('(min-width: 990px)');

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

  document.addEventListener('click', event => {
    if (!desktop.matches) return;

    const summary = event.target.closest(
      '.facets__panel > summary'
    );

    if (summary) event.preventDefault();
  });

  document.addEventListener('change', event => {
    const control = event.target;

    if (!control.matches(
      '.facets input[type="checkbox"], select[name="sort_by"]'
    )) return;

    const form = control.form;

    if (!form?.matches('.facets')) return;

    form.requestSubmit();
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
})();
