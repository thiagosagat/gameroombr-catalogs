import csv
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from import_catalog import build_catalog, enrich_from_local_pkgs, load_csv


class BulkImportTests(unittest.TestCase):
    def test_loads_csv_and_preserves_optional_bgft_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "batch.csv"
            path.write_text(
                "pkg_url,name,size,title_id,content_id,package_type\n"
                "https://example.org/a.pkg,Game A,123,CUSA00001,IV0000-TEST00001_00-TESTPACKAGE00000,PS4GD\n",
                encoding="utf-8",
            )
            entries = load_csv(path)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0][1]["size"], 123)
        self.assertEqual(entries[0][1]["content_id"], "IV0000-TEST00001_00-TESTPACKAGE00000")
        self.assertEqual(entries[0][1]["package_type"], "PS4GD")

    @patch("import_catalog.inspect_pkg")
    def test_verify_local_pkg_enriches_bgft_fields(self, inspect):
        url = "https://downloads.example.org/game.pkg"
        inspect.return_value = {
            "size": 123456,
            "sha256": "b" * 64,
            "content_id": "IV0000-TEST00001_00-TESTPACKAGE00000",
            "package_type": "PS4GD",
            "title_id": "CUSA00001",
        }
        entries = [(url, {"name": "Game", "size": 123456})]
        enrich_from_local_pkgs(entries, {url: Path("game.pkg")})
        metadata = entries[0][1]
        self.assertEqual(metadata["content_id"], inspect.return_value["content_id"])
        self.assertEqual(metadata["package_type"], "PS4GD")
        self.assertEqual(metadata["title_id"], "CUSA00001")
        self.assertEqual(metadata["pkg_sha256"], "b" * 64)
        self.assertTrue(metadata["pkg_inspected"])

    def test_merge_preserves_existing_and_updates_same_url(self):
        old_url = "https://example.org/old.pkg"
        new_url = "https://example.org/new.pkg"
        existing = {"DATA": {old_url: {"name": "Old", "size": 10}}}
        entries = [(new_url, {"name": "New", "size": 20})]
        result = build_catalog(entries, existing, "merge")
        self.assertIn(old_url, result["DATA"])
        self.assertIn(new_url, result["DATA"])

    def test_replace_drops_old_entries(self):
        existing = {"DATA": {"https://example.org/old.pkg": {"name": "Old", "size": 10}}}
        entries = [("https://example.org/new.pkg", {"name": "New", "size": 20})]
        result = build_catalog(entries, existing, "replace")
        self.assertEqual(list(result["DATA"]), ["https://example.org/new.pkg"])

    def test_rejects_duplicate_urls_in_csv(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "batch.csv"
            path.write_text(
                "pkg_url,name,size\n"
                "https://example.org/a.pkg,Game A,123\n"
                "https://example.org/a.pkg,Game A duplicate,456\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "duplicate pkg_url"):
                load_csv(path)


if __name__ == "__main__":
    unittest.main()
