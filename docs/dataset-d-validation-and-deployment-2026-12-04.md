# Dataset D — validation roles and SOC Homelab readiness

This is the execution-stage assessment of existing plans and source code, not a
new admission proposal or a controlled protocol amendment. Frozen V5-SEH remains
the operational baseline; no weak-diagnostic ranking authorizes promotion.

## Evaluation roles (fixed before D inference)

| Role | Actual population / status | Allowed conclusion |
|---|---|---|
| Training quality | Dataset D v02: 1,108 rule-derived pairs; automated identity/field/serialization/proof checks | Mechanical consistency, NOT human semantic certification |
| Training exposure | 540 source/family/class-stratified D rows, original initialization, C-matched sample/class/step schedule | Exploratory effect of changed data mix at fixed example/update budget |
| Development diagnostics | Existing exposed150, historical original/Pilot/C predictions reused; only D inference added | Same-lineage weak comparisons; NOT validation, calibration or model selection |
| Priority12 QA | Original blind packet immutable; separate machine preliminary checks; actual new human judgments0 | Training method QA only; never full-dataset certification |
| Operational48 | Existing sealed packet, ten source sections and48 original claims; actual references absent | Once reviewed: source-first development assessment; NOT independent final acceptance |
| Development model selection | No suitable authorized lineage-isolated human-reviewed population available | No hparam search, early stopping or checkpoint selection |
| Calibration | No eligible fit/check populations or references | NA; no fitted thresholds, calibrated confidence or automatic acceptance |
| Operational acceptance | Fresh authorized human-reviewed operational population not yet supplied | Gates NOT ESTABLISHED; weak diagnostics cannot PASS them |
| Independent scientific A/B | Original gold, independent lineage/splits/locks/custodian gates not complete | Original confirmatory RQ1–RQ3 NOT COMPLETE; reserved B untouched |

All26 newly admitted sources are development/train-only. They cannot be silently
reallocated to validation/test. Original run identity remains UNKNOWN. Conservative
lineage inheritance is fixed before derivative generation; claim-level random
splits cannot establish independent validation. Unused D rows remain train-only.

The existing [fresh A plan](proposals/phase4-fresh-a-validation-v1-2026-12-03.md)
already specifies the route for a genuinely new population: actual authorized
source/operator/custody/rights, scoped already-triaged bundles, immutable capture
and template/image/run provenance, ancestry/overlap audit, prospective whole-lineage
role assignment, frozen arm-independent drafts/atomic units, blind human references
and required double-annotation/adjudication, then candidate freeze and sealed
evaluation. No such new population has been acquired or approved by the current
development-source grant. This document does not request that old proposal again.

## Matched comparison and limitations

- Original, Pilot, C and D receive identical compact premise/hypothesis token IDs
  on each retained diagnostic unit. Native2048, premise first, full hypotheses,
  no truncation, original mappings. Failures remain in the denominator.
- Rule-only, original NLI, frozenV5, Pilot, C, D and each model+Temporal Witness
  are reported separately. Existing redundant original/Pilot/C forward passes
  are not rerun. Missing Pilot+Temporal can be composed from its sealed semantic
  verdict without another model call.
- Structured opaque bindings receive additional rule-visible source identifiers;
  report them as capability, not equal-information semantic superiority. Separate
  pointer-free, single-/multi-evidence, temporal and referenceC/I strata.
- Temporal Witness and weak reference construction share source-order logic.
  Agreement on these finite frames is circular mechanical consistency, not
  independent semantic accuracy. No thresholds/references/denominators are fitted.
- D budget matches C's540 samples,68 updates,216S/171C/153I, LR1e-5, seed31,
  accumulation8 and original initialization. It does not match token exposure,
  per-sample semantics or source mix. Thus this is NOT an isolated causal estimate
  of adding more unique training examples. A full1108-row epoch is NOT claimed.
- Finite language frames remain a weak-supervision limitation; raw log diversity
  is not independent incident or natural-language diversity. Unsupported security
  outcomes remain held for semantic adjudication, not automatically trained asI.

## Quality gates

Use the unchanged [operational protocol](operational-quality-protocol-v1-2026-12-03.md):
minimum F1.80/SP.95/SR.80/Crecall.80/Irecall.80/FSR.05/FCR.10;
preferred F1.85/SP.98/SR.90/FSR.02/FCR.05. Citation validity1.00, cross-scope
violations0 and critical false-support observations0 remain required. All qualified
accuracy gates are NA until suitable actual human references exist. Pairwise Wilson
intervals on exposed weak cases are descriptive within-lineage only.

