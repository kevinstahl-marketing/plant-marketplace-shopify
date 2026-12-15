import unittest

from scripts.inventory.create_products import (
    prepare,
    selected_inventory,
    stable_handle,
    stable_sku,
)


class InventoryTests(unittest.TestCase):

    def setUp(self):
        self.row = {
            "supplier_handle": "test-nursery",
            "source_row_id": "1",
            "raw_plant_name": "Common fig",
            "species_handle": "ficus-carica",
            "cultivar_handle": "",
            "normalized_size": "1 gallon",
            "product_title": "Common fig",
            "product_form": "live-plant",
            "wholesale_cost": "10.00",
            "retail_price": "24.00",
            "availability_status": "available",
            "review_status": "approved",
            "sync_action": "create",
            "classification_tags": "edible|fruit-tree|fig",
        }

    def test_group_sizes(self):
        second = {
            **self.row,
            "source_row_id": "2",
            "normalized_size": "3 gallon",
        }

        result = prepare([self.row, second])

        self.assertEqual(len(result), 1)
        self.assertEqual(len(result[0]["rows"]), 2)

    def test_duplicate_source(self):
        with self.assertRaises(ValueError):
            prepare([self.row, self.row])

    def test_invalid_margin(self):
        self.row["retail_price"] = "5"

        with self.assertRaises(ValueError):
            prepare([self.row])

    def test_unknown_quantity(self):
        self.row["reported_quantity"] = ""

        self.assertEqual(len(prepare([self.row])), 1)

    def test_negative_quantity(self):
        self.row["reported_quantity"] = "-5"

        with self.assertRaises(ValueError):
            prepare([self.row])

    def test_unavailable_product(self):
        self.row["availability_status"] = "unavailable"

        with self.assertRaises(ValueError):
            prepare([self.row])

    def test_pending_selection(self):
        self.row["review_status"] = "pending"

        with self.assertRaises(ValueError):
            selected_inventory([self.row])

    def test_skip(self):
        self.row["sync_action"] = "skip"

        self.assertEqual(
            selected_inventory([self.row]), []
        )

    def test_stable_sku(self):
        handle = stable_handle(self.row)

        self.assertEqual(
            stable_sku(self.row, handle),
            stable_sku(self.row, handle),
        )

    def test_supplier_isolation(self):
        second = {
            **self.row,
            "supplier_handle": "other-nursery",
        }

        self.assertNotEqual(
            stable_handle(self.row),
            stable_handle(second),
        )

    def test_existing_mapping_rejected(self):
        self.row["shopify_product_id"] = "existing"

        with self.assertRaises(ValueError):
            prepare([self.row])


if __name__ == "__main__":
    unittest.main()
