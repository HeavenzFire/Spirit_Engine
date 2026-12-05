# Asset Readiness Register

**Asset:** Spirit Engine Recovery Fabric  
**Assessment date:** 2026-12-05  
**Assessment basis:** Default-branch source and documentation inspection through GitHub. No local machine, cloud bucket, or customer environment was accessed.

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
| Cloud upload | `scripts/upload_snapshot.py` | Optional S3-compatible upload checks bucket versioning, object size, and SHA-256 metadata | Real versioned test bucket run; provider compatibility; failure/retry tests |
| Staged restore | `scripts/restore_snapshot.py` | Restore validates manifest and files into a staging directory | Real round-trip restore and interruption/retry tests |
| Guardian API | README | Read-only loopback status API is documented | Runtime test, auth/bind review, operational hardening |
| CI | `.github/workflows/tests.yml` | Workflow is configured to run unittest discovery on pushes and pull requests | Successful current workflow run and retained URL/log |
| Security | README and source review | Least-privilege and no-secret-in-Git rules are documented | Independent threat model, dependency scan, security review |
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

- [ ] Reproduce CI from a clean checkout and capture a successful run.
- [ ] Run local snapshot → verify → tamper test on a representative test corpus.
- [ ] Complete a restore drill into a separate, empty staging directory and compare file hashes.
- [ ] Exercise interrupted copy, interrupted upload, interrupted restore, low disk space, locked files, symlinks, and malformed manifests.
- [ ] Complete a versioned S3-compatible bucket round trip using a dedicated least-privilege test identity.
- [ ] Add a threat model and document key/manifest custody limitations.
- [ ] Complete dependency/license and first-party provenance inventory.
- [ ] Obtain feedback from at least three target operators; document pain, current alternatives, and willingness to pay.
- [ ] Convert one pilot into a repeatable deployment guide and customer-approved case study.

## Valuation discipline

Do not assign a sale price from repository count, lines of code, commits, or conceptual novelty. The defensible value case should be built from: (a) cleanly attributable IP, (b) reproducible technical performance, (c) low-friction deployment, (d) customer evidence, and (e) recurring gross profit or a strategic buyer's documented integration value.

Until those exist, describe this as a prototype with a defined commercialization path—not as a revenue-generating business or production-ready platform.


## CI evidence update — 2026-12-05

GitHub Actions workflow **Recovery tests**, run **#54**, completed successfully for PR #4's merge commit `c7c18effda962670a50c30f1cadd0158f56f2e5b`.

- Environment: GitHub-hosted Ubuntu runner, CPython 3.12.16.
- Command: `python -m unittest discover -s tests -v`.
- Result: **10 tests passed** in 0.026 seconds; process exit was successful.
- Recovery-specific coverage observed in the log: path-traversal rejection, exclusion of configured secret/dependency paths, snapshot-and-verify, and tamper detection.
- Unified Field ledger tests also passed: canonical persistent append, invalid kind rejection, verification-evidence export, hash-chain linkage, empty-ledger verification, and payload tamper detection.

This is CI evidence for the test suite on the PR merge ref. It is not a full operational restore drill, a cloud round trip, a Windows compatibility result, a security audit, or proof of production readiness.

Run: https://github.com/HeavenzFire/Spirit_Engine/actions/runs/47552594466
