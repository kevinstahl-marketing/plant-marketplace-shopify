# Botanical marketplace development handoff

## Implemented

- Shared variant visibility policy.
- Botanical metaobject and metafield schema.
- Reusable species facts renderer.
- Reusable species care renderer.
- Product grower attribution.
- Related collection metafield support.
- Definition provisioning script.
- Theme editor configurable product editorial blocks.

## Architecture

Shopify owns commerce and storefront content.

The theme renders native Shopify metaobjects and metafields.

Administrative scripts are development tooling, not a hosted app.

Drupal remains responsible for the independent seller marketplace,
auctions and Stripe Connect payments.

## Outstanding provisioning blocker

Shopify CLI app execute requires an app configuration.

The definition discovery dry run stopped before querying the store.
No definitions or records were created.

Do not assume the provisioning script has been integration tested.

Resolve authenticated Admin API access before applying definitions.
Alternatively, create definitions manually through Shopify admin.

## Next development session

1. Resolve definition provisioning access.
2. Create and verify botanical definitions.
3. Create one real species record.
4. Create one real grower record.
5. Assign both records to a test product.
6. Configure the new product editorial blocks.
7. Verify custom.related_collections.
8. Implement dedicated species and grower pages.

## Outstanding storefront acceptance

- Collection card appearance.
- Gallery arrow spacing.
- Single imported variant suppression.
- Multi-variant selection.
- Quick Shop and cart purchasing.
- Responsive layouts and motion.
- Glass material contrast.

See docs/storefront-polish.md for the original checklist.

Do not publish before completing browser acceptance.
