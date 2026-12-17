import argparse
import json
import re

from datetime import datetime
from pathlib import Path
from scripts.shared.shopify_admin import ShopifyAdmin

parser = argparse.ArgumentParser()
parser.add_argument("--apply", action="store_true")
args = parser.parse_args()

admin = ShopifyAdmin()

targets = {
    "sapodilla-alano-manilkara-zapota",
    "sapodilla-silas-wood-manilkara-zapota",
    "sapodilla-makok-manilkara-zapota"
}

pattern = re.compile(
    r"""<a\b[^>]*?\bhref\s*=\s*["']"""
    r"""https?://(?:www\.)?sowexotic\.com/"""
    r"""(?:collections/[^"']*/products/|products/)"""
    r"""[^"']*["'][^>]*>(.*?)</a\s*>""",
    re.I | re.S
)

response = admin.graphql("""
{
  shop {
    primaryDomain {
      host
    }
  }
}
""")

assert response["shop"]["primaryDomain"]["host"] in (
    "rareandrooted.com",
    "www.rareandrooted.com"
)

plans = []

for handle in sorted(targets):

    result = admin.graphql("""
    query Product($identifier: ProductIdentifierInput!) {
      productByIdentifier(identifier: $identifier) {
        id
        handle
        title
        vendor
        descriptionHtml
      }
    }
    """, {
        "identifier": {"handle": handle}
    })["productByIdentifier"]

    if not result:
        print("MISSING:", handle)
        continue

    assert result["handle"] == handle
    assert result["vendor"].lower() == "sow exotic"

    original = result["descriptionHtml"]

    updated, count = pattern.subn(
        lambda match: match.group(1),
        original
    )

    updated = updated.replace("Sapoilla's", "Sapodillas")
    updated = updated.replace("Sapoilla", "Sapodilla")

    if updated == original:
        print("ALREADY CLEAN:", handle)
        continue

    plans.append({
        "id": result["id"],
        "handle": handle,
        "original": original,
        "updated": updated,
        "links_removed": count
    })

    print("PRODUCT:", result["title"])
    print("Links to remove:", count)

print("\nProducts to update:", len(plans))

if not args.apply or not plans:
    print("No changes made.")
    raise SystemExit()

receipt = Path("data/private") / (
    "supplier-cleanup-" +
    datetime.now().strftime("%Y%m%d-%H%M%S") +
    ".json"
)

receipt.parent.mkdir(parents=True, exist_ok=True)

record = {"plans": plans, "completed": []}

def save():
    receipt.write_text(json.dumps(record, indent=2))

save()

for plan in plans:

    current = admin.graphql("""
    query Check($id: ID!) {
      product(id: $id) {
        descriptionHtml
      }
    }
    """, {"id": plan["id"]})["product"]

    if current["descriptionHtml"] != plan["original"]:
        raise RuntimeError("Product changed during cleanup")

    result = admin.graphql("""
    mutation UpdateProduct($product: ProductUpdateInput!) {
      productUpdate(product: $product) {
        product {
          id
          handle
          descriptionHtml
        }
        userErrors {
          field
          message
        }
      }
    }
    """, {
        "product": {
            "id": plan["id"],
            "descriptionHtml": plan["updated"]
        }
    })["productUpdate"]

    if result["userErrors"]:
        raise RuntimeError(result["userErrors"])

    product = result["product"]

    assert not pattern.search(product["descriptionHtml"])

    record["completed"].append(product["handle"])
    save()

    print("VERIFIED:", product["handle"])

print("Backup:", receipt)
