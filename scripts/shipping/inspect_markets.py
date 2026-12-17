"""Inspect market-driven Shopify shipping configuration."""

from scripts.shared.shopify_admin import ShopifyAdmin
from pathlib import Path
import json

admin = ShopifyAdmin()

identity = admin.graphql("""
{
  shop {
    name
    primaryDomain {
      host
    }
    features {
      marketDrivenShipping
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

assert domain in (
    "rareandrooted.com",
    "www.rareandrooted.com"
)

scopes = {
    row["handle"]
    for row in identity["currentAppInstallation"]["accessScopes"]
}

print("\n=== STORE ===")
print(identity["shop"]["name"])
print(domain)
print(identity["shop"]["features"])

print("\n=== ACCESS ===")

for scope in (
    "read_shipping",
    "write_shipping",
    "read_markets",
    "write_markets"
):
    print(scope, "READY" if scope in scopes else "MISSING")

if "read_markets" not in scopes:
    print("\nEnable Markets permissions and rerun.")
    raise SystemExit(0)

print("\n=== MARKETS ===")

result = admin.graphql("""
{
  markets(first: 50) {
    nodes {
      id
      name
      handle
      status
      type

      delivery {
        shipping {
          isEnabled

          optionDefinitionsCount {
            count
          }

          optionDefinitions(first: 20) {
            nodes {
              __typename
            }

            pageInfo {
              hasNextPage
            }
          }
        }
      }
    }

    pageInfo {
      hasNextPage
    }
  }
}
""")["markets"]

for market in result["nodes"]:
    print("\nMARKET:", market["name"])
    print("ID:", market["id"])
    print("Handle:", market["handle"])
    print("Status:", market["status"])
    print("Type:", market["type"])

    shipping = market["delivery"]["shipping"]

    if shipping:
        print("Shipping enabled:", shipping["isEnabled"])
        print(
            "Options:",
            shipping["optionDefinitionsCount"]["count"]
        )
    else:
        print("No explicit shipping configuration; check inheritance.")

print("\n=== SHIPPING SCHEMA ===")

types = [
    "ShippingConfiguration",
    "DeliveryOptionDefinition",
    "ShippingConfigurationInput",
    "MarketUpdateInput",
    "MarketDeliveryConfigurationsInput"
]

schemas = {}

for type_name in types:
    try:
        schema = admin.graphql("""
        query InspectType($name: String!) {
          __type(name: $name) {
            name
            kind

            fields {
              name
              type {
                kind
                name
                ofType {
                  kind
                  name
                  ofType {
                    kind
                    name
                  }
                }
              }
            }

            inputFields {
              name
              type {
                kind
                name
                ofType {
                  kind
                  name
                }
              }
            }
          }
        }
        """, {"name": type_name})["__type"]

        if not schema:
            print(type_name, "not present")
            continue

        schemas[type_name] = schema

        print("\nTYPE:", type_name)

        for field in (
            schema.get("fields")
            or schema.get("inputFields")
            or []
        ):
            field_type = field["type"]

            while field_type.get("ofType"):
                field_type = field_type["ofType"]

            print(" ", field["name"], "|", field_type.get("name"))

    except Exception as error:
        print("Schema inspection:", str(error)[:300])

output = Path("data/private/shipping-markets.json")

output.write_text(json.dumps({
    "markets": result,
    "schemas": schemas
}, indent=2))

print("\nSaved:", output)
print("No live changes made.")
