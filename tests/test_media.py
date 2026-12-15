import unittest

from scripts.media.manage import (
    destination,
    filename,
    selected_rows,
)


class MediaTests(unittest.TestCase):

    def setUp(self):
        self.row = {
            "species_handle": "ficus-carica",
            "source_url": "https://example.org/source",
            "image_url": "https://example.org/fig.jpg",
            "license": "supplier-permission",
            "attribution": "Example nursery",
            "alt_text": "Common fig tree",
            "review_status": "approved",
            "sync_action": "upload",
        }

    def test_approved_media(self):
        self.assertEqual(
            len(selected_rows([self.row])), 1
        )

    def test_pending_media(self):
        self.row["review_status"] = "pending"

        with self.assertRaises(ValueError):
            selected_rows([self.row])

    def test_unknown_license(self):
        self.row["license"] = "unknown"

        with self.assertRaises(ValueError):
            selected_rows([self.row])

    def test_missing_attribution(self):
        self.row["attribution"] = ""

        with self.assertRaises(ValueError):
            selected_rows([self.row])

    def test_https_required(self):
        self.row["image_url"] = "http://example.org/fig.jpg"

        with self.assertRaises(ValueError):
            selected_rows([self.row])

    def test_stable_filename(self):
        self.assertEqual(
            filename(self.row), filename(self.row)
        )

    def test_file_extension(self):
        self.row["image_url"] = "https://example.org/file.exe"

        with self.assertRaises(ValueError):
            filename(self.row)

    def test_species_destination(self):
        self.assertEqual(
            destination(self.row),
            ("plant_species", "ficus-carica", "image"),
        )

    def test_ambiguous_destination(self):
        self.row["product_handle"] = "rr-test"

        with self.assertRaises(ValueError):
            destination(self.row)

    def test_supplier_logo(self):
        self.row["species_handle"] = ""
        self.row["supplier_handle"] = "nursery"
        self.row["target_field"] = "logo"

        self.assertEqual(
            destination(self.row),
            ("grower", "nursery", "logo"),
        )

    def test_missing_file_id(self):
        self.row["sync_action"] = "assign"

        with self.assertRaises(ValueError):
            selected_rows([self.row])

    def test_skip_media(self):
        self.row["sync_action"] = "skip"

        self.assertEqual(
            selected_rows([self.row]), []
        )


if __name__ == "__main__":
    unittest.main()
