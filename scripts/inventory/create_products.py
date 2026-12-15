"""Create approved supplier products as unpublished Shopify drafts."""

import argparse
import hashlib
import json
import re
import sys

from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.shared.shopify_admin import ShopifyAdmin
from scripts.content.import_records import lookup
from scripts.catalog.enrich_products import (
    allowed_tags,
    parse_tags,
)
from scripts.workbook.manager import (
    DEFAULT_WORKBOOK,
    workbook_data,
    validate,
)

VOCABULARY = json.loads(
    (ROOT / "scripts/catalog/vocabulary.json").read_text()
)

CREATE = """
mutation CreateDraft($input: ProductSetInput!) {
  productSet(input: $input, synchronous: true) {
    product {
      id
      handle
      status
      variants(first: 100) {
        nodes {
          id
          sku
          price
          inventoryItem {
            id
            tracked
          }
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

EXISTING = """
query ExistingProducts($after: String) {
  products(first: 100, after: $after) {
    nodes {
      id
      handle
    }
    pageInfo {
      hasNextPage
      endCursor
    }
  }
}
"""

EXISTING_SKUS = """
query ExistingVariants($after: String) {
  productVariants(first: 100, after: $after) {
    nodes {
      id
      sku
    }
    pageInfo {
      hasNextPage
      endCursor
    }
  }
}
"""


def slug(value):
    return re.sub(
        r"[^a-z0-9]+", "-", value.lower()
    ).strip("-")


def money(value, field):
    try:
        number = Decimal(value)

        if not number.is_finite():
            raise ValueError()

        if number <= 0:
            raise ValueError()

        if number != number.quantize(Decimal("0.01")):
            raise ValueError()

        return number

    except (InvalidOperation, ValueError):
        raise ValueError(
            f"Invalid {field}: {value}"
        ) from None


def stable_handle(row):
    if not (
        row.get("species_handle")
        or row.get("cultivar_handle")
    ):
        raise ValueError("Unresolved botanical identity")

    explicit = row.get("product_handle", "")

    if explicit:
        if not explicit.startswith("rr-"):
            raise ValueError(
                "Managed product handles must start with rr-"
            )
        if explicit != slug(explicit):
            raise ValueError("Invalid explicit product handle")
        return explicit

    identity = (
        row.get("cultivar_handle")
        or row.get("species_handle")
    )

    if not identity:
        raise ValueError("Unresolved botanical identity")

    return slug(
        f"rr-{row['supplier_handle']}-"
        f"{identity}-{row['product_form']}"
    )


def stable_sku(row, handle):
    explicit = row.get("variant_sku", "")

    if explicit:
        if not explicit.startswith("RR-"):
            raise ValueError(
                "Managed variant SKUs must start with RR-"
            )

        if len(explicit) > 64 or not re.fullmatch(
            r"[A-Za-z0-9._-]+", explicit
        ):
            raise ValueError("Invalid explicit variant SKU")
        return explicit

    identity = "|".join([
        handle,
        row["normalized_size"].casefold(),
    ])

    digest = hashlib.sha256(
        identity.encode()
    ).hexdigest()[:16].upper()

    return f"RR-{digest}"


def selected_inventory(rows):
    selected = []

    for row in rows:
        action = row.get("sync_action", "")

        if action not in (
            "", "skip", "create",
            "update-price", "update-stock",
        ):
            raise ValueError(
                f"Unsupported inventory action: {action}"
            )

        if action != "create":
            continue

        if row.get("review_status") != "approved":
            raise ValueError(
                "Selected inventory is not approved"
            )

        selected.append(row)

    return selected


def prepare(rows):
    grouped = defaultdict(list)
    seen_source = set()
    seen_skus = set()
    permitted_tags = allowed_tags()

    for row in rows:
        for field in [
            "supplier_handle",
            "source_row_id",
            "raw_plant_name",
            "normalized_size",
            "product_title",
            "product_form",
        ]:
            if not row.get(field):
                raise ValueError(
                    f"Missing required field: {field}"
                )

        if row["product_form"] not in VOCABULARY[
            "product_forms"
        ]:
            raise ValueError("Invalid product form")

        if row.get("shopify_product_id") or row.get(
            "shopify_variant_id"
        ):
            raise ValueError(
                "Already associated with Shopify"
            )

        if row.get("availability_status") != "available":
            raise ValueError(
                "Only explicitly available listings "
                "may be created"
            )

        source_key = (
            row["supplier_handle"],
            row["source_row_id"],
        )

        if source_key in seen_source:
            raise ValueError("Duplicate supplier source row")

        seen_source.add(source_key)

        cost = money(
            row.get("wholesale_cost", ""),
            "wholesale cost",
        )

        price = money(
            row.get("retail_price", ""),
            "retail price",
        )

        if price <= cost:
            raise ValueError(
                "Retail price must exceed wholesale cost"
            )

        quantity = row.get("reported_quantity", "")

        if quantity:
            if not re.fullmatch(r"[0-9]+", quantity):
                raise ValueError(
                    "Invalid reported quantity"
                )

        handle = stable_handle(row)
        sku = stable_sku(row, handle)

        if sku.casefold() in seen_skus:
            raise ValueError("Duplicate variant SKU")

        seen_skus.add(sku.casefold())

        tags = parse_tags(
            row.get("classification_tags", "")
        )

        if tags - permitted_tags:
            raise ValueError(
                f"Unknown classification tags: "
                f"{sorted(tags - permitted_tags)}"
            )

        grouped[handle].append({
            **row,
            "_handle": handle,
            "_sku": sku,
            "_cost": str(cost),
            "_price": str(price),
            "_tags": tags,
        })

    plans = []

    for handle, variants in grouped.items():
        first = variants[0]

        sizes = [
            row["normalized_size"].casefold()
            for row in variants
        ]

        if len(sizes) != len(set(sizes)):
            raise ValueError(
                f"{handle}: duplicate normalized sizes"
            )

        if len(variants) > 100:
            raise ValueError(
                f"{handle}: exceeds initial variant limit"
            )

        for row in variants:
            for key in [
                "supplier_handle",
                "species_handle",
                "cultivar_handle",
                "product_title",
                "product_form",
            ]:
                if row.get(key, "") != first.get(key, ""):
                    raise ValueError(
                        f"{handle}: inconsistent {key}"
                    )

            if row["_tags"] != first["_tags"]:
                raise ValueError(
                    f"{handle}: inconsistent tags"
                )

        plans.append({
            "handle": handle,
            "rows": variants,
        })

    return plans


def live_index(admin, query, connection, field):
    cursor = None
    values = set()

    while True:
        page = admin.graphql(
            query, {"after": cursor}
        )[connection]

        for node in page["nodes"]:
            value = node.get(field)

            if value:
                values.add(value.casefold())

        if not page["pageInfo"]["hasNextPage"]:
            return values

        cursor = page["pageInfo"]["endCursor"]


def resolve(admin, kind, handle, cache):
    if not handle:
        return None

    key = (kind, handle)

    if key not in cache:
        cache[key] = lookup(admin, kind, handle)

    record = cache[key]

    if not record:
        raise ValueError(
            f"Missing {kind}: {handle}"
        )

    if record["capabilities"]["publishable"][
        "status"
    ] != "ACTIVE":
        raise ValueError(
            f"Inactive {kind}: {handle}"
        )

    return record


def build_input(admin, plan, cache):
    rows = plan["rows"]
    first = rows[0]

    supplier = resolve(
        admin, "grower",
        first["supplier_handle"], cache
    )

    species = resolve(
        admin, "plant_species",
        first.get("species_handle"), cache
    )

    cultivar = resolve(
        admin, "plant_cultivar",
        first.get("cultivar_handle"), cache
    )

    if cultivar:
        parent = next((
            field["value"]
            for field in cultivar["fields"]
            if field["key"] == "species"
        ), None)

        if parent and (
            not species or parent != species["id"]
        ):
            raise ValueError(
                "Cultivar parent species mismatch"
            )

    vendor = next((
        field["value"]
        for field in supplier["fields"]
        if field["key"] == "name"
    ), None)

    if not vendor:
        raise ValueError("Supplier name missing")

    metafields = [{
        "namespace": "botanical",
        "key": "product_form",
        "type": "single_line_text_field",
        "value": first["product_form"],
    }]

    for key, record in [
        ("grower", supplier),
        ("species", species),
        ("cultivar", cultivar),
    ]:
        if record:
            metafields.append({
                "namespace": "botanical",
                "key": key,
                "type": "metaobject_reference",
                "value": record["id"],
            })

    variants = []

    for row in rows:
        inventory = {
            "sku": row["_sku"],
            "tracked": True,
            "requiresShipping": True,
            "cost": row["_cost"],
        }

        weight = row.get("shipping_weight", "")
        unit = row.get("weight_unit", "")

        if weight or unit:
            amount = money(weight, "shipping weight")

            units = {
                "lb": "POUNDS",
                "oz": "OUNCES",
                "kg": "KILOGRAMS",
                "g": "GRAMS",
            }

            if unit not in units:
                raise ValueError("Invalid weight unit")

            inventory["measurement"] = {
                "weight": {
                    "value": float(amount),
                    "unit": units[unit],
                }
            }

        variants.append({
            "optionValues": [{
                "optionName": "Size",
                "name": row["normalized_size"],
            }],
            "price": row["_price"],
            "inventoryItem": inventory,
            "inventoryPolicy": "DENY",
        })

    return {
        "title": first["product_title"],
        "handle": plan["handle"],
        "vendor": vendor,
        "status": "DRAFT",
        "tags": sorted(first["_tags"]),
        "metafields": metafields,
        "productOptions": [{
            "name": "Size",
            "position": 1,
            "values": [
                {"name": row["normalized_size"]}
                for row in rows
            ],
        }],
        "variants": variants,
    }


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--file", type=Path,
        default=DEFAULT_WORKBOOK,
    )

    parser.add_argument(
        "--apply", action="store_true"
    )

    parser.add_argument(
        "--limit", type=int
    )

    args = parser.parse_args()

    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")

    data = workbook_data(args.file)
    validate(data)

    rows = selected_inventory(data["Inventory"][1])
    plans = prepare(rows)

    print("\n=== INVENTORY PLAN ===")
    print("Selected inventory rows:", len(rows))
    print("Grouped products:", len(plans))

    if not plans:
        print("Nothing selected. No Shopify changes made.")
        return

    admin = ShopifyAdmin()

    existing = live_index(
        admin, EXISTING, "products", "handle"
    )

    skus = live_index(
        admin, EXISTING_SKUS, "productVariants", "sku"
    )

    cache = {}
    inputs = []

    # Preflight the entire selection before applying limits.
    for plan in plans:
        if plan["handle"].casefold() in existing:
            raise ValueError(
                f"Existing product blocked: {plan['handle']}"
            )

        for row in plan["rows"]:
            if row["_sku"].casefold() in skus:
                raise ValueError(
                    f"Existing SKU blocked: {row['_sku']}"
                )

        inputs.append(
            build_input(admin, plan, cache)
        )

    if args.limit is not None:
        inputs = inputs[:args.limit]

    print("Products ready:", len(inputs))
    print("Variants ready:", sum(
        len(item["variants"]) for item in inputs
    ))
    print("Publication: DRAFT")
    print("Inventory quantities: not imported")

    if not args.apply:
        print("Dry run complete. No Shopify changes made.")
        return

    # Preserve a durable creation receipt.
    from datetime import datetime, timezone

    stamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d-%H%M%S-%f")

    receipt = (
        ROOT / "data/private"
        / f"creation-receipt-{stamp}.jsonl"
    )

    receipt.parent.mkdir(
        parents=True, exist_ok=True
    )

    with receipt.open("x", encoding="utf-8") as output:
        for index, item in enumerate(inputs, start=1):

            # Recheck handles immediately before writing.
            current = admin.graphql("""
              query Existing($handle: String!) {
                productByIdentifier(
                  identifier: {handle: $handle}
                ) {
                  id
                }
              }
            """, {
                "handle": item["handle"]
            })["productByIdentifier"]

            if current:
                raise RuntimeError(
                    f"Product appeared after planning: "
                    f"{item['handle']}"
                )

            result = admin.graphql(
                CREATE, {"input": item}
            )["productSet"]

            if result["userErrors"]:
                raise RuntimeError(json.dumps(
                    result["userErrors"], indent=2
                ))

            product = result["product"]

            # Record results before verification.
            output.write(
                json.dumps(product) + "\n"
            )
            output.flush()

            if (
                product["status"] != "DRAFT"
                or product["handle"] != item["handle"]
            ):
                raise RuntimeError(
                    "Unexpected product creation result"
                )

            expected = {
                v["inventoryItem"]["sku"]
                for v in item["variants"]
            }

            actual = {
                v["sku"]
                for v in product["variants"]["nodes"]
            }

            if actual != expected:
                raise RuntimeError(
                    "Variant verification failed"
                )

            print(
                f"Created drafts: {index}/{len(inputs)}",
                flush=True,
            )

    print("Creation receipt:", receipt)
    print("Draft product creation complete.")


if __name__ == "__main__":
    main()
