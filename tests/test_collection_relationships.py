import json
import unittest

from scripts.catalog.relate_collections import prepare


class CollectionRelationshipTests(unittest.TestCase):

    def setUp(self):
        self.collections = {
            "a": {"id": "id-a", "related": None},
            "b": {"id": "id-b", "related": None},
            "c": {"id": "id-c", "related": None},
        }

    def test_create_relationship(self):
        plans, unchanged = prepare(
            self.collections, {"a": ["b"]}
        )

        self.assertEqual(len(plans), 1)
        self.assertEqual(
            json.loads(plans[0]["value"]), ["id-b"]
        )
        self.assertIsNone(plans[0]["compareDigest"])

    def test_preserve_manual_relationships(self):
        self.collections["a"]["related"] = {
            "value": '["id-c"]',
            "compareDigest": "digest",
        }

        plans, unchanged = prepare(
            self.collections, {"a": ["b"]}
        )

        self.assertEqual(
            json.loads(plans[0]["value"]),
            ["id-c", "id-b"],
        )

        self.assertEqual(
            plans[0]["compareDigest"], "digest"
        )

    def test_idempotency(self):
        self.collections["a"]["related"] = {
            "value": '["id-b"]',
            "compareDigest": "digest",
        }

        plans, unchanged = prepare(
            self.collections, {"a": ["b"]}
        )

        self.assertEqual(plans, [])
        self.assertEqual(unchanged, 1)

    def test_self_reference(self):
        with self.assertRaises(ValueError):
            prepare(self.collections, {"a": ["a"]})

    def test_missing_target(self):
        with self.assertRaises(ValueError):
            prepare(self.collections, {"a": ["missing"]})

    def test_duplicate_target(self):
        with self.assertRaises(ValueError):
            prepare(self.collections, {"a": ["b", "b"]})


if __name__ == "__main__":
    unittest.main()
