"""Inspect Rare and Rooted shipping zones and rates."""

from scripts.shared.shopify_admin import ShopifyAdmin
from pathlib import Path
import json

admin = ShopifyAdmin()

report = json.loads(
    Path("data/private/shipping-readiness.json").read_text()
)

assert report["store"] in (
    "rareandrooted.com",
    "www.rareandrooted.com"
)

print("=== SHIPPING CONFIGURATION ===")

try:
    features = admin.graphql("""
    {
      shop {
        features {
          marketDrivenShipping
        }
      }
    }
    """)
    print("Shipping features:", features["shop"]["features"])
except Exception as error:
    print("Market feature unavailable:", str(error)[:200])

query = """
query ShippingProfile($id: ID!) {
  deliveryProfile(id: $id) {
    id
    name
    default
    activeMethodDefinitionsCount
    locationsWithoutRatesCount
    zoneCountryCount

    profileLocationGroups {
      locationGroup {
        id
        locations(first: 25) {
          nodes {
            id
            name
          }
          pageInfo {
            hasNextPage
          }
        }
      }

      locationGroupZones(first: 10) {
        nodes {
          zone {
            id
            name

            countries {
              name
              provinces {
                name
                code
              }
            }
          }

          methodDefinitions(first: 10) {
            nodes {
              id
              name
              active
              description

              methodConditions {
                field
                operator

                conditionCriteria {
                  __typename

                  ... on MoneyV2 {
                    amount
                    currencyCode
                  }

                  ... on Weight {
                    value
                    unit
                  }
                }
              }

              rateProvider {
                __typename

                ... on DeliveryRateDefinition {
                  price {
                    amount
                    currencyCode
                  }
                }

                ... on DeliveryParticipant {
                  carrierService {
                    id
                    name
                  }

                  fixedFee {
                    amount
                    currencyCode
                  }

                  percentageOfRateFee

                  participantServices {
                    name
                    active
                  }
                }
              }
            }

            pageInfo {
              hasNextPage
            }
          }
        }

        pageInfo {
          hasNextPage
        }
      }
    }
  }
}
"""

profiles = []

for profile in report["profiles"]:
    print("\n====================================")
    print("PROFILE:", profile["name"])
    print("====================================")

    result = admin.graphql(
        query,
        {"id": profile["id"]}
    )["deliveryProfile"]

    profiles.append(result)

    print("Default:", result["default"])
    print("Active methods:", result["activeMethodDefinitionsCount"])
    print("Locations without rates:", result["locationsWithoutRatesCount"])
    print("Countries:", result["zoneCountryCount"])

    for group in result["profileLocationGroups"]:
        location_group = group["locationGroup"]

        print("\nLOCATION GROUP:", location_group["id"])

        for location in location_group["locations"]["nodes"]:
            print("LOCATION:", location["name"])

        if location_group["locations"]["pageInfo"]["hasNextPage"]:
            print("WARNING: More locations exist")

        zones = group["locationGroupZones"]

        for entry in zones["nodes"]:
            zone = entry["zone"]

            print("\nZONE:", zone["name"])

            for country in zone["countries"]:
                provinces = [
                    p["code"] for p in country["provinces"]
                ]

                print(
                    "COUNTRY:", country["name"],
                    "| Regions:", len(provinces)
                )

                if provinces:
                    print(", ".join(provinces))

            methods = entry["methodDefinitions"]

            for method in methods["nodes"]:
                print("\n  METHOD:", method["name"])
                print("  Active:", method["active"])

                provider = method["rateProvider"]
                kind = provider["__typename"]

                print("  Type:", kind)

                if kind == "DeliveryRateDefinition":
                    print("  Price:", provider["price"])

                if kind == "DeliveryParticipant":
                    print(
                        "  Carrier:",
                        provider["carrierService"]["name"]
                    )

                    print("  Fixed fee:", provider["fixedFee"])
                    print(
                        "  Percentage:",
                        provider["percentageOfRateFee"]
                    )

                    for service in provider["participantServices"]:
                        if service["active"]:
                            print("  SERVICE:", service["name"])

                for condition in method["methodConditions"]:
                    print(
                        "  CONDITION:",
                        condition["field"],
                        condition["operator"],
                        condition["conditionCriteria"]
                    )

            if methods["pageInfo"]["hasNextPage"]:
                print("WARNING: More methods exist")

        if zones["pageInfo"]["hasNextPage"]:
            print("WARNING: More zones exist")

output = Path("data/private/shipping-rates.json")
output.write_text(json.dumps(profiles, indent=2))

print("\nRate configuration saved:", output)
print("No live changes made.")
