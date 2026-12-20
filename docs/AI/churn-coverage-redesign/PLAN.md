# Thiết kế lại Churn AI để phủ mọi user — PLAN (NHÁP, CHƯA CHỐT)

> **Trạng thái:** nháp ngày 2026-11-16, lưu để tự research lại rồi mới chốt. **Chưa có dòng code nào được sửa.**
> Mọi quyết định mức Cao/TB bên dưới đang ở trạng thái "chưa chốt". Chỉ code sau khi chốt #1–#8.

## 1. Vấn đề

Churn AI hiện chỉ xét user có ≥2 đơn `DELIVERED` (`MIN_DELIVERED_ORDERS_FOR_CHURN = 2`, `app/training/labels.py:29`;
loại ở `risk_scheduler.py:79`, `forecast.py:264`, panel huấn luyện `train.py:240-246`).

| Nhóm (tổng số đơn đến cuối dữ liệu) | User | % tổng user |
|---|---|---|
| Chưa từng mua (0 đơn) | 291.089 | 87,59% |
| Đúng 1 đơn | 23.521 | 7,08% |
| ≥2 đơn (đang được xét) | 17.737 | 5,34% |

- Nhóm ≥2 đơn chiếm 76,94% số đơn và 81,09% doanh thu DELIVERED.
- Doanh thu thực tế trong 60 ngày sau mốc cắt: nhóm 0 đơn ≈57–60% (đơn đầu tiên), 1 đơn ≈10,5%, ≥2 đơn ≈29–32%.
- Trong nhóm bị bỏ qua có nhiều user đang hoạt động: 71,6% user có thêm giỏ trong 30 ngày và 66,5% trong 7 ngày nằm ngoài nhóm ≥2 đơn. Nhóm 1 đơn có 7.322 user thêm giỏ 30 ngày, lớn hơn nhóm ≥2 đơn (7.057).
- Hệ thống không có trạng thái "chưa đánh giá": scheduler lọc im lặng, FE chỉ hiện banner khi `note != None`.
- Hạn chế khi đọc số: dữ liệu REES46 chỉ ~150 ngày nên nhóm "0 đơn/1 đơn" ở mốc sớm có thể gồm khách đã mua trước khi dữ liệu bắt đầu (left-censoring). Không định lượng được.

## 2. Bằng chứng đo (thí nghiệm `coverage_experiment.py`)

Phương pháp: dùng nguyên hàm production `shared_common.features.fast_compute` trên CSV
`data/transformed/rees46_multi_dec_apr_f0.025`; panel cho MỌI user tại 5 mốc `[137,118,99,80,61]` ngày trước cuối dữ liệu;
nhãn = "không đặt đơn trong 60 ngày sau mốc"; grouped CV tách user, test = mốc 61 ngày, train = user khác ở mốc cũ hơn (giống `train.py`).
Phép đo tái hiện đúng model đang chạy: mô hình A cho AUC 0,7348 ± 0,014 so với 0,7354 ± 0,0138 trong metadata.

AUC **bên trong từng nhóm** (mean ± std qua 5 fold):

| Mô hình | 0 đơn | 1 đơn | ≥2 đơn | AUC gộp |
|---|---|---|---|---|
| A: chỉ huấn luyện ≥2 đơn (production) | 0,5000 | 0,6649 ± 0,012 | 0,7348 ± 0,014 | 0,6801 |
| B: 1 model cho mọi user | 0,7115 ± 0,005 | 0,6600 ± 0,010 | 0,7041 ± 0,016 | 0,7875 |
| D: 3 model riêng | 0,7080 | 0,6321 ± 0,019 | 0,7348 | 0,7159 |
| B2: B + chặn giá trị đệm 9999 ở 150 + cờ `no_orders`, `no_events` | 0,7057 | 0,6771 | 0,7217 ± 0,015 | 0,7870 |
| E2: gộp nhóm 0 + 1 đơn (có cờ, chặn) | 0,7068 | 0,6778 | — | — |
| D2: 3 model riêng + chặn + cờ | 0,7080 ± 0,005 | 0,6802 ± 0,009 | 0,7348 ± 0,014 | 0,7229 |

Chẩn đoán ngoại suy của model hiện tại (A) khi chấm nhóm khác:

| Nhóm | Churn thực | p trung bình | % user có p ≥ 0,9 |
|---|---|---|---|
| 0 đơn | 0,965 | 1,000 | 100% |
| 1 đơn | 0,843 | 0,721 | 28,2% |
| ≥2 đơn | 0,686 | 0,620 | 16,9% |

Tỉ lệ "không đặt đơn trong 60 ngày" theo mốc cắt: 0 đơn ≈0,95–0,96; 1 đơn 0,63–0,84; ≥2 đơn 0,43–0,69.

