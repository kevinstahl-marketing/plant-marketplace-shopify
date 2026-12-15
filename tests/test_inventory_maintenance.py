import unittest

from scripts.inventory.maintain import (
    build_plan,
    quantity,
    selected_rows,
)


class MaintenanceTests(unittest.TestCase):

    def setUp(self):
        self.row = {
            "sync_action": "update-price",
            "review_status": "approved",
            "shopify_variant_id": "variant-1",
            "shopify_product_id": "product-1",
            "variant_sku": "RR-TEST",
            "supplier_handle": "nursery",
            "product_handle": "rr-test",
            "retail_price": "25",
            "wholesale_cost": "12",
            "expected_retail_price": "20",
            "expected_wholesale_cost": "10",
        }

        self.variant = {
            "id": "variant-1",
            "sku": "RR-TEST",
            "price": "20",
            "inventoryPolicy": "DENY",
            "product": {
                "id": "product-1",
                "handle": "rr-test",
                "status": "DRAFT",
                "tags": [],
                "supplier": {
                    "reference": {
                        "handle": "nursery",
                    },
                },
            },
            "inventoryItem": {
                "id": "inventory-1",
                "tracked": True,
                "unitCost": {
                    "amount": "10",
                    "currencyCode": "USD",
                },
                "inventoryLevel": {
                    "quantities": [{
                        "name": "available",
                        "quantity": 0,
                    }],
                },
            },
        }

    def stock_row(self):
        return {
            **self.row,
            "sync_action": "update-stock",
            "availability_status": "available",
            "reported_quantity": "20",
            "sellable_quantity": "5",
            "expected_available_quantity": "0",
        }

    def test_price_update(self):
        plan = build_plan(self.row, self.variant)

        self.assertEqual(
            plan["variant"]["price"], "25"
        )

    def test_stale_price(self):
        self.variant["price"] = "22"

        with self.assertRaisesRegex(
            ValueError, "Stale"
        ):
            build_plan(self.row, self.variant)

    def test_collective_protected(self):
        self.variant["product"]["tags"] = [
            "Shopify Collective"
        ]

        with self.assertRaisesRegex(
            ValueError, "Collective"
        ):
            build_plan(self.row, self.variant)

    def test_active_product_protected(self):
        self.variant["product"]["status"] = "ACTIVE"

        with self.assertRaisesRegex(
            ValueError, "drafts"
        ):
            build_plan(self.row, self.variant)

    def test_wrong_supplier(self):
        self.row["supplier_handle"] = "other"

        with self.assertRaisesRegex(
            ValueError, "ownership"
        ):
            build_plan(self.row, self.variant)

    def test_stock_plan(self):
        plan = build_plan(
            self.stock_row(), self.variant
        )

        change = plan["input"]["quantities"][0]

        self.assertEqual(change["quantity"], 5)
        self.assertEqual(
            change["changeFromQuantity"], 0
        )

    def test_stale_quantity(self):
        self.variant["inventoryItem"][
            "inventoryLevel"
        ]["quantities"][0]["quantity"] = 2

        with self.assertRaisesRegex(
            ValueError, "Stale"
        ):
            build_plan(
                self.stock_row(), self.variant
            )

    def test_stock_exceeds_reported(self):
        row = self.stock_row()
        row["sellable_quantity"] = "21"

        with self.assertRaisesRegex(
            ValueError, "exceeds"
        ):
            build_plan(row, self.variant)

    def test_unknown_availability(self):
        row = self.stock_row()
        row["availability_status"] = "unknown"

        with self.assertRaises(ValueError):
            build_plan(row, self.variant)

    def test_unactivated_location(self):
        self.variant["inventoryItem"][
            "inventoryLevel"
        ] = None

        with self.assertRaisesRegex(
            ValueError, "activated"
        ):
            build_plan(
                self.stock_row(), self.variant
            )

    def test_negative_stock(self):
        with self.assertRaises(ValueError):
            quantity("-1")

    def test_zero_stock(self):
        self.assertEqual(quantity("0"), 0)

    def test_pending_selection(self):
        self.row["review_status"] = "pending"

        with self.assertRaises(ValueError):
            selected_rows([self.row])

    def test_duplicate_selection(self):
        with self.assertRaises(ValueError):
            selected_rows([
                self.row, self.row
            ])


if __name__ == "__main__":
    unittest.main()
