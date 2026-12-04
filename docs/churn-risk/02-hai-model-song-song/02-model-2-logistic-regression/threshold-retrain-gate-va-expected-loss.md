# Chọn ngưỡng, Retrain Gate & Phân tích `expected_loss`

> **Nguồn code tham chiếu (`feat/final-integration`):**
> `AI/forecast-service/app/training/train.py` (`_tune_threshold`, `_retrain_gate`, `_ranking_metrics`), `AI/forecast-service/app/services/risk_scoring.py` (`effective_threshold`, `RiskScoringService.predict`), `AI/forecast-service/app/core/config.py`, `AI/forecast-service/tests/test_qa_ph9_risk.py`, `tests/test_qa_ph9_registry_pricing.py`.

---

## 1. Tune ngưỡng tối ưu trên xác suất ĐÃ hiệu chỉnh

Nếu dùng ngưỡng mặc định `0.5` trên xác suất đã hiệu chỉnh, model thường bị hụt recall (hoặc ngược lại, áp ngưỡng thấp tune cho bản hiệu chỉnh lên model thô sẽ bắn tràn lan). Vì vậy `train.py` xử lý tách biệt:
1. `_calibrated_oof(folds)` sinh tập dự đoán OOF trên **thang đã hiệu chỉnh**.
2. `_tune_threshold(calibrated_oof)` quét ngưỡng từ `0.05` đến `0.95` (bước `0.01`), chọn ngưỡng cho **F1 cao nhất** và lưu vào `metrics.threshold_tuning.suggested_threshold` trong `metadata.json` (ví dụ `0.26` trên synthetic v2, `0.38` trên REES46 v3).

### Cơ chế đọc ngưỡng lúc Predict: `effective_threshold()`
Kiểm chứng đầy đủ bởi `test_tc_ph9_thr_01` → `03` (`tests/test_qa_ph9_risk.py`), hàm trả về `(ngưỡng, model_đã_hiệu_chỉnh)` theo thứ tự ưu tiên nghiêm ngặt:
1. **Model chưa hiệu chỉnh (`calibrated=False` hoặc thiếu cờ):** ép lùi về `RISK_CHURN_PROBABILITY_THRESHOLD_LEGACY = 0.5` (kèm warning), **bỏ qua cả env override** để bảo vệ hệ thống.
2. **Có env `RISK_CHURN_PROBABILITY_THRESHOLD_OVERRIDE`:** dùng giá trị override (cho phép vận hành can thiệp nóng).
3. **Mặc định production:** đọc `metrics.threshold_tuning.suggested_threshold` từ chính `metadata.json` của model đang chạy — giữ ngưỡng và thang xác suất luôn khớp nhau qua từng lần retrain.
4. **Dự phòng (thiếu metadata):** lùi về `RISK_CHURN_PROBABILITY_THRESHOLD = 0.25`.

---

## 2. Retrain Gate (`_retrain_gate`) — Bảo vệ Production đồng bộ cặp Model

Mỗi lần gọi `train_and_evaluate()`, model mới không mặc định đè lên production. `_retrain_gate(cv)` quyết định `update_latest = True/False`:
- **Cho qua không so AUC khi:** (a) chưa có model cũ, (b) đổi `label_version` (vì hai định nghĩa nhãn khác nhau không so AUC trực tiếp được), hoặc (c) thiếu `auc_mean`.
- **So sánh khi cùng `label_version`:**
  `passed = (new_auc_mean >= old_auc_mean - old_auc_std)`
  *(Dùng `std` của **model cũ** làm sàn nhiễu; kiểm chứng biên tại `test_tc_ph9_card_03_retrain_gate`.)*
- **Lưu đồng bộ cả 2 model:** Dù đạt hay rớt gate, cả `churn_kmeans` và `churn_classifier` đều được `save_model()` ghi artifact và append vào `run_log.jsonl` với cùng `version`, và **cùng** dùng `update_latest=gate["passed"]` để không bao giờ xảy ra lệch version giữa K-Means và Classifier (`test_tc_ph9_reg_02`).

---

## 3. Tổn thất kỳ vọng (`expected_loss`) — Giá trị xếp hạng & Phản biện toán học

### 3.1. Công thức và kết quả đo `revenue_recall@K`
Trong `RiskScoringService.predict()`:
$$
\text{expected\_loss} = \text{churn\_probability} \times \text{monetary}
$$
Khi chỉ có đủ ngân sách giữ chân top `K` khách hàng, `_ranking_metrics()` và `calibration._ranking()` so sánh tỷ lệ doanh thu rủi ro giữ lại được (`revenue_recall@K`) giữa xếp theo `P` thuần và xếp theo `P × monetary`:

| Ngân sách `K` | Synthetic (cũ): `P` vs `P × monetary` | REES46 thật (`283.95 tỷ`, 10.501 user): `P` vs `P × monetary` | Hệ số nhân trên REES46 |
|---|---:|---:|---:|
| `25` | `0.1214` vs `0.2651` (`2.18×`) | `0.15%` vs `9.04%` | **`60.27×`** |
| `50` | `0.2571` vs `0.4310` (`1.68×`) | `0.34%` vs `11.40%` | **`33.53×`** |
| `100` | `0.4618` vs `0.6745` (`1.46×`) | `0.84%` vs `15.44%` | **`18.38×`** |
| `200` | `0.8117` vs `0.8835` (`1.09×`) | `1.84%` vs `23.46%` | **`12.75×`** |

Trên dữ liệu thật (phân phối chi tiêu lệch mạnh kiểu Pareto), người có `P` cao nhất thường là khách mua giá trị rất nhỏ (`precision@K` đạt `0.95–0.98` nhưng giữ được chưa tới `2%` doanh thu). Xếp theo `expected_loss` cứu được lượng doanh thu rủi ro lớn hơn **12.75× – 60.27×**.

### 3.2. Phản biện trung thực về tên gọi `expected_loss`
Về mặt kinh tế học và toán học, **không nên hiểu `expected_loss = P × monetary` là "số tiền cửa hàng chắc chắn sẽ mất trong 120 ngày tới"**, vì 2 lý do:
1. **`monetary` là tiền ĐÃ CHI trong quá khứ** (`SUM(total_amount)` của toàn bộ đơn `DELIVERED` từ trước tới nay), không phải dự báo chi tiêu tương lai (Future CLV). Hai khách có cùng `monetary = 10 triệu` nhưng một người mua trong 1 tháng gần đây và một người mua rải rác trong 2 năm có tốc độ chi tiêu tương lai hoàn toàn khác nhau.
2. **Thiếu độ nhạy ưu đãi (uplift) và chi phí khuyến mãi:** Công thức lý tưởng cần nhân thêm $P(\text{khách quay lại nhờ ưu đãi}) - \text{chi phí ưu đãi}$. Hiện hệ thống chưa có dữ liệu vòng phản hồi (Tầng 4) để học đại lượng uplift này.

Do đó, cách diễn giải chính xác nhất khi bảo vệ đồ án là: `monetary` được dùng làm **proxy cho giá trị khách hàng**, và `expected_loss` là **điểm ưu tiên theo giá trị lịch sử có trọng số rủi ro** dùng để xếp thứ hạng tương đối giữa các khách hàng.
