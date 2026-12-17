from scripts.shared.shopify_admin import ShopifyAdmin
from pathlib import Path
from collections import Counter
import json
import re

admin = ShopifyAdmin()

result = admin.graphql("""
{
  shop {
    primaryDomain {
      host
    }
  }
  metaobjectDefinitions(first: 100) {
    nodes {
      type
      name
      fieldDefinitions {
        key
        name
        required
        type {
          name
        }
      }
    }
  }
}
""")

assert result["shop"]["primaryDomain"]["host"] in (
    "rareandrooted.com",
    "www.rareandrooted.com"
)

definitions = {
    d["type"]: d
    for d in result["metaobjectDefinitions"]["nodes"]
}

print("\n=== BOTANICAL DEFINITIONS ===")

for kind, definition in definitions.items():
    if any(k in kind for k in [
        "plant", "species", "cultivar", "grower"
    ]):
        print("\n", kind)

        for field in definition["fieldDefinitions"]:
            print(
                " ",
                field["key"],
                "|",
                field["type"]["name"]
            )

products = []
cursor = None

while True:
    page = admin.graphql("""
    query Audit($cursor: String) {
      products(first: 25, after: $cursor, query: "status:active") {
        nodes {
          id
          title
          handle
          vendor
          productType
          totalInventory
          descriptionHtml
          seo {
            title
            description
          }
          featuredImage {
            url
            altText
          }
          botanical: metafields(
            first: 40,
            namespace: "botanical"
          ) {
            nodes {
              key
              type
              value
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

    products.extend(page["nodes"])

    if not page["pageInfo"]["hasNextPage"]:
        break

    cursor = page["pageInfo"]["endCursor"]

records = {}

def filled(value):
    return (
        value is not None
        and str(value).strip() not in ("", "[]", "{}", "null")
    )

for kind in ("plant_species", "plant_cultivar", "grower"):
    if kind not in definitions:
        continue

    entries = []
    cursor = None

    while True:
        page = admin.graphql("""
        query Records($type: String!, $cursor: String) {
          metaobjects(
            type: $type,
            first: 40,
            after: $cursor
          ) {
            nodes {
              id
              handle
              displayName
              fields {
                key
                type
                value
              }
            }
            pageInfo {
              hasNextPage
              endCursor
            }
          }
        }
        """, {
            "type": kind,
            "cursor": cursor
        })["metaobjects"]

        entries.extend(page["nodes"])

        if not page["pageInfo"]["hasNextPage"]:
            break

        cursor = page["pageInfo"]["endCursor"]

    records[kind] = entries

    print(f"\n=== {kind.upper()} ({len(entries)}) ===")

    coverage = Counter()

    for entry in entries:
        for field in entry["fields"]:
            if filled(field["value"]):
                coverage[field["key"]] += 1

    for field in definitions[kind]["fieldDefinitions"]:
        key = field["key"]
        count = coverage[key]
        missing = len(entries) - count

        print(
            f"{key:32} {count:4}/{len(entries)}"
            f"   missing: {missing}"
        )

print("\n=== ACTIVE PRODUCT COVERAGE ===")

coverage = Counter()
missing_species = []
missing_grower = []

for p in products:
    fields = {
        f["key"]: f["value"]
        for f in p["botanical"]["nodes"]
        if filled(f["value"])
    }

    for key in fields:
        coverage[key] += 1

    if not fields.get("species"):
        missing_species.append(p)

    if not fields.get("grower"):
        missing_grower.append(p)

print("Active products:", len(products))

for key, count in sorted(coverage.items()):
    print(f"{key:32} {count}/{len(products)}")

print("\nMissing direct species links:", len(missing_species))
print("Missing grower links:", len(missing_grower))

print(
    "Missing SEO titles:",
    sum(not p["seo"].get("title") for p in products)
)

print(
    "Missing SEO descriptions:",
    sum(not p["seo"].get("description") for p in products)
)

print(
    "Missing featured image alt text:",
    sum(
        not (p.get("featuredImage") or {}).get("altText")
        for p in products
    )
)

print("\n=== PRODUCTS WITHOUT DIRECT SPECIES ===")

for p in missing_species:
    print(p["vendor"], "|", p["title"][:90])

print("\n=== VENDOR BREAKDOWN ===")

for vendor, count in Counter(
    p["vendor"] for p in products
).most_common():
    print(vendor, count)

path = Path("data/private/botanical-coverage.json")

path.parent.mkdir(parents=True, exist_ok=True)

path.write_text(json.dumps({
    "definitions": definitions,
    "products": products,
    "records": records
}, indent=2, ensure_ascii=False))

print("\nSaved:", path)
print("READ ONLY — No Shopify changes made.")
