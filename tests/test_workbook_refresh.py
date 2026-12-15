import json
import unittest

from openpyxl import Workbook

from scripts.workbook.refresh import (
    merge_value,
    plain_rich_text,
    refresh_sheet,
)


class RefreshTests(unittest.TestCase):

    def test_fill_empty(self):
        self.assertEqual(
            merge_value("", "Shopify"),
            ("Shopify", False),
        )

    def test_preserve_local_edit(self):
        self.assertEqual(
            merge_value("Local", "Shopify"),
            ("Local", True),
        )

    def test_selected_row_protected(self):
        self.assertEqual(
            merge_value("", "Shopify", True),
            ("", True),
        )

    def test_identical(self):
        self.assertEqual(
            merge_value("Same", "Same"),
            ("Same", False),
        )

    def test_empty_live_value(self):
        self.assertEqual(
            merge_value("Local", ""),
            ("Local", False),
        )

    def test_simple_rich_text(self):
        value = json.dumps({
            "type": "root",
            "children": [{
                "type": "paragraph",
                "children": [{
                    "type": "text",
                    "value": "Full sun",
                }],
            }],
        })

        self.assertEqual(
            plain_rich_text(value), "Full sun"
        )

    def test_formatted_content_not_flattened(self):
        value = json.dumps({
            "type": "root",
            "children": [{
                "type": "paragraph",
                "children": [{
                    "type": "text",
                    "value": "Full sun",
                    "bold": True,
                }],
            }],
        })

        self.assertIsNone(
            plain_rich_text(value)
        )

    def test_new_record_is_not_selected(self):
        wb = Workbook()
        ws = wb.active
        ws.title = "Species"

        ws.append([
            "handle",
            "scientific_name",
            "review_status",
            "sync_action",
        ])

        conflicts = []

        refresh_sheet(ws, [{
            "handle": "ficus-carica",
            "scientific_name": "Ficus carica",
        }], "handle", conflicts)

        self.assertEqual(ws["C2"].value, "pending")
        self.assertEqual(ws["D2"].value, "skip")

    def test_preserve_existing_content(self):
        wb = Workbook()
        ws = wb.active
        ws.title = "Species"

        ws.append([
            "handle",
            "description",
            "sync_action",
        ])

        ws.append([
            "ficus-carica",
            "Local research",
            "skip",
        ])

        conflicts = []

        refresh_sheet(ws, [{
            "handle": "ficus-carica",
            "description": "Live description",
        }], "handle", conflicts)

        self.assertEqual(
            ws["B2"].value, "Local research"
        )

        self.assertEqual(len(conflicts), 1)


if __name__ == "__main__":
    unittest.main()
