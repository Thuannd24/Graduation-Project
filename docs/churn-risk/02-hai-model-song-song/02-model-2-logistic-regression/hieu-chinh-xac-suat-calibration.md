# Hiệu chỉnh xác suất (`CalibratedClassifierCV` — Isotonic)

> **Nguồn code tham chiếu (`feat/final-integration`):**
> `AI/forecast-service/app/training/calibration.py`, `AI/forecast-service/app/training/train.py` (`_fit_calibrated`, `_calibrated_oof`, `CALIBRATION_METHOD`).

Nếu chỉ dùng model để sắp xếp thứ tự từ cao xuống thấp (`AUC`) thì bước hiệu chỉnh không làm thay đổi thứ hạng. Nhưng vì hệ thống **nhân xác suất với `monetary`** (`expected_loss = P × monetary`), xác suất bị lệch sẽ làm sai lệch hoàn toàn thứ tự ưu tiên khách hàng.

---

## 1. Gốc rễ vấn đề: `class_weight="balanced"` làm xác suất bị thổi phồng

Khi dùng `LogisticRegression(class_weight="balanced")`, tổng trọng số của lớp churn (`1`) và lớp không churn (`0`) bị ép bằng nhau (`50% / 50%`) thay vì giữ theo tỷ lệ thật (base rate $\pi$).
- Kết quả đo trên dữ liệu gốc (`train.py` & `calibration.py`): tỷ lệ churn thực tế là **`0.2420`**, nhưng xác suất dự đoán trung bình của model thô bị đẩy lên tới **`0.4217`** (thổi phồng `~1.74×`), sai số hiệu chỉnh **ECE = `0.1797`**.
- Ngược lại, nếu base rate thật cao hơn 50% (như REES46 v3 có tỷ lệ churn `0.6311`), cân bằng 50/50 lại kéo xác suất lệch theo hướng ngược lại.

---

## 2. Tại sao lệch xác suất làm hỏng `expected_loss = P × monetary`?

Theo định lý Bayes, chuyển từ xác suất hậu nghiệm dưới tiên nghiệm 50/50 sang tiên nghiệm thật $\pi$ là phép dịch trên thang **odds**:

$$
\text{odds}_{\text{thật}} = \text{odds}_{\text{model}} \times \frac{\pi}{1 - \pi} \qquad \Longrightarrow \qquad P_{\text{thật}} = \frac{\text{odds}_{\text{thật}}}{1 + \text{odds}_{\text{thật}}}
$$

- **Biến đổi này đơn điệu nhưng PHI TUYẾN trên thang xác suất $P$:**
  - Nếu **xếp hạng theo $P$ thuần:** thứ tự giữa hai user bất kỳ **KHÔNG ĐỔI** ($P_A > P_B \iff P_{A,\text{thật}} > P_{B,\text{thật}}$) nên **AUC giữ nguyên**. (`calibration.py` dùng `sanity_auc_invariant_under_prior_shift` để tự kiểm chứng không có bug logic.)
  - Nếu **xếp hạng theo $P \times \text{monetary}$:** vì $P$ bị co giãn phi tuyến khác nhau ở các vùng giá trị cao/thấp, tích $P \times \text{monetary}$ **THAY ĐỔI THỨ HẠNG** giữa các khách hàng có chi tiêu khác nhau!

Ngoài ra, trong giao thức Grouped CV theo thời gian, tỷ lệ churn tăng dần ở các mốc cắt mới hơn (train ~16–26%, test ~28.8% trên dữ liệu cũ), nên hiệu chỉnh cũng giúp bù độ lệch phân bố theo thời gian.

---

## 3. So sánh 4 phương án & lựa chọn `Isotonic Regression`

Module `calibration.py` (`run_calibration_study()`) so sánh 4 biến thể trên **cùng bộ fold Grouped CV** bằng 3 thước đo: **Brier score**, **ECE (Expected Calibration Error)**, và **Reliability Curve** (`10` bins):

1. **`raw`:** Xác suất thô từ `LogisticRegression(class_weight="balanced")`.
2. **`prior_shift`:** Biến đổi đại số theo công thức odds dùng base rate $\pi$ của chính `fold_train` (tránh leak từ test).
3. **`platt` (`method="sigmoid"`):** `CalibratedClassifierCV` khớp thêm một đường cong Sigmoid 1D lên output của model nền.
4. **`isotonic` (`method="isotonic"`):** `CalibratedClassifierCV` học một hàm bậc thang đơn điệu không giảm (phi tham số) ánh xạ điểm thô về tần suất thực tế trên 5 fold lồng nhau (`CALIBRATION_CV = 5`).

### Kết quả & Thiết kế lưu trữ
- `isotonic` giảm ECE từ **`0.1797` xuống `0.0391`** (cải thiện ~`4.6×`) mà vẫn bảo toàn khả năng phân loại AUC → được chọn làm `CALIBRATION_METHOD = "isotonic"` cho production.
- Khi fit cho tập OOF (`_calibrated_oof`), bộ hiệu chỉnh **bắt buộc refit bên trong từng fold của Grouped CV** (không fit trên toàn bộ panel) để giữ tính sạch sẽ của đánh giá.
- Artifact lưu trong `classifier_bundle` luôn mang cờ `"calibrated": True` (hoặc `False` nếu quá ít mẫu khiến hiệu chỉnh thất bại).
