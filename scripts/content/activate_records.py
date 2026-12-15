"""Activate approved botanical records."""

import argparse
import csv
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.shared.shopify_admin import ShopifyAdmin
from scripts.content.import_records import lookup

MUTATION = """
mutation Activate($id: ID!, $input: MetaobjectUpdateInput!) {
  metaobjectUpdate(id: $id, metaobject: $input) {
    metaobject {
      id
      handle
      capabilities {
        publishable { status }
      }
    }
    userErrors { field message }
  }
}
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--type",
        required=True,
        choices=["plant_species", "plant_cultivar", "grower"],
    )
    parser.add_argument("--file", required=True, type=Path)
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

    plans = []
    errors = []
    seen = set()
    active = 0
    skipped = 0

    print("Mode:", "APPLY" if args.apply else "DRY RUN")

    for row in rows:
        if row.get("review_status", "").strip().lower() != "approved":
            skipped += 1
            continue

        handle = row["handle"].strip()

        if not handle or handle in seen:
            errors.append(f"Invalid or duplicate handle: {handle}")
            continue

        seen.add(handle)

        record = lookup(admin, args.type, handle)

        if not record:
            errors.append(f"Missing record: {handle}")
            continue

        fields = {
            field["key"]: field["value"]
            for field in record["fields"]
        }

        identity_key = (
            "scientific_name"
            if args.type == "plant_species"
            else "name"
        )

        if fields.get(identity_key) != row.get(identity_key):
            errors.append(f"Identity mismatch: {handle}")
            continue

        if args.type == "plant_cultivar":
            parent_handle = row.get("species_handle", "").strip()
            parent_id = fields.get("species")

            if parent_handle:
                parent = lookup(
                    admin, "plant_species", parent_handle
                )

                if not parent or parent["id"] != parent_id:
                    errors.append(f"Parent mismatch: {handle}")
                    continue

                if parent["capabilities"]["publishable"]["status"] != "ACTIVE":
                    errors.append(f"Inactive parent: {handle}")
                    continue

            elif parent_id:
                errors.append(f"Unexpected parent: {handle}")
                continue

        status = record["capabilities"]["publishable"]["status"]

        if status == "ACTIVE":
            active += 1
            print("ALREADY ACTIVE", handle, flush=True)
            continue

        if status != "DRAFT":
            errors.append(f"Unexpected status: {handle}: {status}")
            continue

        plans.append(record)
        print("ACTIVATE", handle, flush=True)

    print("\n=== SUMMARY ===")
    print("To activate:", len(plans))
    print("Already active:", active)
    print("Skipped:", skipped)
    print("Errors:", len(errors))

    if errors:
        for error in errors:
            print("ERROR", error)
        raise SystemExit("Validation failed.")

    if not args.apply:
        print("Dry run complete. No store changes made.")
        return

    for record in plans:
        result = admin.graphql(MUTATION, {
            "id": record["id"],
            "input": {
                "capabilities": {
                    "publishable": {"status": "ACTIVE"}
                }
            },
        })["metaobjectUpdate"]

        if result["userErrors"]:
            raise RuntimeError(
                json.dumps(result["userErrors"])
            )

        updated = result["metaobject"]

        if updated["capabilities"]["publishable"]["status"] != "ACTIVE":
            raise RuntimeError("Activation verification failed")

        print("ACTIVE", updated["handle"], flush=True)

    print("Activation complete.")


if __name__ == "__main__":
    main()
