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


# Additional storefront policies
additional_policies = {
    "CONTACT_INFORMATION": """
<h2>Rare and Rooted</h2>
<p>Alamo, Texas, United States</p>

<p>For questions about products, orders, shipping,
returns or general customer support, please contact us.</p>

<p>Email:
<a href="mailto:Kevin@rareandrooted.com">
Kevin@rareandrooted.com</a></p>

<p><a href="https://rareandrooted.com/pages/contact">
Contact form</a></p>

<p>For questions regarding an existing order,
please include your order number.</p>
""",

    "TERMS_OF_SERVICE": """
<h2>Terms of Service</h2>

<p>Welcome to Rare and Rooted. These terms describe
the conditions that apply when you use our website
or purchase products from us.</p>

<h2>1. About our store</h2>

<p>Rare and Rooted is an online retailer based in
Alamo, Texas. We offer plants, seeds, growing supplies
and related products sourced from growers and suppliers.</p>

<p>When you place an order through our storefront,
you purchase directly from Rare and Rooted.
Some products may be shipped directly from our suppliers.</p>

<h2>2. Website use</h2>

<p>You agree to provide accurate information when
placing an order and to use our website for lawful
purposes. You must have the legal authority to enter
into a purchase agreement.</p>

<h2>3. Living plants and natural variation</h2>

<p>Plants are living organisms. Unless a listing
specifically identifies an exact specimen, photographs
represent the product, species or variety being offered.</p>

<p>Individual plants may differ in height, foliage,
coloration, maturity, branching and seasonal appearance.
Some plants may be dormant or experience temporary
stress during shipment.</p>

<p>Growth, flowering, fruit production and successful
cultivation depend on environmental conditions,
care and other factors. We do not guarantee specific
growing outcomes unless expressly stated.</p>

<h2>4. Product information</h2>

<p>We aim to provide accurate product descriptions,
botanical information, prices and photographs.
If we discover a material error affecting an order,
we will contact you to discuss the available options,
including cancellation and refund where appropriate.</p>

<h2>5. Pricing and payment</h2>

<p>Prices are displayed in the currency indicated
on our storefront. Applicable taxes and shipping
charges are presented during checkout.</p>

<p>Payment must be completed using an available
checkout method. Product availability may change
as inventory is updated.</p>

<h2>6. Order fulfillment</h2>

<p>Products may be fulfilled from different growing
locations and may arrive in separate shipments.
If an item becomes unavailable or cannot legally
be shipped to your destination, we will notify you
and refund the affected item.</p>

<h2>7. Shipping restrictions</h2>

<p>Live plants, seeds and growing materials may
be subject to agricultural, quarantine and destination
restrictions. We reserve the right to decline
shipments that cannot be fulfilled lawfully.</p>

<p>Additional information is available in our
<a href="https://rareandrooted.com/policies/shipping-policy">
Shipping Policy</a>.</p>

<h2>8. Returns and refunds</h2>

<p>Due to the living and perishable nature of
many products, returns are generally limited.
Please review our
<a href="https://rareandrooted.com/policies/refund-policy">
Refund Policy</a> before purchasing.</p>

<h2>9. Plant safety and care</h2>

<p>Some plants may be toxic or irritating to people
or animals. Customers should consider the suitability
of each plant for their household and growing environment.
Do not consume any plant or plant material unless
its identity and suitability for consumption have
been established.</p>

<h2>10. Website content</h2>

<p>Website content, photography, illustrations and
other materials belong to Rare and Rooted or their
respective owners and licensors. Third-party materials
remain subject to their applicable licenses.</p>

<h2>11. Privacy</h2>

<p>Our collection and use of personal information
are described in our
<a href="https://rareandrooted.com/policies/privacy-policy">
Privacy Policy</a>.</p>

<h2>12. Changes to these terms</h2>

<p>We may update these terms to reflect changes
to our products, services or business practices.
Updated terms will be published on this website.</p>

<h2>13. Consumer rights</h2>

<p>Nothing in these terms limits any rights or
remedies that cannot be excluded under applicable law.</p>

<h2>14. Contact</h2>

<p>Rare and Rooted<br>
Alamo, Texas, United States<br>
<a href="mailto:Kevin@rareandrooted.com">
Kevin@rareandrooted.com</a></p>
"""
}

for kind, body in additional_policies.items():
    if current.get(kind, {}).get("body", "").strip():
        print("PRESERVE:", kind)
        continue

    plans[kind] = body.strip()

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
