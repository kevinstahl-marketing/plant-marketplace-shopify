# Rare and Rooted catalog development handoff

## Implemented

- Native Shopify botanical schema v3.
- Species, cultivar and supplier relationships.
- Cultivar-aware storefront inheritance.
- Product form classification.
- Supplier role-aware attribution.
- Managed smart collections and related collections.
- Authenticated Shopify Admin API client.
- Unified administrative CLI.
- Compact console output.
- Batched product retrieval.
- Record creation, activation and safe updates.
- Additive schema migrations.
- Excel workbook generation and validation.
- Explicit workbook synchronization selection.
- Initial automated regression tests.

## Verified catalog baseline

- 65 enriched Shopify products.
- 24 active species records.
- 14 active cultivar records.
- 7 active supplier records.
- 35 managed collection configurations.
- 34 related collection configurations.
- Schema v3 provisioned with no conflicts.

## Administrative commands

Install dependencies:

    python3 -m pip install -r requirements-catalog.txt

Inspect commands:

    python3 -m scripts.catalog --help

Validate workbook:

    python3 -m scripts.catalog workbook validate

Preview selected updates:

    python3 -m scripts.catalog sync

Apply selected updates:

    python3 -m scripts.catalog sync --apply

## Ownership

Shopify owns storefront commerce and structured content.

Drupal owns independent marketplace sellers, auctions,
settlements and Stripe Connect payment relationships.

The private workbook is the human-facing catalog management
interface. Generated CSV files are internal interchange data.

Never commit supplier costs, private inventory files,
credentials or the operational workbook.

## Remaining work

- Bulk supplier inventory ingestion.
- Product and variant creation.
- Inventory location and quantity synchronization.
- Pricing and shipping policies.
- Media management.
- Additional synchronization reliability tests.
- Browser acceptance and collection publication.

## Safety

Dry runs are the default.

Blank cells preserve existing content.

Existing commercial data must not be silently overwritten.

New supplier products should begin as drafts.

Never interpret unknown supplier quantities as available stock.

## Release completion

See RELEASE.md for current scope and acceptance requirements.
See OPERATIONS.md for the administrative workflow.

Run infrastructure acceptance before further catalog changes:

    python3 -m scripts.catalog acceptance --live

Real supplier ingestion, live mutation acceptance, inventory
activation, browser verification and publication are still
required before commercial rollout.
