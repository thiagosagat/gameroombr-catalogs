import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from inspect_pkg_bgft import PkgInspectionError, inspect_pkg, parse_param_sfo


def build_sfo(values):
    key_table = bytearray()
    value_table = bytearray()
    rows = []
    for key, value in values.items():
        key_offset = len(key_table)
        key_table.extend(key.encode("ascii") + b"\x00")
        raw = value.encode("utf-8") + b"\x00"
        data_offset = len(value_table)
        value_table.extend(raw)
        rows.append(struct.pack("<HHIII", key_offset, 0x0204, len(raw), len(raw), data_offset))
    key_table_offset = 0x14 + len(rows) * 0x10
    data_table_offset = key_table_offset + len(key_table)
    header = struct.pack("<4sIIII", b"\x00PSF", 0x00000101,
                         key_table_offset, data_table_offset, len(rows))
    return header + b"".join(rows) + bytes(key_table) + bytes(value_table)


def write_test_pkg(path, content_id="IV0000-TEST00001_00-TESTPACKAGE00000",
                   content_type=0x1A, sfo_content_id=None):
    sfo = build_sfo({
        "CONTENT_ID": sfo_content_id or content_id,
        "TITLE_ID": "CUSA00001",
        "CATEGORY": "gd",
    })
    header = bytearray(0x2000)
    header[0:4] = b"\x7fCNT"
    entry_table_offset = 0x2000
    sfo_offset = entry_table_offset + 0x20
    package_size = sfo_offset + len(sfo)
    struct.pack_into(">I", header, 0x10, 1)
    struct.pack_into(">I", header, 0x18, entry_table_offset)
    header[0x40:0x40 + 0x24] = content_id.encode("ascii")
    struct.pack_into(">I", header, 0x74, content_type)
    struct.pack_into(">Q", header, 0x430, package_size)
    entry = bytearray(0x20)
    struct.pack_into(">I", entry, 0x00, 0x1000)
    struct.pack_into(">I", entry, 0x10, sfo_offset)
    struct.pack_into(">I", entry, 0x14, len(sfo))
    path.write_bytes(bytes(header) + bytes(entry) + sfo)


class InspectPkgBgftTests(unittest.TestCase):
    def test_extracts_and_cross_checks_bgft_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.pkg"
            write_test_pkg(path)
            result = inspect_pkg(path)
        self.assertEqual(result["content_id"], "IV0000-TEST00001_00-TESTPACKAGE00000")
        self.assertEqual(result["package_type"], "PS4GD")
        self.assertEqual(result["title_id"], "CUSA00001")
        self.assertTrue(result["header_sfo_content_id_match"])
        self.assertEqual(len(result["sha256"]), 64)

    def test_rejects_header_and_sfo_content_id_mismatch(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "mismatch.pkg"
            write_test_pkg(path, sfo_content_id="IV0000-OTHER00001_00-OTHERPACKAGE00000")
            with self.assertRaisesRegex(PkgInspectionError, "CONTENT_ID mismatch"):
                inspect_pkg(path)

    def test_rejects_unsupported_package_content_type(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "unsupported.pkg"
            write_test_pkg(path, content_type=0x99)
            with self.assertRaisesRegex(PkgInspectionError, "Unsupported PKG content type"):
                inspect_pkg(path)

    def test_rejects_pkg_size_mismatch(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "wrong-size.pkg"
            write_test_pkg(path)
            with path.open("r+b") as stream:
                stream.seek(0x430)
                stream.write(struct.pack(">Q", path.stat().st_size + 1))
            with self.assertRaisesRegex(PkgInspectionError, "PKG size mismatch"):
                inspect_pkg(path)

    def test_parses_title_id_and_content_id_from_sfo(self):
        data = build_sfo({"TITLE_ID": "CUSA00001", "CONTENT_ID": "IV0000-TEST00001_00-TESTPACKAGE00000"})
        parsed = parse_param_sfo(data)
        self.assertEqual(parsed["TITLE_ID"], "CUSA00001")
        self.assertEqual(parsed["CONTENT_ID"], "IV0000-TEST00001_00-TESTPACKAGE00000")


if __name__ == "__main__":
    unittest.main()
