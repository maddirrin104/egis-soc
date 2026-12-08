# W5-08 synthetic end-to-end QA and development report

## Scope and method

The [offline QA runner](../src/egis_soc/summarization/qa.py) re-derives W3 retrieval from the fixed W1 synthetic incident and verifies the saved W5-01 generation, W5-02 claim extraction, W5-03 S1, W5-04 S2, W5-05 operational inventory/omission, W5-06 S3 and W5-07 final report archives in order. It checks the S2 and S3 readers obtain identical verified fork bytes. A failed stage is recorded as `FAIL`; descendants are `BLOCKED`, without treating missing output as success. Error messages are reduced to safe codes. This replay makes **no new generator or NLI call**; it checks the previously saved outputs and current code/model-cache binding.

The create-only [QA archive](../experiments/w5_08_synthetic_qa_v1/) contains `qa_report.json` and a manifest that binds the report, all seven parent manifests, QA code and CLI bytes. The manifest SHA-256 is `c91467e9f5bcd5c2829c04ddc536af02861a85826590113852b15990061352f6`. The exact generation configuration SHA-256 is `66b04d779dc87cfb6bed8519ea6c1974022f268d6687784f4f5cdc01d2055082`; backend binding SHA-256 is `9af63ac936783a5709eb315edfab7d2a45a54d4e37990d73cdcd47a02aa3c023`. The full configuration and per-stage hashes are in [qa_report.json](../experiments/w5_08_synthetic_qa_v1/qa_report.json). No historical W5 archive was overwritten.

## Observed fixed synthetic replay

| Stage | QA status | Saved diagnostic |
|---|---|---|
| Retrieval | PASS | One incident/tenant-scoped evidence hit; re-derived retrieval SHA-256 `7ca3c9d5a26f56cf307ebe4d88fe63f5fb966e779d37dbbcb620100713ced916`. |
| Generation | PASS | Fixed draft `W5D1-0edca0c444bc2f093b02`; saved response hash and model/config binding match. |
| Claims | PASS | One generated claim candidate with review reasons; no support label assigned by extraction. |
| S1 | PASS | One citation occurrence; citation validity and semantic support remain distinct. |
| S2 | PASS | One V3 prediction `insufficient`; S2 abstained and retained zero final claims. |
| Common fork | PASS | S2 and S3 readers return identical bytes, SHA-256 `d19105d2faff4a9022ba4867b693749569003a95d9746367b249e11e1ada2758`; S2 fork records `NOT_ACCESSED_S2` for the operational inventory. |
| Omission | PASS | One source-observed, unadjudicated `candidate_unmentioned`; CFR `NOT_SCORED`. |
| S3 | PASS | Zero reviewed repair rounds, zero additional V3 calls, zero final claims, two review items; stop `NO_REPAIR_PROPOSAL`. |
| Final report | PASS | Zero final claims, four warnings and separate analyst review status; no approval recorded. |

`PASS` means the saved synthetic stage and its current contract matched; it does **not** mean the claim was supported or the incident report was complete. The archive explicitly records five negative findings: `S2_INSUFFICIENT`, `S2_ABSTAINED_CLAIM`, `OPERATIONAL_CANDIDATE_UNMENTIONED_NOT_GOLD`, `S3_ZERO_REPAIR_ROUNDS` and `EMPTY_FINAL_REPORT`. There are no failed stages in this fixed replay. [Focused tests](../tests/test_w5_qa.py) separately corrupt a copied upstream generation response and a copied S3 report: the damaged stage fails, descendants block, the original S2 fork remains unchanged, and an unexpected exception does not leak its text into the QA record.

## Parent manifest identity

| Saved parent | Manifest SHA-256 |
|---|---|
| W5-01 generation | `a9a659218a27898f87d9ab2f873797e7d04aea8334008f8bb5632598ff713ba5` |
| W5-02 claims | `5607ec8a680c590118fa31cf4a9baab9985c4f3cd7b56baf3e7bd77461f095f8` |
| W5-03 S1 | `1b790738bad22bc34948c27b9817994920a238a43562b7deb0b5bf953f86145e` |
| W5-04 S2 | `52a4364ed38de5664cacaca26b28260f88af6392405e3216bd1bb7ab4cc42716` |
| W5-05 omission | `1036d2f8ebd4ed8435aa45f6eee0ba93fd18b803129e32abe85ca301a9d046a5` |
| W5-06 S3 | `fb36479567351024252f61beb9a4adbae502ab430609f3cf1db31755660c58dd` |
| W5-07 final report | `82c659f9ae92939a326dd2d3da32df0514d117b166a91e0813410f8f39523a68` |

## Reproduction and verification

With the configured `.venv` and the pinned local NLI cache present, run the create-only CLI only for a **new** target directory. The existing archive is checked without inference:

```powershell
$env:PYTHONPATH='src;scripts'
$env:PYTHONDONTWRITEBYTECODE='1'
& '.venv/Scripts/python.exe' scripts/w5_synthetic_qa.py --model 'qwen3.5:4b-q4_K_M' --digest 'd8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04' --check
```

Observed checks: W5-08 focused **4/4 PASS**, W5 **50/50 PASS**, W3 **39/39 PASS**, W4 **25/25 PASS**, full offline **488/488 PASS**; create and `--check` returned exit 0 with all nine QA stages `PASS`. These were run in the existing dirty worktree. The [W5-CP checkpoint task](./context/TASK_BOARD.md) still owns a separate clean-checkout reproducibility review.

## Research disposition

### W5-CP source-checkpoint addendum — 2026-11-14

The original W5-08 v1 archive above is preserved as the first saved run. W5-CP replaced the CLI's private W3/PDS-01 import path with a [public synthetic model-binding check](../scripts/w5_model_binding.py); therefore v1's CLI-code hash no longer matches current source. The separate create-only [W5-08 v2 archive](../experiments/w5_08_synthetic_qa_v2/) is the **current** offline check target, manifest SHA-256 `71fb57e0249665dc99fe525e7cb708a1f82b428aaa603ed98dba860d2011db68`. Its nine stage statuses, fork hash and five negative findings are unchanged. A fresh clean Git checkout of the [W5-CP source checkpoint](w5-cp-source-checkpoint-2026-11-14.md) verified v2 with exit 0; W5 50/50, W4 25/25, safe W3 18/18 and the checkout's full available offline suite 357/357 passed. This does not replace the original dirty-worktree 488/488 result or make excluded private W2/W3 tests runnable in the scoped checkpoint.

- **PASS (synthetic engineering):** incident/tenant scope, saved archive lineage, code/config hashes, same S2/S3 fork bytes, fail-closed QA propagation and negative-result reporting.
- **NOT RUN:** PDS-01 V0/V3, independent critical-fact or S/C/I gold, CFR/UCR/CSA, analyst-time measurement, held-out A/B/OOD and any confirmatory RQ2 evaluation. Valid citation IDs in S1/S2 do not establish factual support.
- **BLOCKED for real pilots:** [W2 acceptance](./datasets/w2-final-acceptance-2026-10-28.md) and [W2 completion attempt](./datasets/w2-completion-attempt-2026-10-31.md) retain zero accepted pilots and unresolved rights, scope, original-run lineage and human annotation gates. W5-09 remains blocked; the original M1 is 0/10 and M2 is NOT MET.
