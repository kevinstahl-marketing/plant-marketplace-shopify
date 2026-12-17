"""Complete the Growing Journal without overwriting populated articles."""

from scripts.shared.shopify_admin import ShopifyAdmin
from scripts.content.seed_journal import ARTICLES, BLOG, AUTHOR
from datetime import datetime
from pathlib import Path
from html import escape, unescape
import argparse
import json
import re

parser = argparse.ArgumentParser()
parser.add_argument("--apply", action="store_true")
args = parser.parse_args()

admin = ShopifyAdmin()

result = admin.graphql("""
{
  shop {
    primaryDomain {
      host
    }
  }
  blogs(first: 50) {
    nodes {
      id
      title
      handle
      articles(first: 100) {
        nodes {
          id
          handle
          title
          body
          summary
          isPublished
          image {
            url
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
""")

assert result["shop"]["primaryDomain"]["host"] in (
    "rareandrooted.com",
    "www.rareandrooted.com"
)

assert not result["blogs"]["pageInfo"]["hasNextPage"]

blog = next(
    b for b in result["blogs"]["nodes"]
    if b["handle"] == BLOG
)

assert not blog["articles"]["pageInfo"]["hasNextPage"]

existing = {
    a["handle"].split("/")[-1]: a
    for a in blog["articles"]["nodes"]
}

def plain(html):
    return unescape(
        re.sub(r"<[^>]+>", " ", html or "")
    ).strip()

plans = []

for entry in ARTICLES:
    handle = entry["handle"]
    old = existing.get(handle)

    body = (
        entry["body"].strip()
        + '<p><a href="/collections/'
        + escape(entry["collection"])
        + '">Explore the collection</a></p>'
    )

    if old:
        if not old["isPublished"]:
            print("PRESERVE UNPUBLISHED:", handle)
            continue

        if plain(old["body"]) or "<img" in (old["body"] or ""):
            print("PRESERVE:", handle, len(plain(old["body"])))
            continue

        plans.append({
            "action": "update",
            "id": old["id"],
            "handle": handle,
            "input": {
                "body": body
            }
        })

    else:
        plans.append({
            "action": "create",
            "handle": handle,
            "input": {
                "blogId": blog["id"],
                "title": entry["title"],
                "handle": handle,
                "author": {"name": AUTHOR},
                "summary": "<p>" + escape(entry["summary"]) + "</p>",
                "body": body,
                "tags": [entry["tag"]],
                "isPublished": True
            }
        })

print("\n=== JOURNAL PLAN ===")

for plan in plans:
    print(plan["action"].upper(), plan["handle"])

if not args.apply or not plans:
    print("No changes made.")
    raise SystemExit()

receipt = Path("data/private") / (
    "journal-completion-" +
    datetime.now().strftime("%Y%m%d-%H%M%S") +
    ".json"
)

receipt.parent.mkdir(parents=True, exist_ok=True)

record = {
    "before": existing,
    "plans": plans,
    "completed": []
}

def save():
    receipt.write_text(json.dumps(record, indent=2))

save()

for plan in plans:
    if plan["action"] == "create":
        response = admin.graphql("""
        mutation Create($article: ArticleCreateInput!) {
          articleCreate(article: $article) {
            article {
              id
              title
              handle
              body
              isPublished
            }
            userErrors {
              field
              message
            }
          }
        }
        """, {
            "article": plan["input"]
        })["articleCreate"]

    else:
        fresh = admin.graphql("""
        query Current($id: ID!) {
          node(id: $id) {
            ... on Article {
              body
            }
          }
        }
        """, {"id": plan["id"]})["node"]

        if fresh["body"] != existing[plan["handle"]]["body"]:
            raise RuntimeError("Article changed during operation")

        response = admin.graphql("""
        mutation Update($id: ID!, $article: ArticleUpdateInput!) {
          articleUpdate(id: $id, article: $article) {
            article {
              id
              title
              handle
              body
              isPublished
            }
            userErrors {
              field
              message
            }
          }
        }
        """, {
            "id": plan["id"],
            "article": plan["input"]
        })["articleUpdate"]

    if response["userErrors"]:
        raise RuntimeError(response["userErrors"])

    article = response["article"]

    assert article["isPublished"]
    assert len(plain(article["body"])) > 100

    record["completed"].append(article["id"])
    save()

    print("VERIFIED:", article["title"])

print("Backup:", receipt)
