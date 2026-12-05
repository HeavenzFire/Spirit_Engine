#!/usr/bin/env python3
"""Restore a verified local snapshot into a new, separate staging directory.

This command never writes to the snapshot source or an existing non-empty
destination. A failed run may leave partial files in the staging directory;
inspect or remove that dedicated test directory before retrying.
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
import tempfile
from pathlib import Path

try:
    from .recovery import read_manifest, sha256_file, verify
except ImportError:  # direct execution: python scripts/restore_local_snapshot.py
    from recovery import read_manifest, sha256_file, verify


def restore(snapshot_dir: Path, output: Path) -> tuple[int, int]:
    snapshot_dir = snapshot_dir.expanduser().resolve()
    output = output.expanduser().resolve()
    if output == snapshot_dir or output in snapshot_dir.parents or snapshot_dir in output.parents:
        raise ValueError("Restore source and destination must not overlap.")
    checked, verified_bytes, failures = verify(snapshot_dir)
    if failures:
        raise ValueError("Snapshot verification failed: " + "; ".join(failures))
    manifest = read_manifest(snapshot_dir)
    if checked != manifest["file_count"] or verified_bytes != manifest["total_bytes"]:
        raise ValueError("Verified file count or byte total does not match manifest.")
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError(f"Refusing to restore into a non-empty or non-directory destination: {output}")
    output.mkdir(parents=True, exist_ok=True)

    restored = 0
    restored_bytes = 0
    for record in manifest["files"]:
        relative = Path(record["path"])
        source = snapshot_dir / relative
        target = output / relative
        if output not in target.resolve().parents:
            raise ValueError(f"Restore target escapes staging directory: {relative}")
        if target.exists() or target.is_symlink():
            raise FileExistsError(f"Refusing to overwrite staging path: {relative}")
        target.parent.mkdir(parents=True, exist_ok=True)
        with source.open("rb") as src, tempfile.NamedTemporaryFile(
            mode="wb", dir=str(target.parent), prefix=".hf-restore-", delete=False
        ) as dst:
            temporary = Path(dst.name)
            try:
                shutil.copyfileobj(src, dst, length=1024 * 1024)
                dst.flush()
                os.fsync(dst.fileno())
            except Exception:
                temporary.unlink(missing_ok=True)
                raise
        try:
            if temporary.stat().st_size != record["size_bytes"]:
                raise RuntimeError(f"Restored size mismatch: {relative}")
            if sha256_file(temporary) != record["sha256"]:
                raise RuntimeError(f"Restored SHA-256 mismatch: {relative}")
            os.replace(temporary, target)
            shutil.copystat(source, target, follow_symlinks=False)
        except Exception:
            temporary.unlink(missing_ok=True)
            raise
        restored += 1
        restored_bytes += record["size_bytes"]
    return restored, restored_bytes


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot_dir", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    restored, restored_bytes = restore(args.snapshot_dir, args.output)
    print(f"RESULT=PASS restored_files={restored} restored_bytes={restored_bytes}")
    print(f"STAGING={args.output.expanduser().resolve()}")
    print("Review staging contents before copying anything into a live project.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)
