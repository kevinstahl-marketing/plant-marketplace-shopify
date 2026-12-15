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



UPDATE = """
mutation UpdateRecord($id: ID!, $input: MetaobjectUpdateInput!) {
  metaobjectUpdate(id: $id, metaobject: $input) {
    metaobject { id handle fields { key value } }
    userErrors { field message }
  }
}
"""


def equivalent(field, current, desired):
    if current == desired:
        return True

    if current is None:
        return False

    kind = field["type"]

    if kind.startswith("list.") or kind == "rich_text_field":
        try:
            return json.loads(current) == json.loads(desired)
        except (ValueError, TypeError):
            return False

    return False


def prepare_updates(admin, definition, row, current, overwrite=False):
    existing = {
        field["key"]: field["value"]
        for field in current["fields"]
    }

    protected = {
        definition["display_name_key"],
        "species",
        "genus",
    }

    changes = []

    for field in definition["fields"]:
        key = field["key"]

        column = (
            f"{key}_handle"
            if field["type"] == "metaobject_reference"
            else key
        )

        raw = (row.get(column) or "").strip()

        if not raw:
            continue

        desired = convert_value(admin, field, raw)
        previous = existing.get(key)

        if equivalent(field, previous, desired):
            continue

        if key in protected:
            raise ValueError(
                f"Protected identity field: {key}"
            )

        if previous not in (None, "") and not overwrite:
            raise ValueError(
                f"Populated field requires --overwrite: {key}"
            )

        changes.append({
            "key": key,
            "value": desired,
        })

    return changes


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

    if field["key"] == "partner_type":
        vocabulary = json.loads(
            (ROOT / "scripts/catalog/vocabulary.json").read_text()
        )

        if value not in vocabulary["partner_types"]:
            raise ValueError(f"Invalid partner type: {value}")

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

    parser.add_argument("--update", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    if args.overwrite and not args.update:
        parser.error("--overwrite requires --update")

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
    updates = []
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

            if not approved and (
                args.update or handle not in args.handle
            ):
                skipped += 1
                continue

            current = lookup(
                admin, args.type, handle
            )

            if current:
                if args.update:
                    fields = prepare_updates(
                        admin, definition, row,
                        current, args.overwrite
                    )

                    if fields:
                        updates.append({
                            "id": current["id"],
                            "handle": handle,
                            "fields": fields,
                        })
                        print("UPDATE", handle, len(fields), "fields")
                    else:
                        print("UNCHANGED", handle)
                else:
                    existing += 1
                    print("EXISTS", handle)
                continue

            if args.update:
                raise ValueError("Record does not exist")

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
    print("Update:", len(updates))
    print("Fields to update:", sum(
        len(item["fields"]) for item in updates
    ))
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

    for item in updates:
        current = lookup(admin, args.type, item["handle"])

        if not current or current["id"] != item["id"]:
            raise RuntimeError("Record identity changed")

        row = next(
            r for r in rows
            if r["handle"].strip() == item["handle"]
        )

        fields = prepare_updates(
            admin, definition, row, current, args.overwrite
        )

        if fields != item["fields"]:
            raise RuntimeError(
                "Record changed after planning; rerun dry run"
            )

        result = admin.graphql(UPDATE, {
            "id": item["id"],
            "input": {"fields": fields},
        })["metaobjectUpdate"]

        if result["userErrors"]:
            raise RuntimeError(json.dumps(result["userErrors"]))

        actual = {
            f["key"]: f["value"]
            for f in result["metaobject"]["fields"]
        }

        definitions = {
            f["key"]: f for f in definition["fields"]
        }

        for field in fields:
            if not equivalent(
                definitions[field["key"]],
                actual.get(field["key"]),
                field["value"],
            ):
                raise RuntimeError("Update verification failed")

        print("UPDATED", item["handle"], flush=True)

    print("Import complete.")


if __name__ == "__main__":
    main()
