"""Inventory-aware marketplace navigation management."""

import argparse
import json
from pathlib import Path
from datetime import datetime
from collections import defaultdict

from scripts.shared.shopify_admin import ShopifyAdmin
from scripts.catalog.relate_collections import fetch_collections

ROOT = Path(__file__).resolve().parents[2]

MENU_HANDLE = "rare-and-rooted-catalog"
MENU_TITLE = "Rare & Rooted Catalog"

HIERARCHY = {
    "new-arrivals": [],
    "rare-collectible": [
        "collector-plants",
        "variegated-plants",
        "rare-aroids",
    ],
    "tropical-plants": [
        "anthurium",
        "philodendron",
        "monstera",
        "hoya",
        "alocasia",
        "orchids",
        "bromeliads",
        "ferns",
        "palms",
    ],
    "edible-plants": [
        "fruit-trees",
        "tropical-fruits",
        "citrus",
        "figs",
        "herbs",
        "vegetables",
    ],
    "flowering-plants": [
        "pollinator-plants",
    ],
    "native-plants": [
        "texas-natives",
    ],
    "succulents": [
        "cacti",
    ],
    "seeds-cuttings": [
        "seeds",
        "cuttings",
        "rooted-cuttings",
    ],
    "plant-care-supplies": [
        "soil-growing-media",
        "pots-planters",
    ],
}


EXTRA_PATH = ROOT / "scripts/catalog/navigation-extra.json"

if EXTRA_PATH.exists():
    for parent, children in json.loads(EXTRA_PATH.read_text()).items():
        HIERARCHY[parent] = list(dict.fromkeys(
            HIERARCHY.get(parent, []) + children
        ))

LABELS = {
    "tropical-plants": "Tropical Plants",
    "edible-plants": "Edible Plants",
    "plant-care-supplies": "Plant Care & Supplies",
}

PRODUCT_QUERY = """
query Catalog($after: String) {
  products(first: 15, after: $after) {
    nodes {
      id
      title
      status
      featuredImage { id }
      collections(first: 50) {
        nodes { handle }
        pageInfo { hasNextPage }
      }
    }
    pageInfo {
      hasNextPage
      endCursor
    }
  }
}
"""

MENU_FIELDS = """
id
title
handle
items {
  id
  title
  type
  resourceId
  url
  items {
    id
    title
    type
    resourceId
    url
    items {
      id
      title
      type
      resourceId
      url
    }
  }
}
"""


def membership(admin):
    counts = defaultdict(lambda: {"ACTIVE": 0, "DRAFT": 0})
    cursor = None

    while True:
        page = admin.graphql(
            PRODUCT_QUERY, {"after": cursor}
        )["products"]

        for product in page["nodes"]:
            if product["status"] not in ("ACTIVE", "DRAFT"):
                continue

            if not product["featuredImage"]:
                continue

            collections = product["collections"]

            if collections["pageInfo"]["hasNextPage"]:
                raise RuntimeError("Collection membership overflow")

            for collection in collections["nodes"]:
                counts[collection["handle"]][product["status"]] += 1

        if not page["pageInfo"]["hasNextPage"]:
            return counts

        cursor = page["pageInfo"]["endCursor"]


def fetch_menus(admin):
    menus = []
    cursor = None

    while True:
        page = admin.graphql(
            """
            query Menus($after: String) {
              menus(first: 25, after: $after) {
                nodes { """ + MENU_FIELDS + """ }
                pageInfo { hasNextPage endCursor }
              }
            }
            """,
            {"after": cursor},
        )["menus"]

        menus.extend(page["nodes"])

        if not page["pageInfo"]["hasNextPage"]:
            return menus

        cursor = page["pageInfo"]["endCursor"]


