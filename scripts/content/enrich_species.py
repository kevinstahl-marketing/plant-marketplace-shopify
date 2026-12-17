from scripts.shared.shopify_admin import ShopifyAdmin
from pathlib import Path
from datetime import datetime
import argparse
import json

parser = argparse.ArgumentParser()
parser.add_argument("--apply", action="store_true")
args = parser.parse_args()

admin = ShopifyAdmin()

folder = Path("scripts/content/botanical")

library = {}

for path in sorted(folder.glob("batch_*.json")):
    batch = json.loads(path.read_text())

    for name, entry in batch.items():
        key = " ".join(name.casefold().split())

        if key in library:
            raise ValueError(f"Duplicate species: {name}")

        library[key] = entry

result = admin.graphql("""
{
  shop {
    primaryDomain {
      host
    }
  }
  metaobjectDefinitionByType(type: "plant_species") {
    fieldDefinitions {
      key
      type {
        name
      }
    }
  }
}
""")

host = result["shop"]["primaryDomain"]["host"]

if host not in ("rareandrooted.com", "www.rareandrooted.com"):
    raise RuntimeError("Wrong Shopify store")

types = {
    f["key"]: f["type"]["name"]
    for f in result["metaobjectDefinitionByType"]["fieldDefinitions"]
}

def rich(value):
    return json.dumps({
        "type": "root",
        "children": [{
            "type": "paragraph",
            "children": [{
                "type": "text",
                "value": value
            }]
        }]
    }, ensure_ascii=False)

def encode(key, value):
    kind = types[key]

    if kind == "rich_text_field":
        return rich(value)

    if kind in (
        "single_line_text_field",
        "multi_line_text_field"
    ):
        return value

    raise ValueError(f"Unsupported field: {key} ({kind})")

def fields(record):
    return {
        f["key"]: f["value"]
        for f in record["fields"]
    }

def empty(value):
    return value is None or not str(value).strip()

def normalize(value):
    return " ".join((value or "").casefold().split())

def equivalent(key, actual, expected):
    if types[key] == "rich_text_field":
        return json.loads(actual) == json.loads(expected)

    return actual == expected

records = []
cursor = None

while True:
    result = admin.graphql("""
    query Species($cursor: String) {
      metaobjects(
        type: "plant_species",
        first: 40,
        after: $cursor
      ) {
        nodes {
          id
          handle
          fields {
            key
            value
          }
        }
        pageInfo {
          hasNextPage
          endCursor
        }
      }
    }
    """, {"cursor": cursor})["metaobjects"]

    records.extend(result["nodes"])

    if not result["pageInfo"]["hasNextPage"]:
        break

    cursor = result["pageInfo"]["endCursor"]

plans = []
matched = set()

for record in records:
    existing = fields(record)
    name = normalize(existing.get("scientific_name"))

    if name not in library:
        continue

    matched.add(name)
    entry = library[name]
    changes = []

    for key, value in entry.items():
        if key == "source":
            continue

        if key not in types:
            print("UNKNOWN FIELD:", key)
            continue

        if not empty(existing.get(key)):
            continue

        changes.append({
            "key": key,
            "value": encode(key, value)
        })

    if changes:
        plans.append({
            "before": record,
            "name": name,
            "source": entry["source"],
            "changes": changes
        })

print("\n=== BOTANICAL ENRICHMENT ===")
print("Species in Shopify:", len(records))
print("Researched species:", len(library))
print("Matched species:", len(matched))
print("Records requiring updates:", len(plans))
print("Fields to populate:", sum(
    len(p["changes"]) for p in plans
))

for p in plans:
    print(
        p["name"],
        "→",
        ", ".join(f["key"] for f in p["changes"])
    )

for name in sorted(set(library) - matched):
    print("NO EXACT MATCH:", name)

if not args.apply or not plans:
    print("No Shopify changes made.")
    raise SystemExit()

receipt = Path("data/private") / (
    "species-enrichment-" +
    datetime.now().strftime("%Y%m%d-%H%M%S-%f") +
    ".json"
)

receipt.parent.mkdir(parents=True, exist_ok=True)

report = {
    "plans": plans,
    "completed": []
}

def save():
    receipt.write_text(
        json.dumps(report, indent=2, ensure_ascii=False)
    )

save()

for plan in plans:
    old = plan["before"]

    fresh = admin.graphql("""
    query Current($id: ID!) {
      metaobject(id: $id) {
        id
        fields {
          key
          value
        }
      }
    }
    """, {"id": old["id"]})["metaobject"]

    if not fresh or fields(fresh) != fields(old):
        print("SKIP CHANGED RECORD:", plan["name"])
        continue

    result = admin.graphql("""
    mutation Update(
      $id: ID!,
      $input: MetaobjectUpdateInput!
    ) {
      metaobjectUpdate(id: $id, metaobject: $input) {
        metaobject {
          id
          fields {
            key
            value
          }
        }
        userErrors {
          field
          message
        }
      }
    }
    """, {
        "id": old["id"],
        "input": {
            "fields": plan["changes"]
        }
    })["metaobjectUpdate"]

    if result["userErrors"]:
        raise RuntimeError(result["userErrors"])

    updated = fields(result["metaobject"])

    for change in plan["changes"]:
        key = change["key"]

        if not equivalent(
            key,
            updated[key],
            change["value"]
        ):
            raise RuntimeError(
                f"Verification failed: {plan['name']} {key}"
            )

    report["completed"].append(old["id"])
    save()

    print("VERIFIED:", plan["name"], flush=True)

print("Updated records:", len(report["completed"]))
print("Backup:", receipt)
