#!/usr/bin/env python3
"""Resolve the committed Scryfall catalog using acquisition-manifest provenance first."""
from __future__ import annotations

import json
import pathlib
import sys


def resolve(set_code: str, manifest_path: pathlib.Path, fallback: pathlib.Path | None = None) -> pathlib.Path:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("set_code", "").upper() != set_code.upper():
        raise ValueError(f"Manifest set code does not match requested {set_code}")
    for entry in manifest.get("files", []):
        source_path = entry.get("path", "")
        if "scryfall" not in source_path.lower() or not source_path:
            continue
        candidate = pathlib.Path(source_path)
        if not candidate.is_absolute():
            manifest_relative = manifest_path.parent / candidate
            if manifest_relative.is_file():
                return manifest_relative
            repo_relative = pathlib.Path.cwd() / candidate
            if repo_relative.is_file():
                return repo_relative
        elif candidate.is_file():
            return candidate
    if fallback and fallback.is_file():
        return fallback
    raise FileNotFoundError(
        f"No Scryfall source found in acquisition manifest {manifest_path}"
    )


def main() -> int:
    if len(sys.argv) not in (3, 4):
        print("Usage: resolve_predictive_card_source.py SET MANIFEST [FALLBACK]", file=sys.stderr)
        return 2
    set_code, manifest = sys.argv[1:3]
    fallback = pathlib.Path(sys.argv[3]) if len(sys.argv) == 4 else None
    selected = resolve(set_code, pathlib.Path(manifest), fallback)
    raw = selected.read_bytes()
    prefix = raw[:24]
    print(f"Resolved {set_code} source: {selected} ({len(raw)} bytes; prefix={prefix!r})", file=sys.stderr)
    print(selected)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
