import unittest
from unittest.mock import Mock, patch

from scripts.catalog.enrich_products import (
    fetch_products,
    parse_tags,
    prepare,
)


class CatalogTests(unittest.TestCase):

    def setUp(self):
        self.admin = Mock()
        self.product = {
            "id": "p1",
            "title": "Test plant",
            "handle": "test-plant",
            "tags": ["Shopify Collective", "Tropical"],
        }

        self.row = {
            "product_id": "p1",
            "product_handle": "test-plant",
            "classification_tags": '["tropical", "edible"]',
        }

    def test_batch_retrieval(self):
        ids = [f"p{i}" for i in range(65)]

        self.admin.graphql.side_effect = (
            lambda query, variables: {
                "nodes": [
                    {"id": x} for x in variables["ids"]
                ]
            }
        )

        result = fetch_products(self.admin, ids)

        self.assertEqual(len(result), 65)
        self.assertEqual(self.admin.graphql.call_count, 2)

    def test_missing_product(self):
        with self.assertRaisesRegex(ValueError, "not found"):
            prepare(self.admin, self.row, set(), {}, {})

    def test_tag_parsing(self):
        self.assertEqual(
            parse_tags('["tropical", "edible"]'),
            {"tropical", "edible"},
        )

    def test_preserve_existing_tags(self):
        result = prepare(
            self.admin,
            self.row,
            {"tropical", "edible"},
            {},
            {"p1": self.product},
        )

        self.assertEqual(result["tags"], ["edible"])
        self.assertEqual(result["fields"], [])

    def test_unknown_tag_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unknown"):
            prepare(
                self.admin,
                self.row,
                set(),
                {},
                {"p1": self.product},
            )

    def test_handle_mismatch_rejected(self):
        self.row["product_handle"] = "wrong"

        with self.assertRaisesRegex(ValueError, "mismatch"):
            prepare(
                self.admin,
                self.row,
                set(),
                {},
                {"p1": self.product},
            )

    @patch("scripts.catalog.enrich_products.lookup")
    def test_conflicting_reference_rejected(self, lookup):
        self.row["species_handle"] = "test-species"
        self.product["species"] = {"value": "old-id"}

        lookup.return_value = {
            "id": "new-id",
            "capabilities": {
                "publishable": {"status": "ACTIVE"}
            },
        }

        with self.assertRaisesRegex(ValueError, "conflicts"):
            prepare(
                self.admin,
                self.row,
                {"tropical", "edible"},
                {},
                {"p1": self.product},
            )


if __name__ == "__main__":
    unittest.main()
