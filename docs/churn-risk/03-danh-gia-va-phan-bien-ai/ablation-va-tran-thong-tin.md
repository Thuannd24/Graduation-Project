# Ablation Study, Đa cộng tuyến & Trần thông tin của 11 Đặc trưng

> **Nguồn code tham chiếu (`feat/final-integration` & đối chiếu `ai/behavoir`):**
> `AI/forecast-service/app/training/ablation.py`, `AI/shared-common/shared_common/features/candidates.py`, `AI/forecast-service/app/training/model_card.py`, `docs/AI/churn-risk-feature-overview.md` (`feat/final-integration`), và `experiments/diagnose_model_ceiling.py` (`ai/behavoir`).

---

## 1. Vì sao không được cứ thấy AUC nhích lên là thêm feature?

Trong `ablation.py`, mô hình baseline (11 features) chạy qua Grouped CV cho kết quả `auc_mean ± auc_std`. Độ lệch chuẩn `auc_std` đóng vai trò **sàn nhiễu (noise floor)**:
- Nếu thêm một nhóm feature mới mà `delta_auc <= noise_floor`, sự tăng nhẹ đó không phân biệt được với nhiễu chia fold → `verdict = "LOẠI (trong nhiễu)"`.
- Ngoài ra `candidates.py` tích hợp sẵn **khối đối chứng âm (`_noise_control`)** để tự kiểm chứng harness: nếu feature giả/nhiễu vượt hoặc ngang với feature thật, kết quả mở rộng phải bị bác bỏ.

---

## 2. Kết quả thử nghiệm mở rộng 7 khối đặc trưng (`ablation.py` + `candidates.py`)

7 khối ứng viên đã được cài đặt và kiểm định trên dữ liệu thật REES46 (`docs/AI/churn-risk-feature-overview.md` mục 3.1 & `model_card.py`):
1. `_abandon_shape` (hình dạng bỏ giỏ)
2. `_gap_dispersion` (độ phân tán khoảng cách giữa các lần mua)
3. `_noise_control` (đối chứng âm)
4. `_session` (thông tin phiên)
5. `_review` (số lượt & điểm đánh giá)
6. `_voucher` (lịch sử dùng voucher)
7. `_temporal_rhythm` (tỷ lệ cuối tuần, khối giờ cao điểm)

**Kết quả:** **Cả 7 khối (kể cả gộp tất cả lại) đều bị LOẠI** vì `delta_auc` nằm dưới sàn nhiễu (`0.0138` trên REES46; gộp cả 7 khối chỉ tăng `+0.0044`). Điều này xác nhận hiện tượng bão hòa ở bài toán 11 features không phải do bộ sinh dữ liệu synthetic cũ thiếu đa dạng, mà giữ nguyên ngay cả trên dữ liệu hành vi thật.

---

## 3. Phân tích Permutation Importance & L1 Path

Do 11 đặc trưng ban đầu có **đa cộng tuyến mạnh** (ví dụ Spearman `frequency ↔ monetary = 0.877`, `days_since_last_activity ↔ recent_view_count = -0.847`, `category_diversity_viewed ↔ recent_view_count = 0.751`), `ablation.py` dùng hai công cụ bổ trợ:

1. **`_permutation_importance` (trên holdout của từng fold, `n_repeats = 10`):**
   Xáo trộn ngẫu nhiên từng cột trên tập test và đo mức tụt AUC. Khác với hệ số `coef_` của LR vốn bị chia phần tùy ý giữa các biến tương quan, Permutation Importance cho thấy tín hiệu chi phối mạnh nhất ở nhãn hiện tại là **`days_since_last_activity`**.
2. **`_l1_path` (`L1_C_GRID = [0.01, 0.03, 0.1, 0.3, 1.0, 3.0]`):**
   Dùng `LogisticRegression(penalty="l1", solver="liblinear")` để kiểm tra nếu ép các hệ số nhỏ về `0` thì cần tối thiểu bao nhiêu feature để giữ nguyên AUC.

---

## 4. Chẩn đoán "Trần thông tin" (~0.735 – 0.75 AUC)

Kết hợp bằng chứng từ thí nghiệm `diagnose_model_ceiling.py` (trên nhánh `ai/behavoir`, dữ liệu synthetic) và benchmark trên REES46 (`feat/final-integration`):
- **Không phải do thiếu dữ liệu:** Learning curve tăng số user từ `85` lên `340` làm `std` co lại `3×` (`±0.1602 → ±0.0540`) nhưng AUC hội tụ về `~0.7521` chứ không tăng thêm; trên `10.501` user REES46 thật, AUC là `0.7354 ± 0.0138`.
- **Không phải do model tuyến tính quá đơn giản:** Thử 9 thuật toán phi tuyến và cổ điển khác trên REES46 đều không vượt sàn nhiễu so với Logistic Regression.
- **Nguyên nhân gốc (`at_information_ceiling`):** Trong 11 feature, 6 feature từ `orders` biến động rất ít theo thời gian trong cùng một user (phương sai trong-user thấp) — chúng mô tả *"khách hàng này là ai"* hơn là *"khách hàng này đang thay đổi thế nào"*.

### Phân biệt với bài toán ngắn hạn
`model_card.py` (`KNOWN_LIMITATIONS`) nhấn mạnh: ở một **đích ngắn hạn khác** (quan sát 24h dự đoán mua lại trong 7 ngày ở cấp *episode giỏ hàng*, không phải churn cấp *user* 60–120 ngày), các feature trình tự/liên kết hành vi **có** vượt sàn nhiễu (`+0.0165` AUC, dù AUC tuyệt đối ~`0.65` thấp hơn model chính `0.735`). Hai bài toán có bản chất tín hiệu khác nhau và không được suy luận chéo lẫn nhau.
