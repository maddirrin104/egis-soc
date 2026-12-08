# W2-03 offline synthetic evidence snapshots and provenance

**New isolated accepted-index extension:** The [policy-bound synthetic accepted
index](../../src/egis_soc/accepted_evidence.py) shares this store's exact-byte
snapshot writer and private SQLite connection but uses a separate
`synthetic_accepted_events` table. It requires the [synthetic identity policy](w2-03-identity-policy-proposal.md)
and replays each W2-02 canonical handoff from authoritative source bytes
before acceptance. Existing caller-ID `evidence` rows remain legacy synthetic
bindings and are never automatically promoted. The proposed real namespace
is **not owner approved**. See the acceptance and replay section below.

## Synthetic accepted-event binding and replay

`SyntheticAcceptedEvidenceIndex.register_handoff` accepts only the versioned
`SYN-EV1-` identity policy and W2-02 `CanonicalHandoff`, never PCAP metadata.
It checks the current W2-01 authorization, source manifest/rights/artifact,
structured scope review, exact file line or ZIP/member/record locator, raw
snapshot, parser revision and W1 event schema by re-running the documented
source-specific parser. The supplied handoff must exactly match that fresh
reconstruction. The isolated index stores a source-event key, scoped evidence
ID, original parser version, canonical event bytes/hash, replay contract and
source/scope/authorization references. A second ID or scope for one source
record, raw-ref alias, or conflict with a legacy binding is rejected. Repeated
identical acceptance is idempotent; no old event or raw snapshot is replaced.

`verify`/`lookup` return `verified`, `failed` or `unavailable` with a reason.
Verification rechecks the current authorized source, exact artifact/member/
range, snapshot bytes, identity policy, accepted-index hashes and reconstructed
W1 event. An unavailable recorded parser revision explicitly returns
`parser_unavailable`; it is not silently run through the current parser. A
changed event under the same source identity returns a mismatch, not an
updated accepted record. Windows Security/Sysmon, the narrow synthetic
Splunk-export profile and accepted O5-style Syslog/XML are exercised in
temporary fixtures. PCAP remains staging-only.

This is a library-level synthetic integrity gate. SHA-256 does not prove
source truth, reviewer identity or a security incident. Host ACLs, external
audit anchoring, real W2-01 A access, operational storage/retention and an
owner-approved permanent namespace remain required before real-source
acceptance. No existing private O5 ZIP was opened by this extension.

**Status:** synthetic storage and integration implemented; W2-03 remains **IN_PROGRESS**. No approved W1 artifact specifies a real evidence-ID generator, namespace or permanent assignment rule. The [W1-03 schema](../../src/egis_soc/schemas.py) requires nonblank IDs and exact persisted-byte provenance; the [research protocol](../research-protocol.md) requires immutable identity and lineage. The legacy `SyntheticEvidenceStore.register` path below still uses caller-supplied IDs and never promotes them to permanent identities. The new, separate accepted index accepts only IDs from its explicitly marked synthetic policy. The owner must approve the real ID convention and required uniqueness scope before actual acquisition or incident use.

**Synthetic O5 extension:** The separate [source-to-snapshot bridge](w2-03-o5-binding.md) reuses this store's exact-byte snapshot writer and private SQLite connection for a distinct staging table. It binds generated O5-shaped ZIP/member/record bytes without calling this store's W1-event `register` method or assigning an evidence ID. This existing synthetic Windows path remains unchanged.

## Synthetic-only workflow

The [store](../../src/egis_soc/evidence_store.py) is an in-process custodian adapter with explicit raw and private roots. Tests use temporary directories; no `data/` directory or dataset is created in the repository. For future owner review, the existing [.gitignore](../../.gitignore) covers proposed `data/raw/` for exact snapshots and `data/private/` for a private SQLite index. Git ignore patterns are not ACLs. The owner must authorize actual locations, filesystem access, encryption/retention, backups and audit ownership before real use.

