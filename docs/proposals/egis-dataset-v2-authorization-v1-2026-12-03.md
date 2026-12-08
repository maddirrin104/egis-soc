# EGIS Dataset v2 — one prospective owner decision

**PROPOSED, NOT APPROVED.** No acquisition/admission/annotation approval is implied
by this file. Existing sources, custody gaps, held-out roles and frozen V5 remain unchanged.

## Concrete selected scope

[Exact 30-candidate manifest](./egis-dataset-v2-source-selection-20261203.json):

- **V2-SP-01…20:**20 exact, disjoint attack-technique scenarios/files from
  `splunk/attack_data@282ddc739c551822584515f10fc7849d1f736bba`,41,155,505 bytes,
  with upstream LFS SHA256/size and pointer Git blob fixed. Root Apache-2.0 and
  authored metadata are verified; original operator/run remains UNKNOWN.
- **V2-EV-1…8:**8 exact Windows EVTX files at
  `sbousseaden/EVTX-ATTACK-SAMPLES@4ceed2f4706daf601c212a8f91c113dd85349a2c`,
  557,056 bytes; commit/Git blob/size fixed, local SHA256 to be measured on acquisition.
  Root LICENSE.GPL and README agree GPL-3.0; per-file third-party ownership remains
  unverified. Proposed use is restricted local academic development, no raw or
  derived-data redistribution and no automatic cloud upload.
- **V2-OT-1…2: HOLD.** OTRF atomic host archives only, not reserved sources, at
  `d9d40ef123d2c87d5d3df28c96bcab4f0faccc87`. LICENSE says MIT while README footer
  says GPL-3.0. No payload download/use proposed until a source-specific rights
  disposition resolves that conflict. Neither AIT nor other reserved B data is included.

Scenario/catalog IDs and filenames do not establish original-run identity or an
accepted incident boundary. Above are source candidates, not30accepted incidents.
Existing PDS01_ALL stays one conservative train-only component; all new Splunk
Attack Range descendants provisionally merge with it. EVTX ancestry is unresolved
and remains a separate *provisional collection component*, not proven independent.
No validation/test component allocation or frozen split follows from this proposal.

## Why a specific decision is required

[D-028](../context/DECISION_LOG.md) authorizes an **exact12-scenario/16-object
allowlist**, and states: “Any change to the approved package or manifest requires
new owner review.” [D-020](./d020-solo-development-pilot-decision.md) retains an
actual source-specific rights/privacy/lineage/boundary decision. The existing
[train mutation implementation](../../src/egis_soc/governance/train_mutations.py)
permits only `synthetic_train_reviewed` inputs; it does not authorize weak labels
or controlled negative mutations on real public telemetry.

## Minimal prospective amendment (not applied to controlled documents)

**A — acquisition and private preparation only.** Prospectively allow the exact
20 SP and, if separately accepted,8EV files above to be fetched once, hash checked,
privately parsed, deduplicated and proposed for development scope. Use the existing
owner-protected private ancestor under
`D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1/dataset-v2-20261203-01/`,
with separate v2 namespace/manifests, exclusive creates, append-only access/operation
records, actual UTC, immutable raw bytes, retained license/notice/revision/URL and
SHA256/size. No old PDS manifest/authorization is extended or relabeled. Public
payload availability and per-file rights uncertainty are explicit owner review items.

**C — reconstructible public-data custody.** For only these re-downloadable exact
public files, require protected local storage/integrity/retrieval recipes and
metadata receipts, **not mandatory new physical backup media or a second raw
copy**. Classification: `RECONSTRUCTIBLE_PUBLIC_LOCAL_DEVELOPMENT`, never independent
custody/off-host recovery. Preserve all D-026/O5/AIT/private-source historical gates,
no-cloud/no-redistribution, and existing source-specific privacy/retention rules.
Proposed retention through2027-01-31 unless owner specifies another real date; no
deletion/extension is authorized by a missing response. No ACL/OS audit bypass.

**T — weak supervision for training only.** Permit separate v2 `RULE_DERIVED`
source-exact direct observations and explicitly bound field-refutation/missing-
evidence training cases, with exact label-generation proof, parent/source lineage,
review_status and retained uncertainty. Split/group at parent-source level before
derivatives; every child inherits the parent development/train role. Ambiguous
entity/time/outcome cases stay unlabeled pending actual human review. Human QA
sample must be genuinely reviewed before using the weak-label policy for a claimed
quality result. `AI_AUTHORED` remains distinct; no AI/rule label becomes HUMAN_REVIEWED
or independent gold. No mutation, balancing or weak labels in a primary held-out test.
Until approved, only source-grounded **unlabeled proposals** are prepared locally.

**Not authorized by A/C/T:** automatic incident admission, invented reviewer/time/
rights/custody records; independent lineage findings; final validation/test/split
amendments; AIT/B access; rewriting V5/Modern historical models; public redistribution
of logs/weights; cloud upload; live SIEM; shared Ollama restart; homelab/cloud deployment.
Training requires eligible train and genuinely separate human-reviewed development
validation manifests; no same-component random split for early stopping or selection.

## One response sufficient

Owner can approve **SP20 + C + T**, approve **SP20 + EV8 + C + T**, or HOLD; specify
exceptions if any. The choice is an actual prospective decision, not a request to
invent historical custody or independently reviewed gold. OTRF remains HOLD in
both approval choices. Source admission/critical facts/references remain actual
review work after acquisition/preview, not automatically approved by this decision.
