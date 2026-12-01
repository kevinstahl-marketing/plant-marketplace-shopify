if (!customElements.get('quantity-input')) {
  customElements.define('quantity-input', class extends HTMLElement {
    connectedCallback() {
      if (this.lifecycle) return;

      this.input = this.querySelector('input[type="number"]');
      this.decrease = this.querySelector('[data-quantity-decrease]');
      this.increase = this.querySelector('[data-quantity-increase]');

      if (!this.input || !this.decrease || !this.increase) return;

      this.lifecycle = new AbortController();

      const signal = this.lifecycle.signal;

      this.decrease.addEventListener(
        'click',
        () => this.step(-1),
        { signal }
      );

      this.increase.addEventListener(
        'click',
        () => this.step(1),
        { signal }
      );

      this.input.addEventListener(
        'input',
        () => this.update(),
        { signal }
      );

      this.input.addEventListener(
        'change',
        () => this.update(),
        { signal }
      );

      this.observer = new MutationObserver(() => this.update());

      this.observer.observe(this.input, {
        attributes: true,
        attributeFilter: ['min', 'max', 'step', 'disabled']
      });

      this.decrease.hidden = false;
      this.increase.hidden = false;

      this.setAttribute('data-enhanced', '');
      this.update();
    }

    disconnectedCallback() {
      this.lifecycle?.abort();
      this.observer?.disconnect();
      this.lifecycle = null;
    }

    step(direction) {
      if (this.input.disabled) return;

      const previous = this.input.value;

      if (!Number.isFinite(this.input.valueAsNumber)) {
        this.input.value = this.input.min || '1';
      } else if (direction > 0) {
        this.input.stepUp();
      } else {
        this.input.stepDown();
      }

      this.update();

      if (previous !== this.input.value) {
        this.input.dispatchEvent(
          new Event('input', { bubbles: true })
        );

        this.input.dispatchEvent(
          new Event('change', { bubbles: true })
        );
      }
    }

    update() {
      const value = this.input.valueAsNumber;
      const min = Number(this.input.min || 1);

      const max = this.input.max === ''
        ? Infinity
        : Number(this.input.max);

      const disabled = this.input.disabled;
      const valid = Number.isFinite(value);

      this.decrease.disabled =
        disabled || !valid || value <= min;

      this.increase.disabled =
        disabled || (valid && value >= max);
    }
  });
}
