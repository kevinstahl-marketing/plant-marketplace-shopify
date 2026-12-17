from scripts.shared.shopify_admin import ShopifyAdmin
from pathlib import Path
from collections import Counter
from html import unescape
import re
import json

admin = ShopifyAdmin()

shop = admin.graphql("""
{
  shop {
    primaryDomain {
      host
    }
  }
}
""")

if shop["shop"]["primaryDomain"]["host"] not in (
    "rareandrooted.com",
    "www.rareandrooted.com"
):
    raise RuntimeError("Wrong store")

products = []
cursor = None

while True:
    page = admin.graphql("""
    query DisplayInventory($cursor: String) {
      products(
        first: 15,
        after: $cursor,
        query: "status:active"
      ) {
        nodes {
          id
          handle
          title
          vendor
          productType
          descriptionHtml
          totalInventory
          tags

          displayTitle: metafield(
            namespace: "custom"
            key: "display_title"
          ) {
            value
          }

          displaySubtitle: metafield(
            namespace: "custom"
            key: "display_subtitle"
          ) {
            value
          }

          species: metafield(
            namespace: "botanical"
            key: "species"
          ) {
            reference {
              ... on Metaobject {
                handle
                scientific: field(key: "scientific_name") {
                  value
                }
              }
            }
          }

          cultivar: metafield(
            namespace: "botanical"
            key: "cultivar"
          ) {
            reference {
              ... on Metaobject {
                displayName
              }
            }
          }

          form: metafield(
            namespace: "botanical"
            key: "product_form"
          ) {
            value
          }

          seo {
            title
            description
          }

          featuredImage {
            url
            altText
          }

          variants(first: 20) {
            nodes {
              id
              title
              price
              selectedOptions {
                name
                value
              }
            }
            pageInfo {
              hasNextPage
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

def plain(value):
    return " ".join(
        unescape(
            re.sub(r"<[^>]+>", " ", value or "")
        ).split()
    )

def ref(value):
    return (value or {}).get("reference") or {}

output = Path("data/private/display-inventory.json")

output.write_text(
    json.dumps(products, indent=2, ensure_ascii=False)
)

print("\n=== DISPLAY INVENTORY ===")
print("Active products:", len(products))

print("Existing custom titles:", sum(
    bool(p["displayTitle"]) for p in products
))

print("Existing subtitles:", sum(
    bool(p["displaySubtitle"]) for p in products
))

print("Long titles:", sum(
    len(p["title"]) > 70 for p in products
))

print("Missing SEO titles:", sum(
    not p["seo"]["title"] for p in products
))

print("Missing SEO descriptions:", sum(
    not p["seo"]["description"] for p in products
))

print("\n=== VENDORS ===")

for vendor, count in Counter(
    p["vendor"] for p in products
).most_common():
    print(vendor, count)

print("\n=== IMPORTED PRODUCT REVIEW ===")

for p in sorted(
    products,
    key=lambda x: (x["vendor"], x["title"])
):
    if p["handle"].startswith("rr-los-ebanos-"):
        continue

    species = (
        ref(p["species"]).get("scientific") or {}
    ).get("value", "")

    cultivar = ref(p["cultivar"]).get("displayName", "")

    form = (p["form"] or {}).get("value", "")

    variants = " / ".join(
        v["title"]
        for v in p["variants"]["nodes"]
    )

    print()
    print(p["id"].split("/")[-1], "|", p["title"])
    print("Variant:", variants)
    print("Botanical:", species, "|", cultivar, "|", form)

    if p["variants"]["pageInfo"]["hasNextPage"]:
        print("WARNING: More than 20 variants")

print("\n=== COMPLETE ===")
print("Saved:", output)
print("READ ONLY. No Shopify changes made.")
