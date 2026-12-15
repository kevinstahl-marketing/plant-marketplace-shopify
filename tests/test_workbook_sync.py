import unittest

from scripts.workbook.sync import (
    TARGETS,
    selected_records,
)


class WorkbookSyncTests(unittest.TestCase):

    def setUp(self):
        self.data = {
            name: (
                ["review_status", "sync_action"],
                [],
            )
            for name in TARGETS
        }

    def test_default_no_changes(self):
        self.data["Species"][1].append({
            "review_status": "approved",
            "sync_action": "skip",
        })

        result = selected_records(self.data)

        self.assertEqual(result["Species"][1], [])

    def test_approved_update(self):
        self.data["Species"][1].append({
            "review_status": "approved",
            "sync_action": "update",
        })

        result = selected_records(self.data)

        self.assertEqual(len(result["Species"][1]), 1)

    def test_pending_update_rejected(self):
        self.data["Species"][1].append({
            "review_status": "pending",
            "sync_action": "update",
        })

        with self.assertRaisesRegex(
            ValueError, "not approved"
        ):
            selected_records(self.data)

    def test_invalid_action_rejected(self):
        self.data["Products"][1].append({
            "review_status": "approved",
            "sync_action": "delete",
        })

        with self.assertRaisesRegex(
            ValueError, "invalid sync action"
        ):
            selected_records(self.data)

    def test_missing_sync_column_rejected(self):
        self.data["Species"] = (
            ["review_status"], []
        )

        with self.assertRaisesRegex(
            ValueError, "upgrade required"
        ):
            selected_records(self.data)


if __name__ == "__main__":
    unittest.main()
