# W2 development closeout and W3 handoff — 2026-10-31

## 1. Kết luận W2

**W2 development implementation: hoàn thành ở phạm vi kỹ thuật/provisional. W2 research-data acceptance và original M1: vẫn mở, 0/10.** [D-030](context/DECISION_LOG.md) và [D-031](context/DECISION_LOG.md) cho phép sử dụng riêng cohort provisional để phát triển W3; đây không phải phê duyệt nguồn, incident, REAL ID, gold hoặc test/OOD.

| Phạm vi | Trạng thái đã xác minh |
| --- | --- |
| Ingestion, normalization, source/provenance, audit | 12 file đã mua theo đúng allowlist, audit PDS-01 sequence 87 và nguồn byte SHA được pin; validator provisional PASS. Dữ liệu raw/audit giữ nguyên. |
| Provisional bundles | 10 scenario bundles, 162.320 events từ 231.408 source records; `UNKNOWN` tenant/run, một component `PDS01_ALL`, `train_designated_grouped`. |
| Annotation hỗ trợ development | 50 `AI_REVIEWED_DEV` pairs (46/1/3 S/C/I) và 20 candidate facts `NOT_GOLD`; owner source decisions 0/10, human labels 0/50, reviewed facts 0/20. |
| Giao diện review và QA | Local owner workflow, source/pair/fact queues, validator, source-first brief và synthetic tests có sẵn. Không có completed owner response/receipt. |
| D-028 accepted development pilot | 0/10; rights/notices/privacy, tenant/triage, reviewed boundary/membership và human decisions còn thiếu. |
| Original M1 | 0/10 complete original incidents; số original runs độc lập thực tế chưa biết. Không thay tiêu chí ≥10 của [kế hoạch 8 tuần](EGIS_SOC_Ke_hoach_8_tuan.md). |

## 2. Development checkpoint có thể kiểm tra lại

Protected manifest: `D:\ml-for-cs\egis-w2-backup\pds01\development-checkpoint-v1\manifest.json`, SHA-256 `0bb8d141d899a1f7618eebb6c9942838c321dcb511962e4f436c4fc8ee30f2e5`. [Checkpoint checker](../scripts/w2_pds01_development_checkpoint.py) rehash cả bốn output file cho mỗi trong mười group, xác nhận group digest, pinned provisional manifest, automated-review manifest, source-review package, source-audit head và code SHA. Nó ghi path, incident ID, source artifact SHA, lineage, version, 0 accepted pilots và các mục `forbidden_use`. **Đây là checkpoint development, không phải split freeze hoặc gold seal.**

Dataset root: `D:\ml-for-cs\egis-w2-backup\pds01\development-provisional-v1`; manifest SHA-256 `e6fc191d4984458fdd936d73b9b44554e9652486cbc4f63a47ecc3eac37e1d65`. Automated machine review: `D:\ml-for-cs\egis-w2-backup\pds01\review\automated-dev-v1`; manifest SHA-256 `e2cc4dff8e6c77ef8f69b408630da33ce781c324fd81e64fd89f0e7f093d0f23`. Hai package và raw audit không bị ghi đè. Workspace đang có nhiều file chưa commit; manifest pin SHA của code hiện tại, nên Git HEAD một mình không tái tạo được toàn bộ worktree. Bảo toàn worktree và private checkpoint cho session kế tiếp.

## 3. W3 readiness