For summarization, CFR>=.85/UCR<=.05/CSA>=.95/omission<=.15 and no newly introduced
critical unsupported claims require independently source-first facts and actual
claim/citation/coverage judgments. Do not use the250 operational candidate facts as
evaluation gold. Existing S2/S3 outputs/forks are preserved; no regeneration merely
to fill missing references. Operational48 alone does not provide reviewed coverage
and predecessor equivalence for every S2/S3 added atom. Those judgments must exist
before computing introduced-unsupported and repair-effectiveness metrics. Otherwise
the corresponding metrics stay NA, never inferred from source-exact matching alone.

## Exact existing local runtime commands (not executed by this document)

Source checked against [API](../api/operational_v1.py),
[dashboard](../dashboard/operational_v1.py),
[runtime](../src/egis_soc/operational_runtime.py) and
[Splunk transport](../src/egis_soc/w8_splunk.py). No new UI/API or deployment was added.

```powershell
Set-Location 'D:/ml-for-cs/project.worktrees/egis-soc-phase-4-v5-validation-and-ood'
$egisPython = 'D:/ml-for-cs/project/.venv/Scripts/python.exe'
$env:PYTHONPATH = 'src;scripts;.'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
& $egisPython scripts/phase4_candidate_lock.py --verify experiments/phase4_v5_candidate_lock_20261203.json
& $egisPython scripts/check_engineering_release.py
& $egisPython -m api.operational_v1 --config configs/operational-runtime-v3.json --verifier v5-seh --port 8771
```

In a second terminal, apply the same interpreter/PYTHONPATH settings:

```powershell
$env:EGIS_OPERATIONAL_API_URL = 'http://127.0.0.1:8771'
& $egisPython -m streamlit run dashboard/operational_v1.py --server.address 127.0.0.1 --server.port 8503 --server.headless true --browser.gatherUsageStats false
```

Existing rollback is explicit `--verifier historical-v3`; this does not change
frozenV5 or select a new trained model. No D serving adapter is added because no
candidate promotion has passed. Do not restart Ollama or run a serve command under
the present instruction. Dependency/model availability must be checked, not
substituted with mocks/downloads. Existing offline E2E results are historical;
no repeated actual-generation run is claimed for this dataset task.

## Live Splunk E2E checklist — NOT RUN, server reported off

1. Owner supplies actual already-triaged incident/alert, tenant, host, UTC boundary,
   index/sourcetype allowlist, rights/privacy/retention and read-only authorization.
2. Only after the server is on and live testing is authorized: validate trusted
   TLS CA, least-privilege token/effective capabilities and permitted telemetry.
   Keep credentials out of CLI literals, repository and report. No firewall change.
3. Existing bounded export transport supports XmlWinEventLog EventCode4624/4625/1
   only. It is not general Sysmon/network collection or an operational ingestion API.
4. Canonicalize/authenticate actual export provenance, immutable raw bytes, source
   membership and incident/tenant identity before retrieval/model input. Returned
   search rows are not automatically admitted evidence.
5. Run source-scoped retrieval -> generation -> atomization -> verification ->
   omission -> bounded repair/reverification -> mandatory analyst review; retain
   all errors and actual latencies. Do not claim live quality from an offline smoke.
6. Measure deployed API+UI+model processes together over the protocol's predeclared
   >=20-run workload and cold/warm strata. Single training-worker RAM is not
   combined application RAM; p50/p95 and the12GiB gate remain separately unverified.
7. Quality acceptance precedes controlled live use. No autonomous remediation or
   automatic report acceptance. No network/Splunk troubleshooting occurred here.

## Scientific completion crosswalk

| Research obligation | Existing execution | Remaining original confirmatory requirements |
|---|---|---|
| RQ1 | Frozen development comparisons and separate SFT diagnostics | Independent human primary draft-derived pairs, same NLI/evidence V3vsV2, pre-test method/threshold locks, cluster-valid paired analysis and approved safety hierarchy |
| RQ2 | Existing matched development S2/S3 archives and repair execution | Independent source-first evaluation gold, actual atom/citation/coverage/predecessor judgments, CFR/UCR/CSA/introduced counts, approved pooled-UCR non-inferiority and cluster uncertainty |
| RQ3 | OOD tooling and metadata preparation | Separately authorized independent A/B, B qualification/custody/release, sealed labels, matched adapter, actual frozen inference and absolute/relative robustness analysis; reservedAIT-B remains untouched |
| Requested “RQ4” | Source plan contains auxiliary E4 analyst-review/efficiency, not a fourth approved primary research question | Actual approved study participants/design/measurements or explicitly labeled review-effort proxies; never claim measured analyst time saving from proxies |
| Statistical/reproduction | Existing engineering locks and historical scripts | Required independent units, double annotation/agreement/adjudication, pre-test W7 locks, approved cluster bootstrap and fixed-budget Monte Carlo validity/power checks on actual eligible populations |

D-038/D-043 academic/exploratory deliverables do not complete original research
or production deployment. The current source admission and training grant does
not amend the research protocol, release reserved B or establish scientific gold.
