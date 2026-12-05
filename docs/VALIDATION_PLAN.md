# Spirit Engine — First Validation Protocol

**Goal:** Produce one reproducible, auditable local recovery drill before attempting a customer pilot.

## Safety constraints

- Use synthetic or explicitly authorized test data only.
- Do not point the first run at the live HeavenzFire workspace.
- Use a dedicated source fixture and a separate, empty destination volume or directory.
- Do not include credentials, private keys, personal records, model caches, or customer data.
- Review the plan output before executing a snapshot.
- Restore only into a new empty staging directory. Never restore over a live project.
- Preserve the raw command output, test fixture description, tool versions, and resulting manifest.

## Test sequence

1. Start from a clean checkout of a recorded commit.
2. Record Python version, operating system, filesystem, source fixture size, and free destination space.
3. Create a small fixture containing ordinary files, nested directories, and deliberately excluded test files such as a dummy `.env`, dummy key file, and dependency-cache directory. Use fake values only. Confirm that a missing configured source root causes a non-zero failure rather than an empty snapshot.
4. Configure the example policy for the fixture paths.
5. Run plan mode and inspect the proposed file list and total bytes.
6. Run snapshot mode to a new empty destination.
7. Run verify mode and preserve the manifest and output.
8. Modify one copied fixture file and confirm verification reports a mismatch. Confirm malformed counts, traversal paths, Windows drive paths, and symlinks are rejected.
9. Recreate a clean snapshot and restore it with `scripts/restore_local_snapshot.py` into a different empty staging directory.
10. Compare source and restored file lists, sizes, and SHA-256 digests; retain the restore command output.
11. Record all failures, skipped files, and manual interventions. Do not omit failed runs from the report.

## Required report fields

- Commit SHA and repository URL
- OS, filesystem, Python version
- Exact commands and exit codes
- Fixture file count and total bytes
- Snapshot duration and throughput (only if timed with a documented method)
- Verification result and number of files checked
- Tamper-test result
- Restore result and per-file digest comparison
- Available/free disk space before and after
- Logs and manifest SHA-256
- Deviations, defects, and limitations

## Pass criteria

A local drill passes only when:
- the plan excludes the deliberately excluded fixture files;
- snapshot completes without overwriting existing content;
- verification reports every expected file with no failures;
- a deliberately modified snapshot file is detected;
- a clean local restore completes in a separate staging directory without overwriting files;
- every restored file matches the original fixture's SHA-256 digest;
- all commands, outputs, and the commit SHA are retained.

A pass applies only to the tested environment and fixture. It does not prove cloud-provider compatibility, ransomware resistance, immutability, disaster-recovery readiness, or performance on production datasets.

## Windows synthetic recovery drill

The PowerShell fixture script `scripts/test_windows_recovery.ps1` passed in GitHub Actions on Windows in runs #198 and #199. Each run passed the 19-test Python suite, completed a plan/snapshot/verify/tamper/restore flow, and reported `separate_volume=true`; original and restored SHA-256 values matched. The run retained a JSON report and log as a 14-day artifact. Repeat this drill on the target workstation and a user-controlled separate volume before a deployment pilot.

## Local RustFS S3-compatible smoke test

Before using any cloud account, run the loopback-only RustFS smoke test documented in the README:

```powershell
python .\scripts\test_s3_compatible_roundtrip.py
```

The script requires a loopback RustFS endpoint, a dedicated test bucket name beginning with `hf-recovery-test-`, and throwaway test credentials. It enables bucket versioning, creates a synthetic fixture, runs snapshot/upload/restore, and compares restored SHA-256 digests. It retains remote test objects and performs no bucket deletion. The same round trip passed in GitHub Actions push run #198 and pull-request run #199 using RustFS 1.0.7 pinned to multi-platform index digest `sha256:69bd3c4d8d79b74723bfd68c9fbd9085155d4d4b44a5a136d87502f3075cc68c` and one synthetic file; Docker Compose configuration validation also passed. Repeat on the Windows workstation before a local deployment pilot. A RustFS pass is not a hosted cloud-provider compatibility result.

## Next test layer

After the local drill passes, test S3-compatible upload and restore using a dedicated versioned test bucket and least-privilege credentials. Confirm object hashes and sizes, interrupted-transfer behavior, manifest-last completion semantics, and restoration into a fresh staging directory. Do not use a production bucket for the first integration test.
