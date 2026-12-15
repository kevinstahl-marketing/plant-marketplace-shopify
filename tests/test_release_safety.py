import unittest

from scripts.inventory.create_products import (
    stable_handle,
    stable_sku,
)


class ReleaseSafetyTests(unittest.TestCase):

    def setUp(self):
        self.row = {
            "supplier_handle": "nursery",
            "species_handle": "ficus-carica",
            "product_form": "live-plant",
            "normalized_size": "1 gallon",
        }

    def test_generated_handle_is_managed(self):
        self.assertTrue(
            stable_handle(self.row).startswith("rr-")
        )

    def test_explicit_handle_must_be_managed(self):
        self.row["product_handle"] = "existing-product"

        with self.assertRaises(ValueError):
            stable_handle(self.row)

    def test_explicit_handle_cannot_bypass_identity(self):
        self.row["species_handle"] = ""
        self.row["product_handle"] = "rr-test"

        with self.assertRaises(ValueError):
            stable_handle(self.row)

    def test_explicit_sku_must_be_managed(self):
        self.row["variant_sku"] = "OTHER-123"

        with self.assertRaises(ValueError):
            stable_sku(self.row, stable_handle(self.row))

    def test_managed_explicit_sku(self):
        self.row["variant_sku"] = "RR-TEST-123"

        self.assertEqual(
            stable_sku(self.row, stable_handle(self.row)),
            "RR-TEST-123"
        )


if __name__ == "__main__":
    unittest.main()
