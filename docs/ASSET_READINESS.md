# Asset Readiness Register

**Asset:** Spirit Engine Recovery Fabric  
**Assessment date:** 2026-12-05  
**Assessment basis:** Productization-branch source and documentation inspection through GitHub. CI was run on GitHub-hosted Ubuntu; no local Windows machine, cloud bucket, or customer environment was accessed.

## Executive status

The repository contains a coherent prototype for local file snapshots, SHA-256 integrity verification, optional S3-compatible transfer, and staged restore. It is a plausible product candidate because it addresses a concrete operational problem and has a bounded first use case.

It is **not yet a validated commercial asset**. The largest value gap is operational proof: a complete restore drill on a separate volume and an end-to-end cloud transfer/restore test have not been evidenced in the inspected repository documentation.

## Evidence register

| Area | Evidence inspected | Current conclusion | Evidence still required |
|---|---|---|---|
| Product definition | Repository README | Recovery purpose and safety rules are documented | Customer interviews and a narrow paid use case |
| Local snapshot | `scripts/recovery.py` | Allowlist-based plan/copy/hash workflow is present in source | Run on representative datasets and preserve logs |
| Integrity verification | `scripts/recovery.py`, `tests/test_recovery.py` | SHA-256 manifest verification and tamper test are present | Larger corpus, edge cases, repeatability results |
| Secret/dependency exclusions | `tests/test_recovery.py` | Test covers exclusion of `.env` and `node_modules` | Test symlinks, nested paths, Windows ACL/locked-file behavior |
| S3-compatible integration | `scripts/upload_snapshot.py`, `scripts/restore_snapshot.py`, `scripts/test_s3_compatible_roundtrip.py` | RustFS 1.0.7 push and PR CI runs #153/#154 passed with the image digest pinned; bucket versioning enabled, one synthetic file uploaded/restored, SHA-256 matched | Repeat on Windows Compose; test a hosted provider with least-privilege credentials, larger/multiple files, and interrupted transfers |
| Staged restore | `scripts/restore_local_snapshot.py`, `scripts/restore_snapshot.py` | Local and S3-compatible staged-restore commands are implemented; local restore has CI coverage for SHA-256 equality and overlap refusal | Execute on Windows and a separate volume; cloud round trip and interruption/retry tests |
| Guardian API | README | Read-only loopback status API is documented | Runtime test, auth/bind review, operational hardening |
| CI | `.github/workflows/tests.yml` | GitHub Actions runs #177 (push) and #178 (PR) passed; 19 tests, Compose configuration validation, and the RustFS 1.0.7 S3 upload/restore round trip completed successfully | Keep CI green on subsequent code changes and add Windows runner coverage |
| Security | README, source review, `docs/THREAT_MODEL.md` | Initial threat model documents trust boundaries, controls, and material residual risks | Independent security review, Windows/reparse-point testing, dependency scan, signed-manifest design |
| IP and dependencies | `docs/IP_PROVENANCE.md`, requirements and Compose inspection | Initial provenance register identifies missing license/notice, unpinned dependency and image/action references | Per-file authorship evidence, full SBOM/lockfile, license compatibility review, contributor/assignment checks |
| Pilot readiness | `docs/PILOT_PLAN.md` | Local-first design-partner pilot scope, entry gates, acceptance criteria, and discovery questions are documented | Recruit design partners, conduct interviews, run approved pilot, and record willingness-to-pay/usage evidence |
| Commercial traction | No customer/revenue evidence inspected | Unknown; no traction claim made | Design partners, paid pilot, retention and willingness-to-pay evidence |

## Scope and ownership checks

Before external licensing, sale, or fundraising, create a complete provenance package:

1. Identify the author and copyright status of every first-party file.
2. Identify all third-party code, copied snippets, templates, generated assets, and dependencies.
3. Record each dependency's version and license; review transitive dependencies.
4. Confirm repository ownership, contributor agreements where relevant, and any employer/contractor assignment obligations.
5. Keep credentials, customer data, private keys, and personal records out of the repository.
6. Separate first-party code from forks or vendored upstream projects. Repository presence alone does not establish ownership of upstream IP.
7. Have counsel review the intended license, trademarks, privacy terms, and any customer-data obligations before a transaction.

