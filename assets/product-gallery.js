(() => {
  if (window.MarketplaceProductGallery) return;

  window.MarketplaceProductGallery = {
    initialize(root) {
      let activateMedia = null;

      const gallery = root.querySelector('[data-product-gallery]');
      const viewport = gallery?.querySelector('[data-gallery-viewport]');

      if (gallery && viewport) {
        const slides = Array.from(
          gallery.querySelectorAll('[data-gallery-slide]')
        );

        const thumbnails = Array.from(
          gallery.querySelectorAll('[data-gallery-thumbnail]')
        );

        const dots = Array.from(
          gallery.querySelectorAll('[data-gallery-dot]')
        );

        const thumbnailStrip = gallery.querySelector(
          '[data-gallery-thumbnails]'
        );

        const previous = gallery.querySelector('[data-gallery-prev]');
        const next = gallery.querySelector('[data-gallery-next]');

        const reducedMotion = window.matchMedia(
          '(prefers-reduced-motion: reduce)'
        );

        const lifecycle = new AbortController();
        const signal = lifecycle.signal;

        let activeIndex = 0;
        let targetIndex = null;
        let scrollTimer = null;

        const normalize = index => {
          const count = slides.length;
          return count ? ((index % count) + count) % count : 0;
        };

        const motion = instant =>
          instant || reducedMotion.matches ? 'instant' : 'smooth';

        const revealThumbnail = (index, instant = false) => {
          const thumbnail = thumbnails[index];

          if (!thumbnailStrip || !thumbnail) return;

          const container = thumbnailStrip.getBoundingClientRect();
          const item = thumbnail.getBoundingClientRect();

          const vertical =
            getComputedStyle(thumbnailStrip).flexDirection === 'column';

          const inset = 4;

          let left = 0;
          let top = 0;

          if (vertical) {
            if (item.top < container.top + inset) {
              top = item.top - container.top - inset;
            } else if (item.bottom > container.bottom - inset) {
              top = item.bottom - container.bottom + inset;
            }
          } else {
            if (item.left < container.left + inset) {
              left = item.left - container.left - inset;
            } else if (item.right > container.right - inset) {
              left = item.right - container.right + inset;
            }
          }

          if (left || top) {
            thumbnailStrip.scrollBy({
              left,
              top,
              behavior: motion(instant)
            });
          }
        };

        const setActive = (index, instant = false) => {
          activeIndex = normalize(index);

          thumbnails.forEach((item, i) => {
            item.setAttribute(
              'aria-current',
              String(i === activeIndex)
            );
          });

          dots.forEach((item, i) => {
            item.setAttribute(
              'aria-current',
              String(i === activeIndex)
            );
          });

          if (previous) previous.disabled = slides.length < 2;
          if (next) next.disabled = slides.length < 2;

          revealThumbnail(activeIndex, instant);
        };

        const slideOffset = slide => {
          const bounds = viewport.getBoundingClientRect();
          const item = slide.getBoundingClientRect();

          const rtl = getComputedStyle(viewport).direction === 'rtl';

          return rtl
            ? item.right - bounds.right
            : item.left - bounds.left;
        };

        const nearestIndex = () => {
          let nearest = 0;
          let distance = Infinity;

          slides.forEach((slide, index) => {
            const difference = Math.abs(slideOffset(slide));

            if (difference < distance) {
              distance = difference;
              nearest = index;
            }
          });

          return nearest;
        };

        const settle = () => {
          clearTimeout(scrollTimer);
          scrollTimer = null;
          targetIndex = null;

          if (slides.length) setActive(nearestIndex());
        };

        const goTo = (index, instant = false) => {
          if (!slides.length) return;

          const normalized = normalize(index);

          const wrapping =
            index !== normalized ||
            Math.abs(normalized - activeIndex) > 1;

          const jump = instant || wrapping;

          clearTimeout(scrollTimer);

          targetIndex = normalized;

          setActive(normalized, jump);

          viewport.scrollBy({
            left: slideOffset(slides[normalized]),
            behavior: motion(jump)
          });

          scrollTimer = setTimeout(
            settle,
            jump || reducedMotion.matches ? 50 : 650
          );
        };

        thumbnails.forEach((item, index) => {
          item.addEventListener(
            'click',
            () => goTo(index),
            { signal }
          );
        });

        dots.forEach((item, index) => {
          item.addEventListener(
            'click',
            () => goTo(index),
            { signal }
          );
        });

        previous?.addEventListener('click', () => {
          goTo((targetIndex ?? activeIndex) - 1);
        }, { signal });

        next?.addEventListener('click', () => {
          goTo((targetIndex ?? activeIndex) + 1);
        }, { signal });

        viewport.addEventListener('scroll', () => {
          if (targetIndex !== null) return;

          clearTimeout(scrollTimer);
          scrollTimer = setTimeout(settle, 130);
        }, { passive: true, signal });

        viewport.addEventListener('pointerdown', () => {
          targetIndex = null;
          clearTimeout(scrollTimer);
        }, { passive: true, signal });

        if ('onscrollend' in viewport) {
          viewport.addEventListener('scrollend', () => {
            if (
              targetIndex !== null &&
              Math.abs(slideOffset(slides[targetIndex])) > 2
            ) return;

            settle();
          }, { signal });
        }

        activateMedia = mediaId => {
          if (!mediaId) return;

          const index = slides.findIndex(
            slide => String(slide.dataset.mediaId) === String(mediaId)
          );

          if (index !== -1) goTo(index, true);
        };

        root.addEventListener('product:dispose', () => {
          lifecycle.abort();
          clearTimeout(scrollTimer);
        }, { once: true });

        if (slides.length) setActive(0, true);
      }

      return { activateMedia };
    }
  };
})();
