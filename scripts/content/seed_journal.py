"""Publish the initial Rare & Rooted editorial collection."""

import argparse
import json
from datetime import datetime
from pathlib import Path
from html import escape

from scripts.shared.shopify_admin import ShopifyAdmin
from scripts.workbook.manager import DEFAULT_WORKBOOK, workbook_data


BLOG = "the-growing-journal"
AUTHOR = "Rare & Rooted"

ARTICLES = [
    {
        "title": "A World Worth Growing",
        "handle": "a-world-worth-growing",
        "tag": "Our Story",
        "collection": "tropical-plants",
        "fallback": "rr-los-ebanos-bleeding-heart-vine",
        "summary": "A marketplace built around curiosity, connection, and the joy of growing something extraordinary.",
        "body": """
<p>There is something remarkable about bringing a living thing into your home.</p>

<p>A tiny cutting becomes a sprawling vine. A seed becomes a tree. A flower you have waited months to see finally opens.</p>

<p>Rare &amp; Rooted is built around that experience.</p>

<p>We want to create a place where curious growers can discover unusual plants, explore new species, connect with independent growers, and find something worth nurturing.</p>

<p>Whether you are beginning with your first houseplant or searching for the next addition to an established collection, there is always something new to discover.</p>

<h2>Stay curious</h2>

<p>Growing is about patience, curiosity, and the joy of watching something change.</p>

<p>Welcome to Rare &amp; Rooted.</p>
""",
    },
    {
        "title": "Five Tropical Fruit Trees Worth Discovering",
        "handle": "five-tropical-fruit-trees-worth-discovering",
        "tag": "Edible Gardening",
        "collection": "fruit-trees",
        "fallback": "rr-los-ebanos-barbados-cherry",
        "summary": "Discover five fascinating tropical fruits beyond the ordinary backyard orchard.",
        "body": """
<p>Growing fruit opens the door to an incredible world of botanical diversity. Beyond familiar apples and oranges are fascinating tropical species waiting to be explored.</p>

<h2>Sapodilla</h2>
<p>A tropical fruit tree known for its sweet, brown-sugar-like fruit.</p>

<h2>Barbados cherry</h2>
<p>A tropical shrub that produces bright red fruit.</p>

<h2>Black sapote</h2>
<p>An unusual fruit tree with distinctive dark, soft fruit pulp when ripe.</p>

<h2>Blue Java banana</h2>
<p>A striking banana variety admired for its blue-green unripe fruit.</p>

<h2>Jamaican strawberry tree</h2>
<p>A fast-growing tropical tree bearing small, sweet fruits.</p>

<p>Each species has different requirements for temperature, sunlight, space, and care. Discovering those differences is part of the adventure.</p>
""",
    },
    {
        "title": "The Beauty of a Texas Native Garden",
        "handle": "beauty-of-a-texas-native-garden",
        "tag": "Native Gardening",
        "collection": "texas-natives",
        "fallback": "rr-los-ebanos-red-yucca",
        "summary": "Discover the colors, textures, and understated beauty of Texas native plants.",
        "body": """
<p>A beautiful garden does not have to look tropical to feel extraordinary.</p>

<p>Texas is home to a remarkable diversity of plants, from flowering shrubs to resilient groundcovers.</p>

<h2>Growing with your surroundings</h2>

<p>Red yucca offers architectural form and striking flower stalks. Flame acanthus brings warm colors into the garden, while Texas sage provides silvery foliage and seasonal blooms.</p>

<p>Even smaller plants, such as frogfruit, can introduce an entirely different texture to an outdoor space.</p>

<p>Choose plants suited to your particular region and growing conditions. A native garden can be a wonderful way to feel more connected to the landscape around you.</p>
""",
    },
    {
        "title": "Why Plant Collectors Love Variegation",
        "handle": "why-plant-collectors-love-variegation",
        "tag": "Botanical Discoveries",
        "collection": "variegated-plants",
        "fallback": "rr-los-ebanos-variegated-rubber-tree",
        "summary": "Explore the fascinating patterns that make variegated foliage so captivating.",
        "body": """
<p>No two leaves are necessarily alike. That is part of what makes variegated plants so fascinating.</p>

<p>Patterns of green, cream, white, and yellow can turn familiar foliage into something entirely different.</p>

<h2>What is variegation?</h2>

<p>Variegation describes variation in coloration within plant tissues. It can arise through several biological mechanisms, and its expression differs among species and cultivars.</p>

<p>For collectors, these unusual patterns introduce another dimension to growing. Every new leaf becomes something to look forward to.</p>

<p>From variegated rubber trees to patterned tropical vines and striking ornamental foliage, there is an incredible range of plants to explore.</p>
""",
    },
    {
        "title": "Growing Something from Seed",
        "handle": "growing-something-from-seed",
        "tag": "Growing Guides",
        "collection": "seeds",
        "fallback": "rr-los-ebanos-moringa-tree",
        "summary": "Every plant begins somewhere. Discover the satisfaction of starting your own botanical adventure from seed.",
        "body": """
<p>There is an undeniable satisfaction in seeing the first signs of germination.</p>

<p>Growing from seed allows you to experience the earliest stages of a plant's development, from a tiny root to the emergence of its first leaves.</p>

<h2>Start with the species</h2>

<p>Some seeds germinate readily under warm, moist conditions. Others require specific preparation, temperature changes, or considerably more patience.</p>

<p>Rather than expecting every seed to behave the same way, approach each species as a small experiment.</p>

<p>Keep notes. Observe changes. Learn from the seeds that germinate and those that do not.</p>

<p>Sometimes the most rewarding part of growing is simply discovering what happens next.</p>
""",
    },
    {
        "title": "More Than Just a Plant Shop",
        "handle": "more-than-just-a-plant-shop",
        "tag": "Our Story",
        "collection": "new-arrivals",
        "fallback": "rr-los-ebanos-cape-honeysuckle",
        "summary": "Discover our vision for a marketplace connecting plants, independent growers, and curious people.",
        "body": """
<p>Behind every remarkable plant is a story.</p>

<p>Sometimes it is the story of a grower who has spent years developing a collection. Sometimes it is simply someone who discovered a love for growing things.</p>

<h2>Building a growing community</h2>

<p>Rare &amp; Rooted is being built to bring those stories together.</p>

<p>Our vision is a marketplace where independent growers, collectors, and curious beginners can discover plants and learn from one another.</p>

<p>We are starting with a growing catalog of tropical plants, edible species, flowering plants, seeds, and botanical curiosities.</p>

<p>But this is only the beginning.</p>

<p>We believe the most interesting thing about a plant marketplace is the community that grows around it.</p>
""",
    },
]