Kết luận từ số đo:
1. Model hiện tại **hỏng** với nhóm 0 đơn (AUC 0,5, mọi xác suất = 1,0), lệch hiệu chỉnh với nhóm 1 đơn.
2. Khi huấn luyện đúng dân số, **mọi nhóm đều phân biệt được rủi ro** (AUC 0,68–0,74 trong từng nhóm).
3. Giá trị đệm 9999 gây hại: chặn + cờ nâng nhóm ≥2 đơn của model gộp từ 0,704 lên 0,722.
4. **Không dùng AUC gộp để nghiệm thu**: B có 0,788 cao hơn D2 (0,723) nhưng D2 tốt hơn hoặc bằng ở từng nhóm; AUC gộp chỉ thưởng cho việc tách các nhóm có base rate khác nhau.
5. B2, E2 và D2 chênh nhau trong sàn nhiễu (std ≈0,01–0,015) — chọn giữa chúng không dựa được vào AUC.
6. Giới hạn: chỉ 11 feature hiện có, một mốc test, chưa đo độ hiệu chỉnh (ECE), nhãn nhóm 0 đơn thực chất là "mua lần đầu".

## 3. Phát hiện kèm theo trong code

- `train_and_evaluate()` tính mốc cắt lùi từ đồng hồ hệ thống (`train.py:214`). Dữ liệu kết thúc 2026-10-01 nhưng hôm nay là 2026-11-16, nên gọi `POST /models/train` với mặc định sẽ dựng panel có cửa sổ nhãn vượt quá điểm cuối dữ liệu.
- Model đang chạy (`AI/models/churn_classifier/20261005T152145239424`) dùng nhãn `churn_label_v3_orders_60d_min2_rees46real`, cutoff `[137..61]`, nhưng hằng số trong code là v2/120 ngày/`[270..150]`; script train override (`experiments/retrain_on_real_rees46.py`) đã bị xóa ở commit `6b1e1c4`. Có thể xem lại từ git: `git show 6b1e1c4^:AI/forecast-service/app/training/experiments/retrain_on_real_rees46.py`.
- `_retrain_gate` chỉ so `label_version` (`train.py:353`); đổi dân số mà không đổi `LABEL_VERSION` thì gate so AUC của hai bài toán khác nhau.
- Tầng 2 chạy 1 SQL cho mỗi ứng viên (`risk_scheduler.py:92-98`), chi phí mỗi query chưa đo.
- Hệ số LR `cancel_rate` = 0,0 vì mọi đơn trong dữ liệu đều `DELIVERED` (suy luận); `discount_dependency` chưa kiểm.

## 4. Bảng quyết định — CHƯA CHỐT

| # | Quyết định | Mức | Khuyến nghị (của Claude) | Phương án khác | Quyết định của bạn |
|---|---|---|---|---|---|
| 1 | Định nghĩa | Cao | Một nhãn chung "không đặt đơn trong 60 ngày" + trạng thái vòng đời `PROSPECT` / `ONE_TIME` / `REPEAT` | Nhãn riêng từng nhóm | ☐ |
| 2 | Hợp đồng đầu ra | Cao | Thêm `lifecycleState` vào payload Kafka (chỉ thêm, không phá BPMN). Giữ cổng `At Risk` cho `REPEAT`; hai nhóm mới lọc theo ngưỡng riêng | Một cổng chung | ☐ |
| 3 | Cấu trúc model | Cao | D2: 3 model riêng, `REPEAT` giữ nguyên 0,7348 | B2: 1 model gộp (đơn giản hơn, thấp hơn 0,013 ở `REPEAT`, trong nhiễu) | ☐ |
| 4 | Giá trị khi xếp hạng | Cao | `REPEAT`/`ONE_TIME` giữ `P × monetary`; `PROSPECT` dùng `P × giá trị đơn đầu trung vị nền tảng` | `monetary = 0` thì xếp cuối | ☐ |
| 5 | Tiêu chí nghiệm thu | Cao | AUC từng nhóm ≥ mốc hôm nay − 1 std (0,708 / 0,680 / 0,735) + ECE từng nhóm + báo cáo độ phủ; không dùng AUC gộp | Ngưỡng bạn tự đặt | ☐ |
| 6 | Neo thời gian huấn luyện | TB | `min(hiện tại, sự kiện mới nhất trong dữ liệu)` | Tham số env tường minh | ☐ |
| 7 | Quota voucher theo trạng thái | TB | Tách quota; `REPEAT` giữ 50; **số cho 2 nhóm mới do bạn chọn** | Quota chung | ☐ giá trị: ____ |
| 8 | Hiển thị phủ trên admin | TB | Thêm khối phân bố theo trạng thái ở màn segmentation; **chữ UI do bạn duyệt** | Không đổi UI | ☐ |

