# Engineering delivery checkpoint — 2026-12-02

Git branch `main`, HEAD `0228669522df4eb2197a1bd982f9fa5e519d7986`. Không stage, commit, stash, reset, merge hoặc push. Yêu cầu hiện tại là chuẩn bị checkpoint; dirty tree có nhiều implementation, docs và controlled changes từ trước, nên không tự gom vào một commit. Bản chụp pre-session status/diff/context được giữ trong ignored scratch. Original baselines, protected dataset và historical archives không sửa.

## Nội dung có thể đưa vào checkpoint nội bộ sau review diff

- [Comparison replay](../scripts/final_engineering_compare.py): dùng exact saved logits, không model inference mới/tuning.
- [Local source review/export](../scripts/final_claim_review.py), [tests](../tests/test_final_claim_review.py): source assessment độc lập với verifier prediction; private output nằm ngoài repo.
- [Release checker](../scripts/check_engineering_release.py), [configuration](../configs/engineering-release-2026-12-02.json): 158 source/config/dependency pins; không phải research lock.
- [Final report](engineering-mvp-final-report-2026-12-02.md), [demo](engineering-mvp-demo-2026-12-02.md), [quality assessment](final-claim-quality-review-2026-12-02.md), tài liệu này và scoped context closeout.
- [Comparison artifact](../experiments/final_engineering_comparison_20261202_02/), [synthetic review](../experiments/final_review_outcome_20261202/), [validation receipts](../experiments/final_engineering_validation_20261202/): authored/synthetic hoặc aggregate engineering metadata; không có raw PDS-01 claims/evidence.

Các dependency source cũ trong release manifest vẫn chưa được commit đầy đủ tại HEAD. Chỉ commit các file mới ở trên không tạo thành standalone runnable Git checkout. Cần review/stage prerequisite development source theo manifest trong checkpoint riêng, cùng các source moves/compatibility wrappers sẵn có. Không sửa hoặc bỏ qua controlled protocol changes cũ để làm tree trông sạch.

## Loại trừ

- Không stage private dataset, prompts, generated PDS-01 reports, review HTML/assessments, raw telemetry, credentials, token, model weights, backups hoặc custody/audit objects ngoài repo.
- Không tự duyệt [research protocol](research-protocol.md), [annotation guidelines](annotation-guidelines.md), [split policy](split-freeze-policy.md), split manifests hoặc protocol amendments. Những thay đổi controlled đã tồn tại cần review theo quyết định lịch sử của chúng.
- Ba binary files của inventory (`plan.pdf` và hai historical figure PNGs) không được text-scanned; không đưa vào gói delivery mới. Public redistribution/D-039 chưa được phê duyệt.

## Kiểm tra secrets, dữ liệu và reproducibility

[Inventory trước final docs/context](../experiments/final_engineering_validation_20261202/checkpoint-inventory.json) ghi hashes, sizes và phân loại 726 files; 723 UTF-8 text files đã scan private-key headers, GitHub/Hugging Face/AWS tokens và literal bearer tokens: **0 pattern findings**. Đây là heuristic scan, không chứng nhận mọi dữ liệu không nhạy cảm; các nhóm private/controlled vẫn bị loại trừ. Inventory snapshot có thời điểm riêng, không phải manifest cuối toàn tree.

Full suite 603/603 PASS, native exit 0. Release 158 pins và 11 archive checks PASS. `git diff --check` PASS, context checker `Context: OK`; PDS-01 custody Verify PASS (`roots=5`, local same-host backup), không suy ra offsite backup hoặc independent custody.

Checkpoint nội bộ tập trung nằm tại `D:/ml-for-cs/egis-engineering-mvp-delivery-20261202`. Đây là source/artifact snapshot để chạy synthetic development demo/checks; không bao gồm private PDS-01, models, toàn bộ historical repository hay full regression fixtures. Full regression command áp dụng cho working checkout gốc. Không phải public release hoặc Git commit. Manifest SHA-256 trong gói và validation receipt cho phép kiểm tra exact file set và bytes; khi chuyển máy phải cài dependencies/model cache riêng.

Đề xuất commit message sau khi review prerequisite và staged diff: `chore: consolidate engineering MVP delivery and source review`. Chuỗi kiểm tra trước owner commit:

```powershell
git status --short
git diff --check
git diff --cached --name-only
git diff --cached --check
.venv/Scripts/python.exe -B scripts/check_engineering_release.py
```

Không dùng `git add .`. Không cần owner phê duyệt lại để xem demo hoặc chạy local development đã được cho phép. Operational use, live SIEM scope, protected research changes và public release vẫn theo approval riêng.
