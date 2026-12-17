"""Rare and Rooted botanical taxonomy enrichment."""

from scripts.shared.shopify_admin import ShopifyAdmin
from pathlib import Path
from datetime import datetime
from urllib.request import Request, urlopen
from urllib.parse import urlencode, quote
from collections import Counter
import argparse
import hashlib
import json
import re
import time

parser = argparse.ArgumentParser()
parser.add_argument("--apply", action="store_true")
parser.add_argument("--refresh", action="store_true")
parser.add_argument("--include-kew", action="store_true")
parser.add_argument("--include-names", action="store_true")
args = parser.parse_args()

admin = ShopifyAdmin()

private = Path("data/private")
cache = private / "taxonomy-cache"
cache.mkdir(parents=True, exist_ok=True)

GBIF = "https://api.gbif.org/v1"
POWO = "https://powo.science.kew.org/api/2"

def normalize(value):
    return " ".join(
        str(value or "").casefold().split()
    )

def fetch(url):
    key = hashlib.sha256(url.encode()).hexdigest()
    path = cache / f"{key}.json"

    if path.exists() and not args.refresh:
        return json.loads(path.read_text())

    request = Request(
        url,
        headers={
            "User-Agent": "RareAndRootedBotanicalResearch/1.0",
            "Accept": "application/json"
        }
    )

    for attempt in range(3):
        try:
            time.sleep(.6)

            with urlopen(request, timeout=25) as response:
                data = json.loads(response.read())

            path.write_text(
                json.dumps(data, ensure_ascii=False)
            )

            return data

        except Exception:
            if attempt == 2:
                raise

            time.sleep(2 ** (attempt + 1))

def existing_fields(record):
    return {
        f["key"]: f["value"]
        for f in record["fields"]
    }

def missing(value):
    return (
        value is None
        or str(value).strip() in ("", "[]", "null")
    )