Mức Thấp (Claude tự làm khi code, đã nêu trước): tăng `LABEL_VERSION` lên v4; gate so cả `label_version` lẫn dân số; chặn giá trị đệm 150 + 2 cờ; gộp truy vấn tầng 2; cập nhật test, model card, doc.

Thứ tự phụ thuộc: #1 → #4 (cửa sổ/nhãn) → #2, #3, #5 → #6, #7, #8.

## 5. So với churn gốc

| Khía cạnh | Gốc | Đề xuất |
|---|---|---|
| Dân số | ≥2 đơn (5,34%), phần còn lại bị loại không dấu vết | Mọi user, 3 trạng thái |
| Model | KMeans + LR trên ≥2 đơn | `REPEAT` giữ nguyên + 2 LR mới |
| Cổng tầng 1 | `segment == At Risk` + xác suất ≥ ngưỡng | Giữ cho `REPEAT`; ngưỡng riêng cho 2 nhóm mới |
| Giá trị xếp hạng | `P × monetary` (0 với 0 đơn) | Giữ cho 2 nhóm; `PROSPECT` dùng giá trị đơn đầu trung vị |
| Ngân sách | 1 quota chung = 50 | Quota theo trạng thái |
| Payload Kafka | như hiện tại | Thêm `lifecycleState` |
| Nghiệm thu | AUC gộp của 1 model | AUC + ECE từng nhóm + độ phủ |
| Mốc huấn luyện | đồng hồ hệ thống | `min(now, sự kiện mới nhất)` |
| Gate | chỉ `label_version` | `label_version` + dân số |
| Admin | phân bố chỉ trên ≥2 đơn | Thêm phân bố theo trạng thái |

Giữ nguyên: luồng tầng 0–3, rule tầng 2 (thêm giỏ 24 giờ), topic `user-risk-events`, `eventUniqueId`, registry, hiệu chỉnh isotonic, toàn bộ pipeline `REPEAT`.

## 6. Phạm vi ảnh hưởng nếu code (dự kiến)

- `app/training/labels.py`, `app/training/train.py` (panel, `_label_definition`, gate, mốc thời gian, hai model mới)
- `app/services/risk_scoring.py` (chọn model theo trạng thái, giá trị xếp hạng), `app/services/risk_scheduler.py` (lọc, quota, tầng 2)
- `app/kafka/risk_producer.py` (thêm `lifecycleState`), `PromotionKafkaConsumer.java` (đọc thêm trường, additive)
- `app/api/endpoints/forecast.py` (segmentation + phân bố trạng thái), FE `AnalyticsAITab.jsx` (nếu chốt #8)
- `app/training/model_card.py` (giới hạn đã biết), `docs/AI/churn-risk-feature-overview.md`
- Test: `test_qa_ph9_risk.py` (ca u3, 1 đơn đang kỳ vọng bị loại), `test_qa_ph9_features.py::label_03`, test mới cho trạng thái vòng đời.
- Số liệu báo cáo đang dùng (AUC 0,7354; hệ số nhân 12,75×–60,27×; bảng segment) chỉ đúng cho nhóm ≥2 đơn.

## 7. Cảnh báo cần giữ trong đầu khi research

- Điểm số đo "nguy cơ không đặt đơn", **không** đo "voucher có kéo họ quay lại không". Chưa có vòng phản hồi (`model_card.py:41-42`), nên tiền voucher cho cả ba nhóm dựa trên giả định chưa kiểm chứng.
- Nhãn nhóm 0 đơn là "mua lần đầu" (bài toán chuyển đổi), gọi là "churn" sai nghĩa; cân nhắc tên trường trung tính.
- Rule tầng 2 vẫn yêu cầu thêm giỏ gần đây, nên số user thực sự nhận hành động phụ thuộc rule đó, không phụ thuộc số user được chấm điểm.
- Dữ liệu chỉ ~150 ngày, một mốc test, 11 feature hiện có chưa có feature thiết kế riêng cho nhóm 0/1 đơn.
- Câu hỏi còn mở để tự research: (a) nhãn nào phù hợp cho `PROSPECT` và `ONE_TIME`? (b) feature nào dành riêng cho hai nhóm này? (c) đo ECE và độ hiệu chỉnh từng nhóm; (d) kiểm lại trên nhiều mốc test thay vì một.

## 8. Chạy lại phép đo

`coverage_experiment.py` (cùng thư mục) đọc CSV tại `D:/JAVA/Graduation-Project/data/transformed/rees46_multi_dec_apr_f0.025/`
và import `shared_common` từ `D:/JAVA/Graduation-Project/AI/shared-common` (đường dẫn viết cứng trong file).
Môi trường: Python 3.11, `pandas<3`, `numpy`, `scikit-learn`, `sqlalchemy`. Chạy:

```
python coverage_experiment.py
```

Mất khoảng 1,5 phút. Script chỉ đọc dữ liệu, không ghi vào DB hay repo; kết quả in ra màn hình.
