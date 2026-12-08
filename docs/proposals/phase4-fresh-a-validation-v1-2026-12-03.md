# Phase 4 fresh A population and matched benchmark — amendment proposal v1

## Current acquisition decision — owner-action session, 2026-12-03

This updates the practical status of the SAME proposal, not a second source
proposal or an approved methodological amendment.

| Requested point | Concrete answer / observed status |
|---|---|
| Source | New original, already-triaged Windows Sysmon incident bundles from an owner-operated isolated lab; Attack Range is a collection tool, not a ready-made independent dataset |
| Why suitable for A | Windows process/entity/time evidence resembles the intended A task while allowing prospective original-byte, membership and run provenance capture |
| Independence from PDS01_ALL | NOT ESTABLISHED. New run IDs alone are insufficient; audit concrete scenario/template/image/collection ancestry against all exposed PDS cohorts |
| Original lineage | Must retain original incident/run UUID, operator, capture UTC, template+lab image/config commit/digests, sensor/schema/timezone, exact source bytes and collection identity; current fresh manifest absent |
| Feasible units | 0 verified now; propose 2 pilot bundles for feasibility only. They may remain 1 connected unit. Do not promise15 independent units from local storage/RAM |
| License/custody | Attack Range code is Apache-2.0; Windows/Splunk/scenario tools have separate terms and telemetry rights/privacy need source-specific review. Keep raw local and private, outside Git, with approved access/backup/retention |
| Annotation work | For 2 pilots, annotate EVERY actual draft claim with S/C/I, reason and spans; record real time/item to estimate workload. Independent test annotation requires separately assigned blinded reviewers/adjudication, not owner+AI alone; no invented claims/hour estimate |
| Acquisition steps | Owner identifies an existing isolated Windows lab and approves bounded preparation; freeze lab/template provenance; separately authorize exact scenarios/collection if needed; capture immutable raw bytes and triage boundaries; source-first rights/lineage review; then assign whole lineage components to approved partitions |
| Required approvals | Lab/source/custody scope and any scenario/cloud-spend/collection authorization; later source admission/independence, annotation, split/method/calibration and custodian release. No live-SIEM, cloud spend or attack execution authorized here |

Read-only checks found31.16GiB RAM and a hypervisor-present flag, but no
Get-VM/Hyper-V module, Vagrant/Terraform or VirtualBox/VMware at the checked
command/default paths. This does NOT prove no other lab exists. Named local
coursework folders were not treated as incident telemetry or source admission;
no payloads or sample code in them were opened/executed.

