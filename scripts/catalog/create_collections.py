"""Provision native Shopify collection classification sources."""

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[2])
)

from scripts.shared.shopify_admin import ShopifyAdmin


SOURCE_TITLE = "Rare and Rooted classification"

parser = argparse.ArgumentParser()
parser.add_argument("--apply", action="store_true")
parser.add_argument("--handle", action="append")
args = parser.parse_args()

admin = ShopifyAdmin(
    store=os.environ.get(
        "SHOPIFY_FLAG_STORE",
        "unhg0x-fm.myshopify.com"
    ),
    version="2026-07",
)

registry = json.loads(
    Path(__file__).with_name("collections.json").read_text()
)

if args.handle:
    registry = [
        item for item in registry
        if item["handle"] in args.handle
    ]

    if len(registry) != len(set(args.handle)):
        raise SystemExit("Unknown collection handle")


def existing_collections():
    found = {}
    cursor = None

    while True:
        data = admin.graphql("""
        query Collections($after: String) {
          collections(first: 100, after: $after) {
            nodes {
              id
              title
              handle
              sources {
                __typename
                id
                title
                ... on CollectionConditionsSource {
                  targetType
                  inclusion {
                    matchType
                    conditions {
                      __typename
                      ... on CollectionSourceInclusionConditionProductTag {
                        relation
                        values
                        matchType
                      }
                    }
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
        """, {"after": cursor})

        connection = data["collections"]

        for collection in connection["nodes"]:
            found[collection["handle"]] = collection

        if not connection["pageInfo"]["hasNextPage"]:
            return found

        cursor = connection["pageInfo"]["endCursor"]


def desired_source(item):
    tags = item.get("tags") or [item["tag"]]

    return {
        "source": {
            "title": SOURCE_TITLE,
            "targetType": "PRODUCTS",
            "inclusion": {
                "matchType": "ANY" if item.get("any") else "ALL",
                "conditions": [
                    {
                        "productTag": {
                            "relation": "TAGGED_WITH",
                            "values": [tag],
                            "matchType": "ANY",
                        }
                    }
                    for tag in tags
                ],
            },
        }
    }


def source_matches(source, item):
    expected = desired_source(item)["source"]["inclusion"]

    if source.get("targetType") != "PRODUCTS":
        return False

    inclusion = source.get("inclusion") or {}

    if inclusion.get("matchType") != expected["matchType"]:
        return False

    actual = []

    for condition in inclusion.get("conditions", []):
        if (
            condition["__typename"]
            != "CollectionSourceInclusionConditionProductTag"
        ):
            return False

        if condition.get("relation") != "TAGGED_WITH":
            return False

        if condition.get("matchType") != "ANY":
            return False

        if len(condition.get("values", [])) != 1:
            return False

        actual.extend(condition["values"])

    tags = item.get("tags") or [item["tag"]]

    return sorted(actual) == sorted(tags)


def create_collection(item):
    data = admin.graphql("""
    mutation Create($collection: CollectionCreateInput!) {
      collectionCreate(collection: $collection) {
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
    """, {
        "collection": {
            "title": item["title"],
            "handle": item["handle"],
            "sortOrder": item.get("sort", "BEST_SELLING"),
            "sources": [desired_source(item)],
        }
    })

    return check_result(data["collectionCreate"])


def add_source(collection, item):
    data = admin.graphql("""
    mutation Update($collection: CollectionUpdateInput!) {
      collectionUpdate(collection: $collection) {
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
    """, {
        "collection": {
            "id": collection["id"],
            "sourcesToCreate": [desired_source(item)],
        }
    })

    return check_result(data["collectionUpdate"])


def check_result(result):
    if result["userErrors"]:
        raise RuntimeError(
            json.dumps(result["userErrors"], indent=2)
        )

    if not result.get("collection"):
        raise RuntimeError("No collection returned")

    return result["collection"]


existing = existing_collections()
plan = []
conflicts = []

print("Mode:", "APPLY" if args.apply else "DRY RUN")

for item in registry:
    collection = existing.get(item["handle"])

    if collection is None:
        plan.append(("CREATE", item, None))
        print("CREATE   ", item["title"])
        continue

    managed = [
        source for source in collection["sources"]
        if source["title"] == SOURCE_TITLE
    ]

    if managed:
        if len(managed) == 1 and source_matches(managed[0], item):
            print("EXISTS   ", item["title"])
        else:
            conflicts.append(item["handle"])
            print("CONFLICT ", item["title"])

        continue

    if len(collection["sources"]) >= 10:
        conflicts.append(item["handle"])
        print("LIMIT    ", item["title"])
        continue

    plan.append(("ADD SOURCE", item, collection))
    print("ADD SOURCE", item["title"])


print("\n=== SUMMARY ===")
print("Create:", sum(p[0] == "CREATE" for p in plan))
print("Add source:", sum(p[0] == "ADD SOURCE" for p in plan))
print("Conflicts:", len(conflicts))

if conflicts:
    raise SystemExit("Resolve conflicts before applying.")

if not args.apply:
    print("Dry run complete. No store changes made.")
    raise SystemExit(0)

for action, item, collection in plan:
    if action == "CREATE":
        result = create_collection(item)
    else:
        result = add_source(collection, item)

    print("COMPLETE", result["title"], flush=True)

print("Collection provisioning complete.")
