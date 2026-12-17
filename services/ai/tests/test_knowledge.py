import tempfile
import unittest
from pathlib import Path

from app import knowledge


class KnowledgeIndexTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.original_path = knowledge.DB_PATH
        knowledge.DB_PATH = Path(self.tempdir.name) / "knowledge.sqlite3"
        knowledge.initialize()

    def tearDown(self):
        knowledge.DB_PATH = self.original_path
        self.tempdir.cleanup()

    def test_search_returns_only_approved_sources_with_provenance(self):
        with knowledge.connection() as conn:
            approved = conn.execute(
                "INSERT INTO sources(title, author, license, attribution, source_url) VALUES (?, ?, ?, ?, ?)",
                ("Public domain writing guide", "A. Author", "public_domain", "Public domain", "https://example.test/guide"),
            ).lastrowid
            restricted = conn.execute(
                "INSERT INTO sources(title, author, license, attribution, source_url) VALUES (?, ?, ?, ?, ?)",
                ("Restricted source", "B. Author", "all_rights_reserved", "Not licensed", "https://example.test/restricted"),
            ).lastrowid
            conn.execute(
                "INSERT INTO passages(content, source_id) VALUES (?, ?)",
                ("Narrative pacing and character continuity are important craft techniques.", str(approved)),
            )
            conn.execute(
                "INSERT INTO passages(content, source_id) VALUES (?, ?)",
                ("Narrative pacing and character continuity.", str(restricted)),
            )

        results = knowledge.search("narrative pacing character")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["license"], "public_domain")
        self.assertEqual(results[0]["title"], "Public domain writing guide")
        self.assertEqual(results[0]["source_url"], "https://example.test/guide")

    def test_empty_query_returns_no_results(self):
        self.assertEqual(knowledge.search("!!!"), [])


if __name__ == "__main__":
    unittest.main()
