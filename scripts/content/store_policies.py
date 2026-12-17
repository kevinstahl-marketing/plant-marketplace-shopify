"""Manage Rare and Rooted native Shopify policies."""

import argparse
import json
from datetime import datetime
from pathlib import Path

from scripts.shared.shopify_admin import ShopifyAdmin

parser = argparse.ArgumentParser()
parser.add_argument("--apply", action="store_true")
args = parser.parse_args()

admin = ShopifyAdmin()

def policies():
    return admin.graphql("""
    {
      shop {
        shopPolicies {
          id
          type
          title
          body
          url
        }
      }
    }
    """)["shop"]["shopPolicies"]

existing = policies()

current = {
    policy["type"]: policy
    for policy in existing
}

response = admin.graphql("""
{
  shop {
    name
    primaryDomain {
      host
    }
  }
  pages(first: 100) {
    nodes {
      id
      title
      handle
      body
      isPublished
    }
    pageInfo {
      hasNextPage
    }
  }
}
""")

print("Store:", response["shop"]["name"])
print("Domain:", response["shop"]["primaryDomain"]["host"])

host = response["shop"]["primaryDomain"]["host"]

if host not in ("rareandrooted.com", "www.rareandrooted.com"):
    raise RuntimeError("Unexpected store domain. Stopping.")

if response["pages"]["pageInfo"]["hasNextPage"]:
    raise RuntimeError("Additional pages require pagination.")

pages = {
    page["handle"]: page
    for page in response["pages"]["nodes"]
}

sources = {
    "REFUND_POLICY": "returns-and-refunds",
    "SHIPPING_POLICY": "shipping-information",
}

plans = {}

for kind, handle in sources.items():
    page = pages.get(handle)

    if not page or not page["isPublished"]:
        raise RuntimeError(f"Missing published page: {handle}")

    body = (page["body"] or "").strip()

    if len(body) < 200:
        raise RuntimeError(f"Unexpectedly short content: {handle}")

    if current.get(kind, {}).get("body", "").strip():
        print("PRESERVE:", kind)
        continue

    body = body.replace(
        'href="/pages/',
        'href="https://rareandrooted.com/pages/'
    )

    plans[kind] = body

print("\n=== EXISTING POLICIES ===")

for policy in existing:
    print(policy["type"], len(policy["body"]), "characters")

print("\n=== PROPOSED CHANGES ===")

for kind, body in plans.items():
    print(kind, len(body), "characters")

if not args.apply:
    print("\nDry run complete. No changes made.")
    raise SystemExit(0)

if not plans:
    print("No missing policies to create.")
    raise SystemExit(0)

receipt = Path("data/private") / (
    "store-policies-" +
    datetime.now().strftime("%Y%m%d-%H%M%S") +
    ".json"
)

receipt.parent.mkdir(parents=True, exist_ok=True)

record = {
    "before": existing,
    "changes": []
}

def save():
    receipt.write_text(json.dumps(record, indent=2))

save()

for kind, body in plans.items():

    fresh = {p["type"]: p for p in policies()}

    if fresh.get(kind, {}).get("body", "").strip():
        print("PRESERVE NEWLY ADDED:", kind)
        continue

    result = admin.graphql("""
    mutation UpdatePolicy($policy: ShopPolicyInput!) {
      shopPolicyUpdate(shopPolicy: $policy) {
        shopPolicy {
          id
          type
          title
          url
          body
        }
        userErrors {
          field
          message
        }
      }
    }
    """, {
        "policy": {
            "type": kind,
            "body": body
        }
    })["shopPolicyUpdate"]

    if result["userErrors"]:
        raise RuntimeError(result["userErrors"])

    policy = result["shopPolicy"]

    if not policy or not policy["body"].strip():
        raise RuntimeError(f"Empty policy response: {kind}")

    record["changes"].append(policy)
    save()

    print("PUBLISHED:", kind)

print("\n=== VERIFICATION ===")

verified = {p["type"]: p for p in policies()}

for kind, policy in verified.items():
    print(kind, "|", len(policy["body"]), "characters")

for kind in sources:
    assert verified.get(kind, {}).get("body", "").strip(), kind

if "PRIVACY_POLICY" in current:
    assert (
        verified["PRIVACY_POLICY"]["body"]
        == current["PRIVACY_POLICY"]["body"]
    ), "Privacy policy unexpectedly changed."

print("\nVerification passed.")
print("Backup:", receipt)
