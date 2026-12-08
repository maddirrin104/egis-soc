# W2-06 independent annotation storage and audit — synthetic implementation

**Status:** synthetic library and test implementation. No real pilot annotation,
human attestation, sealed evaluation asset or production gold record was created.
W2-06 remains `IN_PROGRESS` pending host access controls and operational review.

## Data flow and boundaries

1. The inference-facing W1 [IncidentBundle](../../src/egis_soc/schemas.py) and
   W2-03 [evidence store](../../src/egis_soc/evidence_store.py) remain outside
   the new annotation database. A W2-04
   [validated synthetic incident](../../src/egis_soc/incident_scope.py) supplies
   an already scoped candidate; the [annotation store](../../src/egis_soc/annotation_store.py)
   re-runs that validator and exact-byte evidence verification at task creation,
   approval and restricted read. The W2-04 review sidecar and source metadata
   are caller/custodian assertions, not authenticated human or source truth.
   W2-04 now routes policy-bound `SYN-EV1-` IDs through W2-03's separate
   authorization-checked replay lookup, so a task created from such an incident
   is reverified through the same accepted index. Legacy synthetic IDs keep
   their earlier verification path. Neither path copies gold into a bundle.
2. A `custodian` grant scoped to tenant, incident, development partition,
   source-manifest set and snapshot hash creates a fixed `pair` or `fact` task.
   The task binds a deterministic snapshot ID/hash, all incident evidence IDs,
   fixed unit evidence IDs, source candidate IDs, source URI, collection ID,
   W1-04 guideline version and a hashed blinding record. Fact tasks have no
   generated-claim text field. Pair tasks in this W2 path are
   `source_diagnostic`, not the later frozen draft-derived RQ1 population.
3. The custodian assigns one or more annotators. Each annotator submits one
   independent immutable S/C/I judgment with cited evidence IDs, rationale,
   reason code, time and, for fact proposals, statement, criticality and
   observability. `needs_review` is a routing flag, never a fourth label.
   Annotators can read the fixed task through this API but cannot read peer
   judgments or approved gold. A disagreement or review flag appends an
   explicit unresolved review event.
4. A distinct adjudicator may append unresolved and then resolved decisions.
   Every initial judgment remains. A distinct reviewer can approve only after
   the required initial records and any adjudication are complete, the same
   snapshot re-verifies, and protected approval/blinding evidence still matches
   its recorded SHA-256. `double_annotation_required` is fixed per task; the
   selection of units for independent double coding remains a human policy
   decision under the W1-04 guideline.
5. Approval constructs the unchanged W1 `GoldFact` or
   `EvaluationClaimEvidencePair`. Restricted `read_gold` aggregates approved
   facts into `EvaluationGoldRecord` for the fixed incident snapshot. Both
   restricted readers recheck source bytes, approval evidence and the audit
   chain before returning labels. Inference-facing APIs have no gold read.

The private SQLite database is placed under a distinct annotation root, never
inside the W2-03 raw or evidence-index root. Separate logical tables hold
tasks, initial judgments, adjudications, audit events, approved gold facts and
approved claim pairs. `AnnotationStore` exposes no write method for updating
or deleting old judgments. Each task's audit events have stable sequence IDs,
a predecessor digest and a canonical content hash; approved record bytes are
bound into the approval event. This detects ordinary corruption or isolated
edits. An authorized database writer could rewrite both content and hashes;
host ACLs, backups and an externally anchored log are required for operational
immutability.

## Audit sidecar and states

The versioned sidecar (`w2-06-annotation-audit-1`) retains task/annotation IDs,
incident and tenant, partition, snapshot ID/hash, source manifest and collection
references, guideline version, assignment, independent annotator identity
references, initial labels and explanations, disagreement routing,
adjudicator/reviewer references, approval evidence reference/hash and all
event history. Tasks are `pending` until a valid approval; unresolved reviews
report `unresolved`. A resolved adjudication remains pending until reviewer
approval. No pending or unresolved task enters approved gold or pair tables.

Reason codes follow the approved W1-04 vocabulary. The store validates
references and label shape; it **does not decide semantic support**, source
completeness, criticality eligibility or whether an annotator actually read
the permitted evidence. Missing evidence is not automatically contradiction.
Source-derived W2 pilot pairs remain diagnostic and cannot be substituted for
the later arm-independent draft-derived primary RQ1/RQ3 population.

## Access and limits

The W2 path accepts only `train` or `validation` tasks. It refuses held-out A/B
task creation and gives the `development` role no private annotation read.
Grants are scoped and their files are rehashed on use; a string saying
`human_reviewed`, a grant file hash or a reviewer name is **not** human identity
authentication. The host must independently authenticate humans, control
grant creation/revocation and file/database ACLs, log access, seal test/OOD
labels and prevent direct SQLite reads. This in-process module does not open
sealed material or implement W7 unseal/evaluation authorization.

The [synthetic tests](../../tests/test_annotation_store.py) use generated
source/evidence files and temporary roots. They cover labels, scope, unknown
IDs, snapshot tampering, duplicate IDs, independent initial records,
adjudication, audit corruption, approval prerequisites, gold isolation,
role denials, pending states, held-out rejection and W1 model compatibility.
See the current context handoff for the observed focused and full-suite counts.

## Remaining acceptance gates

Before W2-07/W2-08 use, the owner/custodian must approve operational storage,
ACLs, access logging, retention, grant/identity verification, blinding and
reviewer procedures; W2-05 must supply an accepted lawful pilot with a
human-confirmed boundary and independently reviewed source lineage. W2-07
requires human source-derived critical-fact review, and W2-08 requires human
S/C/I pair review. This module creates neither automatically. Test/OOD
annotation access and final freeze remain separate W1-07/W7 gates.
