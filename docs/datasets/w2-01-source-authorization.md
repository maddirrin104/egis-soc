# W2-01 source-use authorization gate — synthetic implementation

**Status:** technical gate implemented and tested with generated fixtures. No real
O5 Environment A authorization record exists, D-018 remains PROPOSED, and the
two D-017 ZIPs remain limited to private research. W2-01 remains IN_PROGRESS.

## Boundaries and compatibility

The existing [source registry](../../src/egis_soc/source_registry.py) preserves
candidate registration, rights review, artifact acquisition and exact-byte
verification as separate lifecycle steps. New acquisition reviews record
`rights_review.intended_use=acquisition_only`. Historical manifests with the
legacy `internal_a_development` or `restricted_b_screening` values still load
unchanged; those values never grant development access. The registry's no-argument
`export_a_development()` and the existing CLI `export-a` remain denied inventories
with `a_artifacts: []` and no raw path. Neither O5 manifest nor W1 schema changed.

The new [authorization module](../../src/egis_soc/source_authorization.py)
defines a separate versioned `SourceAuthorizationDecision` for one registered
source artifact. Its canonical, content-addressed revisions live under the
custodian-controlled private root at
`authorization-decisions/<candidate_id>/<decision_sha256>.json`.
The record binds decision ID/version and predecessor, candidate ID, current
source-manifest SHA-256, exact artifact URI and SHA-256, requested use, explicit
rights scope, owner/reviewer identifiers, approval/rights/lineage/privacy-custody
evidence references and hashes, UTC decision time, and state `pending`,
`approved`, `rejected` or `revoked`. Lineage is separately `unknown`,
`reviewed_for_a_pilot` or `rejected`; this is **not** an Environment B independence
finding. Privacy/custody is separately `unknown`, `approved` or `rejected`.
Revocation adds its actor, protected evidence reference/hash and a new
revision. Old revisions are not overwritten.

`private_diagnostic` and `a_development_export` are distinct uses. An approved
private-diagnostic decision cannot release A metadata. A decision for A export
requires `rights_scope=a_development`, a distinct owner and reviewer, complete
evidence, `privacy_custody_status=approved`, and
`lineage_disposition=reviewed_for_a_pilot`. That disposition is
only a recorded human judgment about A pilot scoping; Python cannot establish
the original operator, run, source truth, legal rights or reviewer identity.

## Export check

The candidate-specific `SourceRegistry.export_a_development(...)` requires a
custodian-supplied **trusted current authorization-head SHA-256**, controlled
private/raw roots and a registered candidate ID. It loads the unique current
source-manifest head and full predecessor chain, then the unique current
authorization chain. A stale approved head fails after revocation. It checks
the decision state/use, source role A, exact source-manifest/artifact identity,
acquisition timing, source rights evidence, persisted raw byte length/SHA-256,
and the separate approval, A-rights, lineage and privacy/custody evidence bytes.
Only then does it emit the candidate ID, upstream artifact URI and digests,
decision ID and decision digest. It emits no private raw path or ZIP bytes.

Missing, pending, rejected, revoked, private-research-only, unknown rights,
unknown lineage, missing/tampered evidence, changed source bytes, stale/forked
head, O1, B-reserved and unknown candidates fail closed. A JSON file and its
self-reported digest are **not** a trusted head. The custodian must obtain the
expected head digest through an independently approved channel and restrict
read/write access to the private root and approval evidence outside Python.
This module does not implement operating-system ACLs, cryptographic signatures,
reviewer authentication or a live data service. A trusted host must enforce
those controls before a real A export can be used. There is deliberately no
CLI command that creates or imports real approval records.

## Synthetic verification and remaining gates

[Registry tests](../../tests/test_source_registry.py) generate rights/source
files, source-manifest revisions, authorization revisions and a revocation in
temporary directories. They exercise positive A export and fail-closed cases;
they never open the restricted O5 archives. The full suite also covers the
unchanged W1/W2 synthetic contracts. See the current context handoff for exact
observed test counts and commands.

Before any real O5 release, the project owner and independent reviewer must
approve or reject D-018, establish exact A-use rights and source/incident
lineage, privacy/retention/access logging and custodian controls, then create
and independently pin a real decision head through an approved operational
procedure. The current private O5 acquisition evidence is not such a decision.
No real incident, split, gold record or Environment B claim follows from this
technical gate.
