"""Provision merchant-owned botanical content definitions.

Dry run by default.
Supports explicit optional field additions. Never deletes definitions.
"""

import argparse
import json
import os
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCHEMA = ROOT / "docs/content/schema.json"


sys.path.insert(
    0, str(Path(__file__).resolve().parents[2])
)

from scripts.shared.shopify_admin import ShopifyAdmin


_admin = None


def graphql(query, variables=None):
    global _admin

    if _admin is None:
        _admin = ShopifyAdmin(
            store=args.store,
            version=args.version,
        )

    return _admin.graphql(query, variables)


def get_metaobject(kind):
    data = graphql("""
      query Definition($type: String!) {
        metaobjectDefinitionByType(type: $type) {
          id
          type
          name
          displayNameKey
          access {
            storefront
          }
          fieldDefinitions {
            key
            required
            type { name }
            validations { name value }
          }
        }
      }
    """, {"type": kind})

    return data["metaobjectDefinitionByType"]


def get_metafield(item):
    cursor = None

    while True:
        data = graphql("""
          query Definitions(
            $owner: MetafieldOwnerType!,
            $namespace: String!,
            $after: String
          ) {
            metafieldDefinitions(
              first: 100,
              ownerType: $owner,
              namespace: $namespace,
              after: $after
            ) {
              nodes {
                id
                namespace
                key
                type { name }
                validations { name value }
              }
              pageInfo {
                hasNextPage
                endCursor
              }
            }
          }
        """, {
            "owner": item["owner_type"],
            "namespace": item["namespace"],
            "after": cursor,
        })

        connection = data["metafieldDefinitions"]

        for field in connection["nodes"]:
            if field["key"] == item["key"]:
                return field

        if not connection["pageInfo"]["hasNextPage"]:
            return None

        cursor = connection["pageInfo"]["endCursor"]


def metaobject_field_input(field, ids):
    definition = {
        "key": field["key"],
        "name": field["name"],
        "type": field["type"],
        "required": field.get("required", False),
    }

    reference = field.get("reference_definition")

    if reference:
        definition["validations"] = [{
            "name": "metaobject_definition_id",
            "value": ids[reference],
        }]

    return definition


def metaobject_input(item, ids):
    return {
        "name": item["name"],
        "type": item["type"],
        "displayNameKey": item["display_name_key"],
        "access": {
            "storefront": "PUBLIC_READ"
        },
        "capabilities": {
            "publishable": {
                "enabled": True
            }
        },
        "fieldDefinitions": [
            metaobject_field_input(field, ids)
            for field in item["fields"]
        ],
    }


def metafield_input(item, ids):
    definition = {
        "name": item["name"],
        "namespace": item["namespace"],
        "key": item["key"],
        "type": item["type"],
        "ownerType": item["owner_type"],
    }

    reference = item.get("reference_definition")

    if reference:
        definition["validations"] = [{
            "name": "metaobject_definition_id",
            "value": ids[reference],
        }]

    return definition


def create_metaobject(item, ids):
    data = graphql("""
      mutation Create($definition: MetaobjectDefinitionCreateInput!) {
        metaobjectDefinitionCreate(definition: $definition) {
          metaobjectDefinition {
            id
            type
          }
          userErrors {
            field
            message
          }
        }
      }
    """, {"definition": metaobject_input(item, ids)})

    result = data["metaobjectDefinitionCreate"]

    if result["userErrors"]:
        raise RuntimeError(
            json.dumps(result["userErrors"], indent=2)
        )

    return result["metaobjectDefinition"]["id"]


def create_metafield(item, ids):
    data = graphql("""
      mutation Create($definition: MetafieldDefinitionInput!) {
        metafieldDefinitionCreate(definition: $definition) {
          createdDefinition {
            id
            namespace
            key
          }
          userErrors {
            field
            message
          }
        }
      }
    """, {
        "definition": metafield_input(item, ids)
    })

    result = data["metafieldDefinitionCreate"]

    if result["userErrors"]:
        raise RuntimeError(
            json.dumps(result["userErrors"], indent=2)
        )

    return result["createdDefinition"]["id"]



def add_metaobject_fields(identifier, fields, ids):
    operations = [
        {"create": metaobject_field_input(field, ids)}
        for field in fields
    ]

    data = graphql("""
      mutation AddFields(
        $id: ID!,
        $definition: MetaobjectDefinitionUpdateInput!
      ) {
        metaobjectDefinitionUpdate(
          id: $id,
          definition: $definition
        ) {
          metaobjectDefinition { id type }
          userErrors { field message }
        }
      }
    """, {
        "id": identifier,
        "definition": {
            "fieldDefinitions": operations,
        },
    })

    result = data["metaobjectDefinitionUpdate"]

    if result["userErrors"]:
        raise RuntimeError(
            json.dumps(result["userErrors"], indent=2)
        )

    if not result["metaobjectDefinition"]:
        raise RuntimeError("Definition update not returned")


