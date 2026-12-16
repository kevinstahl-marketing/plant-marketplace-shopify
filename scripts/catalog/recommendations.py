"""Generate relevant native Shopify product recommendations."""

import argparse
import json
from pathlib import Path
from datetime import datetime

from scripts.shared.shopify_admin import ShopifyAdmin

PUBLICATION = "gid://shopify/Publication/227838951523"
NAMESPACE = "shopify--discovery--product_recommendation"

WEIGHTS = {
    "hibiscus": 45,
    "philodendron": 45,
    "figs": 45,
    "ficus": 45,
    "duranta": 45,
    "oleanders": 45,
    "palms": 40,
    "herbs": 35,
    "succulents": 35,
    "texas-natives": 35,
    "pollinator-plants": 30,
    "fruit-trees": 30,
    "tropical-fruits": 25,
    "variegated-plants": 25,
    "rare-collectible": 20,
    "native-plants": 20,
    "flowering-plants": 15,
    "edible-plants": 15,
}

QUERY = """
query Products($after: String, $publication: ID!) {
  products(first: 50, after: $after, query: "status:active") {
    nodes {
      id
      title
      handle
      vendor
      publishedOnPublication(publicationId: $publication)
      featuredMedia {
        mediaContentType
        status
      }
      variants(first: 100) {
        nodes { availableForSale }
        pageInfo { hasNextPage }
      }
      collections(first: 100) {
        nodes { handle }
        pageInfo { hasNextPage }
      }
      species: metafield(namespace: "botanical", key: "species") {
        reference {
          ... on Metaobject { handle }
        }
      }
      form: metafield(namespace: "botanical", key: "product_form") {
        value
      }
      related: metafield(
        namespace: "shopify--discovery--product_recommendation"
        key: "related_products"
      ) {
        value
        compareDigest
        type
      }
      display: metafield(
        namespace: "shopify--discovery--product_recommendation"
        key: "related_products_display"
      ) {
        value
        compareDigest
        type
      }
    }
    pageInfo { hasNextPage endCursor }
  }
}
"""


def fetch_products(admin):
    cursor = None

    while True:
        page = admin.graphql(
            QUERY,
            {"after": cursor, "publication": PUBLICATION}
        )["products"]

        for product in page["nodes"]:
            if (
                product["variants"]["pageInfo"]["hasNextPage"]
                or product["collections"]["pageInfo"]["hasNextPage"]
            ):
                raise RuntimeError("Unexpected pagination")

            if product["publishedOnPublication"]:
                yield product

        if not page["pageInfo"]["hasNextPage"]:
            break

        cursor = page["pageInfo"]["endCursor"]


def species(p):
    return ((p.get("species") or {}).get("reference") or {}).get("handle", "")


def form(p):
    return (p.get("form") or {}).get("value", "")


def collections(p):
    return {c["handle"] for c in p["collections"]["nodes"]}


def available(p):
    media = p.get("featuredMedia") or {}

    return (
        media.get("mediaContentType") == "IMAGE"
        and media.get("status") == "READY"
        and any(
            v["availableForSale"]
            for v in p["variants"]["nodes"]
        )
    )


def score(source, target):
    if source["id"] == target["id"]:
        return 0

    if not form(source) or form(source) != form(target):
        return 0

    a = collections(source)
    b = collections(target)

    # Ornamental ficus and edible figs are separate shopping intents.
    if (
        ("figs" in a and "ficus" in b)
        or ("ficus" in a and "figs" in b)
    ):
        return 0

    # Don't substitute ornamental plants for edible live plants.
    if form(source) == "live-plant":
        if ("edible-plants" in a) != ("edible-plants" in b):
            return 0

    sa, sb = species(source), species(target)
    result = 0

    if sa and sa == sb:
        result += 150
    elif sa and sb and sa.split("-")[0] == sb.split("-")[0]:
        result += 65

    result += max(
        [WEIGHTS.get(handle, 0) for handle in a & b],
        default=0
    )

    return result


