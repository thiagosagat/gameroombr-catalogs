import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from validate_catalogs import validate_document


class ValidateDocumentTests(unittest.TestCase):
    def test_accepts_empty_catalog(self):
        errors, count = validate_document("empty.json", {"DATA": {}})
        self.assertEqual(errors, [])
        self.assertEqual(count, 0)

    def test_accepts_valid_direct_pkg_entry_without_bgft(self):
        doc = {"DATA": {"https://downloads.example.org/tool.pkg": {
            "name": "Example Tool", "size": 12345, "official_sha256": "a" * 64
        }}}
        errors, count = validate_document("apps.json", doc)
        self.assertEqual(errors, [])
        self.assertEqual(count, 1)

    def test_accepts_bgft_metadata_matching_v041_allow_list(self):
        doc = {"DATA": {"https://downloads.example.org/game.pkg": {
            "name": "Example Game", "size": 123456,
            "title_id": "CUSA00001",
            "content_id": "IV0000-TEST00001_00-TESTPACKAGE00000",
            "package_type": "PS4GD",
        }}}
        errors, count = validate_document("ps4.json", doc, require_bgft=True)
        self.assertEqual(errors, [])
        self.assertEqual(count, 1)

    def test_rejects_non_https_url(self):
        doc = {"DATA": {"http://example.org/tool.pkg": {"name": "Bad", "size": 123}}}
        errors, _ = validate_document("apps.json", doc)
        self.assertTrue(any("HTTPS" in error for error in errors))

    def test_rejects_url_without_pkg_extension(self):
        doc = {"DATA": {"https://example.org/tool.zip": {"name": "Bad", "size": 123}}}
        errors, _ = validate_document("apps.json", doc)
        self.assertTrue(any("end in .pkg" in error for error in errors))

    def test_rejects_missing_name_and_invalid_size(self):
        doc = {"DATA": {"https://example.org/tool.pkg": {"name": "", "size": 0}}}
        errors, _ = validate_document("apps.json", doc)
        self.assertTrue(any("'name'" in error for error in errors))
        self.assertTrue(any("'size'" in error for error in errors))

    def test_rejects_duplicate_pkg_urls(self):
        seen = {"https://example.org/tool.pkg": "homebrew.json"}
        doc = {"DATA": {"https://example.org/tool.pkg": {"name": "Tool", "size": 123}}}
        errors, _ = validate_document("apps.json", doc, seen)
        self.assertTrue(any("duplicate PKG URL" in error for error in errors))

    def test_rejects_content_id_without_package_type(self):
        doc = {"DATA": {"https://example.org/game.pkg": {
            "name": "Game", "size": 10000,
            "content_id": "IV0000-TEST00001_00-TESTPACKAGE00000",
        }}}
        errors, _ = validate_document("ps4.json", doc)
        self.assertTrue(any("requires both" in error for error in errors))

    def test_rejects_package_type_without_content_id(self):
        doc = {"DATA": {"https://example.org/game.pkg": {
            "name": "Game", "size": 10000, "package_type": "PS4GD",
        }}}
        errors, _ = validate_document("ps4.json", doc)
        self.assertTrue(any("requires both" in error for error in errors))

    def test_rejects_unknown_bgft_package_type(self):
        doc = {"DATA": {"https://example.org/game.pkg": {
            "name": "Game", "size": 10000,
            "content_id": "IV0000-TEST00001_00-TESTPACKAGE00000",
            "package_type": "FULL",
        }}}
        errors, _ = validate_document("ps4.json", doc)
        self.assertTrue(any("package_type" in error for error in errors))

    def test_rejects_malformed_content_id(self):
        doc = {"DATA": {"https://example.org/game.pkg": {
            "name": "Game", "size": 10000,
            "content_id": "not-a-valid-content-id",
            "package_type": "PS4GD",
        }}}
        errors, _ = validate_document("ps4.json", doc)
        self.assertTrue(any("content_id" in error for error in errors))

    def test_require_bgft_rejects_local_only_entry(self):
        doc = {"DATA": {"https://example.org/game.pkg": {"name": "Game", "size": 10000}}}
        errors, _ = validate_document("ps4.json", doc, require_bgft=True)
        self.assertTrue(any("BGFT was required" in error for error in errors))

    def test_rejects_pkg_inspected_without_sha256(self):
        doc = {"DATA": {"https://example.org/game.pkg": {
            "name": "Game", "size": 10000,
            "content_id": "IV0000-TEST00001_00-TESTPACKAGE00000",
            "package_type": "PS4GD", "pkg_inspected": True,
        }}}
        errors, _ = validate_document("ps4.json", doc)
        self.assertTrue(any("pkg_inspected=true requires" in error for error in errors))

    def test_rejects_bgft_size_below_ps4_manager_minimum(self):
        doc = {"DATA": {"https://example.org/game.pkg": {
            "name": "Game", "size": 4095,
            "content_id": "IV0000-TEST00001_00-TESTPACKAGE00000",
            "package_type": "PS4GD",
        }}}
        errors, _ = validate_document("ps4.json", doc)
        self.assertTrue(any("at least 4096 bytes" in error for error in errors))

    def test_rejects_invalid_title_id(self):
        doc = {"DATA": {"https://example.org/game.pkg": {
            "name": "Game", "size": 10000, "title_id": "CUSA123",
        }}}
        errors, _ = validate_document("ps4.json", doc)
        self.assertTrue(any("title_id" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
