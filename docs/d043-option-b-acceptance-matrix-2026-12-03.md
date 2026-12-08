# D-043 Option B — acceptance matrix

Resumed 2026-12-03 after the prior completion session errored. **B was already approved**, not approved by this agent: the owner's explicit decision is in [the preceding session](agent-host-session://ahp-session/ab94b245-5a6e-48a8-96c3-bc213ea5fee6), turn 2. The proposal SHA-256 matches `7e0552128979feb9380203b97c5b08b565058022351eb1830c3c0adee14ca3bb`; the [approved addendum](d043-exploratory-academic-scope-amendment-v1-2026-12-03.md) matches `e5a8472a0b7348750eaff8e16e068d298c882188a0a39b0d04607d676effea6c`. No repeat scope approval is requested.

| Deliverable | Verified disposition | Evidence / exact remaining action |
|---|---|---|
| Controlled scope | APPLIED in prior session; preserved | [Protocol §14](research-protocol.md#14-exploratory-academic-completion-addendum--d-043-option-b), [D-043 decision](context/DECISION_LOG.md); original obligations retained |
| Dataset | COMPLETE as development inventory, not independent incidents/gold | [Dataset card](datasets/d043-pds01-development-dataset-2026-12-03.md): ten scenarios, 50 original pairs, 20 reviewed facts, one conservative component; original M1 0/10 |
| Frozen implementation | PASS | 158 D-041 engineering pins checked; no candidate/prompt/rule/threshold tuning |
| RQ1 descriptive analysis | COMPLETE, NEGATIVE | [All50 aggregate](../experiments/accelerated_research_20261202/rq1-summary.json); V3 .037736 vs V2 .281305 Macro-F1; original text/labels/population unchanged |
| RQ2 execution and accounting | COMPLETE as descriptive execution, not efficacy | [Ten-run aggregate](../experiments/accelerated_research_20261202/rq2-summary.json); 30 S2 retained, 20 repairs, 50 final claims; failed S01 attempt retained, retry identified; forks/archives checked |
| CFR/UCR/CSA | NA, NOT MEASURED on owner semantics | 0 new owner judgments; [50-claim/38-coverage-row packet](datasets/d043-owner-semantic-review-packet-2026-12-03.md), executable [checker](../scripts/d043_review_metrics.py). Optional review adds descriptive metrics; not required to finish B with explicit NA |
| Figures, negative findings, error/limitations discussion | COMPLETE within B | [Academic report](d043-final-exploratory-academic-report-2026-12-03.md), two hash-checked [figures](figures/d043-20261203/manifest.json); no independent effectiveness claim |
| Actual-model demo and resource record | EXISTING RUNS VERIFIED, not rerun | S05 development archive/view and S08 profile archive checks PASS; [measurement boundary](d043-actual-resource-profile-2026-12-03.md) excludes Ollama memory; [reproduction](d043-final-demo-and-reproduction-2026-12-03.md) |
| Reproducibility / code checks | See current execution receipt | [Resume checkpoint](execution-checkpoint-2026-12-03-critical-path-resume.md) records exact observed exits; public repository alone lacks private telemetry |
| Owner acceptance of academic handoff | PENDING OWNER REVIEW | Review this matrix and the report; institutional degree acceptance is not established by project-owner scope approval |
| External source / Environment B / RQ3 | NOT RUN / DEFERRED | No qualified B or independent gold; AIT optional, not B's minimum prerequisite |
| Original M1–M4 / final W7 | INCOMPLETE / DEFERRED | [Locked-input and future-run contract](execution-checkpoint-2026-12-03-critical-path.md#required-input-contract-before-an-authenticated-final-runner-is-implemented); no sealed runner or final evaluation claimed |
| Public release / live SIEM / merge | NOT AUTHORIZED / NOT EXECUTED | Separate owner authorization and privacy/release review remain necessary |

**Conclusion:** B's bounded descriptive package is available for owner acceptance with negative RQ1, RQ2 execution counts and explicit NA semantic metrics. It does not establish hybrid superiority, omission efficacy, UCR non-inferiority, independent OOD/generalization or original three-RQ completion. No favorable result is an acceptance requirement.
