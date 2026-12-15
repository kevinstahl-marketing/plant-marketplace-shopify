"""Assign reviewed botanical relationships and classification tags."""

import argparse
import csv
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.shared.shopify_admin import ShopifyAdmin
from scripts.content.import_records import lookup


VOCABULARY = json.loads(
    (ROOT / "scripts/catalog/vocabulary.json").read_text()
)

TYPES = {
    "species": "plant_species",
    "cultivar": "plant_cultivar",
    "grower": "grower",
}

PRODUCT_QUERY = """
query Products($ids: [ID!]!) {
  nodes(ids: $ids) {
    ... on Product {
    id
    title
    handle
    tags
    species: metafield(namespace: "botanical", key: "species") {
      value
    }
    cultivar: metafield(namespace: "botanical", key: "cultivar") {
      value
    }
    grower: metafield(namespace: "botanical", key: "grower") {
      value
    }
    product_form: metafield(
      namespace: "botanical", key: "product_form"
    ) {
      value
    }
    }
  }
}
"""

SET_REFERENCES = """
mutation SetReferences($fields: [MetafieldsSetInput!]!) {
  metafieldsSet(metafields: $fields) {
    metafields { id key value }
    userErrors { field message }
  }
}
"""

ADD_TAGS = """
mutation AddTags($id: ID!, $tags: [String!]!) {
  tagsAdd(id: $id, tags: $tags) {
    node { id }
    userErrors { field message }
  }
}
"""


def allowed_tags():
    registry = json.loads(
        (ROOT / "scripts/catalog/collections.json").read_text()
    )

    result = set()

    for item in registry:
        result.update(item.get("tags") or [item["tag"]])

    return result


def parse_tags(value):
    value = value.strip()

    if not value:
        return set()

    if value.startswith("["):
        values = json.loads(value)

        if not isinstance(values, list):
            raise ValueError("Expected a list of tags")
    else:
        values = re.split(r"[|,;]", value)

    if not all(isinstance(x, str) for x in values):
        raise ValueError("Invalid tag values")

    return {x.strip() for x in values if x.strip()}


def check_result(result):
    if result["userErrors"]:
        raise RuntimeError(
            json.dumps(result["userErrors"], indent=2)
        )


def fetch_products(admin, ids, batch_size=50):
    products = {}
    ids = list(dict.fromkeys(ids))

    for offset in range(0, len(ids), batch_size):
        batch = ids[offset:offset + batch_size]

        nodes = admin.graphql(
            PRODUCT_QUERY, {"ids": batch}
        )["nodes"]

        for node in nodes:
            if node and node.get("id"):
                products[node["id"]] = node

        print(
            f"Fetched products: "
            f"{min(offset + batch_size, len(ids))}/{len(ids)}",
            flush=True,
        )

    return products


