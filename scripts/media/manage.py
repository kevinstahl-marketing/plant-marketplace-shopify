"""Manage approved Shopify media without replacing existing assets."""

import argparse
import hashlib
import json
import sys

from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from openpyxl import load_workbook

from scripts.shared.shopify_admin import ShopifyAdmin
from scripts.content.import_records import lookup
from scripts.inventory.intake import save_with_backup
from scripts.workbook.manager import (
    DEFAULT_WORKBOOK,
    workbook_data,
    validate,
)

CREATE = """
mutation Create($files: [FileCreateInput!]!) {
  fileCreate(files: $files) {
    files {
      id
      fileStatus
    }
    userErrors {
      field
      message
    }
  }
}
"""

ATTACH = """
mutation Attach($files: [FileUpdateInput!]!) {
  fileUpdate(files: $files) {
    files {
      id
      fileStatus
    }
    userErrors {
      field
      message
    }
  }
}
"""

METAOBJECT_UPDATE = """
mutation Assign($id: ID!, $input: MetaobjectUpdateInput!) {
  metaobjectUpdate(id: $id, metaobject: $input) {
    metaobject {
      id
      fields {
        key
        value
      }
    }
    userErrors {
      field
      message
    }
  }
}
"""

LICENSES = {
    "owned",
    "supplier-permission",
    "cc0",
    "public-domain",
    "cc-by",
    "cc-by-sa",
}


def selected_rows(rows):
    selected = []

    for row in rows:
        action = row.get("sync_action", "")

        if action not in ("", "skip", "upload", "assign"):
            raise ValueError("Invalid media action")

        if action == "skip" or not action:
            continue

        if row.get("review_status") != "approved":
            raise ValueError("Media record is not approved")

        if row.get("license") not in LICENSES:
            raise ValueError("Media usage rights not approved")

        for field in ["source_url", "attribution", "alt_text"]:
            if not row.get(field):
                raise ValueError(f"Missing media {field}")

        if action == "upload":
            parsed = urlparse(row.get("image_url", ""))

            if (
                parsed.scheme != "https"
                or not parsed.hostname
                or parsed.username
                or parsed.password
            ):
                raise ValueError("Image URL must be public HTTPS")

        if action == "assign":
            if not row.get("shopify_file_id", "").startswith(
                "gid://shopify/MediaImage/"
            ):
                raise ValueError("Missing valid Shopify image ID")

        selected.append(row)

    return selected


def destination(row):
    targets = [
        ("plant_species", row.get("species_handle")),
        ("plant_cultivar", row.get("cultivar_handle")),
        ("grower", row.get("supplier_handle")),
        ("product", row.get("product_handle")),
    ]

    chosen = [
        (kind, handle)
        for kind, handle in targets
        if handle
    ]

    if len(chosen) != 1:
        raise ValueError(
            "Specify exactly one media destination"
        )

    kind, handle = chosen[0]

    field = row.get("target_field") or "image"

    if kind == "grower":
        if field not in ("image", "logo"):
            raise ValueError("Invalid supplier image field")
    elif field != "image":
        raise ValueError("Invalid image field")

    return kind, handle, field


def filename(row):
    parsed = urlparse(row["image_url"])

    suffix = Path(parsed.path).suffix

    if suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp"):
        raise ValueError(
            "Image URL must identify a supported image format"
        )

    digest = hashlib.sha256(
        row["image_url"].encode()
    ).hexdigest()[:24]

    return f"rr-media-{digest}{suffix}"


def get_image(admin, identifier):
    return admin.graphql("""
      query Image($id: ID!) {
        node(id: $id) {
          ... on MediaImage {
            id
            fileStatus
          }
        }
      }
    """, {"id": identifier})["node"]


def find_file(admin, name):
    data = admin.graphql("""
      query File($query: String!) {
        files(first: 10, query: $query) {
          nodes {
            id
            fileStatus
          }
          pageInfo {
            hasNextPage
          }
        }
      }
    """, {"query": f"filename:{name}"})["files"]

    if (
        len(data["nodes"]) > 1
        or data["pageInfo"]["hasNextPage"]
    ):
        raise ValueError("Ambiguous existing media filename")

    return next(iter(data["nodes"]), None)


def get_product(admin, handle, file_id=None):
    data = admin.graphql("""
      query Product($handle: String!) {
        productByIdentifier(identifier: {handle: $handle}) {
          id
          handle
          status
          tags
          media(first: 100) {
            nodes {
              id
            }
            pageInfo {
              hasNextPage
            }
          }
        }
      }
    """, {"handle": handle})

    product = data["productByIdentifier"]

    if not product or product["handle"] != handle:
        raise ValueError("Product not found")

    if not handle.startswith("rr-"):
        raise ValueError("Only managed products supported")

    if product["status"] != "DRAFT":
        raise ValueError("Media assignment restricted to drafts")

    if any(
        "collective" in tag.casefold()
        for tag in product["tags"]
    ):
        raise ValueError("Collective product protected")

    if product["media"]["pageInfo"]["hasNextPage"]:
        raise ValueError("Product media exceeds initial limit")

    return product


