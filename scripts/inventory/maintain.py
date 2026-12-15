"""Maintain explicitly approved, merchant-managed supplier variants."""

import argparse
import json
import re
import sys
import uuid

from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.shared.shopify_admin import ShopifyAdmin
from scripts.workbook.manager import (
    DEFAULT_WORKBOOK,
    workbook_data,
    validate,
)
from scripts.inventory.create_products import money

LOCATION = "gid://shopify/Location/96490029155"

QUERY = """
query Variant($id: ID!, $location: ID!) {
  productVariant(id: $id) {
    id
    sku
    price
    inventoryPolicy
    product {
      id
      handle
      status
      tags
      supplier: metafield(
        namespace: "botanical", key: "grower"
      ) {
        reference {
          ... on Metaobject {
            handle
          }
        }
      }
    }
    inventoryItem {
      id
      tracked
      unitCost {
        amount
        currencyCode
      }
      inventoryLevel(locationId: $location) {
        id
        quantities(names: ["available"]) {
          name
          quantity
        }
      }
    }
  }
}
"""

PRICE_UPDATE = """
mutation Update(
  $product: ID!,
  $variants: [ProductVariantsBulkInput!]!
) {
  productVariantsBulkUpdate(
    productId: $product,
    variants: $variants,
    allowPartialUpdates: false
  ) {
    productVariants {
      id
      price
      inventoryItem {
        unitCost {
          amount
        }
      }
    }
    userErrors {
      field
      message
    }
  }
}
"""

STOCK_UPDATE = """
mutation SetStock(
  $input: InventorySetQuantitiesInput!,
  $key: String!
) {
  inventorySetQuantities(input: $input)
  @idempotent(key: $key) {
    inventoryAdjustmentGroup {
      reason
    }
    userErrors {
      code
      field
      message
    }
  }
}
"""


def quantity(value):
    if not re.fullmatch(r"[0-9]+", str(value)):
        raise ValueError("Invalid stock quantity")

    result = int(value)

    if result > 2147483647:
        raise ValueError("Stock exceeds integer limit")

    return result


def selected_rows(rows):
    selected = []
    seen = set()

    for row in rows:
        action = row.get("sync_action", "")

        if action not in (
            "", "skip", "create",
            "update-price", "update-stock",
        ):
            raise ValueError(
                f"Invalid maintenance action: {action}"
            )

        if action not in (
            "update-price", "update-stock"
        ):
            continue

        if row.get("review_status") != "approved":
            raise ValueError("Record is not approved")

        for key in [
            "shopify_product_id",
            "shopify_variant_id",
            "variant_sku",
            "product_handle",
            "supplier_handle",
        ]:
            if not row.get(key):
                raise ValueError(f"Missing {key}")

        identifier = row["shopify_variant_id"]

        if identifier in seen:
            raise ValueError("Duplicate variant selection")

        seen.add(identifier)
        selected.append(row)

    return selected


def verify_ownership(row, variant):
    if not variant:
        raise ValueError("Variant not found")

    product = variant["product"]

    if (
        variant["id"] != row["shopify_variant_id"]
        or product["id"] != row["shopify_product_id"]
        or variant["sku"] != row["variant_sku"]
        or product["handle"] != row["product_handle"]
    ):
        raise ValueError("Workbook identity mismatch")

    if not product["handle"].startswith("rr-"):
        raise ValueError("Not a managed supplier product")

    if not variant["sku"].startswith("RR-"):
        raise ValueError("Not a managed supplier SKU")

    if any(
        "collective" in tag.casefold()
        for tag in product["tags"]
    ):
        raise ValueError("Collective product protected")

    supplier = (
        (product.get("supplier") or {})
        .get("reference") or {}
    )

    if supplier.get("handle") != row["supplier_handle"]:
        raise ValueError("Supplier ownership mismatch")

    # Initial maintenance release is draft-only.
    if product["status"] != "DRAFT":
        raise ValueError(
            "Maintenance currently restricted to drafts"
        )


