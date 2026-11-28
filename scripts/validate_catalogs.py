#!/usr/bin/env python3
"""Validate GAME ROOM BR FPKGi catalogs and their BGFT metadata."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

OPTIONAL_TEXT_FIELDS = (
    "title_id", "content_id", "package_type", "region", "version", "release",
    "min_fw", "cover_url", "developer", "license", "source_url", "official_sha256",
    "pkg_sha256",
)
SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")
TITLE_ID_RE = re.compile(r"^[A-Z0-9]{4}[0-9]{5}$")
# Mirrors app/common/bgft_manager.cpp in the PS4 V0.41 integration branch.
BGFT_CONTENT_ID_RE = re.compile(r"^[A-Z0-9_-]{36}$")
BGFT_PACKAGE_TYPES = frozenset({"PS4GD", "PS4AC", "PS4AL", "PS4DP"})
BGFT_MIN_PACKAGE_SIZE = 0x1000


def _https_url(value: object) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    parsed = urlparse(value.strip())
    return parsed.scheme == "https" and bool(parsed.netloc)


def _positive_size(value: object) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int) and value > 0:
        return value
    if isinstance(value, str) and value.isdigit() and int(value) > 0:
        return int(value)
    return None


def validate_document(
    path: str,
    document: object,
    seen_urls: dict[str, str] | None = None,
    require_bgft: bool = False,
) -> tuple[list[str], int]:
    """Return (errors, item_count). require_bgft rejects entries not BGFT-ready."""
    errors: list[str] = []
    if not isinstance(document, dict):
        return [f"{path}: JSON root must be an object"], 0
    data = document.get("DATA")
    if not isinstance(data, dict):
        return [f"{path}: required root member 'DATA' must be an object"], 0

    seen = seen_urls if seen_urls is not None else {}
    for pkg_url, metadata in data.items():
        label = f"{path} [{pkg_url}]"
        if not isinstance(pkg_url, str) or not _https_url(pkg_url):
            errors.append(f"{label}: PKG URL must be a valid HTTPS URL")
            continue
        parsed = urlparse(pkg_url)
        if not parsed.path.lower().endswith(".pkg"):
            errors.append(f"{label}: URL path must end in .pkg")
        previous = seen.get(pkg_url.strip())
        if previous:
            errors.append(f"{label}: duplicate PKG URL also listed in {previous}")
        else:
            seen[pkg_url.strip()] = path

        if not isinstance(metadata, dict):
            errors.append(f"{label}: metadata must be an object")
            continue
        name = metadata.get("name")
        if not isinstance(name, str) or not name.strip():
            errors.append(f"{label}: required field 'name' must be non-empty text")
        size = _positive_size(metadata.get("size"))
        if size is None:
            errors.append(f"{label}: required field 'size' must be a positive byte count")

        for field in OPTIONAL_TEXT_FIELDS:
            if field in metadata and metadata[field] is not None and not isinstance(metadata[field], str):
                errors.append(f"{label}: field '{field}' must be text or null")
        for field in ("cover_url", "source_url"):
            value = metadata.get(field)
            if value is not None and not _https_url(value):
                errors.append(f"{label}: field '{field}' must be a valid HTTPS URL")

        digest = metadata.get("official_sha256")
        if digest is not None and isinstance(digest, str) and not SHA256_RE.fullmatch(digest):
            errors.append(f"{label}: 'official_sha256' must contain exactly 64 hexadecimal characters")
        pkg_digest = metadata.get("pkg_sha256")
        if pkg_digest is not None and isinstance(pkg_digest, str) and not SHA256_RE.fullmatch(pkg_digest):
            errors.append(f"{label}: 'pkg_sha256' must contain exactly 64 hexadecimal characters")
        pkg_inspected = metadata.get("pkg_inspected", False)
        if not isinstance(pkg_inspected, bool):
            errors.append(f"{label}: 'pkg_inspected' must be boolean")
        elif pkg_inspected and (
            not isinstance(pkg_digest, str)
            or not SHA256_RE.fullmatch(pkg_digest)
            or not (isinstance(content_id, str) and content_id)
            or not (isinstance(package_type, str) and package_type)
        ):
            errors.append(f"{label}: pkg_inspected=true requires pkg_sha256, content_id and package_type")

        title_id = metadata.get("title_id")
        if title_id is not None and isinstance(title_id, str) and title_id and not TITLE_ID_RE.fullmatch(title_id):
            errors.append(f"{label}: 'title_id' must match the PS4 title ID format (4 alphanumeric + 5 digits)")

        content_id = metadata.get("content_id")
        package_type = metadata.get("package_type")
        has_content_id = isinstance(content_id, str) and bool(content_id)
        has_package_type = isinstance(package_type, str) and bool(package_type)

        if has_content_id != has_package_type:
            errors.append(f"{label}: BGFT requires both 'content_id' and 'package_type'; do not provide only one")
        elif has_content_id and has_package_type:
            if not BGFT_CONTENT_ID_RE.fullmatch(content_id):
                errors.append(
                    f"{label}: 'content_id' must be 20-48 uppercase letters, digits, '-' or '_' (BGFT V0.41 rule)"
                )
            if package_type not in BGFT_PACKAGE_TYPES:
                errors.append(
                    f"{label}: 'package_type' must be one of {', '.join(sorted(BGFT_PACKAGE_TYPES))}"
                )
            if size is not None and size < BGFT_MIN_PACKAGE_SIZE:
                errors.append(f"{label}: BGFT package size must be at least {BGFT_MIN_PACKAGE_SIZE} bytes")
        elif require_bgft:
            errors.append(f"{label}: BGFT was required but content_id/package_type are missing")

    return errors, len(data)


def validate_repository(root: Path, require_bgft: bool = False) -> tuple[list[str], int, int]:
    catalog_files = sorted(root.rglob("*.json"))
    if not catalog_files:
        return ["No catalog JSON files found"], 0, 0
    errors: list[str] = []
    total_items = 0
    seen_urls: dict[str, str] = {}
    for file_path in catalog_files:
        relative_path = file_path.relative_to(root).as_posix()
        try:
            with file_path.open("r", encoding="utf-8") as stream:
                document = json.load(stream)
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            errors.append(f"{relative_path}: cannot read valid UTF-8 JSON ({exc})")
            continue
        file_errors, item_count = validate_document(
            relative_path, document, seen_urls, require_bgft=require_bgft
        )
        errors.extend(file_errors)
        total_items += item_count
    return errors, len(catalog_files), total_items


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root", type=Path, default=Path(__file__).resolve().parents[1],
        help="catalog repository root (defaults to the parent of scripts/)",
    )
    parser.add_argument(
        "--require-bgft", action="store_true",
        help="require every catalog item to include syntactically valid BGFT metadata",
    )
    args = parser.parse_args()
    errors, file_count, item_count = validate_repository(args.root, args.require_bgft)
    if errors:
        print("CATALOG VALIDATION FAILED")
        for error in errors:
            print(f" - {error}")
        print(f"Checked {file_count} JSON files; found {item_count} entries.")
        return 1
    print(f"CATALOG VALIDATION PASSED: {file_count} JSON files, {item_count} entries.")
    print("BGFT checks validate metadata syntax and V0.41 allow-lists only.")
    print("They do not prove that metadata matches the remote PKG bytes or that the URL is reachable.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