| Hạng mục | Trạng thái kỹ thuật | Metric hợp lệ hiện tại |
| --- | --- | --- |
| Structured retrieval | [W3-01](../src/egis_soc/development_retrieval.py) DONE, scope/time/source/host filters trước ranking | Recall@k trên human supporting evidence: NOT RUN |
| BM25 | [W3-01](../src/egis_soc/development_retrieval.py) DONE, stable IDs và tie order, 6 synthetic tests PASS | Real pilot Recall@5/10/MRR: NOT RUN |
| V1 TF-IDF + Logistic Regression | [W3-02](../src/egis_soc/development_v1.py) DONE kỹ thuật, 3 labels, seed, provenance, local serialization; train-only smoke trên 15 weak pairs từ S01/S02/S12 PASS | Human-gold F1: NOT RUN; không tính F1 từ weak labels |
| V2 pretrained NLI | [W3-03](../src/egis_soc/development_v2.py) core kỹ thuật PASS: pinned [model](https://huggingface.co/cross-encoder/nli-distilroberta-base/tree/b14d131f9d32668a5e6a982729b57ff6ed5dfcbd), revision `b14d131f9d32668a5e6a982729b57ff6ed5dfcbd`, Apache-2.0 metadata, `contradiction/entailment/neutral` mapping, local smoke PASS; batch/repeated-run QA còn mở | Human-gold F1: NOT RUN; one weak pair prediction is diagnostic only |
| Retrieval/F1 development harness | [W3-04 harness](../src/egis_soc/development_benchmark.py) computes synthetic known-answer Recall@5/10, MRR and three-class F1 with denominators; weak labels fail closed | Only synthetic harness self-check; no accepted real pilot metric |
| Experiment logging | Create-only [W3 smoke](../scripts/w3_development_smoke.py) logs code/dependency/model hashes, seed, label provenance and explicit NOT_RUN flags. Protected manifest SHA-256 `f1f64c4d99b4c661a79d2e7a635e5edd0c6b2ff7b702c48e03ae1b2b4b3b0c76` | Logging ready for synthetic/dev diagnostics; real run protocol and independent gold pending |

Direct W3 dependencies are pinned in [requirements-w3.txt](../requirements-w3.txt): scikit-learn 1.9.1, PyTorch 2.15.0, Transformers 5.22.1. The local technical smoke observed NumPy 2.5.4 and SciPy 1.18.1; its private log hashes seven local NLI model files. No private evidence text was sent to remote inference or written in the smoke output. The model card maps labels 0/1/2 to contradiction/entailment/neutral; this mapping must remain identical when V3 is compared with V2.

## 4. Thứ tự W3 và giới hạn

1. Recheck the development checkpoint and protected manifest pins; use only [W3-00 adapter](../src/egis_soc/development_data.py) for PDS-01 and explicit synthetic fixtures.
2. Hoàn tất W3-03 batch/repeated-run QA với đúng revision và evidence mapping; giữ ba nhãn cố định. Tiếp tục W3-04 với per-case logging, fixture manifest và error analysis trên synthetic known-answer.
3. Khi owner có annotation hợp lệ, tạo run development riêng với supporting evidence và mẫu số được ghim. Trước thời điểm đó, real Recall@k và F1 là `NOT_RUN`; không dùng 50 AI labels làm metric truth.
4. Giữ V3/V2 cùng checkpoint/evidence/threshold và giữ test/OOD/B niêm phong. Technical smoke không cấp quyền nghiệm thu nguồn.

## 5. Prompt cho session Codex W3 tiếp theo

> Tiếp tục EGIS-SOC W3 dưới D-031. Đọc AGENTS.md, docs/context/INDEX.md, PROJECT_BRIEF.md, CURRENT_STATE.md, HANDOFF.md, TASK_BOARD.md và docs/w2-w3-transition-2026-10-31.md; xác minh `git status --short`, HEAD và hai private manifest SHA. W3-00/01 và V1 technical development đã có; V2 local inference và synthetic metric harness đã PASS ở mức core. Bắt đầu task hẹp W3-03 batch/repeated-run QA, sau đó W3-04 per-case experiment logging, synthetic error-analysis và negative tests. Dùng 10 PDS-01 bundles chỉ ở `PDS01_ALL` train-designated development, 50 AI labels/20 facts chỉ là `NOT_GOLD`. Không điều tra lại năm nhóm W2 blocker nếu không có chứng cứ owner mới. Không dùng test/OOD/B, không xuất real Recall@k/F1 hoặc đánh dấu M1 DONE khi chưa có nguồn và human gold hợp lệ. Chạy focused tests, validators, sau đó cập nhật context/handoff với kết quả thực.

## 6. Validation

- [Provisional validator](../scripts/w2_pds01_validate_provisional.py) `--check`: PASS, audit sequence 87, 10/162.320/50/20.
- [Automated-review validator](../scripts/w2_pds01_automated_review.py) `--check`: PASS, 46/1/3 and 0 accepted pilots.
- [Checkpoint](../scripts/w2_pds01_development_checkpoint.py) and [W3 smoke](../scripts/w3_development_smoke.py) `--check`: PASS_DEV_ONLY.
- Focused W3 tests **28/28 PASS**; full offline unittest **402/402 PASS**. Không chạy scoring real pilot hoặc post-review acceptance.
