# Spirit Engine — IP and Dependency Provenance Register

**Status:** Initial repository inspection only. This is not a legal opinion, ownership certification, or complete software bill of materials.

## Repository-level findings

- Repository inspected: HeavenzFire/Spirit_Engine, branch asset/initial-productization.
- No root LICENSE or NOTICE file was found during this inspection.
- No pyproject.toml, setup.cfg, package.json, Pipfile.lock, requirements.txt, or .gitmodules file was found at the inspected paths.
- The only inspected Python dependency declaration is requirements-cloud.txt, which declares boto3 >=1.35,<2 without an exact lock or hashes.
- The Compose file references postgres:17-alpine and rustfs/rustfs:1.0.7 pinned to multi-platform index digest `sha256:69bd3c4d8d79b74723bfd68c9fbd9085155d4d4b44a5a136d87502f3075cc68c`; PostgreSQL is not pinned by digest.
- GitHub Actions references actions/checkout@v4 and actions/setup-python@v5 by major-version tags rather than immutable commit SHAs.
- The relocated scripts/toroid_cloud_visualization.py imports NumPy and Matplotlib, but no dependency declaration for those packages was found in the inspected root files.

These are observations about the inspected branch paths, not proof that no other dependency or license information exists elsewhere in the repository or upstream history.

## File and authorship inventory

| Area | Current observation | Required evidence before licensing, sale, or transfer |
|---|---|---|
| Core Python code under scripts/ | Repository source files are present | Review commit authorship, original creation records, copied snippets, AI-assisted contributions, and any third-party source |
| Tests under tests/ | Unit tests are present | Confirm author and origin of fixtures, test vectors, and copied examples |
| Guardian service | Python HTTP service is present | Confirm authorship and inspect any adapted server examples |
| Compose and workflow files | Infrastructure configuration references third-party images/actions | Record source, versions, license/terms, and immutable digests/SHAs |
| Documentation | Product, validation, readiness, and threat-model documents are present | Confirm source and permissions for any diagrams, quotes, or externally sourced text |
| Visualization script | Imports NumPy and Matplotlib | Confirm first-party source; declare dependencies; record versions and licenses |

## Declared and referenced third-party components

| Component | How it is referenced | Current evidence gap |
|---|---|---|
| boto3 | requirements-cloud.txt: >=1.35,<2 | Resolve exact installed version, transitive dependencies, license texts, and hashes in a lock/SBOM |
| NumPy | Imported by scripts/toroid_cloud_visualization.py | Not declared in inspected requirements files; determine supported version and license |
| Matplotlib | Imported by scripts/toroid_cloud_visualization.py | Not declared in inspected requirements files; determine supported version and license |
| actions/checkout | .github/workflows/tests.yml uses @v4 | Pin to reviewed commit SHA and record license/provenance |
| actions/setup-python | .github/workflows/tests.yml uses @v5 | Pin to reviewed commit SHA and record license/provenance |
| PostgreSQL image | deploy/compose.yaml uses postgres:17-alpine | Pin digest; record image build provenance, license notices, and update policy |
| RustFS image | deploy/compose.yaml uses rustfs/rustfs:1.0.7 pinned to index digest `sha256:69bd3c4d8d79b74723bfd68c9fbd9085155d4d4b44a5a136d87502f3075cc68c`; upstream declares Apache-2.0 | Verify selected platform digest and release SBOM/provenance before updates |

Python standard-library modules used by the core local workflow do not require separate package installation, but their Python runtime version and license notices should be included in the release documentation.

RustFS references: [official Docker image and license declaration](https://hub.docker.com/r/rustfs/rustfs) and [official S3 compatibility matrix](https://docs.rustfs.com/en/reference/s3-compatibility). Pinned multi-platform index digest: `sha256:69bd3c4d8d79b74723bfd68c9fbd9085155d4d4b44a5a136d87502f3075cc68c`. Verify the platform-specific manifest and provenance during release review.

## Ownership and rights questions

The following items are **unverified** and must not be represented as settled:

1. Whether every first-party file was created solely by the repository owner.
2. Whether any contributor, employer, contractor, collaborator, or prior project has rights or assignment claims.
3. Whether any source was copied from another repository, tutorial, generated scaffold, or licensed template.
4. Whether AI-generated or AI-assisted material is present and whether the relevant service terms permit the intended commercial use.
5. Whether names, logos, artwork, and product marks are owned or cleared for the intended territories and product categories.
6. Whether user/customer data, secrets, or personal information has ever been committed to repository history.
7. Whether a third-party license is compatible with the planned distribution and commercial model.

## Required closeout actions

- [ ] Add an explicit repository license only after the owner chooses the intended rights and distribution model.
- [ ] Generate a full dependency inventory/SBOM from a clean environment, including transitive packages and hashes.
- [ ] Add a lockfile for Python dependencies and pin container images by digest.
- [ ] Pin GitHub Actions to reviewed immutable commit SHAs.
- [ ] Search the full Git history for credentials, personal data, copied source, and third-party assets; rotate any exposed credentials.
- [ ] Build a per-file provenance ledger with origin, author, creation date, license, and evidence.
- [ ] Confirm contributor, employer, contractor, and assignment obligations.
- [ ] Review trademarks, privacy obligations, and third-party notices with qualified counsel before external commercialization.

## Release rule

Until these checks are complete, describe the code as a repository-held prototype with ownership and dependency provenance still under review. Do not claim that all IP is exclusively owned, that the repository is open source, or that the software is clear for acquisition or commercial sublicensing.