1. A caller provides a W2-01 `SourceRegistry` and W2-02 `RecordContext`, exact raw `bytes`, and the preassigned `evidence_id`, `incident_id`, `tenant_id` and opaque `raw_message_ref`. The store accepts only the W2-02 synthetic A source identity and acquired-and-verified lifecycle. It verifies the W2-01 source artifact and permission-evidence file before reading or storing the record. B, O1-style and real-style source records fail before parsing or snapshot writing.
2. The store validates the caller's identity and safe relative raw reference, computes SHA-256 over the exact supplied bytes, and checks it against the caller's expected digest. A mismatch is quarantined without an accepted event or raw-store write.
3. It writes the **unaltered bytes** with exclusive creation under the raw root, flushes them, then re-reads their byte length and SHA-256. An existing path is never overwritten; it is accepted only if its persisted bytes match the supplied bytes. The caller's raw reference is a store key, not a new W1 evidence-ID format.
4. It invokes the existing [W2-02 parser](../../src/egis_soc/ingestion.py) on the persisted bytes. Only a validated W1-03 `EvidenceEvent` receives a private index binding. A malformed but correctly hashed source line remains an exact private raw snapshot with a scope-filtered quarantine audit row and **no accepted evidence binding**.
5. The private index binds the caller ID and tenant/incident scope to the source-record fingerprint, raw reference, observed digest/length, W2-02 parser revision and normalized-event fingerprint. The returned event's approved `EvidenceProvenance.raw_message_ref` and `.sha256` point back to the exact stored bytes. Later `verify` requires the same tenant and incident, checks the W2-01 source artifact again, re-hashes the snapshot, re-runs W2-02, and compares the normalized event fingerprint.

Re-registering the same identity, source context, reference and bytes returns the same event without replacing the file, including after the store is reopened. Reusing an ID for another incident, tenant, source, reference or digest is quarantined; a raw reference, including a case-only variant, cannot bind two accepted IDs. Identical bytes under different references and IDs are permitted **only as separate caller assertions**, with a duplicate-snapshot review flag. A matching digest does not prove two source events are the same incident or independent lineage cluster. W1-07/W2-09 must adjudicate that relationship.

## Observed facts versus assertions

The store observes exact local bytes, their persisted byte length and SHA-256, and whether its local binding can be reconstructed. The evidence ID, incident and tenant IDs, raw reference, source-registry metadata, original operator, acquisition method and source lineage are **caller/custodian assertions**. The source-record fingerprint preserves which version of those assertions was used. W2-01 verification confirms the current source artifact and rights-evidence bytes match recorded hashes; it cannot authenticate reviewer identity, legal permission or source truth. This synthetic store also cannot prove that an individual supplied line came from the registered source artifact. Real source-event membership requires an authorized acquisition receipt and W2-03/W2-09 lineage evidence under owner-approved custody.

No `IncidentBundle`, split, gold annotation, retrieval privilege, OOD qualification or model result is produced. The index is a private identity/provenance sidecar, **not** the W1-07 split manifest or a substitute for W2-04 incident/tenant bundle validation. The Python checks do not replace OS ACLs or signed audit records.

## Integrity failures and quarantine

Registration returns explicit `accepted`, `already_registered` or `quarantined` outcomes. Source restriction, missing rights/source artifact, invalid caller identity, unsafe reference, hash mismatch, ID/reference collision, snapshot conflict and W2-02 parser failure receive stable reason codes. The private quarantine table links supplied identity and raw reference to claimed/observed hashes and reason; its reader requires tenant and incident scope. It does not expose raw bytes.

Verification fails closed on unknown IDs, scope mismatch, source-record or source-artifact change, missing/unsafe or corrupted snapshot, parser revision mismatch, invalid stored record or normalized-event fingerprint mismatch. It never repairs or replaces a conflicting file automatically. An interrupted write can leave an unbound private file that requires custodian review; a hash alone cannot prevent an authorized writer from changing both bytes and index. External immutable storage, ACLs, backups and signed manifests remain pending operational decisions.

## Synthetic reproduction

From the repository root, with the configured project interpreter:

```powershell
$env:PYTHONPATH = 'src'
$env:PYTHONDONTWRITEBYTECODE = '1'
& '.\.venv\Scripts\python.exe' -m unittest discover -s tests -p test_evidence_store.py -v
```

The [tests](../../tests/test_evidence_store.py) create temporary synthetic W2-01 rights/source records, source-artifact bytes, raw snapshot roots and private indexes. They cover caller-supplied ID conflicts, idempotence, exact bytes/length/hash, tampering, duplicate-byte review, scope checks, quarantine, unsafe paths, B/reserved isolation, and the W2-02/W1-03 round trip. No external dataset or sealed material is used.

## Acceptance blockers

- Owner-approved evidence-ID generation/namespace and uniqueness scope are absent; local collision prevention does **not** settle them.
- W2-01 has not supplied a lawful real artifact, authenticated rights/custody or source-event membership evidence.
- Private storage path, ACLs, retention, source-event lineage and signed audit/manifest procedures remain owner decisions under the W1-07 operational review.
- W2-02 has not been validated against a selected real export. W2-04/W2-09 scope and lineage controls remain separate.

Do not mark W2-03 `DONE` or claim that any pilot evidence has been acquired or verified until these gates and the task-board acceptance have actual evidence.
