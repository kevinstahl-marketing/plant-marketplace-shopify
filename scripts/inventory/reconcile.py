"""Reconcile verified Shopify draft receipts into the workbook."""

import argparse
import json
import sys

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from openpyxl import load_workbook

from scripts.shared.shopify_admin import ShopifyAdmin
from scripts.workbook.manager import DEFAULT_WORKBOOK
from scripts.inventory.intake import save_with_backup
from scripts.inventory.create_products import (
    stable_handle,
    stable_sku,
)


def read_receipts(path):
    products = {}

    with path.open(encoding="utf-8") as f:
        for line in f:
            product = json.loads(line)

            if product["handle"] in products:
                raise ValueError(
                    "Duplicate receipt product handle"
                )

            if product["status"] != "DRAFT":
                raise ValueError("Unexpected receipt status")

            products[product["handle"]] = product

    return products


def verify_live(admin, product):
    data = admin.graphql("""
      query Verify($id: ID!) {
        product(id: $id) {
          id
          handle
          status
          variants(first: 100) {
            nodes {
              id
              sku
              inventoryItem {
                id
                tracked
              }
            }
          }
        }
      }
    """, {"id": product["id"]})

    actual = data["product"]

    if (
        not actual
        or actual["handle"] != product["handle"]
        or actual["status"] != "DRAFT"
    ):
        raise ValueError(
            "Live product does not match receipt"
        )

    expected = {
        (v["id"], v["sku"])
        for v in product["variants"]["nodes"]
    }

    found = {
        (v["id"], v["sku"])
        for v in actual["variants"]["nodes"]
    }

    if expected != found:
        raise ValueError(
            "Live variants do not match receipt"
        )

    return actual


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--receipt", required=True, type=Path
    )

    parser.add_argument(
        "--file", type=Path,
        default=DEFAULT_WORKBOOK
    )

    parser.add_argument(
        "--apply", action="store_true"
    )

    args = parser.parse_args()

    products = read_receipts(args.receipt)

    admin = ShopifyAdmin()

    verified = {
        handle: verify_live(admin, product)
        for handle, product in products.items()
    }

    wb = load_workbook(args.file)
    ws = wb["Inventory"]

    headers = {
        cell.value: cell.column
        for cell in ws[1]
    }

    changes = []
    matched = set()
    unchanged = 0

    for number in range(2, ws.max_row + 1):
        row = {
            field: str(
                ws.cell(number, column).value or ""
            ).strip()
            for field, column in headers.items()
        }

        if not row.get("source_row_id"):
            continue

        if not (
            row.get("species_handle")
            or row.get("cultivar_handle")
            or row.get("product_handle")
        ):
            continue

        handle = stable_handle(row)

        if handle not in verified:
            continue

        sku = stable_sku(row, handle)
        product = verified[handle]

        variants = {
            v["sku"]: v
            for v in product["variants"]["nodes"]
        }

        if sku not in variants:
            raise ValueError(
                f"Receipt variant missing: {sku}"
            )

        variant = variants[sku]

        key = (handle, sku)

        if key in matched:
            raise ValueError(
                "Multiple workbook rows match receipt variant"
            )

        matched.add(key)

        values = {
            "product_handle": handle,
            "variant_sku": sku,
            "shopify_product_id": product["id"],
            "shopify_variant_id": variant["id"],
            "sync_action": "skip",
        }

        for field in [
            "shopify_product_id",
            "shopify_variant_id",
        ]:
            if (
                row.get(field)
                and row[field] != values[field]
            ):
                raise ValueError(
                    f"Existing ID conflict: {field}"
                )

        if all(
            row.get(field) == value
            for field, value in values.items()
        ):
            unchanged += 1
            continue

        changes.append((number, values))

    expected = {
        (handle, v["sku"])
        for handle, product in verified.items()
        for v in product["variants"]["nodes"]
    }

    if expected != matched:
        raise ValueError(
            "Not every receipt variant matched a workbook row"
        )

    print("Verified products:", len(verified))
    print("Matched variants:", len(matched))
    print("Workbook rows to update:", len(changes))
    print("Unchanged:", unchanged)

    if not args.apply:
        print("Dry run. Workbook unchanged.")
        return

    if not changes:
        print("Nothing to reconcile.")
        return

    for number, values in changes:
        for field, value in values.items():
            ws.cell(number, headers[field], value)

    save_with_backup(wb, args.file)

    print("Receipt reconciliation complete.")


if __name__ == "__main__":
    main()
