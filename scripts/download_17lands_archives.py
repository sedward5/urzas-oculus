#!/usr/bin/env python3
"""Download only the archives declared in a retained 17Lands manifest and verify SHA-256."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

TRUSTED_HOSTS = {"data.17landscapes.com", "17lands-public.s3.amazonaws.com"}


def download_manifest_archives(manifest_path: Path, output_dir: Path, event_type: str | None = None) -> dict:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    source = manifest.get("17lands", manifest)
    if event_type and source.get("event_type") != event_type:
        raise ValueError(f"Manifest event scope mismatch: expected {event_type}, got {source.get('event_type')}.")
    output_dir.mkdir(parents=True, exist_ok=True)
    result = {}
    for kind in ("game", "draft"):
        record = source.get("archives", {}).get(kind)
        if not isinstance(record, dict):
            raise ValueError(f"Manifest is missing the {kind} archive record.")
        url = record.get("url", "")
        parsed = urlparse(url)
        expected = record.get("sha256", "")
        if parsed.scheme != "https" or parsed.hostname not in TRUSTED_HOSTS:
            raise ValueError(f"Untrusted archive URL for {kind}: {url}")
        if len(expected) != 64 or any(c not in "0123456789abcdef" for c in expected.lower()):
            raise ValueError(f"Invalid SHA-256 in {kind} archive manifest.")
        request = Request(url, headers={"User-Agent": "UrzasOculus-MetricsPublisher/1.0"})
        destination = output_dir / f"{kind}.csv.gz"
        digest = hashlib.sha256()
        byte_count = 0
        with urlopen(request, timeout=120) as response, destination.open("wb") as output:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                output.write(chunk)
                digest.update(chunk)
                byte_count += len(chunk)
        if digest.hexdigest() != expected:
            destination.unlink(missing_ok=True)
            raise ValueError(f"{kind} archive SHA-256 mismatch: expected {expected}, got {digest.hexdigest()}")
        declared_bytes = record.get("bytes")
        if declared_bytes is not None and int(declared_bytes) != byte_count:
            destination.unlink(missing_ok=True)
            raise ValueError(f"{kind} archive byte count mismatch: expected {declared_bytes}, got {byte_count}")
        result[kind] = {"path": str(destination), "sha256": digest.hexdigest(), "bytes": byte_count}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--event-type")
    args = parser.parse_args()
    print(json.dumps(download_manifest_archives(args.manifest, args.output_dir, args.event_type), indent=2))


if __name__ == "__main__":
    main()
