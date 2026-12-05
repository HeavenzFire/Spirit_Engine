# Spirit Engine Recovery Fabric — Pilot Plan

**Status:** Preparation only. No customer or design partner has been recruited or committed.

## Pilot objective

Determine whether a small engineering team or independent operator will repeatedly use a conservative, auditable workflow to snapshot selected project files, verify integrity, and rehearse restoration into a separate staging directory.

The first pilot is local-only. Cloud upload, scheduled execution, automated retention, and enterprise controls are excluded until separately validated.

## Entry criteria

Do not start a customer-data pilot until all of the following are true:

- [ ] Windows 11 snapshot and restore drill passes on a separate physical volume.
- [ ] Test covers NTFS permissions, locked files, junctions/reparse points, low disk space, and interrupted copy/restore.
- [ ] Independent reviewer has examined the threat model and path-handling implementation.
- [ ] Dependency and license provenance is sufficiently complete for the intended pilot agreement.
- [ ] Customer has approved the exact source paths, exclusions, destination, retention, and data-handling terms.
- [ ] Restore is tested on a customer-approved non-production dataset or synthetic fixture before any operational data is included.

## Pilot scope

Included:
- Operator-defined allowlist of project folders.
- Plan-only review before copying.
- Local snapshot to a separate destination.
- SHA-256 verification and tamper test.
- Restore to a new empty staging directory.
- Manual comparison and operator sign-off.

Excluded:
- Production-system failover.
- Automatic rollback or repair.
- Ransomware protection or immutable backup claims.
- Cloud storage, remote administration, scheduled jobs, and deletion/retention automation.
- Secrets, private keys, regulated personal data, or customer data without written approval.

## Pilot acceptance criteria

| Measure | Acceptance target |
|---|---|
| Scope correctness | Every included and excluded path is reviewed and approved before execution |
| Snapshot integrity | Every manifest-listed file verifies successfully |
| Tamper detection | A controlled modification is detected |
| Restore integrity | Restored file list, sizes, and SHA-256 digests match the source fixture |
| Safety | No source deletion or overwrite; restore only into an empty staging path |
| Operator usability | Operator completes plan, snapshot, verify, and restore using documented steps |
| Evidence | Commit SHA, OS/filesystem, commands, exit codes, logs, manifest digest, and exceptions retained |
| Recovery outcome | Operator confirms recovered files are usable for the agreed test scenario |

A pilot passes only for the exact environment, dataset class, and workflow tested. It does not imply universal compatibility or disaster-recovery certification.

## Two-week design-partner sequence

1. **Discovery (days 1–3):** interview operator about current backup process, failure modes, restore frequency, recovery-time expectations, compliance constraints, and budget.
2. **Scope (days 4–5):** define one low-risk project folder, explicit exclusions, destination separation, and a synthetic test fixture.
3. **Rehearsal (days 6–8):** run plan, snapshot, verification, controlled tamper test, and staged restore.
4. **Evaluation (days 9–10):** compare operator time, failure handling, restore confidence, and current alternatives; document defects and requested capabilities.
5. **Decision:** continue only if the operator would use the workflow again and identifies a budget owner and a concrete willingness-to-pay range.

## Discovery questions

- What data or project state would be costly to recreate?
- How is it backed up today, and who verifies that backups can actually be restored?
- When was the last successful restore test?
- What is the acceptable recovery point and recovery time for this workload?
- Which data must never leave the workstation or network?
- What causes operators to distrust or avoid the current backup process?
- What would make this workflow materially easier or safer?
- Who owns the budget, and what existing tool or labor cost would it replace?
- What price range would be credible if the workflow repeatedly passed their restore tests?

## Stop conditions

Stop the pilot and preserve evidence if a source path is ambiguous, an exclusion is unclear, the destination is not separate, credentials appear in logs, verification fails, or restore output differs from the expected manifest. Do not attempt automatic repair or overwrite the source to make the test pass.

## Commercial evidence required

Record the number and type of operators interviewed, current alternatives, quantified time/cost of the problem, repeat-use intent, budget owner, willingness-to-pay range, pilot conversion, and post-pilot usage. Do not claim product-market fit from compliments, downloads, or a single successful test.