def prepare_assignment(admin, row):
    kind, handle, field = destination(row)

    file_id = row["shopify_file_id"]
    image = get_image(admin, file_id)

    if not image or image["fileStatus"] != "READY":
        raise ValueError("Image is not ready for assignment")

    if kind == "product":
        product = get_product(admin, handle)

        if any(
            item["id"] == file_id
            for item in product["media"]["nodes"]
        ):
            return None

        return {
            "kind": "product",
            "id": product["id"],
            "handle": handle,
            "file_id": file_id,
        }

    record = lookup(admin, kind, handle)

    if not record:
        raise ValueError(f"Missing media destination: {handle}")

    current = next((
        f["value"]
        for f in record["fields"]
        if f["key"] == field
    ), None)

    if current == file_id:
        return None

    if current:
        raise ValueError(
            "Existing botanical image protected"
        )

    return {
        "kind": kind,
        "id": record["id"],
        "handle": handle,
        "field": field,
        "file_id": file_id,
    }


def checked_result(result):
    if result["userErrors"]:
        raise RuntimeError(json.dumps(
            result["userErrors"], indent=2
        ))

    return result


def assign(admin, plan):
    if plan["kind"] == "product":
        return checked_result(admin.graphql(
            ATTACH,
            {"files": [{
                "id": plan["file_id"],
                "referencesToAdd": [plan["id"]],
            }]},
        )["fileUpdate"])

    return checked_result(admin.graphql(
        METAOBJECT_UPDATE,
        {
            "id": plan["id"],
            "input": {
                "fields": [{
                    "key": plan["field"],
                    "value": plan["file_id"],
                }],
            },
        },
    )["metaobjectUpdate"])


def upload(admin, row):
    name = filename(row)

    existing = find_file(admin, name)

    if existing:
        if not existing["id"].startswith(
            "gid://shopify/MediaImage/"
        ):
            raise ValueError("Existing file is not an image")

        return existing

    result = checked_result(admin.graphql(
        CREATE,
        {"files": [{
            "originalSource": row["image_url"],
            "contentType": "IMAGE",
            "filename": name,
            "alt": row["alt_text"],
            "duplicateResolutionMode": "RAISE_ERROR",
        }]},
    )["fileCreate"])

    if len(result["files"]) != 1:
        raise RuntimeError("Unexpected media upload result")

    return result["files"][0]


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--file", type=Path,
        default=DEFAULT_WORKBOOK
    )

    parser.add_argument(
        "--apply", action="store_true"
    )

    args = parser.parse_args()

    data = workbook_data(args.file)
    validate(data)

    selected = selected_rows(data["Media"][1])

    print("Media records selected:", len(selected))

    if not selected:
        print("Nothing selected. No Shopify changes.")
        return

    admin = ShopifyAdmin()

    wb = load_workbook(args.file)
    ws = wb["Media"]

    headers = {
        cell.value: cell.column
        for cell in ws[1]
    }

    plans = []
    destinations = set()
    uploads = {}

    for number in range(2, ws.max_row + 1):
        row = {
            field: str(
                ws.cell(number, column).value or ""
            ).strip()
            for field, column in headers.items()
        }

        action = row.get("sync_action")

        if action not in ("upload", "assign"):
            continue

        target = destination(row)

        if target[0] != "product":
            if target in destinations:
                raise ValueError(
                    "Multiple images selected for one field"
                )

            destinations.add(target)

        if action == "upload":
            name = filename(row)

            if row.get("shopify_file_id"):
                raise ValueError("Media already has a file ID")

            if name in uploads:
                if uploads[name] != row["alt_text"]:
                    raise ValueError(
                        "Conflicting alt text for shared image"
                    )

            uploads[name] = row["alt_text"]

            existing = find_file(admin, name)

            plans.append((
                number, row, existing
            ))

        else:
            plans.append((
                number, row,
                prepare_assignment(admin, row)
            ))

    print("Media operations planned:", len(plans))
    print("Unique upload sources:", len(uploads))

    if not args.apply:
        print("Dry run complete. No Shopify changes.")
        return

    from datetime import datetime, timezone

    stamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d-%H%M%S-%f")

    receipt = ROOT / "data/private" / (
        f"media-receipt-{stamp}.jsonl"
    )

    completed = 0

    with receipt.open("x", encoding="utf-8") as journal:
        for number, row, plan in plans:

            if row["sync_action"] == "upload":
                image = upload(admin, row)

                journal.write(json.dumps({
                    "operation": "upload",
                    "filename": filename(row),
                    "image": image,
                    "row": number,
                }) + "\n")

                journal.flush()

                ws.cell(
                    number, headers["shopify_file_id"],
                    image["id"]
                )

                ws.cell(
                    number, headers["file_status"],
                    image["fileStatus"]
                )

                # Assignment is a separate approval step.
                ws.cell(
                    number, headers["sync_action"], "skip"
                )

            else:
                current = prepare_assignment(admin, row)

                if current != plan:
                    raise RuntimeError(
                        "Media destination changed after preflight"
                    )

                if plan:
                    assign(admin, plan)

                    journal.write(json.dumps({
                        "operation": "assign",
                        "plan": plan,
                        "row": number,
                    }) + "\n")

                    journal.flush()

                    if prepare_assignment(admin, row) is not None:
                        raise RuntimeError(
                            "Image assignment not yet verified"
                        )

                ws.cell(
                    number, headers["file_status"], "READY"
                )

                ws.cell(
                    number, headers["sync_action"], "skip"
                )

            save_with_backup(wb, args.file)

            completed += 1

    print("Completed media operations:", completed)
    print("Receipt:", receipt)


if __name__ == "__main__":
    main()
