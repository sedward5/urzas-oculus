#!/usr/bin/env python3
"""Discover sets whose Scryfall card source has been acquired and committed."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import re
import sys


def discover(root: Path) -> dict[str, Path]:
    """Return set codes backed by a valid, non-empty Scryfall manifest file."""
    root = root.resolve()
    sets_root = root / "website" / "static" / "data" / "sets"
    acquired: dict[str, Path] = {}
    if not sets_root.is_dir():
        return acquired

    for directory in sorted(sets_root.iterdir()):
        if not directory.is_dir() or not re.fullmatch(r"[A-Za-z0-9]{2,8}", directory.name):
            continue
        manifest_path = directory / "manifest.json"
        if not manifest_path.is_file():
            continue
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(manifest, dict):
            continue
        if str(manifest.get("set_code", "")).upper() != directory.name.upper():
            continue
        if not manifest.get("generated_at"):
            continue

        for record in manifest.get("files", []):
            if not isinstance(record, dict):
                continue
            relative = str(record.get("path", ""))
            if "scryfall" not in relative.lower():
                continue
            candidate = (directory / relative).resolve()
            if not candidate.is_relative_to(directory.resolve()):
                continue
            if not candidate.is_file() or not candidate.stat().st_size:
                continue
            try:
                cards = json.loads(candidate.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue

            # Acquisition manifests store {"cards": [...]}; raw Scryfall
            # search responses use {"data": [...]}. Older exports may be arrays.
            card_records = cards if isinstance(cards, list) else (
                cards.get("cards", cards.get("data", [])) if isinstance(cards, dict) else []
            )
            if isinstance(card_records, list) and card_records:
                acquired[directory.name.upper()] = candidate
                break
    return acquired


def resolve(root: Path, requested: str) -> list[str]:
    acquired = discover(root)
    if requested.strip().lower() == "all":
        if not acquired:
            sets_root = root.resolve() / "website" / "static" / "data" / "sets"
            raise ValueError(f"No acquired sets found under {sets_root}. Expected each set manifest to reference a non-empty Scryfall card list.")
        return sorted(acquired)
    code = requested.strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{2,8}", code):
        raise ValueError(f"Invalid set code: {requested!r}")
    if code not in acquired:
        available = ", ".join(sorted(acquired)) or "(none)"
        raise ValueError(f"{code} has no committed Scryfall acquisition manifest/card file. Available acquired sets: {available}")
    return [code]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="Repository root (defaults to the current working directory)")
    parser.add_argument("--resolve", required=True, help="Set code or all")
    parser.add_argument("--output", type=Path, help="GitHub Actions output file")
    args = parser.parse_args()
    codes = resolve(args.root, args.resolve)
    value = " ".join(codes)
    if args.output:
        with args.output.open("a", encoding="utf-8") as stream:
            stream.write(f"codes={value}\n")
    print(f"Resolved {len(codes)} acquired set(s): {value}")


if __name__ == "__main__":
    try:
        main()
    except ValueError as error:
        print(error, file=sys.stderr)
        raise SystemExit(1)
