import argparse
import json
import os
import sys
from pathlib import Path

STORE = os.environ.get(
    "SHOPIFY_FLAG_STORE",
    "unhg0x-fm.myshopify.com"
)

VERSION = "2026-07"

parser = argparse.ArgumentParser()
parser.add_argument("--apply", action="store_true")
args = parser.parse_args()

collections = json.loads(
    Path(__file__).with_name("collections.json").read_text()
)

sys.path.insert(
    0, str(Path(__file__).resolve().parents[2])
)

from scripts.shared.shopify_admin import ShopifyAdmin


_admin = None


def graphql(query, variables=None):
    global _admin

    if _admin is None:
        _admin = ShopifyAdmin(
            store=STORE,
            version=VERSION,
        )

    return _admin.graphql(query, variables)


def existing_collections():
    found = {}
    cursor = None

    while True:
        data = graphql("""
            query Collections($after: String) {
              collections(first: 100, after: $after) {
                nodes {
                  id
                  title
                  handle
                }
                pageInfo {
                  hasNextPage
                  endCursor
                }
              }
            }
        """, {"after": cursor})

        connection = data["collections"]

        for collection in connection["nodes"]:
            found[collection["handle"]] = collection

        if not connection["pageInfo"]["hasNextPage"]:
            return found

        cursor = connection["pageInfo"]["endCursor"]

def create_collection(item):
    tags = item.get("tags") or [item["tag"]]

    collection_input = {
        "title": item["title"],
        "handle": item["handle"],
        "sortOrder": item.get("sort", "BEST_SELLING"),
        "ruleSet": {
            "appliedDisjunctively": item.get("any", False),
            "rules": [
                {
                    "column": "TAG",
                    "relation": "EQUALS",
                    "condition": tag
                }
                for tag in tags
            ]
        }
    }

    data = graphql("""
        mutation CreateCollection($input: CollectionInput!) {
          collectionCreate(input: $input) {
            collection {
              id
              title
              handle
            }
            userErrors {
              field
              message
            }
          }
        }
    """, {"input": collection_input})

    result = data["collectionCreate"]

    if result["userErrors"]:
        raise RuntimeError(
            json.dumps(result["userErrors"], indent=2)
        )

    return result["collection"]

print(f"Store: {STORE}")
print(f"Configured collections: {len(collections)}")
print(f"Mode: {'APPLY' if args.apply else 'DRY RUN'}")

existing = existing_collections()
created = 0
skipped = 0
planned = 0

for item in collections:
    handle = item["handle"]

    if handle in existing:
        print(f"SKIP   {item['title']}")
        skipped += 1
        continue

    if not args.apply:
        print(f"PLAN   {item['title']}")
        planned += 1
        continue

    collection = create_collection(item)
    existing[handle] = collection

    print(f"CREATE {collection['title']}", flush=True)
    created += 1

print("\n=== SUMMARY ===")
print(f"Created: {created}")
print(f"Existing: {skipped}")
print(f"Planned: {planned}")
