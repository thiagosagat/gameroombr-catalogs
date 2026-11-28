#!/usr/bin/env python3
"""Inspect a local PS4 PKG and extract the metadata needed by GAME ROOM BR BGFT.

Reads the Orbis PKG header and its PARAM.SFO entry. Does not install, modify,
or upload the package.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path
from typing import Any

PKG_MAGIC = b"\x7fCNT"
PKG_HEADER_SIZE = 0x2000
PKG_CONTENT_ID_OFFSET = 0x40
PKG_CONTENT_ID_SIZE = 0x24
PKG_CONTENT_TYPE_OFFSET = 0x74
PKG_CONTENT_FLAGS_OFFSET = 0x78
PKG_PACKAGE_SIZE_OFFSET = 0x430
PKG_ENTRY_COUNT_OFFSET = 0x10
PKG_ENTRY_TABLE_OFFSET = 0x18
PKG_ENTRY_SIZE = 0x20
PKG_ENTRY_PARAM_SFO = 0x1000
CONTENT_TYPES = {
    0x1A: "PS4GD",
    0x1B: "PS4AC",
    0x1C: "PS4AL",
    0x1E: "PS4DP",
}


class PkgInspectionError(ValueError):
    """Raised when a local PKG cannot be safely inspected."""


def _read_sfo_string(values: dict[str, Any], key: str) -> str:
    value = values.get(key)
    return value if isinstance(value, str) else ""


def parse_param_sfo(data: bytes) -> dict[str, Any]:
    """Parse the string/integer PARAM.SFO entries needed by this importer."""
    if len(data) < 0x14 or data[:4] != b"\x00PSF":
        raise PkgInspectionError("PARAM.SFO has invalid PSF magic or is truncated")

    _version, key_table_offset, data_table_offset, entry_count = struct.unpack_from(
        "<IIII", data, 4
    )
    index_offset = 0x14
    index_size = 0x10
    if entry_count > 4096 or index_offset + entry_count * index_size > len(data):
        raise PkgInspectionError("PARAM.SFO index table is outside file bounds")
    if key_table_offset >= len(data) or data_table_offset > len(data):
        raise PkgInspectionError("PARAM.SFO string/data table offset is outside file")

    values: dict[str, Any] = {}
    for index in range(entry_count):
        key_offset, value_format, value_length, _max_length, value_offset = (
            struct.unpack_from("<HHIII", data, index_offset + index * index_size)
        )
        key_start = key_table_offset + key_offset
        if key_start >= len(data):
            raise PkgInspectionError("PARAM.SFO key offset is outside file")
        key_end = data.find(b"\x00", key_start)
        if key_end < 0:
            raise PkgInspectionError("PARAM.SFO key is not null-terminated")
        try:
            key = data[key_start:key_end].decode("ascii")
        except UnicodeDecodeError as exc:
            raise PkgInspectionError("PARAM.SFO key is not ASCII") from exc

        value_start = data_table_offset + value_offset
        value_end = value_start + value_length
        if value_end > len(data):
            raise PkgInspectionError(f"PARAM.SFO value '{key}' is outside file")
        raw = data[value_start:value_end]

        # PSF string fields use format 0x0204; integer fields use 0x0404.
        if value_format == 0x0204:
            try:
                values[key] = raw.rstrip(b"\x00").decode("utf-8")
            except UnicodeDecodeError as exc:
                raise PkgInspectionError(f"PARAM.SFO string '{key}' is not UTF-8") from exc
        elif value_format == 0x0404 and len(raw) >= 4:
            values[key] = struct.unpack_from("<I", raw)[0]

    return values


def inspect_pkg(pkg_path: Path) -> dict[str, Any]:
    """Extract PKG header metadata and cross-check it against PARAM.SFO."""
    if not pkg_path.is_file():
        raise PkgInspectionError(f"PKG file not found: {pkg_path}")

    actual_size = pkg_path.stat().st_size
    if actual_size < PKG_HEADER_SIZE:
        raise PkgInspectionError("File is smaller than the PS4 PKG header")

    with pkg_path.open("rb") as stream:
        header = stream.read(PKG_HEADER_SIZE)
        if len(header) != PKG_HEADER_SIZE or header[:4] != PKG_MAGIC:
            raise PkgInspectionError("Invalid PS4 PKG magic/header")

        declared_size = struct.unpack_from(">Q", header, PKG_PACKAGE_SIZE_OFFSET)[0]
        if declared_size <= 0 or declared_size != actual_size:
            raise PkgInspectionError(
                f"PKG size mismatch: header={declared_size}, file={actual_size}"
            )

        header_content_id_raw = header[
            PKG_CONTENT_ID_OFFSET:PKG_CONTENT_ID_OFFSET + PKG_CONTENT_ID_SIZE
        ]
        try:
            header_content_id = header_content_id_raw.split(b"\x00", 1)[0].decode("ascii")
        except UnicodeDecodeError as exc:
            raise PkgInspectionError("PKG header Content ID is not ASCII") from exc
        if len(header_content_id) != PKG_CONTENT_ID_SIZE:
            raise PkgInspectionError("PKG header Content ID is not exactly 36 characters")

        content_type_code = struct.unpack_from(">I", header, PKG_CONTENT_TYPE_OFFSET)[0]
        package_type = CONTENT_TYPES.get(content_type_code)
        if package_type is None:
            raise PkgInspectionError(
                f"Unsupported PKG content type 0x{content_type_code:08X} for BGFT"
            )
        content_flags = struct.unpack_from(">I", header, PKG_CONTENT_FLAGS_OFFSET)[0]

        entry_count = struct.unpack_from(">I", header, PKG_ENTRY_COUNT_OFFSET)[0]
        entry_table_offset = struct.unpack_from(">I", header, PKG_ENTRY_TABLE_OFFSET)[0]
        if entry_count <= 0 or entry_count > 65536:
            raise PkgInspectionError("PKG entry count is invalid")
        entry_table_bytes = entry_count * PKG_ENTRY_SIZE
        if entry_table_offset < PKG_HEADER_SIZE or entry_table_offset + entry_table_bytes > actual_size:
            raise PkgInspectionError("PKG entry table is outside file bounds")

        stream.seek(entry_table_offset)
        table = stream.read(entry_table_bytes)
        if len(table) != entry_table_bytes:
            raise PkgInspectionError("PKG entry table is truncated")

        sfo_offset = sfo_size = None
        for index in range(entry_count):
            row = table[index * PKG_ENTRY_SIZE:(index + 1) * PKG_ENTRY_SIZE]
            entry_id = struct.unpack_from(">I", row, 0)[0]
            if entry_id == PKG_ENTRY_PARAM_SFO:
                sfo_offset = struct.unpack_from(">I", row, 0x10)[0]
                sfo_size = struct.unpack_from(">I", row, 0x14)[0]
                break

        if not sfo_offset or not sfo_size or sfo_offset + sfo_size > actual_size:
            raise PkgInspectionError("PKG does not contain a valid PARAM.SFO entry")
        stream.seek(sfo_offset)
        sfo_data = stream.read(sfo_size)
        if len(sfo_data) != sfo_size:
            raise PkgInspectionError("PARAM.SFO entry is truncated")

    sfo = parse_param_sfo(sfo_data)
    sfo_content_id = _read_sfo_string(sfo, "CONTENT_ID")
    title_id = _read_sfo_string(sfo, "TITLE_ID")
    category = _read_sfo_string(sfo, "CATEGORY")

    if not sfo_content_id:
        raise PkgInspectionError("PARAM.SFO does not contain CONTENT_ID")
    if sfo_content_id != header_content_id:
        raise PkgInspectionError(
            "CONTENT_ID mismatch between PKG header and PARAM.SFO"
        )
    if title_id and (
        len(title_id) != 9
        or not title_id[:4].isalnum()
        or not title_id[:4].isascii()
        or not title_id[:4].isupper()
        or not title_id[4:].isdigit()
    ):
        raise PkgInspectionError(f"PARAM.SFO TITLE_ID has invalid PS4 format: {title_id}")

    digest = hashlib.sha256()
    with pkg_path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)

    return {
        "file": str(pkg_path),
        "size": actual_size,
        "sha256": digest.hexdigest(),
        "content_id": header_content_id,
        "package_type": package_type,
        "content_type_code": f"0x{content_type_code:08X}",
        "content_flags": f"0x{content_flags:08X}",
        "title_id": title_id or None,
        "category": category or None,
        "header_sfo_content_id_match": True,
        "bgft_syntax_supported": True,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pkg_file", type=Path, help="local PS4 .pkg file")
    parser.add_argument("--json-out", type=Path, help="optional path for inspection report")
    args = parser.parse_args()
    try:
        result = inspect_pkg(args.pkg_file)
        output = json.dumps(result, ensure_ascii=False, indent=2)
        print(output)
        if args.json_out:
            args.json_out.parent.mkdir(parents=True, exist_ok=True)
            args.json_out.write_text(output + "\n", encoding="utf-8")
        return 0
    except (OSError, PkgInspectionError) as exc:
        print(f"PKG INSPECTION FAILED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
