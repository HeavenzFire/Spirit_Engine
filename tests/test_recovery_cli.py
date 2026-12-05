import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


class RecoveryCliIntegrationTests(unittest.TestCase):
    def test_plan_snapshot_verify_tamper_and_staged_restore(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            base = Path(temp_dir)
            source = base / "source"
            source.mkdir()
            nested = source / "project" / "docs"
            nested.mkdir(parents=True)
            (nested / "guide.txt").write_text("synthetic recovery fixture\n", encoding="utf-8")
            (source / ".env").write_text("FAKE_SECRET=not-real\n", encoding="utf-8")
            policy = {
                "schema_version": 1,
                "source_roots": [str(source)],
                "destination_root": str(base / "default-snapshot"),
                "exclude_directory_names": [".git", "node_modules", "__pycache__"],
                "exclude_file_names": [".env"],
                "exclude_extensions": [".key", ".pem"],
                "max_file_size_mb": 2,
                "copy_symlinks": False,
            }
            config = base / "policy.json"
            config.write_text(json.dumps(policy), encoding="utf-8")

            def run(*args):
                return subprocess.run(
                    [sys.executable, *map(str, args)],
                    cwd=ROOT,
                    text=True,
                    capture_output=True,
                    check=False,
                )

            plan = run("scripts/recovery.py", "plan", "--config", config)
            self.assertEqual(plan.returncode, 0, plan.stderr)
            self.assertIn("PLAN_ONLY=true", plan.stdout)

            snapshot = base / "snapshot-one"
            created = run("scripts/recovery.py", "snapshot", "--config", config,
                          "--output", snapshot, "--execute")
            self.assertEqual(created.returncode, 0, created.stderr + created.stdout)
            self.assertIn("RESULT=PASS", created.stdout)

            verified = run("scripts/recovery.py", "verify", snapshot)
            self.assertEqual(verified.returncode, 0, verified.stderr + verified.stdout)

            copied_file = snapshot / "root-0" / "project" / "docs" / "guide.txt"
            copied_file.write_text("tampered fixture\n", encoding="utf-8")
            tampered = run("scripts/recovery.py", "verify", snapshot)
            self.assertEqual(tampered.returncode, 2, tampered.stdout + tampered.stderr)
            self.assertIn("RESULT=FAIL", tampered.stdout)

            clean_snapshot = base / "snapshot-clean"
            recreated = run("scripts/recovery.py", "snapshot", "--config", config,
                            "--output", clean_snapshot, "--execute")
            self.assertEqual(recreated.returncode, 0, recreated.stderr + recreated.stdout)

            staging = base / "restore-staging"
            restored = run("scripts/restore_local_snapshot.py", clean_snapshot,
                           "--output", staging)
            self.assertEqual(restored.returncode, 0, restored.stderr + restored.stdout)
            original = nested / "guide.txt"
            recovered = staging / "root-0" / "project" / "docs" / "guide.txt"
            self.assertTrue(recovered.is_file())
            self.assertEqual(digest(original), digest(recovered))
            self.assertFalse((staging / "root-0" / ".env").exists())

    def test_optional_s3_smoke_script_compiles(self):
        script = ROOT / "scripts" / "test_s3_compatible_roundtrip.py"
        compile(script.read_text(encoding="utf-8"), str(script), "exec")


if __name__ == "__main__":
    unittest.main()