def value(record, key):
    return (record.get(key) or {}).get("value", "")


def footer_credit(photo):
    credit = escape(photo["credit"])
    source = photo.get("source", "")
    license_url = photo.get("license_url", "")

    if source.startswith("https://"):
        credit = f'<a href="{escape(source, quote=True)}">{credit}</a>'

    if license_url.startswith("https://"):
        credit += (
            f' · <a href="{escape(license_url, quote=True)}">'
            'Image license</a>'
        )

    return f'<p><small>Featured photograph: {credit}</small></p>'


def select_photo(admin, entry, collections, media_rows):
    collection = collections.get(entry["collection"], {})
    credit = value(collection, "credit")
    source = value(collection, "source")
    license_url = value(collection, "licenseUrl")
    image = collection.get("image")

    # Reuse credited collection images only when licensing is clear.
    if image and credit:
        text = credit.lower()

        if license_url.startswith("https://") and source.startswith("https://"):
            return {
                "url": image["url"],
                "alt": image.get("altText") or collection["title"],
                "credit": credit,
                "source": source,
                "license_url": license_url,
            }

        if any(token in text for token in (
            "(owned)", "(cc0)", "(public-domain)"
        )):
            return {
                "url": image["url"],
                "alt": image.get("altText") or collection["title"],
                "credit": credit,
            }

    # Fall back to approved catalog media with a compatible license.
    for row in media_rows:
        if row.get("product_handle") != entry["fallback"]:
            continue

        if row.get("review_status") != "approved":
            continue

        if row.get("license") not in {"owned", "cc0", "public-domain"}:
            continue

        if not row.get("shopify_file_id") or not row.get("attribution"):
            continue

        result = admin.graphql("""
          query Photo($id: ID!) {
            node(id: $id) {
              ... on MediaImage {
                image { url altText }
              }
            }
          }
        """, {"id": row["shopify_file_id"]})

        image = (result.get("node") or {}).get("image")

        if image:
            return {
                "url": image["url"],
                "alt": image.get("altText") or entry["fallback"].replace(
                    "rr-los-ebanos-", ""
                ).replace("-", " "),
                "credit": (
                    row["attribution"] + " (" + row["license"] + ")"
                ),
            }

    raise RuntimeError(
        f"No appropriately credited image found for {entry['title']}"
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    admin = ShopifyAdmin()

    blogs = admin.graphql("""
      {
        blogs(first: 50) {
          nodes {
            id title handle
            articles(first: 100) {
              nodes {
                id title handle isPublished
                image { url }
              }
              pageInfo { hasNextPage }
            }
          }
          pageInfo { hasNextPage }
        }
      }
    """)["blogs"]

    assert not blogs["pageInfo"]["hasNextPage"]

    blog = next(
        (b for b in blogs["nodes"] if b["handle"] == BLOG),
        None
    )

    if not blog:
        raise RuntimeError("Growing Journal blog was not found")

    assert not blog["articles"]["pageInfo"]["hasNextPage"]

    existing = {
        a["handle"].split("/")[-1]: a
        for a in blog["articles"]["nodes"]
    }

    result = admin.graphql("""
      {
        collections(first: 100) {
          nodes {
            title handle
            image { url altText }
            credit: metafield(namespace: "custom", key: "collection_image_credit") {
              value
            }
            source: metafield(namespace: "custom", key: "collection_image_source") {
              value
            }
            licenseUrl: metafield(namespace: "custom", key: "collection_image_license_url") {
              value
            }
          }
          pageInfo { hasNextPage }
        }
      }
    """)["collections"]

    assert not result["pageInfo"]["hasNextPage"]

    collections = {c["handle"]: c for c in result["nodes"]}
    media_rows = workbook_data(DEFAULT_WORKBOOK)["Media"][1]

    plans = []

    for entry in ARTICLES:
        if entry["handle"] in existing:
            print("PRESERVE EXISTING:", entry["title"])
            continue

        try:
            photo = select_photo(admin, entry, collections, media_rows)
        except RuntimeError as exc:
            if not str(exc).startswith("No appropriately credited image"):
                raise
            print("DEFERRED:", entry["title"])
            continue
        destination = "/collections/" + entry["collection"]

        payload = {
            "blogId": blog["id"],
            "title": entry["title"],
            "handle": entry["handle"],
            "author": {"name": AUTHOR},
            "summary": "<p>" + escape(entry["summary"]) + "</p>",
            "tags": [entry["tag"]],
            "isPublished": True,
            "image": {
                "url": photo["url"],
                "altText": photo["alt"],
            },
            "body": (
                entry["body"]
                + f'<p><a href="{destination}">Explore the collection</a></p>'
                + footer_credit(photo)
            ),
        }

        plans.append(payload)

        print("READY:", entry["title"])
        print("PHOTO:", photo["credit"])

    print("\nArticles to publish:", len(plans))

    if not args.apply:
        print("Dry run. No Shopify changes made.")
        return

    receipt = Path("data/private") / (
        "journal-publication-"
        + datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        + ".json"
    )

    receipt.parent.mkdir(parents=True, exist_ok=True)

    completed = []

    for payload in plans:
        result = admin.graphql("""
          mutation CreateArticle($article: ArticleCreateInput!) {
            articleCreate(article: $article) {
              article {
                id title handle isPublished
                image { url }
              }
              userErrors { field message }
            }
          }
        """, {"article": payload})["articleCreate"]

        if result["userErrors"]:
            raise RuntimeError(result["userErrors"])

        article = result["article"]
        completed.append(article)
        receipt.write_text(json.dumps(completed, indent=2))

        assert article["isPublished"]
        assert article["image"], "Article created but image needs verification"

        print(
            "PUBLISHED:",
            "/blogs/" + BLOG + "/" + article["handle"].split("/")[-1]
        )

    print("Published and verified:", len(completed))
    if completed:
        print("Receipt:", receipt)


if __name__ == "__main__":
    main()
