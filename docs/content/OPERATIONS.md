# Rare and Rooted catalog operations

The private Excel workbook is the primary human-facing
interface for catalog maintenance.

Shopify remains the authoritative source for live commerce.

## Installation

    python3 -m pip install -r requirements-catalog.txt

## Daily workflow

Refresh live records without overwriting local research:

    python3 -m scripts.catalog refresh

Apply the non-destructive refresh:

    python3 -m scripts.catalog refresh --apply

Validate workbook:

    python3 -m scripts.catalog workbook validate

Preview approved botanical or product updates:

    python3 -m scripts.catalog sync

Apply approved updates:

    python3 -m scripts.catalog sync --apply

Existing populated content is protected unless explicit
overwrite permission is provided.

## Supplier onboarding

Prepare source CSV using supplier-inventory.csv template.

Preview intake with a suggested 50 percent merchandise margin:

    python3 -m scripts.catalog intake --source SOURCE.csv --margin 0.5

Import into workbook:

    python3 -m scripts.catalog intake --source SOURCE.csv --margin 0.5 --apply

Review botanical identity, costs, prices, size, availability,
and product grouping before approving creation.

Register and activate missing botanical records before creating
products.

Preview selected draft products:

    python3 -m scripts.catalog inventory

Create a controlled single-product batch:

    python3 -m scripts.catalog inventory --apply --limit 1

Reconcile the returned receipt:

    python3 -m scripts.catalog reconcile --receipt RECEIPT.jsonl

    python3 -m scripts.catalog reconcile --receipt RECEIPT.jsonl --apply

## Commercial maintenance

Use update-price or update-stock actions on mapped Inventory rows.

Provide expected previous values and confirmed sellable stock.

    python3 -m scripts.catalog maintain

    python3 -m scripts.catalog maintain --apply

Maintenance currently supports managed draft products only.
Never equate supplier availability with owned sellable inventory.

## Media

Add approved source URL, usage rights, attribution, image URL,
alt text and destination to Media worksheet.

Select upload. Preview and apply:

    python3 -m scripts.catalog media

    python3 -m scripts.catalog media --apply

Wait until Shopify reports READY before selecting assign.

Display any legally required public attribution before publication.

## Backups

The master workbook, supplier costs, staging files, receipts,
and conflict reports are private and excluded from Git.

Download operational backups outside Codespaces.

Use refresh for routine maintenance. Rebuilding the workbook
from staging can omit newer edits and supplier inventory.

Do not run concurrent workbook-changing commands.

## Release limitations

- Live product creation and reconciliation require acceptance testing.
- Live commercial and stock mutations require acceptance testing.
- Inventory activation at fulfillment locations is separate.
- Published product maintenance is not enabled.
- Media mutations require acceptance testing.
- Refresh preserves conflicts rather than resolving them.
- Complex rich text, file references and collection references
  are not fully round-tripped through Excel.
- Partial batch recovery may require receipt reconciliation.
- No automatic storefront publication.
