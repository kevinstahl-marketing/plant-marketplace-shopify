/**
 * Marketplace Search
 * Reusable Shopify predictive search component.
 */

if (!customElements.get('site-search')) {
  customElements.define('site-search', class extends HTMLElement {
    constructor() {
      super();

      this.timer = null;
      this.controller = null;
      this.activeIndex = -1;
      this.requestVersion = 0;
    }

    connectedCallback() {
      this.input = this.querySelector('.site-search__input');
      this.results = this.querySelector('.site-search__results');
      this.status = this.querySelector('[data-search-status]');
      this.form = this.querySelector('form');

      if (!this.input || !this.results) return;

      this.listeners?.abort();
      this.listeners = new AbortController();

      const options = { signal: this.listeners.signal };

      const reposition = () => {
        if (!this.results.hidden) this.positionResults();
      };
      window.addEventListener('resize', reposition, options);
      document.addEventListener('scroll', event => {
        if (!this.results.contains(event.target)) reposition();
      }, { ...options, passive: true, capture: true });
      window.visualViewport?.addEventListener('resize', reposition, options);
      window.visualViewport?.addEventListener('scroll', reposition, options);

      if (this.input.dataset.mobilePlaceholder) {
        const mobile = window.matchMedia('(max-width: 749px)');

        const syncPlaceholder = () => {
          this.input.placeholder = mobile.matches
            ? this.input.dataset.mobilePlaceholder
            : this.input.dataset.desktopPlaceholder;
        };

        syncPlaceholder();
        mobile.addEventListener('change', syncPlaceholder, options);
      }

      this.input.addEventListener('input', () => this.onInput(), options);
      this.input.addEventListener('keydown', event => this.onKeydown(event), options);

      this.addEventListener('focusout', event => {
        if (!this.contains(event.relatedTarget)) this.close();
      }, options);

      this.onDocumentPointer = event => {
        if ((!this.results.hidden || this.controller || this.timer) && !this.contains(event.target)) this.close();
      };

      document.addEventListener('pointerdown', this.onDocumentPointer, options);
    }

    disconnectedCallback() {
      this.listeners?.abort();
      if (this.results) this.close();
    }

    onInput() {
      this.close();
      this.results.replaceChildren();

      const query = this.input.value.trim();

      if (query.length < 2) {
        this.close();
        return;
      }

      this.status.textContent = 'Searching';

      const version = this.requestVersion;

      this.timer = setTimeout(() => {
        this.search(query, version);
      }, 220);
    }

    async search(query, version) {
      this.controller = new AbortController();

      const endpoint = this.dataset.searchRoot;
      const url = new URL(endpoint, window.location.origin);

      url.searchParams.set('q', query);
      url.searchParams.set(
        'resources[type]',
        'product,collection,page,article'
      );
      url.searchParams.set('resources[limit]', '6');
      url.searchParams.set('resources[options][unavailable_products]', 'last');

      try {
        const response = await fetch(url, {
          signal: this.controller.signal,
          headers: { Accept: 'application/json' }
        });

        if (!response.ok) throw new Error('Search request failed');

        const data = await response.json();

        if (version !== this.requestVersion) return;

        this.render(data.resources?.results || {}, query);
      } catch (error) {
        if (error.name === 'AbortError') return;
        if (version !== this.requestVersion) return;

        this.results.replaceChildren();
        this.close();
        this.status.textContent = 'Suggestions unavailable. Press Enter to search.';
      }
    }

    render(data, query) {
      this.results.replaceChildren();
      this.activeIndex = -1;

      const groups = [
        ['Products', data.products || []],
        ['Collections', data.collections || []],
        ['Articles', data.articles || []],
        ['Pages', data.pages || []]
      ];

      let count = 0;

      for (const [label, items] of groups) {
        if (!items.length) continue;

        const heading = document.createElement('div');
        heading.className = 'site-search__heading';
        heading.textContent = label;
        this.results.append(heading);

        for (const item of items) {
          const link = document.createElement('a');
          link.className = 'site-search__result';
          link.href = this.safeUrl(item.url);
          link.id = `${this.results.id}-option-${count}`;
          link.setAttribute('role', 'option');
          link.setAttribute('aria-selected', 'false');

          if (label === 'Products' && item.featured_image?.url) {
            const image = document.createElement('img');
            image.className = 'site-search__result-image';
            image.src = item.featured_image.url;
            image.alt = '';
            image.loading = 'lazy';
            link.append(image);
          }

          const copy = document.createElement('span');
          copy.className = 'site-search__result-copy';

          const title = document.createElement('span');
          title.className = 'site-search__result-title';
          title.textContent = item.title || '';

          const meta = document.createElement('span');
          meta.className = 'site-search__result-meta';
          meta.textContent = label === 'Products'
            ? (item.vendor || 'Plant Marketplace')
            : label.slice(0, -1);

          copy.append(title, meta);
          link.append(copy);
          this.results.append(link);

          count++;
        }
      }

      if (!count) {
        const empty = document.createElement('div');
        empty.className = 'site-search__empty';
        empty.textContent = 'No instant matches. Try the full search.';
        this.results.append(empty);
      }

      const all = document.createElement('a');
      all.className = 'site-search__all';
      const fullSearchUrl = new URL(
        this.form.action,
        window.location.origin
      );

      for (const [name, value] of new FormData(this.form)) {
        fullSearchUrl.searchParams.set(name, value);
      }

      fullSearchUrl.searchParams.set('q', query);
      all.href = fullSearchUrl.href;
      all.textContent = `View all results for “${query}”`;
      this.results.append(all);

      this.open();
      this.status.textContent = `${count} suggestions available`;
    }

    safeUrl(value) {
      try {
        const url = new URL(value, window.location.origin);
        return url.origin === window.location.origin
          ? url.href
          : '#';
      } catch {
        return '#';
      }
    }

    onKeydown(event) {
      if (event.key === 'Escape') {
        this.close();
        return;
      }

      if (this.results.hidden) return;

      const options = [...this.results.querySelectorAll(
        '.site-search__result'
      )];

      if (event.key === 'ArrowDown') {
        event.preventDefault();
        this.activeIndex = Math.min(
          this.activeIndex + 1,
          options.length - 1
        );
        this.updateActive(options);
      }

      if (event.key === 'ArrowUp') {
        event.preventDefault();
        this.activeIndex = Math.max(this.activeIndex - 1, -1);
        this.updateActive(options);
      }

      if (event.key === 'Enter' && this.activeIndex >= 0) {
        event.preventDefault();
        options[this.activeIndex]?.click();
      }
    }

    updateActive(options) {
      options.forEach((option, index) => {
        const active = index === this.activeIndex;
        option.setAttribute('aria-selected', String(active));
        if (active) option.scrollIntoView({ block: 'nearest' });
      });

      const activeOption = options[this.activeIndex];

      if (activeOption) {
        this.input.setAttribute(
          'aria-activedescendant',
          activeOption.id
        );
      } else {
        this.input.removeAttribute('aria-activedescendant');
      }
    }

    resetPosition() {
      if (this.results.hasAttribute('popover')) {
        if (this.results.matches(':popover-open')) this.results.hidePopover();
        this.results.removeAttribute('popover');
      }
      for (const key of ['top', 'left', 'width', 'max-height']) {
        this.results.style.removeProperty(key);
      }
    }

    positionResults() {
      const panel = this.results;
      if (!window.matchMedia('(max-width: 749px)').matches || !panel.showPopover) {
        this.resetPosition();
        return;
      }

      // The top layer escapes hero clipping and transformed ancestors.
      const viewport = window.visualViewport;
      const y = viewport?.offsetTop ?? 0;
      const height = viewport?.height ?? window.innerHeight;
      const field = this.form.getBoundingClientRect();
      const below = y + height - field.bottom - 16;
      const above = field.top - y - 16;
      const upwards = below < 160 && above > below;
      const space = Math.min(420, height - 16, upwards ? above : below);
      if (field.bottom < y || field.top > y + height) {
        this.close();
        return;
      }
      const vw = viewport?.width ?? window.innerWidth;
      const edge = viewport?.offsetLeft ?? 0;
      const width = Math.max(0, Math.min(vw - 24, Math.max(320, field.width)));
      const left = Math.max(edge + 12, Math.min(field.left, edge + vw - width - 12));
      panel.style.left = left + 'px';
      panel.style.width = width + 'px';
      panel.style.maxHeight = Math.max(0, space) + 'px';
      if (!panel.hasAttribute('popover')) {
        panel.setAttribute('popover', 'manual');
      }
      if (!panel.matches(':popover-open')) {
        panel.showPopover();
        panel.scrollTop = 0;
      }
      panel.style.top = (upwards ? field.top - panel.offsetHeight - 8 : field.bottom + 8) + 'px';
    }

    open() {
      this.results.hidden = false;
      this.input.setAttribute('aria-expanded', 'true');
      this.positionResults();
    }

    close() {
      clearTimeout(this.timer);
      this.controller?.abort();
      this.requestVersion++;

      this.resetPosition();
      this.results.hidden = true;
      this.input?.setAttribute('aria-expanded', 'false');
      this.input?.removeAttribute('aria-activedescendant');
      this.activeIndex = -1;

      if (this.status) this.status.textContent = '';

      this.results
        .querySelectorAll('[aria-selected="true"]')
        .forEach(option => {
          option.setAttribute('aria-selected', 'false');
        });
    }
  });
}
