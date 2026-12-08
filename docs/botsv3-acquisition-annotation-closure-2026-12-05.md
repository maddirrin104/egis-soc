# BOTSv3 acquisition và annotation closure — 05/12/2026

> **Historical pre-approval snapshot.** Retention/privacy đã được owner xác nhận và
> payload đã acquire thành công sau báo cáo này. Xem [actual acquisition và targeted
> qualification](botsv3-acquired-targeted-qualification-2026-12-05.md) cho SHA-256,
> inventory, privacy screening, export staging và các blockers hiện tại; các trạng
> thái “chưa GET / chờ policy” bên dưới không còn là trạng thái mới nhất.

## Kết quả thực tế, không phải acceptance

Làm trực tiếp trên worktree Phase4 được owner chỉ định; branch
`agents/egis-soc-phase-4-v5-validation-and-ood`, HEAD `0228669`.
Preflight: 561 đường dẫn dirty/untracked, 1.170 file hiện có đã hash trước thay đổi.
Không mở V7, training, model-development hoặc lặp lại historical engineering runs.

| Hạng mục | Kết quả xác minh trong phiên |
|---|---|
| Acquisition | **Chưa GET payload**. Owner đã cấp conditional acquisition theo proposal; còn thiếu retention/privacy disposition bắt buộc của chính proposal. Câu hỏi xác nhận đã gửi; chưa nhận câu trả lời. |
| Exact publisher/version | `splunk/botsv3`, Boss of the SOC version 3, pre-indexed Splunk; documentation revision `5f556f8b4c4ce0bd7498e642fdb52801e89bee0f`. |
| Exact payload | Chỉ `https://botsdataset.s3.amazonaws.com/botsv3/botsv3_data_set.tgz`; HEAD mới vẫn 335.251.397 bytes, Last-Modified `2020-06-01T19:42:59Z`, ETag `449754311eb35ba52ea57e8b41327632-20`. |
| Publisher checksum | MD5 `d7ccca99a01cff070dff3c139cdc10eb`; multipart ETag không phải MD5. Payload SHA-256 **chưa có**, không bịa hash. |
| License | CC0-1.0 từ exact publisher revision; không warranty/clearance về quyền bên thứ ba hay privacy. |
| Qualified incidents / independent components | **0 / 0**. Chưa có payload, event export, reviewed boundaries hoặc original-run proof. |
| Human import | **0** genuine decisions; 64 actual human label/reviewer/time fields vẫn null. First12 và S12-01 unresolved, không giả lập owner judgments. |
| Fresh population | **0** incidents, **0** drafts, **0** natural atomic claims, **0** source-first human critical facts; chưa đủ source gate để tạo population. |
| Fresh evaluation | **NOT RUN**; Macro-F1/per-class/SP/SR/FSR/FCR/rule applicability/review burden/latency/RAM, matched S2/S3 CFR/UCR/CSA đều **NA** cho fresh population. |
| Final selection / acceptance | **NOT SELECTED / NOT READY**. Formal RQ1–RQ3 vẫn NA. |

## A. Authority, custody và đường acquisition đã chuẩn bị

Owner's current task là source-specific conditional grant cho existing
[proposal](replacement-source-proposal-2026-12-05.md), không phải source admission,
human annotation hoặc authority cài software cũ/live SIEM. Proposal ghi rõ:
“Owner phải xác định retention/deletion date và người chịu trách nhiệm privacy.”

Đã hỏi owner xác nhận kho private hiện có, không chia sẻ raw, owner chịu trách
nhiệm privacy và review retention ngày 2027-01-31, không tự xóa; chưa coi im lặng
là approval. Payload GET chưa bắt đầu nên budget payload đã tiêu **0 bytes**.
Metadata allowance riêng chỉ dùng README/LICENSE và HEAD; không acquire nguồn khác.

Private output:
`D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1/botsv3-acquisition-20261205-01`.
ACL thực tế chỉ có `TUY-EM\tongtai`, SYSTEM và Administrators, đều FullControl;
không có Everyone/Users grant. Không raw trong repository, upload, redistribute,
AV bypass, Windows-APT restore hoặc AIT-B unseal.

[Script narrowly scoped](../scripts/botsv3_qualify.py) chỉ hỗ trợ:

1. `acquire`: exact URL, HEAD/GET identity check, không redirect; charge toàn bộ
   335.251.397 bytes trước **một** GET, không retry/resume nếu lỗi; create-only files.
   Expected MD5 và length cố định, SHA-256 tính mới sau transfer. Size/checksum thay
   đổi giữ quarantine, không cập nhật expected identity để cho qua.