def prepare(admin, row, permitted, cache, products):
    product_id = row["product_id"]
    product = products.get(product_id)

    if not product:
        raise ValueError("Product not found")

    if product["handle"] != row["product_handle"]:
        raise ValueError("Product handle mismatch")

    fields = []
    records = {}

    for key, kind in TYPES.items():
        handle = (row.get(f"{key}_handle") or "").strip()

        if not handle:
            continue

        cache_key = (kind, handle)

        if cache_key not in cache:
            cache[cache_key] = lookup(admin, kind, handle)

        record = cache[cache_key]

        if not record:
            raise ValueError(f"Missing {key}: {handle}")

        status = record["capabilities"]["publishable"]["status"]

        if status != "ACTIVE":
            raise ValueError(f"Inactive {key}: {handle}")

        records[key] = record
        current = product.get(key)

        if current:
            if current["value"] != record["id"]:
                raise ValueError(
                    f"Existing {key} reference conflicts"
                )
            continue

        fields.append({
            "ownerId": product_id,
            "namespace": "botanical",
            "key": key,
            "type": "metaobject_reference",
            "value": record["id"],
            "compareDigest": None,
        })

    if "cultivar" in records:
        parent = next(
            (
                field["value"]
                for field in records["cultivar"]["fields"]
                if field["key"] == "species"
            ),
            None,
        )

        species_id = (
            records["species"]["id"]
            if "species" in records
            else (product.get("species") or {}).get("value")
        )

        if parent and parent != species_id:
            raise ValueError("Cultivar parent species mismatch")

    if "species" in records and "cultivar" not in records:
        current = product.get("cultivar")

        if current:
            raise ValueError(
                "Include existing cultivar when assigning species"
            )

    form = (row.get("product_form") or "").strip()

    if form:
        if form not in VOCABULARY["product_forms"]:
            raise ValueError(f"Invalid product form: {form}")

        current_form = product.get("product_form")

        if current_form:
            if current_form["value"] != form:
                raise ValueError("Existing product form conflicts")
        else:
            fields.append({
                "ownerId": product_id,
                "namespace": "botanical",
                "key": "product_form",
                "type": "single_line_text_field",
                "value": form,
                "compareDigest": None,
            })

    tags = parse_tags(
        row.get("classification_tags") or ""
    )

    unknown = tags - permitted

    if unknown:
        raise ValueError(
            f"Unknown classification tags: {sorted(unknown)}"
        )

    existing_tags = {
        tag.casefold() for tag in product["tags"]
    }

    return {
        "id": product_id,
        "title": product["title"],
        "fields": fields,
        "tags": sorted(
            tag for tag in tags
            if tag.casefold() not in existing_tags
        ),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", required=True, type=Path)
    parser.add_argument("--handle", action="append", default=[])
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    admin = ShopifyAdmin(
        store=os.environ.get("SHOPIFY_FLAG_STORE")
        or "unhg0x-fm.myshopify.com",
        version="2026-07",
    )

    with args.file.open(
        encoding="utf-8-sig", newline=""
    ) as file:
        rows = list(csv.DictReader(file))

    permitted = allowed_tags()
    cache = {}
    plans = []
    errors = []
    seen = set()
    selected = set()
    skipped = 0

    print("Mode:", "APPLY" if args.apply else "DRY RUN")

    product_ids = [
        row["product_id"]
        for row in rows
        if row.get("product_id")
        and (
            not args.handle
            or row.get("product_handle") in args.handle
        )
        and (
            (row.get("review_status") or "").strip().lower()
            == "approved"
            or (args.handle and not args.apply)
        )
    ]

    products = fetch_products(admin, product_ids)

    for row in rows:
        handle = row.get("product_handle", "")

        if args.handle and handle not in args.handle:
            continue

        selected.add(handle)

        approved = (
            row.get("review_status") or ""
        ).strip().lower() == "approved"

        if not approved:
            if args.apply:
                skipped += 1
                continue

            if not args.handle:
                skipped += 1
                continue

        try:
            if None in row or None in row.values():
                raise ValueError("Malformed CSV row")

            if row["product_id"] in seen:
                raise ValueError("Duplicate product ID")

            seen.add(row["product_id"])

            plan = prepare(admin, row, permitted, cache, products)

            if plan["fields"] or plan["tags"]:
                plans.append(plan)
                print(
                    "PLAN", plan["title"],
                    f"| {len(plan['fields'])} references",
                    f"| tags: {plan['tags']}",
                )
            else:
                print("UNCHANGED", plan["title"])

        except (ValueError, KeyError) as error:
            errors.append(f"{handle}: {error}")

    for handle in set(args.handle) - selected:
        errors.append(f"Product not found in CSV: {handle}")

    print("\n=== SUMMARY ===")
    print("Products to enrich:", len(plans))
    print("Unapproved skipped:", skipped)
    print("Errors:", len(errors))

    if errors:
        for error in errors:
            print("ERROR", error)

        raise SystemExit("Validation failed")

    if not args.apply:
        print("Dry run complete. No store changes made.")
        return

    for plan in plans:
        if plan["fields"]:
            result = admin.graphql(
                SET_REFERENCES,
                {"fields": plan["fields"]},
            )["metafieldsSet"]

            check_result(result)

        if plan["tags"]:
            result = admin.graphql(
                ADD_TAGS,
                {"id": plan["id"], "tags": plan["tags"]},
            )["tagsAdd"]

            check_result(result)

        print("COMPLETE", plan["title"], flush=True)

    print("Enrichment complete.")


if __name__ == "__main__":
    main()
