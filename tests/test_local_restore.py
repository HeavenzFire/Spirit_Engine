import errno
import json
import tempfile
import unittest
from unittest.mock import patch
import os
from pathlib import Path

from scripts.recovery import snapshot
from scripts.restore_local_snapshot import restore_snapshot


class LocalRestoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.source = self.base / "source"
        self.snapshot_dir = self.base / "snapshot"
        self.staging = self.base / "staging"
        self.source.mkdir()
        (self.source / "nested").mkdir()
        (self.source / "hello.txt").write_text("verified recovery\n", encoding="utf-8")
        (self.source / "nested" / "data.bin").write_bytes(bytes(range(256)))
        self.policy = {
            "schema_version": 1,
            "source_roots": [str(self.source)],
            "destination_root": str(self.snapshot_dir),
            "exclude_directory_names": [],
            "exclude_file_names": [],
            "exclude_extensions": [],
            "max_file_size_mb": 2,
        }
        snapshot(self.policy, self.snapshot_dir)

    def tearDown(self):
        self.temp.cleanup()

    def test_restore_reconstructs_exact_files_in_staging(self):
        count, size = restore_snapshot(self.snapshot_dir, self.staging)
        self.assertEqual(count, 2)
        self.assertEqual(size, sum(p.stat().st_size for p in self.source.rglob("*") if p.is_file()))
        self.assertEqual(
            (self.staging / "root-0" / "hello.txt").read_bytes(),
            (self.source / "hello.txt").read_bytes(),
        )
        self.assertEqual(
            (self.staging / "root-0" / "nested" / "data.bin").read_bytes(),
            (self.source / "nested" / "data.bin").read_bytes(),
        )
        self.assertFalse((self.staging / "manifest.json").exists())

    def test_restore_refuses_nonempty_destination(self):
        self.staging.mkdir()
        marker = self.staging / "keep.txt"
        marker.write_text("do not overwrite", encoding="utf-8")
        with self.assertRaises(ValueError):
            restore_snapshot(self.snapshot_dir, self.staging)
        self.assertEqual(marker.read_text(encoding="utf-8"), "do not overwrite")

    def test_restore_rejects_tampered_snapshot_before_writing(self):
        payload = self.snapshot_dir / "root-0" / "hello.txt"
        payload.write_text("tampered", encoding="utf-8")
        with self.assertRaises(ValueError):
            restore_snapshot(self.snapshot_dir, self.staging)
        self.assertFalse(self.staging.exists())

    def test_restore_rolls_back_partial_staging_on_copy_failure(self):
        real_link = os.link
        calls = 0

        def fail_on_second_link(source, target):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise OSError("simulated destination failure")
            return real_link(source, target)

        with patch("scripts.restore_local_snapshot.os.link", side_effect=fail_on_second_link):
            with self.assertRaises(OSError):
                restore_snapshot(self.snapshot_dir, self.staging)
        self.assertFalse(self.staging.exists())

    def test_restore_rolls_back_new_destination_parent_directories(self):
        destination = self.base / "new-parent" / "staging"
        with patch(
            "scripts.restore_local_snapshot.os.link",
            side_effect=OSError("simulated destination failure"),
        ):
            with self.assertRaises(OSError):
                restore_snapshot(self.snapshot_dir, destination)
        self.assertFalse(destination.exists())
        self.assertFalse(destination.parent.exists())

    def test_restore_rejects_inconsistent_manifest_total_before_writing(self):
        manifest_path = self.snapshot_dir / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["total_bytes"] += 1
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaises(ValueError):
            restore_snapshot(self.snapshot_dir, self.staging)
        self.assertFalse(self.staging.exists())

    def test_restore_rejects_windows_path_separator(self):
        manifest_path = self.snapshot_dir / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["files"][0]["path"] = r"root-0\\..\\outside.txt"
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaises(ValueError):
            restore_snapshot(self.snapshot_dir, self.staging)
        self.assertFalse(self.staging.exists())

    def test_restore_rejects_manifest_path_traversal(self):
        manifest_path = self.snapshot_dir / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["files"][0]["path"] = "../outside.txt"
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaises(ValueError):
            restore_snapshot(self.snapshot_dir, self.staging)
        self.assertFalse(self.staging.exists())

    def test_restore_rejects_dot_manifest_path(self):
        manifest_path = self.snapshot_dir / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["files"][0]["path"] = "."
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaises(ValueError):
            restore_snapshot(self.snapshot_dir, self.staging)
        self.assertFalse(self.staging.exists())

    def test_restore_rejects_symlinked_snapshot_payload(self):
        link = self.snapshot_dir / "root-0" / "linked.txt"
        try:
            link.symlink_to(self.source / "hello.txt")
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"symlinks unavailable on this platform: {exc}")
        manifest_path = self.snapshot_dir / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["files"][0]["path"] = "root-0/linked.txt"
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaises(ValueError):
            restore_snapshot(self.snapshot_dir, self.staging)
        self.assertFalse(self.staging.exists())

    def test_restore_falls_back_when_hardlinks_are_unavailable(self):
        with patch(
            "scripts.restore_local_snapshot.os.link",
            side_effect=OSError(errno.EPERM, "hard links unsupported"),
        ):
            count, size = restore_snapshot(self.snapshot_dir, self.staging)
        self.assertEqual(count, 2)
        self.assertEqual(
            size,
            sum(p.stat().st_size for p in self.source.rglob("*") if p.is_file()),
        )
        self.assertEqual(
            (self.staging / "root-0" / "hello.txt").read_bytes(),
            (self.source / "hello.txt").read_bytes(),
        )

    def test_restore_rejects_windows_invalid_component_names(self):
        manifest_path = self.snapshot_dir / "manifest.json"
        original = json.loads(manifest_path.read_text(encoding="utf-8"))
        for unsafe_path in (
            "root-0/nested:stream.txt",
            "root-0/CON.txt",
            "root-0/trailing. ",
        ):
            manifest = json.loads(json.dumps(original))
            manifest["files"][0]["path"] = unsafe_path
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.subTest(path=unsafe_path):
                with self.assertRaises(ValueError):
                    restore_snapshot(self.snapshot_dir, self.staging)
                self.assertFalse(self.staging.exists())

    def test_restore_rejects_snapshot_destination_overlap(self):
        for destination in (self.snapshot_dir, self.snapshot_dir / "staging"):
            with self.subTest(destination=destination):
                with self.assertRaises(ValueError):
                    restore_snapshot(self.snapshot_dir, destination)
        self.assertFalse((self.snapshot_dir / "staging").exists())

    def test_restore_rejects_symlinked_manifest(self):
        manifest = self.snapshot_dir / "manifest.json"
        external_manifest = self.base / "external-manifest.json"
        manifest.replace(external_manifest)
        try:
            manifest.symlink_to(external_manifest)
        except (OSError, NotImplementedError) as exc:
            external_manifest.replace(manifest)
            self.skipTest(f"symlinks unavailable on this platform: {exc}")
        with self.assertRaises(ValueError):
            restore_snapshot(self.snapshot_dir, self.staging)
        self.assertFalse(self.staging.exists())


if __name__ == "__main__":
    unittest.main()