2. `inventory`: hash lại payload trước đọc; scan TAR/gzip offline với cap expanded
   8 GiB, 100.000 members, reject traversal/absolute/Windows ADS/reserved paths,
   casefold duplicates, links/devices/FIFO/sparse. Chỉ copy tối đa 32 MiB config/meta
   dạng text vào tên numeric dưới private child; không general untar, không execute,
   không copy vào Splunk. CRC/truncation và selected-byte hashes phải PASS.
3. `check`: verify payload và selected metadata, không admission hoặc inference.

Nếu inventory gặp scope/security bất thường thì dừng đúng phần bị ảnh hưởng;
không bypass controls. Splunk Enterprise/add-on installation, licensed software và
disposable offline loader do owner vận hành vẫn **không nằm trong payload grant**.

## B. Telemetry, scenarios, boundaries và original lineage

Exact pinned README và LICENSE được đọc bằng connected GitHub tool, lưu byte-exact
private và kiểm tra Git blob SHA-1 (object identity) cùng SHA-256 mới:

| Metadata | Git blob | SHA-256 |
|---|---|---|
| README, 7.743 bytes | `ab131110a52d0329af3c98c9dfea254050abed21` | `216791b9dea617fcb98d2755940966d497c3ee0256bc4af6934278179b37abac` |
| LICENSE, 6.555 bytes | `670154e3538863b2d9891fd5483160fbdfc89164` | `36ffd9dc085d529a7e60e1276d73ae5a030b020313e6c5408593a6ae2af39673` |

Pinned repository root chỉ có hai metadata files trên. README công bố Windows
`wineventlog`, `xmlwineventlog:microsoft-windows-sysmon/operational`, AWS, Azure/O365,
Linux/osquery, network stream, Cisco/SEP và các sourcetypes khác. Đây là
**publisher-declared availability**, chưa phải actual provider/Event-ID audit.
`wineventlog` một mình không chứng minh có Windows **Security** provider/Event IDs
cần thiết hoặc đúng incident scope.

Publisher yêu cầu Splunk Enterprise 7.1.7, Windows add-on 4.8.4, Sysmon add-on 8.0.0
và dependencies được license riêng. Không tự cài/chạy chúng. README mô tả dữ liệu
từ actual incidents hoặc realistic lab recreations nhưng không cung cấp reviewed
incident membership, original run/sensor map, full scenario narratives, UTC/clock
alignment hoặc tenant ancestry. File mtimes/bucket time bounds nếu tìm được sau
download không đủ thay các bằng chứng này.

| Qualification field | Hiện trạng |
|---|---|
| Available actual providers / Security / Sysmon | Chờ payload inventory và source-preserving offline export. |
| Documented scenarios và membership | Chưa có source-grounded reviewed manifest; CTF/scenario labels không phải S/C/I. |
| Original runs / actual triaged incident boundaries | UNKNOWN; không biến mỗi event/host/time window/bucket thành incident. |
| UTC/timezone và environment scope | Chưa kiểm tra actual events/operator evidence. |
| Privacy disposition | Policy confirmation pending; actual credential/PII scan/redaction review chưa thể chạy. |
| Original lineage / overlap training-dev-test | UNKNOWN; khác publisher/corpus name không chứng minh independence; không đọc reserved gold để kiểm tra. |

## C. Isolated evaluation roles

**Định hướng phân bổ bảo thủ, chưa freeze/admit source:** toàn BOTSv3 distribution
là một provisional ancestry component, dành riêng **fresh development model
selection**, không training/tuning. Đây không phải “một qualified independent
component”. Không dùng cùng component cho acceptance hoặc formal test/OOD.

Nếu sau export chứng minh được nhiều actual disjoint original-run components,
phải freeze exact membership/ancestry và role trước inference; không suy independence
từ số scenarios/hosts hoặc random event splits. Cho tới lúc đó, independent
operational acceptance vẫn cần **một unused whole-lineage source/component khác**, được
owner cấp quyền và qualify riêng. Phiên này không acquire nguồn khác. Không mở
reserved AIT-B/Windows-APT để bù gate; SOCBED final HOLD không bị scan lại.

Formal research test/OOD vẫn là role riêng, cần các gates của
[protocol](research-protocol.md), không được đổi thành BOTSv3 selection cohort.

## D. Genuine review import và fresh construction gates

Bounded search: file-level Downloads, worktree root và original automated-review64
directory; private review child directories được liệt kê nhưng không quét sealed
data. Không tìm thấy supplied `development-review-decisions.json`, actual
item-confirmation hoặc new import state. Current task cũng không cung cấp decisions.
Search không phải khẳng định rằng mọi vị trí trên máy đều đã được kiểm tra.

