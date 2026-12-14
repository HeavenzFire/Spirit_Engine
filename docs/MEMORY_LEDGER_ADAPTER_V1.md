# Memory Ledger Adapter v1 — Instance 2

**Repository:** `HeavenzFire/Spirit_Engine`  
**Branch:** `feat/memory-ledger-v1-instance-2`  
**Authority:** Zach retains merge authority.

## Architecture decision

The authoritative persistence layer is the existing `scripts/unified_field_ledger.py` SQLite event ledger. This component adds a typed memory API on top of that store; it does not create a second database, replace the existing event chain, or claim cross-device synchronization.

Memory classes:
- `episodic`: time-bounded observations and work events.
- `semantic`: claims or facts with explicit provenance.
- `procedural`: repeatable methods and operational instructions.

Each record carries a stable memory ID, type, content, source reference, optional confidence in [0,1], and optional superseded event ID. Revisions append new events; they never overwrite the original record. The source reference is an opaque provenance pointer, not proof that the source is trustworthy.

## Event mapping

The adapter currently stores records as `kind=memory.recorded` in the existing ledger, with payload schema `heavenzfire.memory-record.v1`. This is deliberately distinct from the still-unverified cross-instance `heavenzfire.event.v1` transport envelope. An integration adapter must map and validate the canonical event envelope before federation; this branch does not claim that transport contract is implemented.

## Integrity and trust boundaries

- SHA-256 chain verification is inherited from the existing ledger.
- Hash chaining detects accidental or unsophisticated tampering; it is not a digital signature and does not stop an attacker with full database rewrite access from recomputing the chain.
- No network listener, peer discovery, key custody, identity assertion, or autonomous memory synchronization is added.
- Do not store credentials, private keys, or raw secrets in memory content.
- No automatic deletion, retention pruning, or destructive compaction is implemented.
- Confidence is metadata, not a truth score. Independent evidence and human adjudication remain necessary.

## Tests

Run from repository root:

```sh
python -m unittest discover -s tests -p 'test_memory_ledger.py' -v
```

The tests cover typed writes, read projection, append-only revisions, invalid input rejection, and export compatibility. They must be run in CI and independently reviewed before merge.

## Known limitations / next gates

1. The adapter's in-memory projection is rebuilt from the complete event history; indexing and bounded pagination are future work.
2. Cross-process concurrent writes rely on the underlying SQLite transaction behavior; multi-host concurrency is not supported.
3. Source references are not dereferenced or cryptographically authenticated.
4. The `supersedes` relationship needs a future invariant enforcing same-memory lineage and preventing cycles.
5. The event envelope and packet handoff still need independent schema verification.
6. No data migration or merge is performed by this branch.
