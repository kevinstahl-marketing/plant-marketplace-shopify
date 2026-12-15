"""Safely import approved botanical records into Shopify."""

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


SCHEMA = json.loads(
    (ROOT / "docs/content/schema.json").read_text()
)

DEFINITIONS = {
    item["type"]: item
    for item in SCHEMA["metaobjects"]
}

LOOKUP = """
query Lookup($handle: MetaobjectHandleInput!) {
  metaobjectByHandle(handle: $handle) {
    id
    handle
    type
    fields {
      key
      value
    }
    capabilities {
      publishable {
        status
      }
    }
  }
}
"""

CREATE = """
mutation Create($metaobject: MetaobjectCreateInput!) {
  metaobjectCreate(metaobject: $metaobject) {
    metaobject {
      id
      handle
    }
    userErrors {
      field
      message
    }
  }
}
"""


def lookup(admin, kind, handle):
    return admin.graphql(
        LOOKUP,
        {"handle": {
            "type": kind,
            "handle": handle,
        }},
    )["metaobjectByHandle"]


def rich_text(value):
    paragraphs = [
        paragraph.strip()
        for paragraph in value.split("\n\n")
        if paragraph.strip()
    ]

    return json.dumps({
        "type": "root",
        "children": [
            {
                "type": "paragraph",
                "children": [{
                    "type": "text",
                    "value": paragraph,
                }],
            }
            for paragraph in paragraphs
        ],
    }, ensure_ascii=False)


def convert_value(admin, field, value):
    kind = field["type"]

    if kind == "rich_text_field":
        return rich_text(value)

    if kind == "list.single_line_text_field":
        if value.startswith("["):
            items = json.loads(value)
            if not isinstance(items, list):
                raise ValueError("Expected JSON list")
            if not all(isinstance(x, str) for x in items):
                raise ValueError("Expected list of strings")
        else:
            items = value.split("|")

        return json.dumps([
            item.strip()
            for item in items
            if item.strip()
        ], ensure_ascii=False)

    if kind == "metaobject_reference":
        target = lookup(
            admin,
            field["reference_definition"],
            value,
        )

        if not target:
            raise ValueError(
                f"Missing reference: {value}"
            )

        return target["id"]

    if kind in ("single_line_text_field", "url"):
        return value

    raise ValueError(
        f"Unsupported populated field type: {kind}"
    )


def prepare_fields(admin, definition, row):
    fields = []

    for field in definition["fields"]:
        key = field["key"]

        column = (
            f"{key}_handle"
            if field["type"] == "metaobject_reference"
            else key
        )

        value = (row.get(column) or "").strip()

        if not value:
            if field.get("required"):
                raise ValueError(
                    f"Missing required field: {column}"
                )
            continue

        fields.append({
            "key": key,
            "value": convert_value(
                admin, field, value
            ),
        })

    return fields


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--type",
        required=True,
        choices=sorted(DEFINITIONS),
    )

    parser.add_argument(
        "--file",
        required=True,
        type=Path,
    )

    parser.add_argument(
        "--handle",
        action="append",
        default=[],
    )

    parser.add_argument(
        "--apply",
        action="store_true",
    )

    args = parser.parse_args()

    admin = ShopifyAdmin(
        store=os.environ.get("SHOPIFY_FLAG_STORE")
        or "unhg0x-fm.myshopify.com",
        version="2026-07",
    )
    definition = DEFINITIONS[args.type]

    with args.file.open(
        encoding="utf-8-sig",
        newline="",
    ) as file:
        rows = list(csv.DictReader(file))

    handles = set()
    plan = []
    errors = []
    skipped = 0
    existing = 0
    selected = set()

    print("Mode:", "APPLY" if args.apply else "DRY RUN")

    for row in rows:
        handle = (row.get("handle") or "").strip()

        if args.handle and handle not in args.handle:
            continue

        selected.add(handle)

        try:
            if None in row:
                raise ValueError("Malformed CSV row")

            if not re.fullmatch(
                r"[a-z0-9]+(?:-[a-z0-9]+)*",
                handle,
            ):
                raise ValueError("Invalid handle")

            if handle in handles:
                raise ValueError("Duplicate CSV handle")

            handles.add(handle)

            approved = (
                row.get("review_status") or ""
            ).strip().lower() == "approved"

            if not approved and handle not in args.handle:
                skipped += 1
                continue

            current = lookup(
                admin, args.type, handle
            )

            if current:
                existing += 1
                print("EXISTS", handle)
                continue

            fields = prepare_fields(
                admin, definition, row
            )

            plan.append({
                "type": args.type,
                "handle": handle,
                "fields": fields,
                "capabilities": {
                    "publishable": {
                        "status": "DRAFT"
                    }
                },
            })

            print(
                f"CREATE DRAFT {handle} "
                f"({len(fields)} fields)"
            )

        except ValueError as error:
            errors.append(f"{handle}: {error}")

    for handle in set(args.handle) - selected:
        errors.append(f"Handle not found: {handle}")

    print("\n=== SUMMARY ===")
    print("Create:", len(plan))
    print("Existing:", existing)
    print("Unapproved skipped:", skipped)
    print("Errors:", len(errors))

    if errors:
        for error in errors:
            print("ERROR", error)

        raise SystemExit("Validation failed.")

    if not args.apply:
        print("Dry run complete. No store changes made.")
        return

    for item in plan:
        result = admin.graphql(
            CREATE, {"metaobject": item}
        )["metaobjectCreate"]

        if result["userErrors"]:
            raise RuntimeError(
                json.dumps(result["userErrors"], indent=2)
            )

        print(
            "CREATED",
            result["metaobject"]["handle"],
            result["metaobject"]["id"],
            flush=True,
        )

    print("Import complete.")


if __name__ == "__main__":
    main()
