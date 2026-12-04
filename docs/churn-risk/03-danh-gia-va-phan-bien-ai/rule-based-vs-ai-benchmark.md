# Benchmark Rule-based vs AI (`rule_benchmark.py`)

> **Nguồn code tham chiếu (`feat/final-integration`):**
> `AI/forecast-service/app/training/rule_benchmark.py`, `AI/forecast-service/docs/AI/churn-risk-feature-overview.md` (mục 3.2), `AI/forecast-service/app/training/model_card.py`.

Để trả lời trực diện câu hỏi phản biện *"Sao không viết vài câu `IF/SQL` cho xong mà phải dùng Machine Learning?"*, `rule_benchmark.py` thực hiện đối chiếu định lượng giữa model Logistic Regression đã hiệu chỉnh và các tập rule ở nhiều mức độ phức tạp.

---

## 1. Nguyên tắc thiết kế Benchmark công bằng

Một lỗi phổ biến là tự chọn một rule yếu rồi chứng minh AI thắng. Để tránh tự lừa mình, `rule_benchmark.py` áp dụng 3 nguyên tắc:
1. **Quét lưới tìm rule TỐT NHẤT có thể** ở 3 mức độ:
   - `rule_1feature`: quét mọi feature × 2 chiều (`>=`, `<=`) × 19 mốc phân vị (`0.05..0.95`).
   - `rule_2feature`: quét mọi cặp 2 điều kiện `AND` (55 cặp × 4 tổ hợp chiều × lưới `9×9` phân vị).
   - `tree_depth_1/2/3`: `DecisionTreeClassifier` giới hạn độ sâu `1, 2, 3` — đại diện cho **tập rule tối ưu nhất do máy tìm được** ở cùng độ phức tạp.
   - Kèm `REFERENCE_RULES` (3 rule viết tay kinh điển: `days_inactive>7 AND cart_abandon>=1`, `recency>30 AND cart_abandon>=2`, `recency>90`).
2. **Chọn ngưỡng trên `fold_train`, đo trên `fold_test`:** Ngưỡng cắt F1 của cả rule lẫn model (`_tuned_cut`) đều được tối ưu trên tập train rồi mới đo trên test.
3. **Dùng chung bộ fold Grouped CV:** Mọi phương pháp chạy trên cùng 5 fold tách user và nhân quả thời gian.

---

## 2. Kết quả đo trên dữ liệu thật REES46 (`docs/AI/churn-risk-feature-overview.md`)

| Phương pháp | F1 | AUC (xếp hạng) |
|---|---:|---:|
| Rule viết tay: `days_inactive>7 AND cart_abandon>=1` | `0.187` | Không xếp hạng được |
| Rule viết tay: `recency>30 AND cart_abandon>=2` | `0.066` | Không xếp hạng được |
| Rule viết tay: `recency>90` | `0.016` | Không xếp hạng được |
| Rule 1 biến quét lưới (`recency>=4`) | `0.8179` | `0.6889` |
| Rule 2 điều kiện AND quét lưới (`recency>=2 AND frequency>=2`) | `0.8187` | Không xếp hạng được |
| Cây quyết định sâu 3 (rule mạnh nhất tìm được) | **`0.8245`** | `0.733` |
| **Model (Logistic Regression 11 đặc trưng + Isotonic)** | `0.8244` | **`0.7352`** (cao nhất) |

---

## 3. Ba kết luận trung thực (Luận điểm bảo vệ)

1. **Rule viết tay thuần túy rất yếu, nhưng rule được quét lưới/cây sâu 3 ngang ngửa model về F1:**
   Model đạt F1 `0.8244` so với `0.8245` của cây sâu 3 (chênh `-0.0001`, nằm hoàn toàn trong sàn nhiễu `0.0031`). Thêm nữa, để tìm được rule tối ưu như cây sâu 3 vẫn cần quy trình quét lưới + chia fold train/test của ML.
2. **Model thắng rõ về khả năng xếp hạng liên tục (`AUC`):**
   Logistic Regression đạt AUC cao nhất trong mọi phương pháp (`0.7352`).
3. **Luận điểm cốt lõi không nằm ở F1, mà nằm ở NĂNG LỰC RA QUYẾT ĐỊNH:**
   Rule chỉ trả về **nhãn nhị phân (`0`/`1`)**, không sinh ra xác suất liên tục hiệu chỉnh được ⇒ **không thể nhân với `monetary` để tính `expected_loss` và phân bổ ngân sách hữu hạn** (vốn giúp giữ lại doanh thu rủi ro cao gấp **12.75× – 60.27×** trên dữ liệu REES46). Đây là khác biệt về mặt năng lực thuật toán, đứng vững bất kể F1 chênh lệch bao nhiêu.
