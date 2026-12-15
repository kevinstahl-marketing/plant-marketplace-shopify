"""Manage related collection references without destructive overwrites."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.shared.shopify_admin import ShopifyAdmin

QUERY = """
query Collections($after: String) {
  collections(first: 50, after: $after) {
    nodes {
      id
      handle
      title
      productsCount { count }
      related: metafield(
        namespace: "custom",
        key: "related_collections"
      ) {
        value
        compareDigest
      }
    }
    pageInfo {
      hasNextPage
      endCursor
    }
  }
}
"""

MUTATION = """
mutation SetRelationships($fields: [MetafieldsSetInput!]!) {
  metafieldsSet(metafields: $fields) {
    metafields { id key value }
    userErrors { field message }
  }
}
"""


def fetch_collections(admin):
    result = {}
    cursor = None

    while True:
        page = admin.graphql(
            QUERY, {"after": cursor}
        )["collections"]

        for node in page["nodes"]:
            result[node["handle"]] = node

        if not page["pageInfo"]["hasNextPage"]:
            return result

        cursor = page["pageInfo"]["endCursor"]


def prepare(collections, registry):
    plans = []
    unchanged = 0

    for handle, targets in registry.items():
        if handle not in collections:
            raise ValueError(f"Missing collection: {handle}")

        if handle in targets:
            raise ValueError(f"Self reference: {handle}")

        if len(targets) != len(set(targets)):
            raise ValueError(f"Duplicate relationships: {handle}")

        missing = set(targets) - collections.keys()

        if missing:
            raise ValueError(
                f"{handle}: missing targets {sorted(missing)}"
            )

        owner = collections[handle]

        desired = [
            collections[target]["id"]
            for target in targets
        ]

        current = owner.get("related")
        existing = json.loads(current["value"]) if current else []

        if not isinstance(existing, list):
            raise ValueError(f"Invalid existing references: {handle}")

        # Preserve manually configured relationships.
        combined = list(dict.fromkeys(existing + desired))

        if combined == existing:
            unchanged += 1
            continue

        plans.append({
            "ownerId": owner["id"],
            "namespace": "custom",
            "key": "related_collections",
            "type": "list.collection_reference",
            "value": json.dumps(combined),
            "compareDigest": (
                current["compareDigest"] if current else None
            ),
        })

    return plans, unchanged


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    admin = ShopifyAdmin()

    registry = json.loads(
        (ROOT / "scripts/catalog/relationships.json").read_text()
    )

    collections = fetch_collections(admin)
    plans, unchanged = prepare(collections, registry)

    print("Mode:", "APPLY" if args.apply else "DRY RUN")
    print("Collections discovered:", len(collections))
    print("Managed relationships:", len(registry))
    print("Updates required:", len(plans))
    print("Unchanged:", unchanged)

    if args.apply:
        for start in range(0, len(plans), 25):
            batch = plans[start:start + 25]

            result = admin.graphql(
                MUTATION, {"fields": batch}
            )["metafieldsSet"]

            if result["userErrors"]:
                raise RuntimeError(
                    json.dumps(result["userErrors"], indent=2)
                )

            actual = result.get("metafields") or []

            if len(actual) != len(batch):
                raise RuntimeError("Incomplete mutation response")

        verified = fetch_collections(admin)
        remaining, _ = prepare(verified, registry)

        if remaining:
            raise RuntimeError("Relationship verification failed")

        print("Relationship updates verified:", len(plans))

    print("\n=== COLLECTION MEMBERSHIP ===")

    populated = [
        c for c in collections.values()
        if c["productsCount"]["count"] > 0
    ]

    for item in sorted(
        populated,
        key=lambda c: -c["productsCount"]["count"],
    ):
        print(
            item["handle"],
            item["productsCount"]["count"],
        )

    print("Nonempty collections:", len(populated))
    print("Empty collections:", len(collections) - len(populated))


if __name__ == "__main__":
    main()
