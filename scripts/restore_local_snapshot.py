#!/usr/bin/env python3
"""Restore a verified local snapshot into a new staging directory.

This operation never writes into the original source tree and refuses to
overwrite existing files. It uses only the Python standard library.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _inside(root: Path, candidate: Path) -> bool:
    return candidate != root and root in candidate.parents


def _load_verified_records(snapshot_dir: Path) -> list[dict]:
    manifest_path = snapshot_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("schema_version") != 1 or manifest.get("hash_algorithm") != "sha256":
        raise ValueError("Unsupported manifest schema or hash algorithm.")
    records = manifest.get("files")
    if not isinstance(records, list) or len(records) != int(manifest.get("file_count", -1)):
        raise ValueError("Manifest file_count does not match its file records.")

    seen: set[str] = set()
    verified: list[dict] = []
    for record in records:
        raw = record.get("path")
        if not isinstance(raw, str) or not raw:
            raise ValueError("Manifest contains an empty or invalid path.")
        rel = Path(raw)
        if rel.is_absolute() or ".." in rel.parts or raw in seen:
            raise ValueError(f"Unsafe or duplicate manifest path rejected: {raw}")
        seen.add(raw)

        source = (snapshot_dir / rel).resolve()
        if not _inside(snapshot_dir, source) or not source.is_file():
            raise ValueError(f"Missing or unsafe snapshot file: {raw}")
        size = int(record["size_bytes"])
        if source.stat().st_size != size or sha256_file(source) != record["sha256"]:
            raise ValueError(f"Snapshot integrity verification failed: {raw}")
        verified.append({"path": rel, "source": source, "size_bytes": size, "sha256": record["sha256"]})
    return verified


def restore_snapshot(snapshot_dir: Path, output: Path) -> tuple[int, int]:
    snapshot_dir = snapshot_dir.expanduser().resolve()
    if not snapshot_dir.is_dir():
        raise ValueError(f"Snapshot directory does not exist: {snapshot_dir}")

    # Verify every source record before creating or writing the staging tree.
    records = _load_verified_records(snapshot_dir)

    output = output.expanduser().resolve()
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError(f"Refusing to restore into a non-empty destination: {output}")
    output.mkdir(parents=True, exist_ok=True)

    restored_bytes = 0
    for record in records:
        target = (output / record["path"]).resolve()
        if not _inside(output, target):
            raise ValueError(f"Restore target escapes staging directory: {record['path']}")
        if target.exists() or target.is_symlink():
            raise FileExistsError(f"Refusing to overwrite: {target}")
        target.parent.mkdir(parents=True, exist_ok=True)

        fd, temp_name = tempfile.mkstemp(prefix=".hf-restore-", dir=str(target.parent))
        temporary = Path(temp_name)
        try:
            with os.fdopen(fd, "wb") as dst, record["source"].open("rb") as src:
                shutil.copyfileobj(src, dst, length=1024 * 1024)
                dst.flush()
                os.fsync(dst.fileno())
            if temporary.stat().st_size != record["size_bytes"]:
                raise RuntimeError(f"Restored size mismatch: {record['path']}")
            if sha256_file(temporary) != record["sha256"]:
                raise RuntimeError(f"Restored SHA-256 mismatch: {record['path']}")
            # A hard-link create is atomic and fails rather than replacing a
            # file created concurrently at the destination.
            os.link(temporary, target)
            temporary.unlink()
        except Exception:
            temporary.unlink(missing_ok=True)
            raise
        restored_bytes += record["size_bytes"]

    return len(records), restored_bytes


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot_dir", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        count, size = restore_snapshot(args.snapshot_dir, args.output)
        print(f"restored_files={count} restored_bytes={size}")
        print(f"STAGING={args.output.expanduser().resolve()}")
        print("RESULT=PASS")
        print("Review staging contents before copying anything into a live project.")
        return 0
    except Exception as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
