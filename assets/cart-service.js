(() => {
  if (window.MarketplaceCart) return;

  const root = window.Shopify?.routes?.root || '/';

  let queue = Promise.resolve();

  function enqueue(operation) {
    const result = queue.then(operation);

    queue = result.catch(() => {});

    return result;
  }

  async function request(path, options = {}) {
    const response = await fetch(root + path, {
      ...options,
      headers: {
        Accept: 'application/json',
        ...options.headers
      }
    });

    const result = await response.json();

    if (!response.ok) {
      throw new Error(
        typeof result.description === 'string'
          ? result.description
          : result.message || `Cart request failed (${response.status}).`
      );
    }

    return result;
  }

  async function refresh() {
    const cart = await request('cart.js', {
      cache: 'no-store'
    });

    document.dispatchEvent(
      new CustomEvent('cart:updated', {
        detail: { cart }
      })
    );

    return cart;
  }

  async function mutate(path, options) {
    const result = await request(path, options);

    let cart = null;

    try {
      cart = await refresh();
    } catch (error) {
      console.warn('Cart updated, but refresh failed:', error);

      document.dispatchEvent(
        new CustomEvent('cart:refresh-error')
      );
    }

    return { result, cart };
  }

  window.MarketplaceCart = Object.freeze({
    get() {
      return enqueue(refresh);
    },

    add(formData) {
      return enqueue(async () => {
        const response = await mutate('cart/add.js', {
          method: 'POST',
          body: formData
        });

        document.dispatchEvent(
          new CustomEvent('cart:added', {
            detail: response
          })
        );

        return response;
      });
    },

    change(lineKey, quantity) {
      return enqueue(() =>
        mutate('cart/change.js', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json'
          },
          body: JSON.stringify({
            id: lineKey,
            quantity
          })
        })
      );
    }
  });
})();