def choose(source, candidates):
    scored = [
        (score(source, candidate), candidate)
        for candidate in candidates
    ]

    remaining = [
        (weight, candidate)
        for weight, candidate in scored
        if weight > 0
    ]

    chosen = []

    while remaining and len(chosen) < 6:
        species_counts = {}

        for candidate in chosen:
            key = species(candidate)
            species_counts[key] = species_counts.get(key, 0) + 1

        remaining.sort(
            key=lambda pair: (
                -(pair[0] - 12 * species_counts.get(species(pair[1]), 0)),
                pair[1]["handle"]
            )
        )

        _, candidate = remaining.pop(0)

        chosen.append(candidate)

    return chosen


def known_recommendations():
    owned = {}

    def inspect(value):
        if isinstance(value, dict):
            owner = value.get("ownerId")
            recommendations = value.get("recommendations")

            if (
                owner
                and isinstance(recommendations, list)
                and all(
                    isinstance(item, str)
                    and item.startswith("gid://shopify/Product/")
                    for item in recommendations
                )
            ):
                owned.setdefault(owner, set()).add(tuple(recommendations))

            for child in value.values():
                inspect(child)

        elif isinstance(value, list):
            for child in value:
                inspect(child)

    for path in sorted(Path("data/private").glob("recommendations-*.json")):
        inspect(json.loads(path.read_text()))

    return owned


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    admin = ShopifyAdmin()

    products = list(fetch_products(admin))
    candidates = [p for p in products if available(p)]

    owned = known_recommendations()
    plans = []
    preserved = 0
    unchanged = 0

    for product in products:
        related = product.get("related")
        display = product.get("display")

        current = json.loads(related["value"]) if related else []

        if related and tuple(current) not in owned.get(product["id"], set()):
            preserved += 1
            continue

        if display and display["value"] != "ahead":
            preserved += 1
            continue

        chosen = choose(product, candidates)
        desired = [candidate["id"] for candidate in chosen]

        if desired == current:
            unchanged += 1
            continue

        print(
            product["title"],
            "->",
            ", ".join(candidate["title"] for candidate in chosen)
            or "(return to native recommendations)"
        )

        fields = [{
            "ownerId": product["id"],
            "namespace": NAMESPACE,
            "key": "related_products",
            "type": "list.product_reference",
            "value": json.dumps(desired),
            "compareDigest": related["compareDigest"] if related else None,
        }]

        if not display and desired:
            fields.append({
                "ownerId": product["id"],
                "namespace": NAMESPACE,
                "key": "related_products_display",
                "type": "single_line_text_field",
                "value": "ahead",
                "compareDigest": None,
            })

        plans.append({
            "ownerId": product["id"],
            "product": product["title"],
            "previous": current,
            "recommendations": desired,
            "fields": fields,
        })

    print("\n=== RECOMMENDATION SUMMARY ===")
    print("Published products:", len(products))
    print("Available candidates:", len(candidates))
    print("Manual or unrecognized lists preserved:", preserved)
    print("Unchanged:", unchanged)
    print("Updates planned:", len(plans))

    if not args.apply or not plans:
        print("No Shopify changes made.")
        return

    receipt = Path("data/private") / (
        "recommendations-"
        + datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        + ".json"
    )

    completed = []

    for plan in plans:
        response = admin.graphql("""
          mutation Recommendations($fields: [MetafieldsSetInput!]!) {
            metafieldsSet(metafields: $fields) {
              metafields { key value }
              userErrors { field message }
            }
          }
        """, {"fields": plan["fields"]})["metafieldsSet"]

        if response["userErrors"]:
            print("BLOCKED:", plan["product"], response["userErrors"])
            continue

        result = next(
            field for field in response["metafields"]
            if field["key"] == "related_products"
        )

        assert json.loads(result["value"]) == plan["recommendations"]

        completed.append(plan)
        receipt.write_text(json.dumps(completed, indent=2))

    print("Verified updates:", len(completed))
    print("Receipt:", receipt)


if __name__ == "__main__":
    main()
