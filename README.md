# Spirit Engine — HeavenzFire Recovery Fabric

A portable, auditable recovery system for HeavenzFire projects and services. It is designed to preserve source, configuration templates, deployment manifests, and recovery evidence across independent storage providers.

## Design rules

- **Portable, not evasive:** deploy only to machines, accounts, cloud projects, and networks you own or are authorized to administer. It does not escape host controls or conceal persistence.
- **Backup before repair:** create versioned snapshots and verify SHA-256 hashes before restore.
- **No secrets in Git:** configuration is a template. Credentials belong in an OS credential store or a cloud secret manager.
- **Least privilege:** separate backup writer, read-only verifier, and restore operator identities. Restore is an explicit action, not an automatic response to an alert.
- **No destructive retention by default:** no automatic pruning and no overwrite of existing snapshot files.
- **Independent recovery:** the restore procedure must not depend on Ollama, ChatGPT, or the service being restored.

## Current implementation

- `scripts/recovery.py`: allowlist-based file inventory, plan-only mode, snapshot copy, SHA-256 verification, and strict manifest/path/symlink checks.
- `scripts/restore_local_snapshot.py`: verifies a local snapshot and copies it into a separate empty staging directory, refusing source/destination overlap and overwrites.
- `scripts/upload_snapshot.py`: uploads an already verified snapshot to an S3-compatible bucket only when bucket versioning is enabled; uploads a sanitized manifest last and checks remote object sizes/hash metadata.
- `scripts/restore_snapshot.py`: downloads a named cloud snapshot into a new staging directory and verifies the manifest, size, and SHA-256 for each file. It never overwrites a live project.
- `services/guardian/server.py`: read-only health/status API, loopback-only by default (`127.0.0.1:8789`).
- `config/backup-policy.example.json`: sample policy with placeholder paths and secret/cache exclusions.
- `deploy/compose.yaml`: optional PostgreSQL metadata store and RustFS object store, with ports bound to loopback and credentials required through environment variables.
- `tests/test_recovery.py`: unit tests for exclusions, snapshot verification, tamper detection, and unsafe manifest paths.
- `.github/workflows/tests.yml`: CI test workflow.

The local snapshot and staged-restore paths have passed synthetic CI validation. A loopback RustFS 1.0.7 S3-compatible upload/restore round trip has also passed in Linux CI with bucket versioning enabled and SHA-256 verified. **No hosted cloud-provider bucket, user's Windows workstation, production dataset, or production restore flow has been validated.** No cloud account, remote bucket, database schema, or scheduled job is claimed to be connected.

## Safe first run (PowerShell 5.1 compatible)

1. Copy `config/backup-policy.example.json` to a local config file that is ignored by Git, then set only the project directories you actually want to preserve and a destination on a separate drive or server.
2. Review the plan before copying anything:

   ```powershell
   python .\scripts\recovery.py plan --config .\config\backup-policy.local.json
   ```

3. Choose a **new, empty, dedicated snapshot directory** on the destination volume. Snapshot mode checks available space, skips excluded files and files larger than the configured limit, refuses overwrites, and verifies SHA-256 hashes. It never deletes source data.

   ```powershell
   python .\scripts\recovery.py snapshot --config .\config\backup-policy.local.json --output 'E:\HeavenzFire-Recovery\snapshots\first' --execute
   python .\scripts\recovery.py verify 'E:\HeavenzFire-Recovery\snapshots\first'
   ```

Restore the verified local snapshot into a separate, new staging directory:

```powershell
python .\scripts\restore_local_snapshot.py 'E:\HeavenzFire-Recovery\snapshots\first' --output 'E:\HeavenzFire-Recovery\restore-staging\local-first'
```

Compare the restored files with the source fixture by file list, size, and SHA-256 before treating the drill as passed. The restore command does not overwrite existing files or write into the snapshot source. A failed restore may leave partial content in the dedicated staging directory; inspect that directory and use a new empty path for a retry.

Do not run the copy step when the source or destination drive is critically full. The example policy intentionally excludes model blobs, caches, credentials, and dependency trees; add a path or file class only after deciding that it belongs in the backup and confirming the destination can hold it.

## Windows synthetic recovery drill

Run the Windows-only fixture drill from PowerShell 7. It creates synthetic source files under the current user's temp directory and writes snapshots, restore staging, a log, and a JSON result to a dedicated destination folder. It refuses a non-empty destination and never touches a live project.

For a separate-volume test, replace `E:` with an available dedicated volume:

```powershell
pwsh -File .\scripts\test_windows_recovery.ps1 -DestinationRoot 'E:\HF-Recovery-Drill' -RequireSeparateVolume
```

The script exercises plan, snapshot, verify, controlled tamper detection, a clean staged restore, and SHA-256 comparison. It leaves evidence in the destination folder. Without `-RequireSeparateVolume`, it can run on one volume, but the result explicitly records that limitation. The synthetic drill passed on GitHub Actions Windows runners in push run #198 and pull-request run #199; this is not a test of the user's workstation or physical storage.

## Local RustFS S3-compatible round-trip test

The S3 smoke test uses **RustFS 1.0.7** on loopback. It does not contact a cloud provider. The harness refuses non-loopback endpoints and requires a bucket name beginning with `hf-recovery-test-`. It creates a unique snapshot prefix and retains test objects; it does not delete bucket data.

