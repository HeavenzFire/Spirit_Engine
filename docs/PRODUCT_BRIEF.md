# Spirit Engine — Product Brief

**Product category:** Local-first backup integrity and recovery tooling  
**Working product name:** Spirit Engine Recovery Fabric  
**Repository:** https://github.com/HeavenzFire/Spirit_Engine  
**Status:** Prototype / pre-pilot. This document does not claim production readiness.

## Customer problem

Small engineering teams and independent operators need a repeatable way to preserve important project files, detect corruption or tampering, and rehearse recovery without overwriting the live system. Existing backup workflows are often difficult to audit, depend on a single provider, or are rarely restore-tested.

## Proposed product

Spirit Engine creates an allowlist-based file snapshot, records file sizes and SHA-256 digests in a manifest, verifies the snapshot, and can optionally transfer a verified snapshot to a versioned S3-compatible bucket. A restore operation stages files into a new directory and checks the manifest before the operator reviews the recovered data.

## Current implemented scope (source-inspection summary)

- Local planning and snapshot workflow in `scripts/recovery.py`.
- Strict manifest validation, SHA-256 verification, duplicate-path checks, path traversal rejection, and symlink rejection.
- Local staged restore into a separate empty directory with no-overwrite and source/destination overlap protections.
- Windows synthetic recovery drill in `scripts/test_windows_recovery.ps1`; GitHub-hosted Windows CI ran the drill across separate volume roots and confirmed matching SHA-256 hashes.
- Exclusion controls for configured directories, file names, extensions, symlinks, and maximum file size.
- Refusal to write into a non-empty or source-overlapping snapshot destination; missing configured source roots fail closed; capacity preflight before copying.
- Optional S3-compatible upload in `scripts/upload_snapshot.py`, requiring bucket versioning and checking remote object size and SHA-256 metadata.
- Loopback-only RustFS 1.0.7 S3-compatible round-trip harness in `scripts/test_s3_compatible_roundtrip.py`; CI push and PR runs passed with the RustFS 1.0.7 multi-platform image digest pinned, bucket versioning enabled, one synthetic file uploaded/restored, matching SHA-256 digests, and Compose config validation. No hosted cloud provider has been tested.
- Local restore staging in `scripts/restore_local_snapshot.py`; verifies the snapshot and restored file hashes, and refuses source/destination overlap and overwrites.
- Optional S3-compatible restore staging in `scripts/restore_snapshot.py`; rejects unsafe relative paths and refuses overwrite of existing files.
- Read-only loopback status API in `services/guardian/server.py`, as documented in the repository README.
- Unit tests and a GitHub Actions workflow invoking Python unittest discovery.

These bullets describe code and repository configuration inspected on the productization branch. The local restore path has CI unit-test coverage, but no Windows workstation or separate-volume operational recovery drill has yet passed.

## Intended initial customer

A small software consultancy, independent developer, or internal IT team that needs auditable project snapshots and a practical restore drill without adopting a large enterprise backup suite.

## Value proposition to test

"Create a verifiable project snapshot, preserve its integrity evidence, and rehearse recovery into a clean staging directory before touching production."

The first commercial proof should be a successful, independently repeatable restore drill on a separate volume, followed by a pilot with a real customer dataset that the customer authorizes.

## Differentiation hypotheses (not yet proven)

1. Recovery is reviewable: the workflow produces a manifest and explicit verification results.
2. Recovery is conservative: restore is staged, not written over live paths.
3. Data movement is controlled: cloud transfer is optional and gated on bucket versioning.
4. Operation is portable: the local workflow does not require the service being recovered or an AI runtime.

These are hypotheses to validate against competing backup tools and actual customer workflows, not claims of market superiority.

## Commercial packaging hypothesis

- **Community:** local plan, snapshot, and verify.
- **Team:** documented policies, scheduled execution, retention controls, alerts, and operator audit history.
- **Managed/enterprise:** supported deployment, access-control integration, policy reporting, and recovery-drill evidence.

Do not sell scheduled execution, retention automation, multi-user access control, or enterprise compliance until implemented, tested, and documented.

## Success metrics

- Snapshot completion rate across a defined test corpus.
- Restore success rate and restore time.
- Byte-for-byte integrity verification rate.
- False-positive and false-negative rates for tamper detection tests.
- Operator time to configure and complete a restore drill.
- Customer willingness to pay and repeat usage.

## Explicit non-claims

Spirit Engine is not currently represented as a certified backup product, immutable-storage system, ransomware-proof system, disaster-recovery service, or production-tested cloud backup service. SHA-256 manifests are tamper-evident only when the manifest and its custody are independently protected. Bucket versioning alone does not establish immutability or prevent privileged deletion. No customer deployments, revenue, service-level commitments, or third-party security review are claimed.
