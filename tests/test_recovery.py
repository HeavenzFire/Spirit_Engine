import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.recovery import snapshot, verify, build_plan
from scripts.restore_local_snapshot import restore


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.source = self.base / "source"
        self.destination = self.base / "snapshot"
        self.source.mkdir()
        (self.source / "hello.txt").write_text("hello recovery\n", encoding="utf-8")
        (self.source / ".env").write_text("SECRET=must-not-copy\n", encoding="utf-8")
        (self.source / "node_modules").mkdir()
        (self.source / "node_modules" / "ignored.js").write_text("ignored", encoding="utf-8")
        self.policy = {
            "schema_version": 1,
            "source_roots": [str(self.source)],
            "destination_root": str(self.destination),
            "exclude_directory_names": [".git", "node_modules", "__pycache__"],
            "exclude_file_names": [".env"],
            "exclude_extensions": [".key", ".pem"],
            "max_file_size_mb": 2,
            "copy_symlinks": False,
        }

    def tearDown(self):
        self.temp.cleanup()

    def test_plan_excludes_secrets_and_dependency_trees(self):
        entries, _ = build_plan(self.policy)
        names = [Path(entry["source"]).name for entry in entries]
        self.assertEqual(names, ["hello.txt"])

    def test_snapshot_and_verify(self):
        manifest_path = snapshot(self.policy, self.destination)
        self.assertTrue(manifest_path.is_file())
        checked, byte_count, failures = verify(self.destination)
        self.assertEqual(checked, 1)
        self.assertGreater(byte_count, 0)
        self.assertEqual(failures, [])
        self.assertFalse((self.destination / "root-0" / ".env").exists())

    def test_tampering_is_detected(self):
        snapshot(self.policy, self.destination)
        payload = self.destination / "root-0" / "hello.txt"
        payload.write_text("modified\n", encoding="utf-8")
        checked, _, failures = verify(self.destination)
        self.assertEqual(checked, 0)
        self.assertTrue(any("mismatch" in item for item in failures))

    def test_manifest_path_traversal_is_rejected(self):
        snapshot(self.policy, self.destination)
        manifest_path = self.destination / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["files"][0]["path"] = "../outside.txt"
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaises(ValueError):
            verify(self.destination)

    def test_local_restore_matches_source_hash(self):
        from scripts.recovery import sha256_file
        snapshot(self.policy, self.destination)
        staging = self.base / "restore-staging"
        restored, restored_bytes = restore(self.destination, staging)
        original = self.source / "hello.txt"
        recovered = staging / "root-0" / "hello.txt"
        self.assertEqual(restored, 1)
        self.assertEqual(restored_bytes, original.stat().st_size)
        self.assertEqual(sha256_file(original), sha256_file(recovered))

    def test_restore_refuses_destination_inside_snapshot(self):
        snapshot(self.policy, self.destination)
        with self.assertRaises(ValueError):
            restore(self.destination, self.destination / "nested-restore")

    def test_snapshot_refuses_destination_inside_source(self):
        nested = self.source / "backup"
        with self.assertRaises(ValueError):
            snapshot(self.policy, nested)

    def test_manifest_file_count_mismatch_is_rejected(self):
        snapshot(self.policy, self.destination)
        manifest_path = self.destination / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["file_count"] += 1
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaises(ValueError):
            verify(self.destination)

    def test_internal_symlink_is_rejected(self):
        snapshot(self.policy, self.destination)
        payload = self.destination / "root-0" / "hello.txt"
        alias = self.destination / "root-0" / "alias.txt"
        try:
            alias.symlink_to(payload.name)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation is not permitted on this runner")
        manifest_path = self.destination / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["files"][0]["path"] = "root-0/alias.txt"
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        _, _, failures = verify(self.destination)
        self.assertTrue(any("symlink rejected" in item for item in failures))

    def test_unreadable_source_file_aborts_plan(self):
        target = self.source / "hello.txt"
        original_stat = Path.stat

        def deny_target(path, *args, **kwargs):
            if path == target:
                raise PermissionError("synthetic access denied")
            return original_stat(path, *args, **kwargs)

        with patch("scripts.recovery.Path.stat", new=deny_target):
            with self.assertRaisesRegex(OSError, "Unable to inspect configured source file"):
                build_plan(self.policy)

    def test_missing_source_root_is_fatal(self):
        policy = dict(self.policy)
        policy["source_roots"] = [str(self.base / "does-not-exist")]
        with self.assertRaises(FileNotFoundError):
            build_plan(policy)

    def test_manifest_windows_drive_path_is_rejected(self):
        snapshot(self.policy, self.destination)
        manifest_path = self.destination / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["files"][0]["path"] = "C:/outside.txt"
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaises(ValueError):
            verify(self.destination)


if __name__ == "__main__":
    unittest.main()
