# Spirit Engine Recovery Fabric — Initial Threat Model

**Status:** Draft engineering threat model; not an independent security assessment.  
**Scope inspected:** Local snapshot/verification, local staged restore, optional S3-compatible upload/restore, Guardian status service, CI workflow, and optional Compose services.

## Security objectives

1. Preserve source data; snapshot and restore operations must not delete or overwrite source files.
2. Detect accidental corruption and ordinary payload tampering before a restore is accepted.
3. Constrain manifest paths to the selected snapshot and restore output.
4. Keep credentials out of source control and limit storage access.
5. Make recovery evidence reproducible and reviewable.

## Assets

| Asset | Security concern |
|---|---|
| Source project files | Confidentiality, integrity, availability |
| Snapshot payloads | Integrity, confidentiality, availability |
| Local and remote manifests | Integrity and trustworthy association with payloads |
| S3 credentials | Confidentiality and least privilege |
| Bucket objects and versions | Integrity, retention, access control |
| Restore staging directory | Path containment and overwrite prevention |
| CI workflow and dependencies | Supply-chain integrity |
| Logs and validation reports | Evidence integrity and accidental secret disclosure |

## Trust boundaries

- **Source host:** local OS account, filesystem permissions, open/locked files, and other processes.
- **Snapshot destination:** a separate local volume or remote filesystem; its administrator may differ from the source host administrator.
- **Object-store boundary:** S3-compatible endpoint, bucket policy, versioning configuration, credentials, and provider administrators.
- **GitHub boundary:** repository permissions, branch protections, Actions runners, and third-party actions.
- **Operator boundary:** a human selects source roots, destination, credentials, snapshot ID, and restore staging path.

## Threats, existing controls, and residual risk

| Threat | Existing control observed | Residual risk / required next control |
|---|---|---|
| Manifest path traversal or absolute-path restore | Manifest paths are validated; local and cloud restore constrain resolved targets | Add fuzz/property tests for platform-specific path forms and race conditions |
| Symlink substitution inside snapshot | Verifier rejects symlink components for manifest-listed files | Filesystem race between verification and later copy remains possible; use descriptor-relative/no-follow APIs where supported |
| Snapshot destination inside source tree | Snapshot rejects source/destination overlap; missing configured source roots fail closed | Validate on Windows, junctions, mount points, and network shares |
| Payload corruption or simple tampering | SHA-256 and file-size checks; tamper test in CI | SHA-256 alone does not authenticate who created a manifest |
| Attacker changes payload and manifest together | No cryptographic signature currently implemented | Sign manifests with a separately protected key; document key custody and rotation |
| Privileged attacker deletes or rewrites backups | Object-store versioning is required by cloud scripts | Versioning is not immutability; add Object Lock/retention where supported, separate admin identities, and offline copy |
| Credential theft | Credentials are read from environment variables and not committed | Environment variables can be exposed to same-account processes/logging; integrate OS credential store or secret manager and narrow IAM policy |
| Source file changes during copy | Size and hash checks compare copied bytes with source | No point-in-time filesystem snapshot or application-consistent capture; quiesce writers or use filesystem snapshots |
| Interrupted local restore | Writes through temporary files and stages into a separate directory | A crash can leave partial staging content; provide a resume/cleanup protocol and verify after restart |
| Interrupted cloud upload | Manifest is uploaded last as completion marker | Orphaned versioned objects may remain; add lifecycle cleanup and upload reconciliation |
| Reused snapshot ID / concurrent upload | Snapshot ID is syntactically validated | Existing keys can be overwritten with new object versions; enforce unique IDs and conditional create semantics |
| Malicious or compromised object-store administrator | Size and SHA-256 metadata are checked | Administrator can replace both objects and manifest metadata; signed manifest and independent trust anchor required |
| Guardian status information exposed | Service binds to loopback by default and rejects non-loopback binds | No authentication on loopback; local processes can query status; review host firewall and local-user trust assumptions |
| Dependency/action supply-chain compromise | Python standard library is used for core local operations | boto3 is range-pinned only and GitHub Actions use major-version tags; RustFS is pinned by multi-platform image index digest; add a Python lock/SBOM and pin GitHub Actions to reviewed commit SHAs |

## Security invariants for implementation

- Never restore directly into a live source directory.
- Never follow symlinks from a manifest path.
- Never trust a manifest until schema, counts, sizes, digests, and paths validate.
- Never silently convert a missing configured source root into an empty successful snapshot.
- Never treat bucket versioning as WORM/immutability.
- Never claim ransomware resistance while backup credentials are reachable from the source host.
- Never log access keys, secret keys, or raw environment dumps.
- Treat a missing, malformed, or unverified manifest as a failed recovery, not an empty successful backup.

## Required verification before a pilot

- [ ] Windows 11 local snapshot and staged restore on a separate volume.
- [ ] NTFS junction/reparse-point and locked-file tests.
- [ ] Power-loss/interruption tests for snapshot and restore.
- [ ] S3-compatible test bucket round trip with a least-privilege identity.
- [ ] Reused snapshot ID and concurrent upload tests.
- [ ] Signed-manifest design and key-rotation procedure.
- [ ] Threat review by an independent security engineer.
- [ ] Confirm backup separation, retention, and recovery access under a compromised workstation scenario.

## Current conclusion

The inspected implementation has useful defensive controls for a prototype: allowlist-based selection, no-overwrite staging, hash verification, path validation, symlink rejection, and versioning checks. It is **not** yet a complete backup security architecture. In particular, unsigned manifests, shared host credentials, lack of point-in-time consistency, and non-immutable object storage remain material risks.
