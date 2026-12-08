# Local Snapshot Restore Drill

This drill validates the local recovery path without a cloud account. It restores
only into a new staging directory; it does not overwrite the original source.

## Requirements

- Python 3.9 or newer
- A verified local snapshot created by `scripts/recovery.py`

## Create and verify a snapshot

On Windows PowerShell, first create a private policy file from
`config/backup-policy.example.json`. Set `source_roots` to a disposable test
folder and `destination_root` to a new snapshot folder. Do not point a test
policy at a live project or include credentials.

```powershell
python .\scripts\recovery.py plan --config .\config\backup-policy.local.json
python .\scripts\recovery.py snapshot --config .\config\backup-policy.local.json --execute
python .\scripts\recovery.py verify 'E:\HeavenzFire-Recovery\snapshots\first'
```

## Restore into staging

Choose a different, new, empty destination:

```powershell
python .\scripts\restore_local_snapshot.py 'E:\HeavenzFire-Recovery\snapshots\first' --output 'E:\HeavenzFire-Recovery\restore-staging\first'
```

The restore utility verifies every manifest entry before writing, rejects unsafe
or duplicate paths, checks each copied file's size and SHA-256 digest, refuses
non-empty destinations, and never writes into the source tree. Review staging
contents before manually promoting anything into a live project.

## Automated tests

```powershell
python -m unittest discover -s tests -v
```

The local restore tests cover exact file reconstruction, refusal to overwrite,
tampered snapshot rejection, manifest path traversal and malformed paths,
Windows-style separators, inconsistent aggregate metadata, symlink rejection,
and rollback after simulated mid-restore failures, including newly created destination parents (fourteen tests total).

## Scope and limitations

This proves local snapshot-to-staging restoration only. It does not prove remote
object-storage upload/download, disaster recovery across separate machines,
backup scheduling, cryptographic signing, or production readiness. Those require
separate tests and infrastructure.
