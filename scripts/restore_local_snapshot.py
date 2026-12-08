#!/usr/bin/env python3
"""Restore a verified local snapshot into a new staging directory.

This operation never writes into the original source tree and refuses to
overwrite existing files. It uses only the Python standard library.
"""
from __future__ import annotations

import argparse
import errno
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path, PurePosixPath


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
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise ValueError("Snapshot manifest must be a regular, non-symlink file.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict):
        raise ValueError("Manifest must be a JSON object.")
    if manifest.get("schema_version") != 1 or manifest.get("hash_algorithm") != "sha256":
        raise ValueError("Unsupported manifest schema or hash algorithm.")

    records = manifest.get("files")
    file_count = manifest.get("file_count")
    total_bytes = manifest.get("total_bytes")
    if (not isinstance(records, list) or isinstance(file_count, bool)
            or not isinstance(file_count, int) or len(records) != file_count):
        raise ValueError("Manifest file_count does not match its file records.")
    if isinstance(total_bytes, bool) or not isinstance(total_bytes, int) or total_bytes < 0:
        raise ValueError("Manifest total_bytes must be a non-negative integer.")

    seen: set[str] = set()
    verified: list[dict] = []
    calculated_total = 0
    windows_reserved = {
        "CON", "PRN", "AUX", "NUL",
        *(f"COM{index}" for index in range(1, 10)),
        *(f"LPT{index}" for index in range(1, 10)),
    }
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("Manifest file records must be JSON objects.")
        raw = record.get("path")
        if (not isinstance(raw, str) or not raw or "\\" in raw or "\x00" in raw):
            raise ValueError("Manifest contains an empty or invalid path.")
        posix_rel = PurePosixPath(raw)
        if (posix_rel.is_absolute() or raw != posix_rel.as_posix()
                or not posix_rel.parts
                or any(part in ("", ".", "..") for part in posix_rel.parts)
                or any(
                    any(char in '<>:"|?*' or ord(char) < 32 for char in part)
                    or part.endswith((" ", "."))
                    or part.split(".", 1)[0].upper() in windows_reserved
                    for part in posix_rel.parts
                )):
            raise ValueError(f"Unsafe manifest path rejected: {raw}")
        if raw in seen:
            raise ValueError(f"Duplicate manifest path rejected: {raw}")
        seen.add(raw)

        size = record.get("size_bytes")
        digest = record.get("sha256")
        if isinstance(size, bool) or not isinstance(size, int) or size < 0:
            raise ValueError(f"Invalid size_bytes for: {raw}")
        if (not isinstance(digest, str) or len(digest) != 64
                or any(char not in "0123456789abcdef" for char in digest)):
            raise ValueError(f"Invalid SHA-256 digest for: {raw}")

        rel = Path(*posix_rel.parts)
        source_candidate = snapshot_dir / rel
        cursor = snapshot_dir
        for part in posix_rel.parts:
            cursor = cursor / part
            if cursor.is_symlink():
                raise ValueError(f"Symlink in snapshot path rejected: {raw}")
        source = source_candidate.resolve()
        if not _inside(snapshot_dir, source) or not source.is_file():
            raise ValueError(f"Missing or unsafe snapshot file: {raw}")
        if source.stat().st_size != size or sha256_file(source) != digest:
            raise ValueError(f"Snapshot integrity verification failed: {raw}")
        calculated_total += size
        verified.append({"path": rel, "source": source, "size_bytes": size, "sha256": digest})

    if calculated_total != total_bytes:
        raise ValueError("Manifest total_bytes does not match its file records.")
    return verified


def restore_snapshot(snapshot_dir: Path, output: Path) -> tuple[int, int]:
    snapshot_dir = snapshot_dir.expanduser()
    if snapshot_dir.is_symlink():
        raise ValueError("Snapshot directory must not be a symlink.")
    snapshot_dir = snapshot_dir.resolve()
    if not snapshot_dir.is_dir():
        raise ValueError(f"Snapshot directory does not exist: {snapshot_dir}")

    output = output.expanduser()
    if output.is_symlink():
        raise ValueError("Restore destination must not be a symlink.")
    output = output.resolve()
    if (output == snapshot_dir or _inside(snapshot_dir, output)
            or _inside(output, snapshot_dir)):
        raise ValueError("Snapshot and restore destination must not overlap.")

    # Verify every source record and aggregate before creating staging output.
    records = _load_verified_records(snapshot_dir)

    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError(f"Refusing to restore into a non-empty destination: {output}")
    missing_output_dirs: list[Path] = []
    cursor = output
    while not cursor.exists():
        missing_output_dirs.append(cursor)
        cursor = cursor.parent
    output.mkdir(parents=True, exist_ok=True)

    created_files: list[Path] = []
    created_dirs: list[Path] = []
    restored_bytes = 0
    try:
        for record in records:
            target = (output / record["path"]).resolve()
            if not _inside(output, target):
                raise ValueError(f"Restore target escapes staging directory: {record['path']}")
            if target.exists() or target.is_symlink():
                raise FileExistsError(f"Refusing to overwrite: {target}")

            missing_dirs = []
            parent = target.parent
            while parent != output and not parent.exists():
                missing_dirs.append(parent)
                parent = parent.parent
            target.parent.mkdir(parents=True, exist_ok=True)
            created_dirs.extend(reversed(missing_dirs))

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
                # Prefer an atomic hard-link create. Some Windows/external filesystems
                # do not support hard links, so fall back to an exclusive file create.
                try:
                    os.link(temporary, target)
                except OSError as exc:
                    unsupported_link_errors = {
                        errno.EPERM, errno.EACCES, errno.EXDEV,
                        getattr(errno, "EOPNOTSUPP", errno.EPERM),
                        getattr(errno, "ENOTSUP", errno.EPERM),
                    }
                    if exc.errno not in unsupported_link_errors:
                        raise
                    target_fd = os.open(
                        target,
                        os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0),
                        0o600
                    )
                    try:
                        with os.fdopen(target_fd, "wb") as dst, temporary.open("rb") as src:
                            shutil.copyfileobj(src, dst, length=1024 * 1024)
                            dst.flush()
                            os.fsync(dst.fileno())
                    except Exception:
                        target.unlink(missing_ok=True)
                        raise
                created_files.append(target)
                temporary.unlink()
            except Exception:
                temporary.unlink(missing_ok=True)
                raise
            restored_bytes += record["size_bytes"]

        return len(records), restored_bytes
    except Exception:
        # Roll back only paths created by this operation; never remove user data.
        for path in reversed(created_files):
            path.unlink(missing_ok=True)
        for path in reversed(created_dirs):
            try:
                path.rmdir()
            except OSError:
                pass
        # Remove only destination ancestors created by this operation,
        # from the staging leaf upward; preserve pre-existing directories.
        for path in missing_output_dirs:
            try:
                path.rmdir()
            except OSError:
                pass
        raise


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
