# Phản biện chuyên sâu về Model 2 (Logistic Regression & Calibration)

> **Nguồn code & thực nghiệm tham chiếu (`feat/final-integration`):**
> `AI/forecast-service/app/training/train.py`, `calibration.py`, `ablation.py`, `rule_benchmark.py`, `model_card.py`, `AI/forecast-service/app/services/risk_scoring.py`, `AI/shared-common/shared_common/features/rfm.py`, `docs/AI/churn-risk-feature-overview.md`.

Tài liệu này tổng hợp các câu hỏi phản biện trực diện vào **Model 2 (`churn_classifier`)**, chỉ rõ **điểm yếu thật sự**, **bằng chứng số liệu**, và **cách lập luận chuẩn xác** (không tô hồng).

---

## 1. "Sao lại dùng Logistic Regression cổ điển mà không dùng XGBoost / LightGBM / Deep Learning?"

**Điểm yếu cần thừa nhận:**
Logistic Regression chỉ tạo được **một mặt phẳng phân cách tuyến tính** ($z = w_0 + \sum w_i x_i$). Nếu ranh giới rủi ro của dữ liệu đòi hỏi tương tác phi tuyến phức tạp (ví dụ dạng hình học cong hoặc điều kiện chéo nhiều tầng), bản thân mô hình tuyến tính không thể tự uốn cong ranh giới.

**Câu trả lời bằng thực nghiệm (`docs/AI/churn-risk-feature-overview.md` mục 3.2):**
- Trên dữ liệu thật REES46 (`10.501` user, `31.458` dòng panel), hệ thống đã thử đối chiếu thêm **9 thuật toán khác** (CatBoost, LightGBM, XGBoost, GradientBoosting, RandomForest, SVM, Decision Tree đơn, KNN, Gaussian Naive Bayes) trên cùng bộ fold Grouped CV.
- Nhóm boosting hiện đại chỉ nhỉnh hơn **`+0.0014` đến `+0.0082` AUC** — **nằm hoàn toàn dưới sàn nhiễu `±0.0138`**, không có ý nghĩa thống kê. Nhóm cổ điển khác (SVM, KNN, Naive Bayes, cây đơn) **kém hơn LR rõ rệt** (`-0.012` đến `-0.026`).
- Trên bộ dữ liệu synthetic trước đó, LightGBM (`0.7340`) còn đạt AUC **thấp hơn** Logistic Regression (`0.7521`).

**Kết luận:** Vấn đề nằm ở **trần thông tin của 11 đặc trưng**, không phải do mô hình tuyến tính yếu. Chọn Logistic Regression giúp ít tham số (12 tham số cho 11 features), chống overfit tốt, tốc độ nhanh và dễ kiểm soát.

---

## 2. "Cây quyết định sâu 3 đạt F1 = `0.8245` còn Model chỉ đạt `0.8244` — vậy dùng AI làm gì?"

**Điểm yếu cần thừa nhận (`rule_benchmark.py`):**
- Về chỉ số **F1**, Logistic Regression **không thắng** tập rule tối ưu do cây quyết định sâu 3 tìm ra (`0.8244` vs `0.8245`, chênh `-0.0001`, nằm trong sàn nhiễu `0.0031`). Không được dùng F1 làm luận điểm chính chứng minh AI hơn rule.

**Lập luận phản biện đứng vững (đã đo trên REES46):**
1. **Rule viết tay thực tế rất kém:** Các rule con người hay tự viết cho F1 chỉ **`0.016 – 0.187`**. Để ra được cây sâu 3 (`0.8245`), vẫn phải dùng bộ máy quét lưới + chia fold train/test của Machine Learning để tìm ngưỡng tối ưu.
2. **Khác biệt về NĂNG LỰC (khả năng xếp hạng theo giá trị):** Rule nhị phân chỉ trả ra `0` hoặc `1`, không có xác suất liên tục hiệu chỉnh được nên không thể nhân với giá trị khách hàng để xếp hạng ưu tiên. Logistic Regression đạt AUC cao nhất (`0.7352`), và khi xếp hạng theo `expected_loss` trên ngân sách `K = 25..200`, giữ được doanh thu rủi ro cao gấp **`12.75× – 60.27×`** so với xếp theo xác suất thuần (và hơn hẳn chọn ngẫu nhiên trong tập bị rule gắn cờ).

---

## 3. "Có thể dựa vào hệ số `coef_` của Logistic Regression để giải thích feature nào quan trọng nhất không?"

**Phản biện: KHÔNG ĐƯỢC.**

`model_card.py` (`KNOWN_LIMITATIONS`) và `ablation.py` ghi rõ lý do:
- Bộ 11 đặc trưng có **đa cộng tuyến nặng** (đo tương quan Spearman: `frequency ↔ monetary = 0.877`, `days_since_last_activity ↔ recent_view_count = -0.847`, `category_diversity_viewed ↔ recent_view_count = 0.751`).
- Khi hai biến tương quan mạnh, Logistic Regression có thể chia trọng số tùy ý giữa chúng (đẩy biến này lên rất cao, dìm biến kia xuống gần 0 hoặc đảo dấu) mà tổng $z$ gần như không đổi.
- **Cách làm đúng:** Dù `classifier_bundle` vẫn lưu `uncalibrated_model` để đọc hướng `+`/`-` của `coef_`, muốn biết feature nào thực sự quan trọng phải dùng **`permutation_importance`** trên tập holdout (`ablation.py`), đo mức AUC sụt giảm khi xáo trộn từng cột độc lập.

---

## 4. "Sao phải dùng `class_weight='balanced'` rồi lại vá bằng `CalibratedClassifierCV(isotonic)`?"