Official [Attack Range README](https://github.com/splunk/attack_range) currently
describes v5 cloud environments on AWS/Azure/GCP via Terraform/Ansible; the Docker
application is not proof that the vulnerable lab itself is local. Its
[code license](https://github.com/splunk/attack_range/blob/develop/LICENSE) is
Apache-2.0, not blanket permission for OS/Splunk/scenario assets or redistribution
of resulting telemetry. No deployment, clone, credentials access or spend occurred.

**Concrete decision requested:** `A0: approve preparation of2pilot bundles on
<actual existing isolated lab>; raw/provenance outside Git; no cloud spend,
live SIEM or attack-script execution; no admission or independent-holdout claim`.
Name the actual lab/path and operator, or say no lab is available. If a new lab
or cloud is needed, identify its real resource plan before any deployment.

Keep uses distinct: PDS01_ALL is exposed development; new pilots are development
feasibility only unless prospectively assigned otherwise. Calibration-fit/check
need approved human references and lineage-disjoint populations. Final held-out A
needs untouched independent run/template components, sealed annotations and
custodian release. B is never a development/calibration source. Do not split
claims randomly across these roles or change the original V3/V2 primary here.

**PROPOSED, not approved or an active protocol edit.** Complements D-050;
does not replace original RQ1 V3/V2, RQ2 S3/S2, hypotheses, endpoints, thresholds,
statistical requirements or final-test authorization. No source was collected.

## Concrete A source proposal

Collect new, owner-operated **Splunk Attack Range / Windows Sysmon** triaged
incident bundles in an isolated lab, outside Git and outside the reserved AIT B
path. Owner must first name the lab/operator, custody account/non-cloud backup,
rights/privacy basis, exact acquisition scope and safe scenario authorization.
No live SIEM or attack execution is authorized by this proposal.

Retain original run UUID, lab image/config and scenario/template commit digests,
operator/capture UTC, sensor/schema/timezone, exact event bytes and raw SHA256,
incident/tenant boundaries and evidence membership. Require genuinely new
original runs AND independently audited template ancestry against PDS01_ALL and
all previously exposed cohorts; rerunning the same concrete template or merely
changing IDs does not supply an independent component. Independently review
overlap against A development and reserved B provenance before final release.
If shared ancestry connects all runs, count ONE cluster and downgrade inference.
If new template ancestry cannot be established, seek a separately reviewed A
source proposal; do not relabel these runs independent.

**Actual available fresh independent A units: 0 verified.** This is an acquisition
proposal, not source admission. Keep PDS01_ALL as one exposed development unit.
AIT is evaluation-only and cannot supply calibration/development examples.

## Population construction and size

Start from the approved source plan's aspirational 15 A-test and 15 B-test
incident bundles, but budget by audited independent lineage components, not
claim count: 15 incidents from one template still supply one unit. Obtain a
prospective feasibility/power assessment and annotation-time pilot on separately
designated A development data before choosing final numbers. Preserve approved
cluster/Monte Carlo/CI gates; the proposed 10-unit check is not sufficient proof
of statistical adequacy. No forced class balance or synthetic negatives.

Within each admitted bundle, freeze an **arm-independent LLM draft** and claim
atomization before verifier predictions. Generator ID/revision/prompt/seed,
draft hash, original claim span and construction/exposure provenance belong in
the pair manifest. Retain every eligible claim. Source-derived diagnostic claims
use a separate manifest, never the primary denominator. Do not select from V5
errors or score outputs. Final A evaluation and calibration-fit/check populations
must be disjoint by audited run/template/lineage, not randomly split claim rows.

## Blind packet contract for the eventual real population

Each pair must contain pair/incident/tenant IDs; immutable original claim/span;
fixed ordered evidence membership and full authorized record fields; raw/source
hashes and identity/time semantics; lineage/exposure/source-rights provenance;
blank S/C/I, reviewer, actual UTC, reason and decisive evidence-span fields.
Reviewers see no reference proposals, arm predictions, scores or error-selected
examples. Independently double-review/adjudicate the required portion under the
existing guidelines. Independently annotated critical facts remain separate from
generated claims if RQ2 resumes. No packet or human label is fabricated here.

## Prespecified three-arm fairness checks

Primary proposed comparison: rule-only, frozen ModernBERT semantic-only, frozen
V5-SEH. The semantic-only and hybrid component share the exact revision,
compact premise, full hypothesis, 2048 cap, score policy and thresholds.
All three receive the same incident/tenant-scoped record set; audit additional
rule-visible IDs, source refs, raw digests and metadata explicitly.

Keep a full-denominator frozen capability table, and separately report
structured binding, pointer-free semantics, multi-evidence, temporal/entity,
explicit contradiction and insufficient-evidence strata. These are overlapping
source-reviewed strata, not labels inferred from predictions. Before inference,
review decisive fields/spans against the actual per-arm premise and tokenizer
retention. Pointer-free alone does not establish information equality. Do not
exclude unfavorable visibility failures; retain their full-denominator results
and report the limitation. A new binding-visible serializer requires a separately
named treatment/amendment; do not modify frozen V5.

## Calibration and remaining release

No approved calibration-fit/check population is available. Confidence metrics
(ECE/Brier/reliability/risk-coverage/selective risk) remain NOT RUN, not scores
computed from AI references. Semantic probabilities, deterministic proof status
and hybrid confidence are distinct; mandatory review is not abstention.
Automatic admission remains disabled. CI Monte Carlo calibration is a separate
locked study under the existing protocol, not temperature fitting.

Only after source admission, independent A/B qualification, leakage audit,
independent annotation, approved manifests/method amendment and calibration/
custodian release may the protected adapter perform real A/B evaluation.
Owner-reviewed Blind10 remains development assessment and is not independent gold.