def build_menu(collections, counts, include_drafts):
    def eligible(handle):
        values = counts.get(handle, {})
        return values.get("ACTIVE", 0) + (
            values.get("DRAFT", 0) if include_drafts else 0
        )

    def item(handle, children=None):
        collection = collections[handle]

        return {
            "title": LABELS.get(handle, collection["title"]),
            "type": "COLLECTION",
            "resourceId": collection["id"],
            "items": children or [],
        }

    items = []

    for parent, children in HIERARCHY.items():
        available_children = [
            item(child)
            for child in children
            if child in collections and eligible(child)
        ]

        if parent in collections and eligible(parent):
            items.append(item(parent, available_children))
        else:
            items.extend(available_children)

    return items


def signature(items):
    return [
        (
            i["title"],
            i["type"],
            i.get("resourceId"),
            signature(i.get("items") or []),
        )
        for i in items
    ]


def preserve_ids(desired, existing):
    for item in desired:
        previous = next(
            (
                old for old in existing
                if old.get("resourceId") == item.get("resourceId")
                and old["type"] == item["type"]
            ),
            None,
        )

        if previous:
            item["id"] = previous["id"]
            preserve_ids(
                item["items"],
                previous.get("items") or [],
            )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--include-drafts", action="store_true")
    args = parser.parse_args()

    admin = ShopifyAdmin()
    collections = fetch_collections(admin)
    counts = membership(admin)

    print("\n=== COLLECTION COVERAGE ===")

    for handle in sorted(collections):
        count = counts.get(handle, {})

        print(
            handle,
            "| active:", count.get("ACTIVE", 0),
            "| draft:", count.get("DRAFT", 0),
        )

    desired = build_menu(
        collections, counts, args.include_drafts
    )

    if not desired:
        raise RuntimeError("Refusing to create empty navigation")

    print("\n=== PROPOSED NAVIGATION ===")

    for item in desired:
        print(item["title"])

        for child in item["items"]:
            print("  └─", child["title"])

    menus = fetch_menus(admin)

    print("\n=== EXISTING MENUS ===")
    for menu in menus:
        print(menu["handle"], "|", menu["title"])

    existing = next(
        (m for m in menus if m["handle"] == MENU_HANDLE),
        None,
    )

    if existing and signature(existing["items"]) == signature(desired):
        print("Navigation already synchronized.")
        return

    if not args.apply:
        print("\nDry run. No changes made.")
        return

    private = ROOT / "data/private"
    private.mkdir(parents=True, exist_ok=True)

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")

    receipt = private / f"navigation-plan-{stamp}.json"
    receipt.write_text(json.dumps({
        "before": existing,
        "desired": desired,
        "include_drafts": args.include_drafts,
    }, indent=2))

    if existing:
        preserve_ids(desired, existing["items"])

        result = admin.graphql("""
            mutation Update(
              $id: ID!,
              $title: String!,
              $items: [MenuItemUpdateInput!]!
            ) {
              menuUpdate(
                id: $id, title: $title, items: $items
              ) {
                menu { """ + MENU_FIELDS + """ }
                userErrors { field message }
              }
            }
        """, {
            "id": existing["id"],
            "title": MENU_TITLE,
            "items": desired,
        })["menuUpdate"]

    else:
        result = admin.graphql("""
            mutation Create(
              $title: String!,
              $handle: String!,
              $items: [MenuItemCreateInput!]!
            ) {
              menuCreate(
                title: $title,
                handle: $handle,
                items: $items
              ) {
                menu { """ + MENU_FIELDS + """ }
                userErrors { field message }
              }
            }
        """, {
            "title": MENU_TITLE,
            "handle": MENU_HANDLE,
            "items": desired,
        })["menuCreate"]

    if result["userErrors"]:
        raise RuntimeError(result["userErrors"])

    if signature(result["menu"]["items"]) != signature(desired):
        raise RuntimeError("Navigation verification failed")

    print("Menu synchronized:", result["menu"]["handle"])
    print("Recovery record:", receipt)


if __name__ == "__main__":
    main()
