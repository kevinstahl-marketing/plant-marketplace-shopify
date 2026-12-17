from scripts.shared.shopify_admin import ShopifyAdmin
from pathlib import Path
from html import unescape
import json
import re

admin = ShopifyAdmin()

def plain(value):
    return " ".join(
        unescape(re.sub(r"<[^>]+>", " ", value or "")).split()
    )

products = []
cursor = None

while True:
    result = admin.graphql("""
    query Audit($cursor: String) {
      products(first: 40, after: $cursor, query: "status:active") {
        nodes {
          id
          title
          handle
          vendor
          descriptionHtml
          featuredImage {
            url
            altText
          }
          species: metafield(namespace: "botanical", key: "species") {
            reference {
              ... on Metaobject {
                handle
                fields {
                  key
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

missing = []
short = []

for p in products:
    length = len(plain(p["descriptionHtml"]))

    if length == 0:
        missing.append(p)
        print("MISSING:", p["vendor"], p["title"])
    elif length < 100:
        short.append(p)
        print("SHORT:", length, p["title"])

print("\n=== ACTIVE CATALOG ===")
print("Active products:", len(products))
print("Missing descriptions:", len(missing))
print("Short descriptions:", len(short))
print("Products with images:",
      sum(bool(p["featuredImage"]) for p in products))

blogs = admin.graphql("""
{
  blogs(first: 50) {
    nodes {
      title
      handle
      articles(first: 100) {
        nodes {
          id
          title
          handle
          body
          isPublished
          image {
            url
          }
        }
      }
    }
  }
}
""")["blogs"]["nodes"]

print("\n=== JOURNAL ===")

for blog in blogs:
    for article in blog["articles"]["nodes"]:
        print(
            article["title"],
            "| Published:", article["isPublished"],
            "| Text:", len(plain(article["body"])),
            "| Image:", bool(article["image"])
        )

path = Path("data/private/live-content-audit.json")
path.parent.mkdir(parents=True, exist_ok=True)

path.write_text(json.dumps({
    "products": products,
    "missing": missing,
    "short": short,
    "blogs": blogs
}, indent=2))

print("\nSaved:", path)
