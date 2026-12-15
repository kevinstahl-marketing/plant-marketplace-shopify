"""Export Shopify products for offline catalog enrichment."""

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.shared.shopify_admin import ShopifyAdmin


QUERY = """
query ExportProducts($after: String) {
  products(first: 100, after: $after) {
    nodes {
      id
      title
      handle
      vendor
      productType
      product_form: metafield(
        namespace: "botanical", key: "product_form"
      ) {
        value
      }
      status
      tags
      species: metafield(
        namespace: "botanical", key: "species"
      ) {
        reference {
          ... on Metaobject {
            handle
          }
        }
      }
      cultivar: metafield(
        namespace: "botanical", key: "cultivar"
      ) {
        reference {
          ... on Metaobject {
            handle
          }
        }
      }
      grower: metafield(
        namespace: "botanical", key: "grower"
      ) {
        reference {
          ... on Metaobject {
            handle
          }
        }
      }
    }
    pageInfo {
      hasNextPage
      endCursor
    }
  }
}
"""


def reference_handle(product, key):
    field = product.get(key) or {}
    reference = field.get("reference") or {}
    return reference.get("handle", "")


def fetch_products(admin):
    cursor = None

    while True:
        data = admin.graphql(
            QUERY, {"after": cursor}
        )

        connection = data["products"]

        yield from connection["nodes"]

        if not connection["pageInfo"]["hasNextPage"]:
            break

        cursor = connection["pageInfo"]["endCursor"]


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "data/staging/products-export.csv",
    )

    parser.add_argument(
        "--overwrite",
        action="store_true",
    )

    args = parser.parse_args()

    if args.output.exists() and not args.overwrite:
        raise SystemExit(
            "Output already exists. "
            "Use --overwrite to replace it."
        )

    products = list(fetch_products(ShopifyAdmin()))

    fields = [
        "product_id",
        "product_handle",
        "title",
        "vendor",
        "product_type",
        "status",
        "existing_tags",
        "species_handle",
        "cultivar_handle",
        "grower_handle",
        "product_form",
        "classification_tags",
        "review_status",
    ]

    args.output.parent.mkdir(
        parents=True, exist_ok=True
    )

    with args.output.open(
        "w",
        newline="",
        encoding="utf-8-sig",
    ) as file:
        writer = csv.DictWriter(
            file, fieldnames=fields
        )

        writer.writeheader()

        for product in products:
            writer.writerow({
                "product_id": product["id"],
                "product_handle": product["handle"],
                "title": product["title"],
                "vendor": product["vendor"],
                "product_type": product["productType"],
                "status": product["status"],
                "existing_tags": json.dumps(
                    product["tags"], ensure_ascii=False
                ),
                "species_handle": reference_handle(
                    product, "species"
                ),
                "cultivar_handle": reference_handle(
                    product, "cultivar"
                ),
                "grower_handle": reference_handle(
                    product, "grower"
                ),
                "product_form": (
                    product.get("product_form") or {}
                ).get("value", ""),
                "classification_tags": "",
                "review_status": "pending",
            })

    print(f"Exported {len(products)} products.")
    print(f"Output: {args.output}")


if __name__ == "__main__":
    main()
