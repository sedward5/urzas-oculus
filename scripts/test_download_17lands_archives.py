import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import download_17lands_archives


class _Response:
    def __init__(self, data):
        self.data = data
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def read(self, size=-1):
        if not self.data:
            return b""
        chunk, self.data = self.data[:size], self.data[size:]
        return chunk


class DownloadArchivesTests(unittest.TestCase):
    def test_downloads_and_verifies_both_archives(self):
        payloads = {"game": b"game archive", "draft": b"draft archive"}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            records = {kind: {"url": f"https://data.17landscapes.com/{kind}.csv.gz",
                              "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
                       for kind, data in payloads.items()}
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({"set_code": "HOB", "17lands": {"event_type": "PremierDraft", "archives": records}}))
            def open_url(request, timeout):
                kind = "game" if "/game." in request.full_url else "draft"
                return _Response(payloads[kind])
            with patch.object(download_17lands_archives, "urlopen", side_effect=open_url):
                result = download_17lands_archives.download_manifest_archives(manifest, root / "out", "PremierDraft")
            self.assertEqual(Path(result["game"]["path"]).read_bytes(), payloads["game"])
            self.assertEqual(Path(result["draft"]["path"]).read_bytes(), payloads["draft"])

    def test_rejects_untrusted_url_and_checksum_mismatch(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({"17lands": {"event_type": "PremierDraft", "archives": {
                "game": {"url": "https://example.com/game.csv.gz", "sha256": "a" * 64},
                "draft": {"url": "https://data.17landscapes.com/draft.csv.gz", "sha256": "b" * 64}
            }}}))
            with self.assertRaises(ValueError):
                download_17lands_archives.download_manifest_archives(manifest, root / "out")
            manifest.write_text(json.dumps({"archives": {
                "game": {"url": "https://data.17landscapes.com/game.csv.gz", "sha256": "a" * 64},
                "draft": {"url": "https://data.17landscapes.com/draft.csv.gz", "sha256": "b" * 64}
            }}))
            with patch.object(download_17lands_archives, "urlopen", return_value=_Response(b"wrong")):
                with self.assertRaises(ValueError):
                    download_17lands_archives.download_manifest_archives(manifest, root / "out")


if __name__ == "__main__":
    unittest.main()
