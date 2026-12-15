import unittest

from scripts.inventory.intake import (
    suggested_price,
    alias_index,
    prepare,
)


class InventoryIntakeTests(unittest.TestCase):

    def setUp(self):
        self.row = {
            "supplier_handle": "nursery",
            "source_row_id": "1",
            "raw_plant_name": "Common fig",
            "wholesale_cost": "10",
            "raw_size": "1 gallon",
        }

    def test_margin(self):
        self.assertEqual(
            suggested_price("10", "0.5"), "20"
        )

    def test_round_up(self):
        self.assertEqual(
            suggested_price("10", "0.45"), "19"
        )

    def test_invalid_margin(self):
        with self.assertRaises(ValueError):
            suggested_price("10", "1")

    def test_safe_defaults(self):
        rows, _ = prepare(
            [self.row], [], {}
        )

        self.assertEqual(
            rows[0]["review_status"], "pending"
        )

        self.assertEqual(
            rows[0]["sync_action"], "skip"
        )

        self.assertEqual(
            rows[0]["availability_status"], "unknown"
        )

    def test_exact_duplicate_skipped(self):
        rows, count = prepare(
            [self.row], [self.row], {}
        )

        self.assertEqual(rows, [])
        self.assertEqual(count, 1)

    def test_changed_source_blocked(self):
        existing = {
            **self.row,
            "wholesale_cost": "12",
        }

        with self.assertRaises(ValueError):
            prepare([self.row], [existing], {})

    def test_approved_alias(self):
        aliases = alias_index([{
            "supplier_handle": "nursery",
            "raw_name": "Common fig",
            "species_handle": "ficus-carica",
            "review_status": "approved",
        }])

        rows, _ = prepare(
            [self.row], [], aliases
        )

        self.assertEqual(
            rows[0]["species_handle"],
            "ficus-carica"
        )

    def test_pending_alias_ignored(self):
        aliases = alias_index([{
            "supplier_handle": "nursery",
            "raw_name": "Common fig",
            "species_handle": "ficus-carica",
            "review_status": "pending",
        }])

        self.assertEqual(aliases, {})

    def test_ambiguous_alias_ignored(self):
        first = {
            "supplier_handle": "nursery",
            "raw_name": "Fig",
            "species_handle": "ficus-carica",
            "review_status": "approved",
        }

        second = {
            **first,
            "species_handle": "ficus-other",
        }

        self.assertEqual(
            alias_index([first, second]), {}
        )


if __name__ == "__main__":
    unittest.main()
