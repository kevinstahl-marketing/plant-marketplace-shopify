import unittest
from unittest.mock import Mock

from scripts.catalog.enrich_products import prepare
from scripts.content.import_records import convert_value


class ProductFormTests(unittest.TestCase):

    def setUp(self):
        self.admin = Mock()

        self.product = {
            "id": "p1",
            "handle": "test-plant",
            "title": "Test plant",
            "tags": [],
        }

        self.row = {
            "product_id": "p1",
            "product_handle": "test-plant",
            "product_form": "seed",
        }

    def plan(self):
        return prepare(
            self.admin,
            self.row,
            set(),
            {},
            {"p1": self.product},
        )

    def test_assign_form(self):
        result = self.plan()
        field = result["fields"][0]

        self.assertEqual(field["key"], "product_form")
        self.assertEqual(field["value"], "seed")
        self.assertIsNone(field["compareDigest"])

    def test_existing_form_unchanged(self):
        self.product["product_form"] = {"value": "seed"}
        self.assertEqual(self.plan()["fields"], [])

    def test_conflicting_form(self):
        self.product["product_form"] = {"value": "live-plant"}

        with self.assertRaisesRegex(ValueError, "conflicts"):
            self.plan()

    def test_invalid_form(self):
        self.row["product_form"] = "unknown"

        with self.assertRaisesRegex(ValueError, "Invalid"):
            self.plan()

    def test_blank_form_preserved(self):
        self.row["product_form"] = ""
        self.assertEqual(self.plan()["fields"], [])

    def test_invalid_supplier_role(self):
        with self.assertRaisesRegex(ValueError, "Invalid"):
            convert_value(
                self.admin,
                {
                    "key": "partner_type",
                    "type": "single_line_text_field",
                },
                "invalid",
            )


if __name__ == "__main__":
    unittest.main()
