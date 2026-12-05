#!/usr/bin/env python3
"""Run an end-to-end S3-compatible round trip against loopback RustFS only.

The script creates a synthetic fixture, snapshots it, uploads it, restores it
into a separate staging directory, and compares SHA-256 digests. It never
deletes bucket objects. The dedicated bucket name must start with
'hf-recovery-test-' to reduce the risk of targeting production storage.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
from urllib.parse import urlparse

try:
    import boto3
    from botocore.exceptions import ClientError
except ImportError:
    print("Missing optional dependency. Install with: python -m pip install -r requirements-cloud.txt", file=sys.stderr)
    raise SystemExit(2)


ROOT = Path(__file__).resolve().parents[1]


def required_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise ValueError(f"Required environment variable is not set: {name}")
    return value


def sha256_file(path: Path) -> str:
    import hashlib
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run_command(*args: object, env: dict[str, str]) -> None:
    result = subprocess.run(
        [sys.executable, *map(str, args)],
        cwd=ROOT,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )
    if result.stdout:
        print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, end="", file=sys.stderr)
    if result.returncode:
        raise RuntimeError(f"Command failed with exit code {result.returncode}: {args[0]}")


def main() -> int:
    endpoint = required_env("HF_S3_ENDPOINT_URL")
    bucket = required_env("HF_S3_TEST_BUCKET")
    access_key = required_env("HF_S3_ACCESS_KEY_ID")
    secret_key = required_env("HF_S3_SECRET_ACCESS_KEY")
    parsed = urlparse(endpoint)
    if parsed.scheme not in ("http", "https") or parsed.hostname not in ("localhost", "127.0.0.1", "::1"):
        raise ValueError("This smoke test only permits a loopback RustFS endpoint.")
    if parsed.username or parsed.password:
        raise ValueError("Do not embed credentials in HF_S3_ENDPOINT_URL.")
    if not bucket.startswith("hf-recovery-test-"):
        raise ValueError("HF_S3_TEST_BUCKET must start with 'hf-recovery-test-'.")

    region = os.environ.get("HF_S3_REGION", "us-east-1")
    client = boto3.client(
        "s3",
        endpoint_url=endpoint,
        region_name=region,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
    )
    try:
        client.head_bucket(Bucket=bucket)
    except ClientError:
        client.create_bucket(Bucket=bucket)
    client.put_bucket_versioning(
        Bucket=bucket,
        VersioningConfiguration={"Status": "Enabled"},
    )
    versioning = client.get_bucket_versioning(Bucket=bucket)
    if versioning.get("Status") != "Enabled":
        raise RuntimeError("Test bucket versioning could not be enabled.")

    snapshot_id = "rustfs-test-" + uuid.uuid4().hex
    child_env = os.environ.copy()
    child_env["HF_S3_BUCKET"] = bucket

    with tempfile.TemporaryDirectory(prefix="hf-rustfs-roundtrip-") as temp:
        base = Path(temp)
        source = base / "source"
        (source / "project" / "docs").mkdir(parents=True)
        (source / "project" / "docs" / "readme.txt").write_text(
            "Synthetic RustFS recovery fixture.\n", encoding="utf-8"
        )
        (source / ".env").write_text("FAKE_SECRET=not-real\n", encoding="utf-8")
        policy = {
            "schema_version": 1,
            "source_roots": [str(source)],
            "destination_root": str(base / "snapshot"),
            "exclude_directory_names": [".git", "node_modules", "__pycache__"],
            "exclude_file_names": [".env"],
            "exclude_extensions": [".key", ".pem"],
            "max_file_size_mb": 2,
            "copy_symlinks": False,
        }
        config = base / "policy.json"
        config.write_text(json.dumps(policy), encoding="utf-8")
        snapshot_dir = base / "snapshot"
        staging = base / "restore-staging"

        run_command("scripts/recovery.py", "plan", "--config", config, env=child_env)
        run_command("scripts/recovery.py", "snapshot", "--config", config,
                    "--output", snapshot_dir, "--execute", env=child_env)
        run_command("scripts/upload_snapshot.py", snapshot_dir,
                    "--snapshot-id", snapshot_id, env=child_env)
        run_command("scripts/restore_snapshot.py", "--snapshot-id", snapshot_id,
                    "--output", staging, env=child_env)

        manifest = json.loads((snapshot_dir / "manifest.json").read_text(encoding="utf-8"))
        for record in manifest["files"]:
            relative = Path(record["path"])
            original = snapshot_dir / relative
            restored = staging / relative
            if not restored.is_file():
                raise RuntimeError(f"Restored file missing: {relative}")
            if original.stat().st_size != restored.stat().st_size:
                raise RuntimeError(f"Restored file size differs: {relative}")
            if sha256_file(original) != sha256_file(restored):
                raise RuntimeError(f"Restored file SHA-256 differs: {relative}")
        if (staging / "root-0" / ".env").exists():
            raise RuntimeError("Excluded fake .env file unexpectedly appeared in restored staging.")
        print(f"RESULT=PASS local_rustfs_roundtrip=true snapshot_id={snapshot_id}")
        print(f"bucket={bucket} verified_files={len(manifest['files'])}")
        print("Remote test objects were retained; this script does not delete bucket data.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)