## Current readiness gates

- [x] Reproduce CI from a clean checkout and capture successful Linux/Windows push and PR runs (19 tests, Compose validation, RustFS S3 round trip, Windows synthetic separate-volume drill; runs #195 and #196).
- [x] Exercise plan → snapshot → verify → tamper detection → clean snapshot → staged restore on a synthetic fixture in CI; compare source/restored SHA-256.
- [ ] Repeat the full local drill on Windows 11 and a separate physical volume with a representative, authorized dataset.
- [x] Add CI checks for symlinks, malformed manifests, path traversal, missing roots, and source/destination overlap.
- [ ] Exercise interrupted copy/restore, low disk space, locked files, NTFS junctions/reparse points, and Windows ACL behavior.
- [x] Run the loopback-only RustFS round-trip harness in GitHub Actions (RustFS 1.0.7, one synthetic file, push and PR runs passed).
- [x] Run RustFS 1.0.7 S3 round trip with bucket versioning in Linux CI using the pinned image digest.
- [ ] Repeat the RustFS round trip on the Windows workstation using local Compose.
- [ ] Complete a hosted S3-compatible bucket round trip using a dedicated least-privilege test identity.
- [x] Add an initial threat model and document key/manifest custody limitations.
- [x] Create an initial IP/dependency provenance register.
- [ ] Complete per-file authorship evidence, full SBOM/lockfile, license compatibility, and contributor/assignment review.
- [ ] Obtain an independent security review.
- [ ] Obtain feedback from at least three target operators; document pain, current alternatives, and willingness to pay.
- [ ] Convert one pilot into a repeatable deployment guide and customer-approved case study.

## Valuation discipline

Do not assign a sale price from repository count, lines of code, commits, or conceptual novelty. The defensible value case should be built from: (a) cleanly attributable IP, (b) reproducible technical performance, (c) low-friction deployment, (d) customer evidence, and (e) recurring gross profit or a strategic buyer's documented integration value.

Until those exist, describe this as a prototype with a defined commercialization path—not as a revenue-generating business or production-ready platform.


## CI evidence update — 2026-12-05 (current branch)

GitHub Actions workflow **Recovery tests**, runs **#195** (push) and **#196** (pull request), completed successfully for PR head commit `617e8ad016d6f0013f812512e1dd6e8fcaba5641`.

- Environment: GitHub-hosted Ubuntu 26.04 runner, CPython 3.12.16.
- Command: `python -m unittest discover -s tests -v`.
- Result: **18 tests passed** in 1.072 seconds; process exit was successful.
- Recovery coverage: configured exclusions, snapshot and verification, tamper detection, fail-closed path traversal and Windows drive-path rejection, malformed file-count rejection, internal-symlink rejection, missing-source-root failure, snapshot destination overlap refusal, local staged restore, SHA-256 equality after restore, and restore destination overlap refusal. A separate CLI integration test exercised plan, snapshot, verify, tamper detection, clean snapshot, and staged restore end-to-end against synthetic files. The loopback RustFS harness ran against a live RustFS 1.0.7 container pinned by multi-platform image index digest: bucket versioning was enabled, one synthetic file uploaded and restored, and SHA-256 matched. Docker Compose configuration validation also passed. This is not a hosted-provider test. Windows CI evidence artifacts (available through 2026-12-19): [push run](https://github.com/HeavenzFire/Spirit_Engine/actions/runs/47556766800) and [PR run](https://github.com/HeavenzFire/Spirit_Engine/actions/runs/47556769638).
- Unified Field ledger coverage: canonical persistent append, invalid kind rejection, verification-evidence export, hash-chain linkage, empty-ledger verification, and payload tamper detection.

This is CI evidence on the productization branch. It is not a Windows workstation run, a separate-volume drill on customer-like data, a cloud bucket round trip, a security audit, or proof of production readiness.

Push run: https://github.com/HeavenzFire/Spirit_Engine/actions/runs/47556766800  
PR run: https://github.com/HeavenzFire/Spirit_Engine/actions/runs/47556769638