store = admin.graphql("""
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

host = store["shop"]["primaryDomain"]["host"]

if host not in (
    "rareandrooted.com",
    "www.rareandrooted.com"
):
    raise RuntimeError("Wrong Shopify store")

types = {
    f["key"]: f["type"]["name"]
    for f in store["metaobjectDefinitionByType"]["fieldDefinitions"]
}

expected = {
    "common_names": "list.single_line_text_field",
    "family": "single_line_text_field",
    "native_region": "single_line_text_field"
}

for key, kind in expected.items():
    if types.get(key) != kind:
        raise RuntimeError(
            f"Unexpected field definition: {key}"
        )

records = []
cursor = None

while True:
    page = admin.graphql("""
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

    records.extend(page["nodes"])

    if not page["pageInfo"]["hasNextPage"]:
        break

    cursor = page["pageInfo"]["endCursor"]

def gbif_lookup(name):
    url = GBIF + "/species/match?" + urlencode({
        "name": name,
        "kingdom": "Plantae",
        "rank": "SPECIES",
        "strict": "true"
    })

    match = fetch(url)

    if match.get("matchType") != "EXACT":
        return None

    if match.get("rank") != "SPECIES":
        return None

    if match.get("kingdom") != "Plantae":
        return None

    if match.get("confidence", 0) < 95:
        return None

    if normalize(match.get("canonicalName")) != normalize(name):
        return None

    if match.get("status") != "ACCEPTED":
        return None

    return match

def english_names(key, scientific):
    url = (
        f"{GBIF}/species/{key}/vernacularNames"
        "?limit=100"
    )

    result = fetch(url)
    candidates = {}
    scores = Counter()

    for entry in result.get("results", []):
        language = normalize(entry.get("language"))

        if language not in (
            "eng", "en", "english"
        ):
            continue

        value = " ".join(
            (entry.get("vernacularName") or "").split()
        )

        if not 3 <= len(value) <= 65:
            continue

        if normalize(value) == normalize(scientific):
            continue

        if re.search(r"[<>{}|;/]", value):
            continue

        if len(value.split()) > 7:
            continue

        normalized = normalize(value)

        candidates[normalized] = value
        scores[normalized] += 1

    return [
        candidates[key]
        for key, count in scores.most_common(3)
        if count >= 2
    ]

def kew_lookup(name):
    url = POWO + "/search?" + urlencode({
        "q": name
    })

    result = fetch(url)

    matches = []

    for item in result.get("results", []):
        if normalize(item.get("name")) != normalize(name):
            continue

        if normalize(item.get("rank")) != "species":
            continue

        status = normalize(item.get("taxonomicStatus"))

        if item.get("accepted") is not True and status != "accepted":
            continue

        if not item.get("fqId"):
            continue

        matches.append(item)

    if len(matches) != 1:
        return None

    identifier = matches[0]["fqId"]

    detail_url = (
        POWO + "/taxon/" +
        quote(identifier, safe=":") +
        "?fields=distribution"
    )

    detail = fetch(detail_url)

    if normalize(detail.get("name")) != normalize(name):
        return None

    distribution = detail.get("distribution") or {}

    if not isinstance(distribution, dict):
        return None

    natives = distribution.get("natives") or []

    regions = sorted({
        entry["name"].strip()
        for entry in natives
        if isinstance(entry, dict)
        and isinstance(entry.get("name"), str)
        and entry["name"].strip()
    })

    if not regions:
        return None

    value = ", ".join(regions)

    if len(value) > 500:
        return None

    return {
        "value": value,
        "source": (
            "https://powo.science.kew.org/taxon/" +
            identifier
        )
    }

plans = []
review = []
counts = Counter()

print("\n=== BOTANICAL TAXONOMY RESEARCH ===")
print("Species:", len(records))
print("Mode:", "APPLY" if args.apply else "DRY RUN")

for index, record in enumerate(records, 1):
    fields = existing_fields(record)

    name = fields.get("scientific_name")

    if not name:
        continue

    needed = [
        key for key in expected
        if missing(fields.get(key))
    ]

    if not needed:
        continue

    print(
        f"\n[{index}/{len(records)}] {name}",
        flush=True
    )

    changes = []
    sources = {}
    problems = []

    if "family" in needed or (args.include_names and "common_names" in needed):
        try:
            match = gbif_lookup(name)

            if not match:
                problems.append("GBIF uncertain or synonym")
            else:
                key = match["usageKey"]

                sources["gbif"] = (
                    f"https://www.gbif.org/species/{key}"
                )

                family = match.get("family", "")

                if (
                    "family" in needed
                    and re.fullmatch(
                        r"[A-Z][a-z]+aceae",
                        family or ""
                    )
                ):
                    changes.append({
                        "key": "family",
                        "value": family
                    })

                    print("  Family:", family)

                if args.include_names and "common_names" in needed:
                    names = english_names(key, name)

                    if names:
                        changes.append({
                            "key": "common_names",
                            "value": json.dumps(
                                names,
                                ensure_ascii=False
                            )
                        })

                        print("  Common names:", names)

                    else:
                        problems.append(
                            "No corroborated English name"
                        )

        except Exception as exc:
            problems.append(f"GBIF: {exc}")

    if args.include_kew and "native_region" in needed:
        try:
            found = kew_lookup(name)

            if found:
                changes.append({
                    "key": "native_region",
                    "value": found["value"]
                })

                sources["kew"] = found["source"]

                print("  Native:", found["value"])

            else:
                problems.append(
                    "Kew exact native distribution unavailable"
                )

        except Exception as exc:
            problems.append(f"Kew: {exc}")

    if changes:
        plans.append({
            "name": name,
            "before": record,
            "changes": changes,
            "sources": sources
        })

        counts.update(c["key"] for c in changes)

    if problems:
        review.append({
            "name": name,
            "issues": problems
        })

        for problem in problems:
            print("  REVIEW:", problem)

report = {
    "plans": plans,
    "review": review,
    "counts": dict(counts)
}

report_path = private / "taxonomy-current.json"

report_path.write_text(
    json.dumps(report, indent=2, ensure_ascii=False)
)

print("\n=== TAXONOMY SUMMARY ===")

print("Species inspected:", len(records))
print("Species with proposed updates:", len(plans))
print("Family additions:", counts["family"])
print("Common name additions:", counts["common_names"])
print("Native region additions:", counts["native_region"])
print("Total proposed fields:", sum(counts.values()))
print("Species requiring review:", len(review))
print("Research report:", report_path)

if not args.apply or not plans:
    print("No Shopify changes made.")
    raise SystemExit()

backup = private / (
    "taxonomy-backup-" +
    datetime.now().strftime("%Y%m%d-%H%M%S-%f") +
    ".json"
)

receipt = {
    "plans": plans,
    "completed": [],
    "skipped": []
}

def save():
    backup.write_text(
        json.dumps(
            receipt,
            indent=2,
            ensure_ascii=False
        )
    )

save()

for index, plan in enumerate(plans, 1):
    old = plan["before"]

    current = admin.graphql("""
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

    if not current:
        receipt["skipped"].append(plan["name"])
        save()
        continue

    values = existing_fields(current)

    if (
        normalize(values.get("scientific_name"))
        != normalize(plan["name"])
    ):
        print("SKIP: scientific name changed")
        receipt["skipped"].append(plan["name"])
        save()
        continue

    changes = [
        c for c in plan["changes"]
        if missing(values.get(c["key"]))
    ]

    if not changes:
        continue

    response = admin.graphql("""
    mutation Update(
      $id: ID!,
      $input: MetaobjectUpdateInput!
    ) {
      metaobjectUpdate(
        id: $id,
        metaobject: $input
      ) {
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
            "fields": changes
        }
    })["metaobjectUpdate"]

    if response["userErrors"]:
        print("ERROR:", response["userErrors"])
        receipt["skipped"].append(plan["name"])
        save()
        continue

    updated = existing_fields(response["metaobject"])

    for change in changes:
        key = change["key"]
        actual = updated.get(key)
        expected_value = change["value"]

        if key == "common_names":
            valid = json.loads(actual) == json.loads(
                expected_value
            )
        else:
            valid = actual == expected_value

        if not valid:
            raise RuntimeError(
                f"Verification failed: {plan['name']} {key}"
            )

    receipt["completed"].append(plan["name"])
    save()

    print(
        f"{index}/{len(plans)} VERIFIED:",
        plan["name"],
        flush=True
    )

print("\n=== COMPLETE ===")
print("Species updated:", len(receipt["completed"]))
print("Skipped:", len(receipt["skipped"]))
print("Backup:", backup)
