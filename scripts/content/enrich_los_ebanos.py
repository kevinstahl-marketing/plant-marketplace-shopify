from scripts.shared.shopify_admin import ShopifyAdmin
from pathlib import Path
from datetime import datetime
from html import escape, unescape
import argparse
import json
import re
import textwrap

parser = argparse.ArgumentParser()
parser.add_argument("--apply", action="store_true")
args = parser.parse_args()

admin = ShopifyAdmin()

copy = json.loads(
    Path("scripts/content/los_ebanos_copy.json").read_text()
)

assert len(copy) == 74

def plain(value):
    return " ".join(
        unescape(
            re.sub(r"<[^>]+>", " ", value or "")
        ).split()
    )

def normalize(value):
    return re.sub(
        r"[^a-z0-9]", "", value.lower()
    )

catalog = {
    normalize(title): description
    for title, description in copy.items()
}

assert len(catalog) == len(copy)

store = admin.graphql("""
{
  shop {
    primaryDomain {
      host
    }
  }
}
""")

assert store["shop"]["primaryDomain"]["host"] in (
    "rareandrooted.com",
    "www.rareandrooted.com"
)

products = []
cursor = None

while True:
    result = admin.graphql("""
    query Products($cursor: String) {
      products(first: 40, after: $cursor) {
        nodes {
          id
          title
          vendor
          handle
          status
          descriptionHtml
          seo {
            title
            description
          }
          species: metafield(
            namespace: "botanical"
            key: "species"
          ) {
            reference {
              ... on Metaobject {
                scientificName: field(key: "scientific_name") {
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

plans = []
matched = set()

for product in products:
    if product["status"] != "ACTIVE":
        continue

    if not product["handle"].startswith("rr-los-ebanos-"):
        continue

    if product["vendor"] != "Los Ebanos":
        print("CHECK VENDOR:", product["handle"])
        continue

    key = normalize(product["title"])

    if key not in catalog:
        print("UNMATCHED:", product["title"])
        continue

    matched.add(key)

    scientific = (
        ((product.get("species") or {}).get("reference") or {})
        .get("scientificName") or {}
    ).get("value", "")

    description = catalog[key]

    current = product["descriptionHtml"] or ""

    changes = {"id": product["id"]}

    if not plain(current) and not re.search(
        r"<(?:img|video|iframe)\b", current, re.I
    ):
        body = "<p>" + escape(description) + "</p>"

        if scientific:
            body += (
                "<p><em>"
                + escape(scientific)
                + "</em></p>"
            )

        changes["descriptionHtml"] = body

    elif len(plain(current)) < 40:
        print("PRESERVE SHORT EXISTING:", product["title"])

    seo = {}

    if not product["seo"].get("title"):
        seo["title"] = textwrap.shorten(
            product["title"] + " | Rare and Rooted",
            width=65,
            placeholder=""
        )

    if not product["seo"].get("description"):
        seo["description"] = textwrap.shorten(
            product["title"] + ". " + description,
            width=155,
            placeholder="…"
        )

    if seo:
        changes["seo"] = seo

    if len(changes) == 1:
        continue

    plans.append({
        "before": product,
        "changes": changes
    })

print("\n=== ENRICHMENT PLAN ===")
print("Matched descriptions:", len(matched))
print("Catalog descriptions:", len(catalog))
print("Products requiring updates:", len(plans))

print(
    "New descriptions:",
    sum("descriptionHtml" in p["changes"] for p in plans)
)

print(
    "SEO updates:",
    sum("seo" in p["changes"] for p in plans)
)

for key in sorted(set(catalog) - matched):
    print("MISSING PRODUCT MATCH:", key)

if not args.apply or not plans:
    print("No Shopify changes made.")
    raise SystemExit()

receipt = Path("data/private") / (
    "botanical-enrichment-" +
    datetime.now().strftime("%Y%m%d-%H%M%S") +
    ".json"
)

receipt.parent.mkdir(parents=True, exist_ok=True)

record = {"plans": plans, "completed": []}

def save():
    receipt.write_text(json.dumps(record, indent=2))

save()

for number, plan in enumerate(plans, 1):
    old = plan["before"]

    current = admin.graphql("""
    query Check($id: ID!) {
      product(id: $id) {
        title
        vendor
        handle
        status
        descriptionHtml
        seo {
          title
          description
        }
      }
    }
    """, {"id": old["id"]})["product"]

    if not current or any(
        current[k] != old[k]
        for k in (
            "title",
            "vendor",
            "handle",
            "status",
            "descriptionHtml",
            "seo"
        )
    ):
        print("SKIPPED CHANGED PRODUCT:", old["handle"])
        continue

    response = admin.graphql("""
    mutation Update($product: ProductUpdateInput!) {
      productUpdate(product: $product) {
        product {
          id
          handle
          descriptionHtml
          seo {
            title
            description
          }
        }
        userErrors {
          field
          message
        }
      }
    }
    """, {"product": plan["changes"]})["productUpdate"]

    if response["userErrors"]:
        raise RuntimeError(response["userErrors"])

    product = response["product"]
    changes = plan["changes"]

    if "descriptionHtml" in changes:
        assert plain(product["descriptionHtml"]) == plain(
            changes["descriptionHtml"]
        )

    for key, value in changes.get("seo", {}).items():
        assert product["seo"][key] == value

    record["completed"].append(product["handle"])
    save()

    print(
        f"{number}/{len(plans)} VERIFIED:",
        product["handle"],
        flush=True
    )

print("Products updated:", len(record["completed"]))
print("Backup:", receipt)
