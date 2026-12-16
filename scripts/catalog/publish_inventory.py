"""Publish verified, stocked supplier products to the Online Store."""

import argparse
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook

from scripts.shared.shopify_admin import ShopifyAdmin
from scripts.workbook.manager import DEFAULT_WORKBOOK, workbook_data, validate
from scripts.inventory.intake import save_with_backup
from scripts.inventory.maintain import fetch_variant, build_plan, selected_rows


PUBLICATION = "gid://shopify/Publication/227838951523"

QUERY = """
query ProductReadiness($id: ID!, $publication: ID!) {
  product(id: $id) {
    id
    title
    handle
    status
    featuredMedia {
      mediaContentType
      status
    }
    variants(first: 100) {
      nodes { id }
      pageInfo { hasNextPage }
    }
    publishedOnPublication(publicationId: $publication)
    collections(first: 50) {
      nodes { id handle }
    }
  }
}
"""


def fetch_product(admin, product_id):
    return admin.graphql(
        QUERY,
        {"id": product_id, "publication": PUBLICATION}
    )["product"]


def check(result):
    if result["userErrors"]:
        raise RuntimeError(json.dumps(result["userErrors"], indent=2))
    return result


def publish(admin, product_id):
    result = check(admin.graphql("""
      mutation Publish($id: ID!, $publication: ID!) {
        publishablePublish(
          id: $id,
          input: [{publicationId: $publication}]
        ) {
          publishable {
            publishedOnPublication(publicationId: $publication)
          }
          userErrors { field message }
        }
      }
    """, {
        "id": product_id,
        "publication": PUBLICATION
    })["publishablePublish"])

    if not result["publishable"]["publishedOnPublication"]:
        raise RuntimeError("Publication verification failed")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    admin = ShopifyAdmin()

    scopes = {
        scope["handle"]
        for scope in admin.graphql("""
          {
            currentAppInstallation {
              accessScopes { handle }
            }
          }
        """)["currentAppInstallation"]["accessScopes"]
    }

    missing = {"read_publications", "write_publications"} - scopes

    if missing:
        raise SystemExit(f"Missing scopes: {missing}")

    data = workbook_data(DEFAULT_WORKBOOK)
    validate(data)

    groups = defaultdict(list)

    for row in selected_rows(data["Inventory"][1]):
        if (
            row["supplier_handle"] == "los-ebanos"
            and row["sync_action"] == "update-stock"
            and row["availability_status"] == "available"
            and int(row["sellable_quantity"]) > 0
        ):
            groups[row["shopify_product_id"]].append(row)

    planned = []

    for product_id, rows in groups.items():
        product = fetch_product(admin, product_id)

        if not product:
            raise RuntimeError("Product missing")

        if product["status"] not in ("DRAFT", "ACTIVE"):
            raise RuntimeError("Archived or unsupported product")

        media = product.get("featuredMedia") or {}

        if (
            media.get("mediaContentType") != "IMAGE"
            or media.get("status") != "READY"
        ):
            raise RuntimeError(f"Missing photography: {product['title']}")

        expected = {row["shopify_variant_id"] for row in rows}
        actual = {v["id"] for v in product["variants"]["nodes"]}

        if product["variants"]["pageInfo"]["hasNextPage"] or actual != expected:
            raise RuntimeError(f"Unexpected variants: {product['title']}")

        for row in rows:
            variant = fetch_variant(admin, row)

            if not variant:
                raise RuntimeError("Missing variant")

            # Allow safe resumption after a partially completed publication.
            if variant["product"]["status"] == "ACTIVE":
                variant = {
                    **variant,
                    "product": {
                        **variant["product"],
                        "status": "DRAFT",
                    }
                }

            if build_plan(row, variant) is not None:
                raise RuntimeError(f"Stock not verified: {row['variant_sku']}")

        planned.append(product)

        print(
            "READY:",
            product["title"],
            "| variants:", len(rows),
            "| status:", product["status"]
        )

    print("\nProducts ready:", len(planned))
    print("Variants verified:", sum(len(groups[p["id"]]) for p in planned))

    if not args.apply or not planned:
        print("No changes made.")
        return

    if input(
        "Confirm fulfillment and shipping are ready. Type PUBLISH: "
    ) != "PUBLISH":
        raise SystemExit("Cancelled.")

    receipt = Path("data/private") / (
        "inventory-publication-"
        + datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        + ".json"
    )

    receipt.write_text(json.dumps(planned, indent=2))
    print("Recovery record:", receipt)

    completed = set()

    for product in planned:
        product_id = product["id"]
        current = fetch_product(admin, product_id)

        if current["status"] == "DRAFT":
            check(admin.graphql("""
              mutation Activate($product: ProductUpdateInput!) {
                productUpdate(product: $product) {
                  product { id status }
                  userErrors { field message }
                }
              }
            """, {
                "product": {
                    "id": product_id,
                    "status": "ACTIVE"
                }
            })["productUpdate"])
        elif current["status"] != "ACTIVE":
            raise RuntimeError("Product status changed unexpectedly")

        if not current["publishedOnPublication"]:
            publish(admin, product_id)

        verified = fetch_product(admin, product_id)

        if (
            verified["status"] != "ACTIVE"
            or not verified["publishedOnPublication"]
        ):
            raise RuntimeError("Product verification failed")

        completed.add(product_id)
        print("PUBLISHED:", product["title"])

    wb = load_workbook(DEFAULT_WORKBOOK)

    ws = wb["Products"]
    headers = {cell.value: cell.column for cell in ws[1]}

    for cells in ws.iter_rows(min_row=2):
        if cells[headers["product_id"] - 1].value in completed:
            ws.cell(
                cells[0].row,
                headers["status"],
                "ACTIVE"
            )

    ws = wb["Inventory"]
    headers = {cell.value: cell.column for cell in ws[1]}

    verified_variants = {
        row["shopify_variant_id"]
        for product_id in completed
        for row in groups[product_id]
    }

    for cells in ws.iter_rows(min_row=2):
        variant_id = cells[headers["shopify_variant_id"] - 1].value

        if variant_id not in verified_variants:
            continue

        quantity = cells[headers["sellable_quantity"] - 1].value

        ws.cell(cells[0].row, headers["sync_action"], "skip")
        ws.cell(
            cells[0].row,
            headers["expected_available_quantity"],
            quantity
        )

    save_with_backup(wb, DEFAULT_WORKBOOK)
    validate(workbook_data(DEFAULT_WORKBOOK))

    print("\nPublished and verified:", len(completed))


if __name__ == "__main__":
    main()
