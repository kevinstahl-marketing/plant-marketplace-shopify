# Marketplace Design System

## Ownership

- tokens.css: Shared design primitives.
- css-variables.liquid: Merchant configuration and color schemes.
- greenhouse.css: Environmental and atmospheric state.
- glass.css: Central glass material rendering.
- overlay.css: Shared overlay appearance and backdrop.
- controls.css: Reusable interactive controls.
- Component stylesheets: Geometry, spacing and layout.

## Glass materials

Clear, Mist, Cloudlight, Canopy and Shelter are shared
materials, not component-specific visual effects.

Components should consume glass-surface and the selected
material class rather than implementing their own blur,
opacity, tint or backdrop-filter.

Material colors must remain compatible with the active
Shopify color scheme.

## Atmospheric state

Atmosphere and material are independent dimensions.

Atmospheric inputs include:

- --greenhouse-light
- --greenhouse-mist
- --greenhouse-condensation

Future time-of-day, weather and mood effects should modify
environmental inputs centrally.

The glass renderer should consume those inputs and derive
effective material appearance without requiring individual
components to know the current atmospheric state.

Atmospheric changes must preserve readability, accessibility,
material hierarchy and reduced-transparency preferences.

Atmospheric glass modulation is intentionally deferred.

## Commerce components

Product pages and Quick View share purchasing components,
variant resolution, quantity controls and cart operations.

JavaScript should prefer semantic data attributes over
presentation classes.

Shopify remains authoritative for variant availability,
pricing, inventory and quantity rules.

Avoid duplicated purchase logic and per-card modal instances.

## Overlay appearance inheritance

Overlay components use overlay-appearance.liquid to resolve
their color scheme and glass material.

Material resolution:

1. Explicit component material, if selected.
2. Global overlay material when set to inherit.
3. Shelter as the fallback.

All resolved glass materials use the shared glass renderer.
Components must not introduce independent blur or opacity
engines.

Component geometry remains independent of material selection.

## Shared material typography

Glass typography is an optional material treatment.

Use glass-text for appropriate headings and navigation
labels inside glass surfaces. Do not apply decorative
etching indiscriminately to body copy, prices or inputs.

Merchant settings control activation and intensity.

## Shared interactive surfaces

Use ui-interactive for appropriate interactive rows and
navigation elements.

Interactive surfaces should consume interaction-ink and
interaction-surface when provided by their material.

Do not recreate hover, focus and selected-state colors
independently in each component.

## Directional control geometry

Directional buttons consume control-arrow.

Adjacent directional buttons can consume
control-arrow-group for merchant-configurable spacing.

Components retain ownership of control placement.

## Scroll reveal architecture

reveal.css and reveal.js own storefront entrance animations.

Global motion settings control style, duration, distance
and stagger. Supported sections can override the style.

Reveal targets:
- data-reveal-group: showcase carousel items.
- data-reveal-children: immediate content children.
- data-reveal: explicit individual targets.

Dynamic content consumers use MarketplaceReveal.refresh()
and MarketplaceReveal.dispose().

Content remains visible without JavaScript.
Reduced-motion preferences must be respected.
Avoid nested reveals and repeated horizontal entrances.
Primary purchase controls remain static.

## Collection resource ownership

botanical-collection-card.liquid accepts card_collection
as its explicit collection resource.

The card owns title, URL, product count and image resolution.
Sections own collection selection and ordering.

Related collection sources may fall back to manually
selected collections when metafield references are empty.

## Product card composition

product-card.liquid owns product presentation and actions.

listing-product-card.liquid resolves shared presentation
settings for listing and showcase consumers.

product-showcase-card.liquid owns the carousel item wrapper
and delegates card configuration to the listing adapter.

Compact card geometry responds to component width rather
than viewport width.

## Photographic treatment

card.css owns shared photographic scrims and vignettes.

Global photographic settings provide shared values.
Collection sections may retain explicit local overrides.

Preserve sufficient photographic contrast for overlay text.

## Shopping surface lifecycle

Shared drawers expose a dismissal lifecycle for transitioning
between navigation, Quick Shop and the cart.

Preserve focus restoration and avoid competing shopping
dialogs during transitions.
