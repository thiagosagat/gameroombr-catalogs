#!/usr/bin/env python3
"""Safely import a CSV batch into a GAME ROOM BR FPKGi-style catalog.

Preview is the default. Pass --write to save the resulting JSON.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

from validate_catalogs import validate_document

REQUIRED_COLUMNS = ("pkg_url", "name", "size")
OPTIONAL_COLUMNS = (
    "title_id", "content_id", "package_type", "version", "release", "region",
    "min_fw", "cover_url", "developer", "license", "source_url",
    "official_sha256",
)


def load_csv(path: Path) -> list[tuple[str, dict[str, Any]]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        columns = set(reader.fieldnames or [])
        missing = [name for name in REQUIRED_COLUMNS if name not in columns]
        if missing:
            raise ValueError("CSV missing required columns: " + ", ".join(missing))

        entries: list[tuple[str, dict[str, Any]]] = []
        seen: set[str] = set()
        for line_number, row in enumerate(reader, start=2):
            url = (row.get("pkg_url") or "").strip()
            name = (row.get("name") or "").strip()
            raw_size = (row.get("size") or "").strip()
            if not url or not name or not raw_size:
                raise ValueError(f"CSV line {line_number}: pkg_url, name and size are required")
            try:
                size = int(raw_size, 10)
            except ValueError as exc:
                raise ValueError(f"CSV line {line_number}: size must be an integer byte count") from exc
            if size <= 0:
                raise ValueError(f"CSV line {line_number}: size must be greater than zero")
            if url in seen:
                raise ValueError(f"CSV line {line_number}: duplicate pkg_url in input: {url}")
            seen.add(url)

            metadata: dict[str, Any] = {"name": name, "size": size}
            for field in OPTIONAL_COLUMNS:
                value = (row.get(field) or "").strip()
                if value:
                    metadata[field] = value
            entries.append((url, metadata))
    if not entries:
        raise ValueError("CSV contains no data rows")
    return entries


def build_catalog(
    entries: list[tuple[str, dict[str, Any]]],
    existing: dict[str, Any],
    mode: str,
) -> dict[str, Any]:
    if mode == "replace":
        data: dict[str, Any] = {}
    else:
        current = existing.get("DATA", {})
        if not isinstance(current, dict):
            raise ValueError("Existing catalog must contain an object named DATA")
        data = dict(current)
    for url, metadata in entries:
        data[url] = metadata
    return {"DATA": data}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="CSV file to import")
    parser.add_argument("--catalog", required=True, type=Path, help="existing catalog JSON")
    parser.add_argument("--output", type=Path, help="destination JSON; required with --write")
    parser.add_argument("--mode", choices=("merge", "replace"), default="merge",
                        help="merge preserves existing entries; replace rebuilds DATA from CSV")
    parser.add_argument("--require-bgft", action="store_true",
                        help="reject incoming rows without syntactically valid BGFT metadata")
    parser.add_argument("--write", action="store_true",
                        help="write output; without this flag, only preview and validate")
    args = parser.parse_args()

    if args.write and args.output is None:
        parser.error("--output is required when --write is used")

    try:
        entries = load_csv(args.input)
        with args.catalog.open("r", encoding="utf-8") as stream:
            existing = json.load(stream)
        if not isinstance(existing, dict):
            raise ValueError("Existing catalog root must be a JSON object")
        if args.require_bgft:
            incoming = {"DATA": {url: metadata for url, metadata in entries}}
            bgft_errors, _ = validate_document(
                str(args.input), incoming, require_bgft=True
            )
            if bgft_errors:
                print("BGFT IMPORT REJECTED")
                for error in bgft_errors:
                    print(f" - {error}")
                return 1

        result = build_catalog(entries, existing, args.mode)
        errors, count = validate_document(str(args.output or args.catalog), result)
        if errors:
            print("IMPORT REJECTED")
            for error in errors:
                print(f" - {error}")
            return 1

        print(f"IMPORT VALID: {len(entries)} CSV rows; {count} catalog entries after {args.mode}.")
        print("Preview only. No file was changed." if not args.write else f"Writing {args.output}")
        if args.write:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            temporary = args.output.with_suffix(args.output.suffix + ".tmp")
            temporary.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                                 encoding="utf-8")
            temporary.replace(args.output)
            print("IMPORT WRITTEN")
        return 0
    except (OSError, UnicodeError, json.JSONDecodeError, csv.Error, ValueError) as exc:
        print(f"IMPORT FAILED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
