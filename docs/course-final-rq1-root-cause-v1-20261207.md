# Final RQ1 remediation — nguyên nhân và thiết kế kiểm chứng

**Phạm vi:** D-052, evidence đã triage, offline. Không đổi nhãn, split, tiêu chí,
telemetry, generator, RET5, triển khai mặc định hoặc lock v2.

| Vấn đề | Cơ chế quan sát được | Thay đổi và phép kiểm |
|---|---|---|
| Veto và abstention | Verifier semantic cũ **không** veto typed proof; nó đòi ML đồng thuận với source-bound frame khi typed parser chưa quyết định. Ablation gate-only kiểm tra riêng phần lọc này. | Phân biệt proof đầy đủ, permission cho ML và missing evidence. So sánh V3 với cả matched V2 lẫn rules-only có đúng cùng proof; không đánh đồng gate-only với deployed model. |
| Phản chứng thời gian | Quan hệ với ordinal citation vốn nằm ngoài một số typed proof; guard cũ dùng mốc ở độ phân giải datetime thông thường và không phải parser quan hệ qua nhiều record. | So sánh source event clocks ở độ chính xác nano, cùng host/provider/channel, định danh ordinal, kiểm thử before/after/same/between/sequence và chiều đảo. Không dùng process startup hay alert clock thay mốc evidence khác. |
| Ownership | Khớp cùng tên không đủ để gán attribute; một record có thể đồng thời có process image, parent image và module image. | Exact whole-clause observation gắn host/time/event family và field owner; thiếu field hoặc sai loại event không phải C. Chỉ dùng known role cho semantic review. |
| Join | Co-occurrence hoặc tên file giống nhau không tạo identity và không suy ra nhân quả. | Join giới hạn vào ProcessGuid của cùng nguồn/host với quan sát nhất quán, không dùng basename làm join key. Không join cross-tenant hoặc cross-incident. |
| Paraphrase và hồi quy | Legacy source gate dựa nhiều vào ngữ pháp/word set; representation thay không đủ tự đảm bảo hỗ trợ. Weak-150/Natural-36 phải báo riêng, không trộn với controlled-200. | So sánh pretrained legacy và role/clock representation với head mới trên development; chỉ cho semantic S review ở trường hợp có ràng buộc nguồn. Đo thêm abstention, false contradiction và contribution trên unresolved. |
| Eligibility và RQ2 | Điểm semantic hoặc citation hợp lệ không chứng minh fact. Áp classifier trực tiếp vào S2 có thể bỏ toàn bộ fact hoặc đưa unsupported vào report. | Giữ operational allowlist của typed proof; dựng S2 mới từ draft đã khóa, kiểm tra hash và S3 prefix, chạy lại novel4/reverification, chấm bằng reference tách riêng. |
| Lỗi kỹ thuật | Invalid scope phải reject; dữ liệu thiếu khác lỗi model hoặc artifact. | Fail closed trên lệch hash/mapping/shape, không silently truncate, ghi over-budget và chỉ báo PASS cho job thực tế hoàn tất. |

Các test authored chỉ kiểm tra hợp đồng phần mềm, không phải dữ liệu fit/score.
Các diễn giải lỗi theo nhóm là chẩn đoán, không phải nhãn mới cho từng cặp.
