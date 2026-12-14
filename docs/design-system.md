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