def inspect_metaobject(item, existing, ids):
    problems = []

    fields = {
        field["key"]: field
        for field in existing["fieldDefinitions"]
    }

    for expected in item["fields"]:
        actual = fields.get(expected["key"])

        if not actual:
            problems.append(
                f"Missing field: {expected['key']}"
            )
            continue

        if actual["type"]["name"] != expected["type"]:
            problems.append(
                f"Type mismatch: {expected['key']}"
            )

        if actual["required"] != expected.get("required", False):
            problems.append(
                f"Required mismatch: {expected['key']}"
            )

        reference = expected.get("reference_definition")

        if reference:
            validations = {
                value["name"]: value["value"]
                for value in actual["validations"]
            }

            if (
                reference not in ids
                or validations.get("metaobject_definition_id")
                != ids[reference]
            ):
                problems.append(
                    f"Reference mismatch: {expected['key']}"
                )

    if existing["displayNameKey"] != item["display_name_key"]:
        problems.append("Display name field mismatch")

    if existing["access"]["storefront"] != "PUBLIC_READ":
        problems.append("Storefront access mismatch")

    return problems


parser = argparse.ArgumentParser()
parser.add_argument(
    "--store",
    default=os.environ.get(
        "SHOPIFY_FLAG_STORE",
        "unhg0x-fm.myshopify.com",
    ),
)
parser.add_argument("--version", default="2026-07")
parser.add_argument("--apply", action="store_true")
parser.add_argument("--allow-additions", action="store_true")
args = parser.parse_args()

schema = json.loads(SCHEMA.read_text())

print(f"Store: {args.store}")
print(f"API: {args.version}")
print(f"Mode: {'APPLY' if args.apply else 'DRY RUN'}")

ids = {}
missing_objects = []
missing_fields = []
additions = []
conflicts = []

print("\n=== METAOBJECT DEFINITIONS ===")

for item in schema["metaobjects"]:
    kind = item["type"]
    existing = get_metaobject(kind)

    if not existing:
        print(f"PLAN    {kind}")
        missing_objects.append(item)
        continue

    ids[kind] = existing["id"]
    problems = inspect_metaobject(item, existing, ids)

    existing_keys = {
        field["key"]
        for field in existing["fieldDefinitions"]
    }

    optional_additions = [
        field for field in item["fields"]
        if field["key"] not in existing_keys
        and not field.get("required", False)
    ]

    if args.allow_additions and optional_additions:
        permitted = {
            f"Missing field: {field['key']}"
            for field in optional_additions
        }

        problems = [
            problem for problem in problems
            if problem not in permitted
        ]

        additions.append((item, optional_additions))

        for field in optional_additions:
            print(f"ADD     {kind}.{field['key']}")

    if problems:
        conflicts.extend(
            f"{kind}: {problem}"
            for problem in problems
        )
        print(f"CONFLICT {kind}")
    elif not (args.allow_additions and optional_additions):
        print(f"EXISTS  {kind}")

print("\n=== METAFIELD DEFINITIONS ===")

for item in schema["metafields"]:
    label = (
        f"{item['owner_type']}:"
        f"{item['namespace']}.{item['key']}"
    )

    existing = get_metafield(item)

    if not existing:
        print(f"PLAN    {label}")
        missing_fields.append(item)
        continue

    problems = []

    if existing["type"]["name"] != item["type"]:
        problems.append("Type mismatch")

    reference = item.get("reference_definition")

    if reference:
        validations = {
            value["name"]: value["value"]
            for value in existing["validations"]
        }

        if (
            reference not in ids
            or validations.get("metaobject_definition_id")
            != ids[reference]
        ):
            problems.append("Reference definition mismatch")

    if problems:
        conflicts.extend(
            f"{label}: {problem}"
            for problem in problems
        )
        print(f"CONFLICT {label}")
    else:
        print(f"EXISTS  {label}")

print("\n=== PROVISIONING SUMMARY ===")
print(f"Missing metaobjects: {len(missing_objects)}")
print(f"Missing metafields: {len(missing_fields)}")
print("Optional field additions:", sum(
    len(fields) for _, fields in additions
))
print(f"Conflicts: {len(conflicts)}")

if conflicts:
    for conflict in conflicts:
        print(f" - {conflict}")

    raise SystemExit(
        "Existing definitions require manual review."
    )

if not args.apply:
    print("\nDry run complete. No store changes made.")
    raise SystemExit(0)

for item in missing_objects:
    ids[item["type"]] = create_metaobject(item, ids)
    print(f"CREATED {item['type']}", flush=True)

for item, fields in additions:
    identifier = ids[item["type"]]

    current = get_metaobject(item["type"])

    if not current or current["id"] != identifier:
        raise RuntimeError("Definition identity changed")

    existing_keys = {
        field["key"]
        for field in current["fieldDefinitions"]
    }

    if any(f["key"] in existing_keys for f in fields):
        raise RuntimeError(
            "Definition changed after planning; rerun"
        )

    add_metaobject_fields(identifier, fields, ids)

    verified = get_metaobject(item["type"])
    problems = inspect_metaobject(item, verified, ids)

    if problems:
        raise RuntimeError(str(problems))

    print(f"ADDED {item['type']}: {len(fields)} fields")

for item in missing_fields:
    identifier = create_metafield(item, ids)
    print(
        f"CREATED {item['namespace']}.{item['key']}: "
        f"{identifier}",
        flush=True,
    )

print("\nProvisioning completed.")