def build_plan(row, variant):
    verify_ownership(row, variant)

    action = row["sync_action"]
    inventory = variant["inventoryItem"]

    if action == "update-price":
        price = money(
            row.get("retail_price", ""),
            "retail price",
        )

        cost = money(
            row.get("wholesale_cost", ""),
            "wholesale cost",
        )

        if price <= cost:
            raise ValueError("Retail must exceed cost")

        current_price = Decimal(variant["price"])

        unit_cost = inventory.get("unitCost") or {}

        if unit_cost.get("currencyCode") != "USD":
            raise ValueError(
                "Missing cost or unexpected currency"
            )

        current_cost = Decimal(unit_cost["amount"])

        expected_price = money(
            row.get("expected_retail_price", ""),
            "expected retail price",
        )

        expected_cost = money(
            row.get("expected_wholesale_cost", ""),
            "expected wholesale cost",
        )

        if (
            current_price == price
            and current_cost == cost
        ):
            return None

        if (
            current_price != expected_price
            or current_cost != expected_cost
        ):
            raise ValueError("Stale commercial baseline")

        return {
            "action": action,
            "product": variant["product"]["id"],
            "variant": {
                "id": variant["id"],
                "price": str(price),
                "inventoryItem": {
                    "cost": str(cost),
                },
            },
        }

    if action == "update-stock":
        if not inventory["tracked"]:
            raise ValueError("Inventory is not tracked")

        if variant["inventoryPolicy"] != "DENY":
            raise ValueError("Overselling is enabled")

        desired = quantity(
            row.get("sellable_quantity", "")
        )

        expected = quantity(
            row.get("expected_available_quantity", "")
        )

        availability = row.get("availability_status")

        if desired > 0 and availability != "available":
            raise ValueError(
                "Positive stock requires confirmed availability"
            )

        reported = row.get("reported_quantity", "")

        if reported and desired > quantity(reported):
            raise ValueError(
                "Sellable stock exceeds reported stock"
            )

        level = inventory.get("inventoryLevel")

        if not level:
            raise ValueError(
                "Inventory item must first be activated "
                "at the fulfillment location"
            )

        current = next(
            q["quantity"]
            for q in level["quantities"]
            if q["name"] == "available"
        )

        if current == desired:
            return None

        if current != expected:
            raise ValueError("Stale stock baseline")

        return {
            "action": action,
            "input": {
                "name": "available",
                "reason": "correction",
                "quantities": [{
                    "inventoryItemId": inventory["id"],
                    "locationId": LOCATION,
                    "quantity": desired,
                    "changeFromQuantity": expected,
                }],
            },
        }

    raise ValueError("Unsupported maintenance action")


def fetch_variant(admin, row):
    return admin.graphql(
        QUERY,
        {
            "id": row["shopify_variant_id"],
            "location": LOCATION,
        },
    )["productVariant"]


def execute(admin, plan):
    if plan["action"] == "update-price":
        result = admin.graphql(
            PRICE_UPDATE,
            {
                "product": plan["product"],
                "variants": [plan["variant"]],
            },
        )["productVariantsBulkUpdate"]

    else:
        result = admin.graphql(
            STOCK_UPDATE,
            {
                "input": plan["input"],
                "key": str(uuid.uuid4()),
            },
        )["inventorySetQuantities"]

    if result["userErrors"]:
        raise RuntimeError(json.dumps(
            result["userErrors"], indent=2
        ))


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--file", type=Path,
        default=DEFAULT_WORKBOOK,
    )

    parser.add_argument(
        "--apply", action="store_true"
    )

    args = parser.parse_args()

    data = workbook_data(args.file)
    validate(data)

    rows = selected_rows(data["Inventory"][1])

    print("Selected maintenance rows:", len(rows))

    if not rows:
        print("Nothing selected. No Shopify changes.")
        return

    admin = ShopifyAdmin()
    plans = []

    for row in rows:
        variant = fetch_variant(admin, row)
        plan = build_plan(row, variant)

        if plan:
            plans.append((row, plan))

    print("Changes planned:", len(plans))
    print("Unchanged:", len(rows) - len(plans))

    if not args.apply:
        print("Dry run complete. No Shopify changes.")
        return

    for index, (row, plan) in enumerate(
        plans, start=1
    ):
        current = fetch_variant(admin, row)

        if build_plan(row, current) != plan:
            raise RuntimeError(
                "Variant changed after preflight"
            )

        execute(admin, plan)

        verified = fetch_variant(admin, row)

        if build_plan(row, verified) is not None:
            raise RuntimeError(
                "Maintenance verification failed"
            )

        if index % 25 == 0:
            print(f"Updated: {index}/{len(plans)}")

    print("Verified updates:", len(plans))


if __name__ == "__main__":
    main()
