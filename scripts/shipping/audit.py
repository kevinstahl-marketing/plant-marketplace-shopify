"""Rare and Rooted shipping and fulfillment readiness."""

from collections import Counter
from pathlib import Path
from scripts.shared.shopify_admin import ShopifyAdmin
import json
import re

admin = ShopifyAdmin()

identity = admin.graphql("""
{
  shop {
    name
    primaryDomain {
      host
    }
  }
  currentAppInstallation {
    accessScopes {
      handle
    }
  }
}
""")

domain = identity["shop"]["primaryDomain"]["host"]

if domain not in ("rareandrooted.com", "www.rareandrooted.com"):
    raise RuntimeError("Unexpected Shopify store")

scopes = {
    item["handle"]
    for item in identity["currentAppInstallation"]["accessScopes"]
}

print("\n=== STORE ===")
print(identity["shop"]["name"])
print(domain)

print("\n=== SHIPPING PERMISSIONS ===")

for scope in (
    "read_shipping",
    "write_shipping",
    "read_inventory",
    "write_inventory",
    "read_locations",
    "write_products"
):
    print(scope, "READY" if scope in scopes else "MISSING")

profiles = []
profile_access = False

try:
    profile_result = admin.graphql("""
    {
      deliveryProfiles(first: 100) {
        nodes {
          id
          name
          default
          activeMethodDefinitionsCount
        }
        pageInfo {
          hasNextPage
        }
      }
    }
    """)["deliveryProfiles"]

    profiles = profile_result["nodes"]
    profile_access = True

    print("\n=== CURRENT SHIPPING PROFILES ===")

    for profile in profiles:
        print(
            profile["name"],
            "|", profile["id"],
            "| Default:", profile["default"],
            "| Methods:", profile["activeMethodDefinitionsCount"]
        )

    if profile_result["pageInfo"]["hasNextPage"]:
        print("WARNING: Additional profiles exist.")

except Exception as error:
    print("\nShipping profile access unavailable:")
    print(str(error)[:500])

print("\n=== FULFILLMENT LOCATIONS ===")

locations = []

try:
    locations = admin.graphql("""
    {
      locations(first: 100) {
        nodes {
          id
          name
          isActive
          fulfillsOnlineOrders
          address {
            city
            province
            country
          }
        }
      }
    }
    """)["locations"]["nodes"]

    for location in locations:
        print(
            location["name"],
            "|", location["id"],
            "|", location["address"]["city"],
            "| Active:", location["isActive"],
            "| Online:", location["fulfillsOnlineOrders"]
        )

except Exception as error:
    print("Location audit unavailable:", str(error)[:400])

print("\n=== LOADING PRODUCTS ===")

products = []
cursor = None

while True:
    result = admin.graphql("""
    query Products($cursor: String) {
      products(first: 50, after: $cursor) {
        nodes {
          id
          title
          handle
          vendor
          status
          onlineStoreUrl

          species: metafield(
            namespace: "botanical"
            key: "species"
          ) {
            reference {
              ... on Metaobject {
                handle
                scientificName: field(
                  key: "scientific_name"
                ) {
                  value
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
    """, {"cursor": cursor})["products"]

    products.extend(result["nodes"])

    if not result["pageInfo"]["hasNextPage"]:
        break

    cursor = result["pageInfo"]["endCursor"]

targets = [
    product for product in products
    if product["status"] == "ACTIVE"
    and product["handle"].startswith("rr-los-ebanos-")
]

print("Catalog size:", len(products))
print("Self-fulfilled products:", len(targets))

if not targets:
    raise RuntimeError("No Los Ebanos products identified")

profile_field = """
deliveryProfile {
  id
  name
  default
}
""" if profile_access else ""

variant_query = """
query Variants($id: ID!, $cursor: String) {
  product(id: $id) {
    variants(first: 20, after: $cursor) {
      nodes {
        id
        title
        sku
        price
        availableForSale
        inventoryQuantity
        inventoryPolicy

        PROFILE_FIELD

        inventoryItem {
          id
          requiresShipping
          tracked

          measurement {
            weight {
              value
              unit
            }
          }

          inventoryLevels(first: 10) {
            nodes {
              location {
                id
                name
                fulfillsOnlineOrders
                address {
                  city
                }
              }

              quantities(names: ["available"]) {
                name
                quantity
              }
            }

            pageInfo {
              hasNextPage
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
}
""".replace("PROFILE_FIELD", profile_field)

rows = []

sizes = Counter()
weights = Counter()
vendors = Counter()
assigned_profiles = Counter()
inventory_locations = Counter()
issues = Counter()