Original packet binding, review-priority IDs/order, assessment manifest 11 files và
64 null actual fields được xác minh. Giữ existing first12 interface; không tạo UI
mới. Immediate historical review vẫn **12 + 1**: first12 và S12-01 riêng; S10-04
còn semantic adjudication, S12-01 cần actual owner reading/judgment. AI-to-AI 62/64
không phải human agreement. Compound corrections cần versioned atomization; không
đổi frozen parent denominator sau import.

Fresh BOTSv3 workload chưa thể định lượng có căn cứ khi chưa có qualified incident.
Khi source gate PASS: freeze whole incident/component membership + evidence trước
inference; source-first human critical facts tách khỏi generator/predictions; chạy
một arm-independent Qwen draft/config đã lock; giữ zero-output/failure incidents;
atomize toàn bộ natural factual claims theo approved rubric; freeze pair/evidence
sampling trước bất kỳ V5/V6 predictions. Không chọn claims theo V6, không synthetic
negatives/class quotas, không đưa evaluation gold vào inference inventory.

Chỉ sau genuine human references + source/exposure gates mới chạy frozen V5,
V6 Compact/Structured và matched rules/NLI/hybrid; S2/S3 dùng cùng draft/evidence
và integrated V6 runtime. Unknown class denominators giữ NA, không ép cân bằng để
tạo Macro-F1 đẹp. AI-assisted exploratory scoring nếu có phải báo riêng.

## E. Validation và preservation

**PASSED trong phiên này:**

- `python -m unittest tests.test_botsv3_qualify tests.test_automated_review64 tests.test_offline_v6 -v`: **42 tests**, exit 0.
- V5 lock verification **173 pins**, V6 original five-source freeze và supplemental
  **433 pins**, engineering-release **158 pins**, review64 **11 output pins**.
- Existing RC ZIP SHA-256 `6c503b806960de1b95022763b2ca59780fc6fafcdeb83e3d3bc4f02f9494d5ea`,
  **335 ZIP + 335 extracted file hashes**; không rebuild/rerun model experiments.
- Editor Problems cho acquisition script/tests: không lỗi.

Initial focused run **FAILED**: GNU sparse member chưa bị explicit reject; đã sửa
và final suite PASS. Cũng có một command dùng tên test module không tồn tại và một
one-off read thiếu UTF-8; cả hai đã được sửa và rerun PASS, không che failure.

**NOT RUN:** payload GET/checksum/archive inventory (privacy policy pending), actual
provider/event/privacy/overlap qualification, genuine human import (no input), fresh
generation/evaluation/model selection/acceptance (prerequisites missing), full
historical suite/model diagnosis/SOCBED scans/training/live SIEM.

Python thực tế: existing private project venv, 3.14.7; command prefix
`D:/ml-for-cs/project/.venv/Scripts/python.exe`, `PYTHONPATH=.;src;scripts;tests`,
`PYTHONDONTWRITEBYTECODE=1`. Private preflight, test logs, metadata/tool receipts,
RC integrity và authorization status giữ dưới private output trên. Final
context/whitespace/preservation receipts được ghi sau khi lưu context.

## F. Critical path tối thiểu

1. Owner trả lời retention/privacy question; agent ghi actual policy receipt,
   thực hiện exact one-attempt transfer rồi safe inventory. Không xin lại source
   acquisition scope đã được cấp.
2. Nếu pre-indexed payload không đủ boundaries/export: owner cung cấp disposable
   offline export + exact source locators, sourcetype/provider/time metadata,
   triaged incident membership, original-run/scenario/clock/privacy evidence. Chỉ
   qualify một vài whole-lineage incidents, không normalize toàn corpus vô ích.
3. Import existing **12 + 1** genuine decisions khi owner cung cấp. Đây không thay
   fresh source-first facts/atomic reference review hoặc formal double annotation.
4. Với qualified unused selection component: freeze natural drafts/pairs/evidence,
   complete source-first/atomic human review, chạy matched frozen candidates/S2–S3;
   quyết định theo fixed gates, không known-case 1.0000 hay AI proposals.
5. Freeze selected candidate nếu đủ gates; chỉ sau đó thực hiện independent
   acceptance trên một unused separately-qualified component/source. Formal RQs
   chỉ mở khi independent gold/splits/locks/calibration đáp ứng protocol; không
   đổi methodology để tuyên bố project đã hoàn tất.