**Phân tích hai mặt (`calibration.py`, `train.py`):**
- `class_weight="balanced"` ép tổng trọng số hai lớp bằng nhau (`50/50`), làm xác suất thô bị **thổi phồng hệ thống** so với tỷ lệ thật (đo trên synthetic: trung bình dự đoán `0.4217` vs thực tế `0.2420`, `ECE = 0.1797`).
- Dù biến đổi đơn điệu không làm đổi `AUC`, nó làm **méo thứ hạng `P × monetary`** vì xác suất bị co giãn phi tuyến.
- Bọc `CalibratedClassifierCV(method="isotonic", cv=5)` đưa ECE từ `0.1797` xuống `0.0391` mà giữ nguyên AUC.

**Điểm yếu kỹ thuật của Isotonic cần lưu ý:**
- Isotonic Regression học một hàm bậc thang không giảm nên có thể sinh các giá trị xác suất **trùng nhau (ties)** trên cùng một bậc thang (làm lệch rất nhẹ AUC nếu có nhiều ties), và dễ overfit hơn Platt scaling (`sigmoid`) khi dữ liệu train quá nhỏ.
- Để giảm rủi ro, `train.py` chạy `CalibratedClassifierCV` với `cv=5` lồng nhau và gắn cờ `"calibrated": True/False` vào bundle để `risk_scoring.effective_threshold()` tự động lùi về ngưỡng `0.5` nếu bước hiệu chỉnh thất bại.

---

## 5. "Gọi `churn_probability × monetary` là `expected_loss` (tổn thất kỳ vọng) có chuẩn không?"

**Phản biện trực diện (điểm rất dễ bị bắt bẻ khi bảo vệ):**

Về mặt toán học và kinh tế, **`churn_probability × monetary` KHÔNG phải số tiền thực tế cửa hàng sẽ mất trong tương lai**, vì 3 lý do:
1. **`monetary` là tiền ĐÃ THU trong quá khứ** (`SUM(total_amount)` của toàn bộ đơn `DELIVERED` trong `rfm.py`), không phải dự báo chi tiêu tương lai (Future CLV). Khách đã tiêu 10 triệu trong 2 năm qua và khách tiêu 10 triệu trong 1 tháng qua có giá trị tương lai mất đi rất khác nhau dù cùng `monetary`.
2. **Thiếu yếu tố hiệu quả can thiệp (`uplift`):** Một người có `P(churn) = 0.95` nhưng chắc chắn bỏ đi dù có ưu đãi thì giá trị cứu được thực chất bằng `0`.
3. **Thiếu chi phí khuyến mãi & biên lợi nhuận:** Tổn thất doanh thu khác với thiệt hại lợi nhuận ròng, và mỗi ưu đãi phát ra đều tốn chi phí.

**Cách bảo vệ trung thực:**
- Trong code, `monetary` đang đóng vai trò **đại lượng xấp xỉ (proxy)** cho giá trị khách hàng khi chưa có dữ liệu vòng phản hồi (Tầng 4).
- Giá trị `expected_loss` nên được diễn giải chính xác là **chỉ số ưu tiên theo giá trị lịch sử có trọng số rủi ro**, dùng để **xếp thứ hạng tương đối** trong ngân sách hữu hạn — **không** trình bày là *"cửa hàng sắp mất X triệu đồng"*.

---

## 6. "Dùng `MinMaxScaler` ở Classifier khi `days_since_last_activity` có giá trị mặc định `9999` có gây méo không?"

**Phân tích từ code (`assembler.py`, `train.py`):**
- Nhờ điều kiện lọc dân số `frequency >= 2` đơn `DELIVERED`, giá trị mặc định `recency = 9999` không xuất hiện trong tập train của classifier.
- Tuy nhiên, nếu một khách có `>= 2` đơn hàng nhưng **hoàn toàn không có bản ghi `user_events` nào trước `cutoff`**, cột `days_since_last_activity` vẫn nhận **`9999`**.
- Với `MinMaxScaler`, dải hoạt động bình thường (ví dụ `0–180` ngày) bị nén về `[0, ~0.018]`, còn trường hợp thiếu event nằm ở `1.0`. Dù Logistic Regression vẫn có thể coi đó như một bước nhảy phân biệt nhóm "mù hành vi", nó góp phần làm thang trọng số giữa các biến lệch nhau thêm (thêm một lý do nữa không nên đọc thẳng `coef_`). Đây là điểm có thể cân nhắc thử thay bằng `QuantileTransformer` hoặc cắt ngưỡng (winsorize/cap) ở các thử nghiệm nâng cấp sau.

---

## 7. "Cửa sổ nhãn `v2` (`120` ngày) làm mất 5 tháng dữ liệu gần nhất & Lệch phân bố theo thời gian"

- **Mất dữ liệu gần đây:** `CUTOFF_DAYS_AGO = [270, 240, 210, 180, 150]` khiến model mặc định chỉ học từ lát cắt cách hiện tại `5–9` tháng (vì phải chừa `120` ngày tương lai + `30` ngày đệm để quan sát nhãn). Thí nghiệm trên REES46 (`v3`) phải rút xuống `60` ngày vì tập dữ liệu thật chỉ dài ~`151` ngày.
- **Lệch base rate giữa Train và Test:** Vì test luôn nằm ở mốc cắt mới nhất còn train ở các mốc cũ hơn, tỷ lệ churn có xu hướng tăng dần theo mốc cắt (`16.1% → 28.8%` trên dữ liệu synthetic cũ) — khiến model luôn phải đối mặt với sự dịch chuyển tiên nghiệm (prior shift) theo thời gian.
