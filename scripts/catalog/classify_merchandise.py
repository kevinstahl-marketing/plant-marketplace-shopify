"""Add missing storefront classification tags without replacing existing tags."""

import argparse
import json
from datetime import datetime
from pathlib import Path
from collections import Counter

from scripts.shared.shopify_admin import ShopifyAdmin
from scripts.catalog.export_products import fetch_products, reference_handle


TEXAS_NATIVE = {
    "anisacanthus-quadrifidus",
    "anisacanthus-quadrifidus-var-wrightii",
    "phyla-nodiflora",
    "conoclinium-greggii",
    "conoclinium-dissectum",
    "hesperaloe-parviflora",
    "leucophyllum-frutescens",
    "dermatophyllum-secundiflorum",
    "sophora-secundiflora",
    "stemodia-tomentosa",
    "wedelia-hispida",
    "wedelia-acapulcensis-var-hispida",
    "wedelia-texana",
}

GENUS_TAGS = {
    "philodendron": "philodendron",
    "anthurium": "anthurium",
    "monstera": "monstera",
    "hoya": "hoya",
    "alocasia": "alocasia",
    "citrus": "citrus",
    "hibiscus": "hibiscus",
    "duranta": "duranta",
    "nerium": "oleander",
}

COMMERCIAL_PHILODENDRONS = {
    "rr-los-ebanos-hope-philodendron",
    "rr-los-ebanos-xanadu-philodendron",
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    admin = ShopifyAdmin()

    receipts = sorted(
        Path("data/private").glob("inventory-publication-*.json")
    )

    arrivals = set()

    if receipts:
        arrivals = {
            item["id"]
            for item in json.loads(receipts[-1].read_text())
        }

    plans = []
    counts = Counter()

    for product in fetch_products(admin):
        if product["status"] != "ACTIVE":
            continue

        existing = set(product["tags"])
        desired = set()

        species = reference_handle(product, "species")
        genus = species.split("-")[0]
        form = (product.get("product_form") or {}).get("value", "")

        if product["id"] in arrivals:
            desired.add("new-arrival")

        if form == "live-plant":
            if genus in GENUS_TAGS:
                desired.add(GENUS_TAGS[genus])

            if species in TEXAS_NATIVE:
                desired.update(["native", "texas-native"])

            if product["handle"] in COMMERCIAL_PHILODENDRONS:
                desired.add("philodendron")

            if species == "ficus-carica":
                desired.add("fig")
            elif genus == "ficus":
                desired.add("ficus")

            if genus == "rhapis":
                desired.add("palm")

        missing = sorted(desired - existing)

        if not missing:
            continue

        plans.append({
            "id": product["id"],
            "title": product["title"],
            "previous_tags": sorted(existing),
            "tags": missing,
        })

        counts.update(missing)

        print(product["title"], "->", ", ".join(missing))

    print("\n=== CLASSIFICATION SUMMARY ===")
    print("Products affected:", len(plans))

    for tag, count in counts.most_common():
        print(tag, count)

    if not args.apply or not plans:
        print("No Shopify changes made.")
        return

    receipt = Path("data/private") / (
        "classification-"
        + datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        + ".json"
    )
    receipt.write_text(json.dumps(plans, indent=2))

    for plan in plans:
        result = admin.graphql("""
            mutation AddTags($id: ID!, $tags: [String!]!) {
              tagsAdd(id: $id, tags: $tags) {
                node {
                  ... on Product { id tags }
                }
                userErrors { field message }
              }
            }
        """, {
            "id": plan["id"],
            "tags": plan["tags"],
        })["tagsAdd"]

        if result["userErrors"]:
            raise RuntimeError(result["userErrors"])

        if not set(plan["tags"]).issubset(result["node"]["tags"]):
            raise RuntimeError("Classification verification failed")

    print("Verified products:", len(plans))
    print("Recovery record:", receipt)


if __name__ == "__main__":
    main()
