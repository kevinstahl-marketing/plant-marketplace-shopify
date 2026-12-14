# Botanical content infrastructure

The canonical local definition registry is `schema.json`.

## Data relationships

- Products reference a plant species and a grower.
- Articles can reference multiple species and growers.
- Collections can reference related collections.

## Provisioning

Inspect existing definitions:

    python3 scripts/content/provision_definitions.py

Create missing definitions on an authorized development store:

    python3 scripts/content/provision_definitions.py --apply

The script performs discovery before mutation, skips compatible
existing definitions, and stops when it detects incompatibilities.

It does not update or delete existing definitions. Creating a
definition can affect matching pre-existing unstructured metafields.

Shopify CLI restricts mutations to development stores. Production
stores require an appropriately authorized Admin API integration
or manual configuration in Shopify admin.

Online-store page capabilities and templates are a separate
deployment milestone.

## Storefront components

Species facts and Species care are available as configurable
product editorial blocks. They render assigned botanical records
and omit absent content on the customer-facing storefront.

Definitions alone do not create or assign botanical records.

## Related collections

Create the COLLECTION definition:

    custom.related_collections

Type: list.collection_reference

Assign related collections in Shopify admin, then configure the
Featured collections section to use the Related source.

## Acceptance

Verify species rendering, missing-data behavior, product assignment,
variant selection, Quick Shop, purchasing and collection relationships
before publishing the theme.
