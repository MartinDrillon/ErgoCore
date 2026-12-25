"""Tests de l'enregistrement additif des empreintes des originaux."""
from __future__ import annotations

import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import manifest  # noqa: E402


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class ManifestTests(unittest.TestCase):
    def test_add_preserves_existing_lines_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw = root / "raw"
            new_dir = raw / "local" / "nouveau"
            new_dir.mkdir(parents=True)
            existing_file = raw / "local" / "ancien.txt"
            existing_file.parent.mkdir(parents=True, exist_ok=True)
            existing_file.write_bytes(b"ancien")
            new_file = new_dir / "piece.txt"
            new_file.write_bytes(b"nouvelle piece")
            manifest_path = root / "manifest.sha256"
            original_line = f"{digest(b'ancien')}  local/ancien.txt\n"
            manifest_path.write_text(original_line, encoding="utf-8")

            result = manifest.add(raw, manifest_path, ["local/nouveau"])

            self.assertEqual(result, 0)
            content = manifest_path.read_text(encoding="utf-8")
            self.assertTrue(content.startswith(original_line))
            self.assertIn(
                f"{digest(b'nouvelle piece')}  local/nouveau/piece.txt\n",
                content,
            )
            self.assertEqual(manifest.verify(raw, manifest_path), 0)
            self.assertEqual(manifest.add(raw, manifest_path, ["local/nouveau"]), 0)
            self.assertEqual(manifest_path.read_text(encoding="utf-8"), content)

    def test_add_refuses_changed_existing_original_without_writing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw = root / "raw"
            existing_file = raw / "local" / "ancien.txt"
            existing_file.parent.mkdir(parents=True, exist_ok=True)
            existing_file.write_bytes(b"modifie")
            new_file = raw / "local" / "nouveau.txt"
            new_file.write_bytes(b"nouveau")
            manifest_path = root / "manifest.sha256"
            original_line = f"{digest(b'ancien')}  local/ancien.txt\n"
            manifest_path.write_text(original_line, encoding="utf-8")

            result = manifest.add(raw, manifest_path, ["local/ancien.txt", "local/nouveau.txt"])

            self.assertEqual(result, 1)
            self.assertEqual(manifest_path.read_text(encoding="utf-8"), original_line)

    def test_add_refuses_path_outside_raw_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw = root / "raw"
            raw.mkdir()
            outside = root / "dehors.txt"
            outside.write_bytes(b"hors corpus")
            manifest_path = root / "manifest.sha256"
            manifest_path.write_text("", encoding="utf-8")

            result = manifest.add(raw, manifest_path, [str(outside)])

            self.assertEqual(result, 1)
            self.assertEqual(manifest_path.read_text(encoding="utf-8"), "")


if __name__ == "__main__":
    unittest.main()
