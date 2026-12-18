(() => {
  if (window.RareRootedMotion) return;
  window.RareRootedMotion = true;

  const NS = 'http://www.w3.org/2000/svg';


  const selectors = [
    '.product-card__media',
    '.article-card__media',
    '.collection-banner__media',
    '.article-featured-image',
    '.botanical-collection-card__media',
    '.theme-image'
  ].join(',');

  const processed = new WeakSet();
  const compactSections = new WeakSet();

  const compact = window.matchMedia(
    '(max-width: 749px), (pointer: coarse)'
  );

  const random = (min, max) =>
    min + Math.random() * (max - min);

  const choose = items =>
    items[Math.floor(Math.random() * items.length)];

  function create(tag, attrs = {}) {
    const el = document.createElementNS(NS, tag);

    for (const [name, value] of Object.entries(attrs)) {
      el.setAttribute(name, String(value));
    }

    return el;
  }

  function path(parent, d, attrs = {}) {
    const el = create('path', { d, ...attrs });
    parent.appendChild(el);
    return el;
  }

  function growingLine(parent, d, delay = 0) {
    const el = path(parent, d, {
      class: 'rr-motion-stem',
      pathLength: 1,
      fill: 'none',
      'stroke-width': random(1.25, 1.75).toFixed(2)
    });

    el.style.setProperty('--rr-delay', `${delay}s`);
    return el;
  }

  function group(parent, x, y, angle, delay) {
    const container = create('g', {
      transform: `translate(${x} ${y}) rotate(${angle})`
    });

    const inner = create('g', {
      class: 'rr-motion-unfold'
    });

    inner.style.setProperty('--rr-delay', `${delay}s`);

    container.appendChild(inner);
    parent.appendChild(container);

    return inner;
  }

  function leaf(parent, point, angle, length, delay, slim = false, lobed = false) {
    const g = group(parent, point.x, point.y, angle, delay);

    const w = length * (
      slim ? random(.12, .19) : random(.25, .42)
    );

    const bend = random(-3, 3);

    path(g, lobed ? `
      M0 0 C${-w*.5} ${-length*.07} ${-w*1.4} ${-length*.19} ${-w} ${-length*.35}
      L${-w*.35} ${-length*.44} Q${-w*1.4} ${-length*.56} ${-w*.7} ${-length*.73}
      L${-w*.22} ${-length*.7} Q${-w*.6} ${-length*.88} ${bend} ${-length}
      Q${w*.8} ${-length*.8} ${w*.25} ${-length*.67} L${w*.77} ${-length*.68}
      Q${w*1.25} ${-length*.48} ${w*.32} ${-length*.4} L${w} ${-length*.32}
      Q${w*1.3} ${-length*.12} 0 0Z
    ` : `
      M0 0
      C${-w} ${-length*.24}
       ${-w+bend} ${-length*.72}
       ${bend} ${-length}
      C${w+bend} ${-length*.7}
       ${w} ${-length*.2}
       0 0Z
    `, {
      fill: 'currentColor',
      'fill-opacity': random(.12, .32).toFixed(2),
      'stroke-width': 1.1
    });

    path(g, `M0 0 Q${bend*.4} ${-length*.5} ${bend} ${-length}`, {
      fill: 'none',
      'stroke-width': .85
    });

    if (!compact.matches && !slim && length > 17) {
      for (let i = 1; i <= 2; i++) {
        const y = -length * (.2 + i*.14);

        path(g, `
          M${bend*.35} ${y}
          l${w*.53} ${-length*.13}
          M${bend*.35} ${y}
          l${-w*.53} ${-length*.13}
        `, {
          fill: 'none',
          'stroke-width': .6,
          opacity: .7
        });
      }
    }
  }

  function flower(parent, point, delay) {
    const g = group(
      parent, point.x, point.y, random(-25, 25), delay
    );

    const petals = choose([5, 6, 7]);
    const size = random(5, 8);

    for (let i = 0; i < petals; i++) {
      const petal = create('ellipse', {
        cx: 0,
        cy: -size*.72,
        rx: size*.43,
        ry: size*.72,
        transform: `rotate(${360 / petals * i})`,
        fill: 'var(--rr-petal)',
        'fill-opacity': .87,
        'stroke-width': .8
      });

      g.appendChild(petal);
    }

    g.appendChild(create('circle', {
      cx: 0,
      cy: 0,
      r: 2.7,
      fill: '#d8b66b',
      stroke: 'none'
    }));
  }

  function fruit(parent, point, delay) {
    const g = group(
      parent, point.x, point.y, random(-15, 15), delay
    );

    path(g, 'M0 0 Q3 5 1 10', {
      fill: 'none',
      'stroke-width': 1.1
    });

    g.appendChild(create('ellipse', {
      cx: 1,
      cy: 15,
      rx: random(4, 6),
      ry: random(5, 8),
      fill: 'var(--rr-fruit)',
      'fill-opacity': .85,
      'stroke-width': 1
    }));

    path(g, 'M-1 12 Q0 10 2 11', {
      stroke: '#fff',
      opacity: .55,
      fill: 'none',
      'stroke-width': 1
    });
  }

  function illustration(kind) {
    const svg = create('svg', {
      viewBox: '0 0 150 180',
      width: 120,
      height: 144,
      class: 'rr-motion-art',
      'aria-hidden': 'true',
      focusable: 'false',
      fill: 'none',
      stroke: 'currentColor',
      'stroke-linecap': 'round',
      'stroke-linejoin': 'round'
    });

    const branch = create('g');
    svg.appendChild(branch);

    const tipX = random(20, 62);
    const tipY = random(16, 40);

    const shape = choose([
      `M132 164 C30 161 8 107 ${tipX} ${tipY}`,
      `M130 166 C75 163 11 128 34 79 Q49 48 ${tipX} ${tipY}`,
      `M122 164 Q50 159 35 117 T${tipX} ${tipY}`,
      `M126 165 C25 150 56 96 ${tipX} ${tipY}`
    ]);

    const stem = growingLine(branch, shape);
    const total = stem.getTotalLength();

    const count = compact.matches
      ? Math.floor(random(4, 6))
      : kind === 'fern'
        ? Math.floor(random(7, 10))
        : Math.floor(random(5, 7));

    for (let i = 0; i < count; i++) {
      const t = .12 + (i / count) * .76;
      const pt = stem.getPointAtLength(total*t);
      const next = stem.getPointAtLength(
        Math.min(total, total*t + 1)
      );

      const tangent =
        Math.atan2(next.y - pt.y, next.x - pt.x)
        * 180 / Math.PI + 90;

      const side = i % 2 ? -1 : 1;
      const delay = .12 + t*1.25;

      if (kind === 'fern') {
        const length = 8 + Math.sin(t*Math.PI)*17;

        leaf(branch, pt, tangent + 60,
          length, delay, true);

        leaf(branch, pt, tangent - 60,
          length, delay+.04, true);

        continue;
      }

      const angle = tangent + side*random(34, 68);

      leaf(
        branch,
        pt,
        angle,
        random(15, 30),
        delay,
        kind === 'grass',
        kind === 'aroid'
      );

      if (
        i === 2 ||
        (i === 4 && Math.random() > .35)
      ) {
        const end = {
          x: pt.x + random(15, 29),
          y: pt.y - random(18, 31)
        };

        growingLine(
          branch,
          `M${pt.x} ${pt.y}
           Q${pt.x+5} ${pt.y-20}
           ${end.x} ${end.y}`,
          delay
        );

        if (kind === 'flower') {
          flower(branch, end, delay+.48);
        } else if (kind === 'fruit') {
          fruit(branch, end, delay+.48);
        } else {
          leaf(branch, end, random(10, 50), 18, delay+.4);
        }
      }
    }

    const tip = stem.getPointAtLength(total);

    if (kind === 'flower') {
      flower(branch, tip, 1.45);
    } else {
      leaf(branch, tip, random(-24, 24), 15, 1.42);
    }

    return svg;
  }

  function getKind(el) {
    const context = el.closest(
      '.product-card, .article-card, .botanical-collection-card, .collection-banner, .theme-image, article'
    );

    const text = [
      context?.textContent || '',
      el.querySelector('img')?.alt || '',
      context?.querySelector('a')?.getAttribute('href') || '',
      location.pathname
    ].join(' ').toLowerCase();

    if (/fern|maidenhair|asparagus fern/.test(text)) {
      return 'fern';
    }

    if (/seed|grass|lemongrass|liriope|herb/.test(text)) {
      return 'grass';
    }

    if (/fruit|mango|fig|sapodilla|papaya|guava|cherry|pawpaw|avocado/.test(text)) {
      return 'fruit';
    }

    if (/flower|hibiscus|gardenia|jasmine|butterfly|pollinator|bloom/.test(text)) {
      return 'flower';
    }

    if (/monstera|philodendron|aroid|anthurium/.test(text)) {
      return 'aroid';
    }

    if (/pothos|vine|hoya/.test(text)) {
      return 'vine';
    }

    return choose(['vine', 'fern', 'grass', 'flower', 'aroid', 'fruit']);
  }

  function draw(el) {
    if (!el.isConnected || el.querySelector('.rr-motion-art')) {
      return;
    }

    const card = el.matches('.product-card__media');
    const journal = el.matches('.article-card__media');
    const collection = el.matches('.botanical-collection-card__media');

    const kind = getKind(el);

    const corner = card
      ? choose(['bottom-left', 'top-left'])
      : journal || collection
        ? choose(['top-left', 'top-right'])
        : choose([
            'bottom-left',
            'bottom-right',
            'top-left',
            'top-right'
          ]);

    if (getComputedStyle(el).position === 'static') {
      el.classList.add('rr-motion-relative');
    }

    el.classList.add('rr-motion-host');

    const artwork = illustration(kind);

    artwork.dataset.corner = corner;
    artwork.dataset.kind = kind;

    artwork.style.setProperty(
      '--rr-ink',
      choose(['#dce9c8', '#eaf0d9', '#b8d69a', '#f3efe0'])
    );

    artwork.style.setProperty(
      '--rr-petal',
      choose(['#f4d5c7', '#f5e6b7', '#f7efe1', '#e2c8df'])
    );

    artwork.style.setProperty(
      '--rr-fruit',
      choose(['#dcaa64', '#c78067', '#d5bd75'])
    );

    artwork.style.setProperty(
      '--rr-size',
      card
        ? `${random(43, 66)}px`
        : journal || collection
          ? `${random(63, 93)}px`
          : `${random(90, 148)}px`
    );

    el.appendChild(artwork);

    artwork.classList.add('rr-motion-visible');
  }

  function scan(scope = document) {
    const items = [
      ...(scope.matches?.(selectors) ? [scope] : []),
      ...scope.querySelectorAll(selectors)
    ];

    items.forEach(el => {
      if (processed.has(el)) return;

      processed.add(el);

      if (!el.querySelector('img')) return;

      if (el.closest(
        'dialog, header, footer, .cart-drawer, .quick-view'
      )) return;

      const section = el.closest('.shopify-section') || el;

      // Keep shopping cards particularly quiet on touch devices.
      if (compact.matches) {
        if (el.matches('.product-card__media')) return;
        if (compactSections.has(section)) return;

        compactSections.add(section);
      } else {
        const probability =
          el.matches('.product-card__media') ? .12 :
          el.matches('.botanical-collection-card__media') ? .35 :
          el.matches('.article-card__media') ? .5 : .75;

        if (Math.random() > probability) return;
      }

      if (window.MarketplaceReveal) {
        window.MarketplaceReveal.onEntrance(el, () => draw(el));
      } else {
        draw(el);
      }
    });
  }

  function start() {
    scan();

    const main = document.getElementById('MainContent');

    if (main) {
      const changes = new MutationObserver(records => {
        for (const record of records) {
          for (const node of record.addedNodes) {
            if (
              node.nodeType === 1 &&
              !(node instanceof SVGElement)
            ) {
              scan(node);
            }
          }

          for (const node of record.removedNodes) {
            if (node.nodeType !== 1 || node.isConnected) continue;
            window.MarketplaceReveal?.dispose(node);
            const media = [
              ...(node.matches(selectors) ? [node] : []),
              ...node.querySelectorAll(selectors)
            ];
            media.forEach(el => {
              if (!el.querySelector('.rr-motion-art')) processed.delete(el);
            });
          }
        }
      });

      changes.observe(main, {
        childList: true,
        subtree: true
      });
    }
  }

  document.addEventListener('shopify:section:load', event => {
    scan(event.target);
  });

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', start);
  } else {
    start();
  }
})();
