# Catalog enrichment — first release

## Scope

Native Shopify structured botanical content and a private
Excel-driven administrative workflow.

This release introduces:

- Botanical schema v3.
- Species and cultivar inheritance.
- Supplier relationships and role-aware attribution.
- Product form classification.
- Automated collection classification and discovery.
- Shared authenticated Admin API infrastructure.
- Workbook creation, validation, refresh and synchronization.
- Supplier availability intake.
- Draft product and variant creation.
- Creation receipt reconciliation.
- Guarded commercial and inventory maintenance.
- Approved image upload and assignment.
- Regression tests and read-only acceptance checks.

## Release verification

    python3 -m scripts.catalog acceptance

With Shopify credentials and private workbook:

    python3 -m scripts.catalog acceptance --live

## Operational workflow

See OPERATIONS.md for the daily workflow.

The master workbook is the operational editing interface.
Shopify is authoritative for live commerce.

Do not rebuild the workbook from staging after adding
operational data without first preserving that data.

## Required pilot before production use

1. Import a real supplier availability list.
2. Review botanical identities and pricing.
3. Create and activate missing botanical records.
4. Create one approved draft product with real variants.
5. Verify product, variants, costs, SKUs and relationships.
6. Reconcile the creation receipt into Excel.
7. Confirm duplicate creation is blocked.
8. Test commercial maintenance on the draft.
9. Test inventory activation and stock changes.
10. Upload and assign an authorized image.
11. Verify storefront rendering and collection discovery.
12. Review shipping eligibility, stock, permissions,
    attribution and publication before selling.

## Known release boundaries

- No automatic publication.
- Commercial maintenance and product media assignment
  are restricted to merchant-managed drafts.
- Supplier-reported quantities are not sellable quantities.
- Uncertain botanical identities require review.
- Missing responses after remote mutations require
  manual verification before retrying.
- Complex rich text and file references do not fully
  round-trip through Excel.
- Local file media uploads are not implemented.
- Workbook synchronization is not transactional.
- Workbook-changing commands must not run concurrently.
- Live mutation acceptance remains outstanding.

## Merge policy

Passing infrastructure acceptance means the branch is
eligible for code review and integration.

It does not certify that the supplier inventory pipeline
is production-ready or that the storefront is ready to launch.