for number, product in enumerate(targets, 1):

    if number % 10 == 0:
        print("Inspected:", number, "/", len(targets), flush=True)

    vendors[product["vendor"]] += 1

    species = (
        (product.get("species") or {}).get("reference") or {}
    )

    scientific = (
        species.get("scientificName") or {}
    ).get("value", "")

    cursor = None

    while True:
        result = admin.graphql(
            variant_query,
            {"id": product["id"], "cursor": cursor}
        )["product"]["variants"]

        for variant in result["nodes"]:
            item = variant["inventoryItem"]

            weight = (
                item.get("measurement") or {}
            ).get("weight") or {}

            value = weight.get("value", 0)
            unit = weight.get("unit", "UNKNOWN")

            profile = variant.get("deliveryProfile") or {}

            profile_name = profile.get(
                "name",
                "UNVERIFIED"
            )

            assigned_profiles[profile_name] += 1

            size = variant["title"].strip()

            sizes[size] += 1
            weights[f"{value} {unit}"] += 1

            flags = []
            stock_locations = []

            if not item["requiresShipping"]:
                flags.append("SHIPPING_DISABLED")

            if not value or float(value) <= 0:
                flags.append("MISSING_WEIGHT")

            if not variant["availableForSale"]:
                flags.append("UNAVAILABLE")

            if float(variant["price"]) <= 0:
                flags.append("INVALID_PRICE")

            if not item["tracked"]:
                flags.append("INVENTORY_UNTRACKED")

            if not product["onlineStoreUrl"]:
                flags.append("NOT_ONLINE")

            if not scientific:
                flags.append("MISSING_SCIENTIFIC_NAME")

            if not profile:
                flags.append("PROFILE_UNVERIFIED")
            elif not profile.get("default"):
                flags.append("EXISTING_CUSTOM_PROFILE")

            levels = item["inventoryLevels"]

            if levels["pageInfo"]["hasNextPage"]:
                flags.append("MORE_INVENTORY_LOCATIONS")

            for level in levels["nodes"]:
                location = level["location"]

                available = sum(
                    quantity["quantity"]
                    for quantity in level["quantities"]
                    if quantity["name"] == "available"
                )

                if available > 0:
                    stock_locations.append({
                        "id": location["id"],
                        "name": location["name"],
                        "city": location["address"]["city"],
                        "online": location["fulfillsOnlineOrders"],
                        "available": available
                    })

                    inventory_locations[location["name"]] += 1

            if not stock_locations:
                flags.append("NO_POSITIVE_STOCK")

            if not any(
                location["online"]
                for location in stock_locations
            ):
                flags.append("NO_ONLINE_STOCK_LOCATION")

            if not any(
                (location["city"] or "").lower() == "alamo"
                and location["online"]
                for location in stock_locations
            ):
                flags.append("VERIFY_ALAMO_LOCATION")

            if not re.search(
                r"\b1\s*(gal|gallon)\b",
                size,
                re.I
            ):
                flags.append("REVIEW_PACKAGE_SIZE")

            for flag in flags:
                issues[flag] += 1

            rows.append({
                "product_id": product["id"],
                "variant_id": variant["id"],
                "inventory_item_id": item["id"],
                "product": product["title"],
                "handle": product["handle"],
                "vendor": product["vendor"],
                "scientific_name": scientific,
                "size": size,
                "sku": variant["sku"],
                "price": variant["price"],
                "weight": value,
                "weight_unit": unit,
                "requires_shipping": item["requiresShipping"],
                "available": variant["availableForSale"],
                "inventory_quantity": variant["inventoryQuantity"],
                "profile": profile,
                "locations": stock_locations,
                "flags": flags
            })

        if not result["pageInfo"]["hasNextPage"]:
            break

        cursor = result["pageInfo"]["endCursor"]

print("\n=== SHIPPING SUMMARY ===")

print("Products:", len(targets))
print("Variants:", len(rows))

for title, counter in (
    ("VENDORS", vendors),
    ("VARIANT SIZES", sizes),
    ("CURRENT WEIGHTS", weights),
    ("PROFILE ASSIGNMENTS", assigned_profiles),
    ("STOCK LOCATIONS", inventory_locations),
    ("REVIEW FLAGS", issues)
):
    print("\n===", title, "===")

    for key, count in counter.most_common():
        print(key, "|", count)

print("\n=== PACKAGE EXCEPTIONS ===")

for row in rows:
    if "REVIEW_PACKAGE_SIZE" in row["flags"]:
        print(row["product"], "|", row["size"])

print("\n=== BOTANICAL CATALOG ===")

for product in sorted(targets, key=lambda p: p["title"]):
    species = (
        (product.get("species") or {}).get("reference") or {}
    )

    scientific = (
        species.get("scientificName") or {}
    ).get("value", "")

    print(product["title"], "|", scientific)

report = {
    "store": domain,
    "profiles": profiles,
    "locations": locations,
    "products": len(targets),
    "variants": len(rows),
    "rows": rows,
    "review_flags": dict(issues),
    "variant_ids": [row["variant_id"] for row in rows]
}

output = Path("data/private/shipping-readiness.json")
output.write_text(json.dumps(report, indent=2))

print("\nReport:", output)
print("Audit complete. No Shopify changes made.")
