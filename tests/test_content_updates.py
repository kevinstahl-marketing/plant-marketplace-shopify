import unittest
from unittest.mock import Mock

from scripts.content.import_records import (
    DEFINITIONS,
    prepare_updates,
    equivalent,
)


class ContentUpdateTests(unittest.TestCase):

    def setUp(self):
        self.admin = Mock()
        self.definition = DEFINITIONS["plant_species"]

        self.current = {
            "fields": [
                {"key": "scientific_name", "value": "Ficus carica"},
                {"key": "light", "value": "Full sun"},
                {"key": "common_names", "value": None},
            ]
        }

    def prepare(self, row, overwrite=False):
        return prepare_updates(
            self.admin,
            self.definition,
            row,
            self.current,
            overwrite,
        )

    def test_blank_preserves_existing(self):
        self.assertEqual(self.prepare({"light": ""}), [])

    def test_unchanged_value(self):
        self.assertEqual(
            self.prepare({"light": "Full sun"}), []
        )

    def test_fill_empty_field(self):
        result = self.prepare({
            "common_names": '["Common fig"]'
        })

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["key"], "common_names")

    def test_overwrite_requires_permission(self):
        with self.assertRaisesRegex(ValueError, "overwrite"):
            self.prepare({"light": "Partial shade"})

    def test_explicit_overwrite(self):
        result = self.prepare(
            {"light": "Partial shade"},
            overwrite=True,
        )
        self.assertEqual(len(result), 1)

    def test_identity_protected(self):
        with self.assertRaisesRegex(ValueError, "Protected"):
            self.prepare(
                {"scientific_name": "Ficus lyrata"},
                overwrite=True,
            )

    def test_json_equivalence(self):
        self.assertTrue(equivalent(
            {"type": "list.single_line_text_field"},
            '["a","b"]',
            '["a", "b"]',
        ))


if __name__ == "__main__":
    unittest.main()