In PowerShell, set throwaway credentials and start a disposable local RustFS container:

```powershell
$env:RUSTFS_ACCESS_KEY = 'hf-local-test'
$env:RUSTFS_SECRET_KEY = 'set-a-unique-local-test-password'
docker run -d --rm --name hf-rustfs-test `
  -p 127.0.0.1:9000:9000 -p 127.0.0.1:9001:9001 `
  -e "RUSTFS_ACCESS_KEY=$env:RUSTFS_ACCESS_KEY" `
  -e "RUSTFS_SECRET_KEY=$env:RUSTFS_SECRET_KEY" `
  -e "RUSTFS_ADDRESS=:9000" `
  -e "RUSTFS_CONSOLE_ADDRESS=:9001" `
  -e "RUSTFS_CONSOLE_ENABLE=true" `
  rustfs/rustfs:1.0.7@sha256:69bd3c4d8d79b74723bfd68c9fbd9085155d4d4b44a5a136d87502f3075cc68c /data

python -m pip install -r .\requirements-cloud.txt
$env:HF_S3_ENDPOINT_URL = 'http://127.0.0.1:9000'
$env:HF_S3_TEST_BUCKET = 'hf-recovery-test-local'
$env:HF_S3_ACCESS_KEY_ID = $env:RUSTFS_ACCESS_KEY
$env:HF_S3_SECRET_ACCESS_KEY = $env:RUSTFS_SECRET_KEY
$env:HF_S3_REGION = 'us-east-1'
python .\scripts\test_s3_compatible_roundtrip.py
```

The script creates the dedicated test bucket if needed, enables bucket versioning, snapshots synthetic files, uploads the snapshot, restores it into a separate temporary staging directory, and compares file sizes and SHA-256 digests. The container publishes ports only on loopback. These root credentials are for this disposable local test only; they are not a least-privilege production credential design.

Stop the local service when finished:

```powershell
docker stop hf-rustfs-test
```

This proves compatibility only with the tested RustFS version and configuration. It does not establish compatibility with every S3 provider, cloud account security, object immutability, or production readiness.

## S3-compatible upload and restore

Install the optional client dependency:

```powershell
python -m pip install -r .\requirements-cloud.txt
```

Set these variables in the current PowerShell session using credentials created specifically for this backup service (do not paste credentials into chat or commit them): `HF_S3_ENDPOINT_URL`, `HF_S3_BUCKET`, `HF_S3_ACCESS_KEY_ID`, `HF_S3_SECRET_ACCESS_KEY`; optionally set `HF_S3_REGION` and `HF_S3_SERVER_SIDE_ENCRYPTION` (`AES256` or `aws:kms`). The target bucket must already exist and report **versioning enabled**. Prefer a dedicated backup identity with write access to the backup prefix and read access only where needed. Confirm provider-side encryption and access policy before uploading personal or private data.

Upload a verified snapshot:

```powershell
python .\scripts\upload_snapshot.py 'E:\HeavenzFire-Recovery\snapshots\first' --snapshot-id '2026-10-18T201500Z'
```

Restore to a **new, empty staging directory**, never directly over the live project:

```powershell
python .\scripts\restore_snapshot.py --snapshot-id '2026-10-18T201500Z' --output 'E:\HeavenzFire-Recovery\restore-staging\first'
```

The remote manifest omits absolute local source paths. The upload writes the manifest last as a completion marker. A failed upload may leave orphaned versioned objects; it does not delete or overwrite the source snapshot.

## Guardian status API

Set `HF_SNAPSHOT_ROOT` to a directory containing per-snapshot folders with `manifest.json`, then run:

```powershell
$env:HF_SNAPSHOT_ROOT = 'E:\HeavenzFire-Recovery\snapshots'
python .\services\guardian\server.py
```

- `GET http://127.0.0.1:8789/healthz` — process liveness.
- `GET http://127.0.0.1:8789/v1/status` — snapshot manifest presence/JSON validity and free space.

The service rejects non-loopback binds. It is intentionally read-only and does not trigger restores or deletion.

## Optional data services

`deploy/compose.yaml` defines PostgreSQL and RustFS with ports published only on `127.0.0.1`. Set `HF_DB_PASSWORD`, `HF_OBJECT_USER`, and `HF_OBJECT_PASSWORD` in the launching shell or a properly protected local secret manager before running Compose. Do not commit a `.env` file. Use unique strong secrets and do not expose these ports to the internet. PostgreSQL is currently provisioned as an optional component; the snapshot metadata has not yet been wired to it.

## Next milestones

- [x] Run CI: latest push run #198 and pull-request run #199 passed on Linux and Windows.
- [ ] Repeat the synthetic snapshot/restore drill on the user's Windows workstation and a separate physical volume.
- [x] Test upload/download against a versioned loopback RustFS 1.0.7 S3-compatible bucket in Linux CI.
- [ ] Test upload/download against a hosted S3-compatible provider using a dedicated least-privilege test identity.
- [ ] Add a transactional metadata schema and structured audit log.
- [ ] Add signed manifests and key-rotation instructions.
- [ ] Add scheduled backups and restore drills with alerts, not automatic destructive actions.

## Security

Do not commit API keys, access tokens, private archives, personal records, or raw `.env` files. Do not publish a backup bucket or database publicly. Use at least two independent copies and periodically prove recovery by restoring into a separate staging directory.
