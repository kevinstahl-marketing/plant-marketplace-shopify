# Marketplace content conventions

## Naming

- Machine identifiers use lowercase snake_case.
- Metaobject types use singular entity names.
- Display names use readable sentence case.
- Record handles use lowercase kebab-case.
- Reference fields use singular or plural names
  according to their cardinality.
- Liquid snippets and CSS component names use kebab-case.
- Existing identifiers must not be renamed casually.

## Namespaces

botanical:
  Botanical information and grower relationships.

custom:
  Existing general Shopify merchandising relationships.

Do not introduce additional namespaces without a
distinct ownership or functional requirement.

## Canonical entities

plant_species:
  Taxonomy and shared species-level characteristics.

plant_cultivar (planned):
  Cultivar-specific characteristics and species relationship.

grower:
  Public-facing grower identity and attribution.

product:
  Shopify commercial listing.

variant:
  Purchasable configuration of a Shopify product.

seller:
  Independent marketplace participant.
  Not interchangeable with a grower profile.

## Ownership

Shopify owns storefront products, variants, inventory,
orders and native storefront content.

Drupal owns independent seller accounts, auctions,
settlements and marketplace payment relationships.

Grower attribution does not imply payment ownership.

## Canonical registry

docs/content/schema.json is the current definition registry.

Storefront Liquid, provisioning scripts and documentation
must agree with this registry.

Existing definitions must be inspected before creation.
Never silently rename, replace or duplicate definitions.

## Planned records

Species handle example:
  ficus-carica

Cultivar handle example:
  ficus-carica-black-madeira

Grower handle example:
  madhouse-farm

These are naming examples, not provisioned records.

Do not use display names as permanent cross-platform IDs.
Maintain explicit external ID mappings when integrating
Shopify and Drupal.

## Schema evolution

Prefer additive changes.

Renaming or changing a field type requires an explicit
migration plan, compatibility review and data preservation.

Avoid duplicating botanical information across products
when it belongs to a shared species or cultivar record.
