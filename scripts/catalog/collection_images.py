"""Assign approved catalog photography to native collections."""

import argparse
import json
from pathlib import Path
from collections import defaultdict
from datetime import datetime

from scripts.shared.shopify_admin import ShopifyAdmin
from scripts.workbook.manager import DEFAULT_WORKBOOK, workbook_data

parser = argparse.ArgumentParser()
parser.add_argument("--apply", action="store_true")
args = parser.parse_args()

admin = ShopifyAdmin()

registry = json.loads(
    Path("scripts/catalog/collections.json").read_text()
)

managed = {r["handle"] for r in registry}

licenses = {
    "owned", "cc0", "public-domain", "cc-by", "cc-by-sa"
}

approved = defaultdict(list)

for row in workbook_data(DEFAULT_WORKBOOK)["Media"][1]:
    if (
        row.get("review_status") == "approved"
        and row.get("license") in licenses
        and row.get("shopify_file_id")
        and row.get("attribution")
        and row.get("source_url", "").startswith("https://")
    ):
        approved[row["shopify_file_id"]].append(row)

collections = {}
cursor = None

while True:
    page = admin.graphql("""
    query Collections($after: String) {
      collections(first: 100, after: $after) {
        nodes {
          id handle title
          image { id url }
          previous: metafield(
            namespace: "custom",
            key: "collection_image_asset"
          ) { value }
        }
        pageInfo { hasNextPage endCursor }
      }
    }
    """, {"after": cursor})["collections"]

    for c in page["nodes"]:
        if c["handle"] in managed:
            collections[c["handle"]] = c

    if not page["pageInfo"]["hasNextPage"]:
        break

    cursor = page["pageInfo"]["endCursor"]

candidates = defaultdict(list)
cursor = None

while True:
    page = admin.graphql("""
    query Products($after: String) {
      products(first: 10, after: $after) {
        nodes {
          id title handle status
          collections(first: 50) {
            nodes { handle }
          }
          media(first: 10) {
            nodes {
              id
              ... on MediaImage {
                image { url width height }
              }
            }
          }
        }
        pageInfo { hasNextPage endCursor }
      }
    }
    """, {"after": cursor})["products"]

    for p in page["nodes"]:
        if p["status"] not in ("ACTIVE", "DRAFT"):
            continue

        for media in p["media"]["nodes"]:
            image = media.get("image")

            if not image or media["id"] not in approved:
                continue

            records = approved[media["id"]]

            record = next(
                (
                    r for r in records
                    if r.get("product_handle") == p["handle"]
                ),
                records[0],
            )

            w = image.get("width") or 0
            h = image.get("height") or 0

            if min(w, h) < 500:
                continue

            score = (
                min(w, h)
                + (500 if p["status"] == "ACTIVE" else 0)
                + (200 if w >= h else 0)
            )

            for c in p["collections"]["nodes"]:
                if c["handle"] not in managed:
                    continue

                candidates[c["handle"]].append({
                    "asset": media["id"],
                    "url": image["url"],
                    "product": p["title"],
                    "score": score,
                    "credit": " ".join(
                        record["attribution"].split()
                    ),
                    "license": record["license"],
                    "source": record["source_url"],
                })

    if not page["pageInfo"]["hasNextPage"]:
        break

    cursor = page["pageInfo"]["endCursor"]

used = {
    c["previous"]["value"]
    for c in collections.values()
    if c.get("previous")
}

plans = []

for handle, c in sorted(
    collections.items(),
    key=lambda item: len(candidates[item[0]])
):
    if c["image"]:
        print("PRESERVE:", c["title"])
        continue

    choices = [
        item for item in candidates[handle]
        if item["asset"] not in used
    ]

    if not choices:
        print("NEEDS PHOTO:", c["title"])
        continue

    best = max(choices, key=lambda item: item["score"])
    used.add(best["asset"])

    plans.append({
        "id": c["id"],
        "title": c["title"],
        **best,
    })

    print("ASSIGN:", c["title"], "<-", best["product"])

print("\nImages planned:", len(plans))

if not args.apply:
    raise SystemExit("Dry run. No Shopify changes.")

if not plans:
    raise SystemExit("Nothing to assign.")

stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
receipt = Path(f"data/private/collection-images-{stamp}.json")
receipt.write_text(json.dumps(plans, indent=2))

for p in plans:
    current = admin.graphql("""
    query Collection($id: ID!) {
      collection(id: $id) {
        id image { id }
      }
    }
    """, {"id": p["id"]})["collection"]

    if not current or current["image"]:
        raise RuntimeError("Collection changed after planning")

    fields = [
        ("collection_image_credit",
         "single_line_text_field",
         f'{p["credit"]} ({p["license"]})'),
        ("collection_image_source", "url", p["source"]),
        ("collection_image_asset",
         "single_line_text_field", p["asset"]),
    ]

    result = admin.graphql("""
    mutation Update($collection: CollectionUpdateInput!) {
      collectionUpdate(collection: $collection) {
        collection {
          id title image { id url }
        }
        userErrors { field message }
      }
    }
    """, {"collection": {
        "id": p["id"],
        "image": {
            "src": p["url"],
            "altText": p["product"],
        },
        "metafields": [
            {
                "namespace": "custom",
                "key": key,
                "type": kind,
                "value": value,
            }
            for key, kind, value in fields
        ],
    }})["collectionUpdate"]

    if result["userErrors"]:
        raise RuntimeError(result["userErrors"])

    if not result["collection"]["image"]:
        raise RuntimeError("Image verification failed")

    print("COMPLETE:", p["title"])

print("Receipt:", receipt)
