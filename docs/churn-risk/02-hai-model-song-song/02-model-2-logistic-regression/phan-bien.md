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

---

## Phụ lục nền tảng: Bản chất Logistic Regression (dùng làm gốc giải thích)

### 1. Logistic Regression giải bài toán gì?
Nó giải bài toán **phân loại nhị phân có kèm xác suất**:
- Đầu vào: một loạt thông số của một người ($x_1, x_2, \dots, x_n$).
- Đầu ra cần có: nhãn **Có / Không** ($1$ hoặc $0$, ví dụ *Churn / Không Churn*) và quan trọng hơn là **xác suất $P$ nằm từ `0%` đến `100%`** ($0 < P < 1$).
*(Nếu dùng đường thẳng Linear Regression $\hat{y} = w_0 + w_1 x_1$, kết quả có thể ra `1.7` hoặc `-0.5` — không thể gọi là xác suất được.)*

### 2. Cơ chế 2 bước bên trong Logistic Regression

```text
  Các đặc trưng (x₁, x₂, ..., xₙ)
        │
        ▼  [Bước 1: Cộng trọng số tuyến tính]
  Điểm rủi ro tổng hợp z = w₀ + w₁x₁ + w₂x₂ + ... + wₙxₙ    (z ∈ (-∞, +∞))
        │
        ▼  [Bước 2: Ép qua hàm Sigmoid σ(z)]
  Xác suất P(y=1 | x) = 1 / (1 + e^(-z))                     (P ∈ (0, 1))
```

- **Bước 1 — Tính điểm thô $z$ (Log-odds):** mỗi thông số $x_i$ nhân với trọng số $w_i$ ($w_i > 0$ kéo rủi ro lên, $w_i < 0$ kéo xuống).
- **Bước 2 — Hàm Sigmoid $\sigma(z) = \frac{1}{1 + e^{-z}}$:** nén mọi giá trị $z \in (-\infty, +\infty)$ mượt vào $(0, 1)$ ($z = -5 \rightarrow 0.007$; $z = 0 \rightarrow 0.500$; $z = +5 \rightarrow 0.993$).

### 3. Ví dụ tính tay siêu nhỏ
Giả sử chỉ xét 2 thông số và model học được:

$$
z = -1.0 + 0.05 \times \text{recency} - 0.30 \times \text{frequency}
$$

- **Khách A** (`recency = 10`, `frequency = 8`): $z = -2.9 \implies P \approx \mathbf{5.2\%}$ (an toàn).
- **Khách B** (`recency = 80`, `frequency = 2`): $z = +2.4 \implies P \approx \mathbf{91.7\%}$ (rất dễ rời bỏ).
- **Về mặt hình học:** $z = 0$ là một đường thẳng / siêu phẳng chia không gian thành 2 nửa; càng nằm xa mặt phẳng về phía nào thì xác suất càng tiệm cận $1$ hoặc $0$.

### 4. Ý nghĩa của Log-odds & Cách model học trọng số (Log Loss)
- **Log-odds:** với $\text{odds} = \frac{P}{1 - P}$, biến đổi ngược Sigmoid cho $\ln\left(\frac{P}{1 - P}\right) = z = w_0 + \sum w_i x_i$. Vì vậy việc đặt `class_weight="balanced"` làm dịch chuyển $w_0$ (cộng hằng số vào $z$), tương đương nhân `odds` với một hằng số ở bước Calibration.
- **Cách học trọng số (Log Loss / Binary Cross-Entropy):**
  - Nếu nhãn thật $y = 1$: phạt $-\ln(\hat{p})$ (đoán $\hat{p} = 0.01$ bị phạt rất nặng $\approx 4.61$; đoán $\hat{p} = 0.95$ phạt nhẹ $\approx 0.05$).
  - Nếu nhãn thật $y = 0$: phạt $-\ln(1 - \hat{p})$.
  - Hàm Log Loss của Logistic Regression là **hàm lồi (convex)** có đúng 1 đáy duy nhất, nên bộ giải (`lbfgs`) luôn hội tụ về nghiệm tối ưu toàn cục, không phụ thuộc hên xui điểm khởi tạo.

### 5. Ghi chú từng bước trong vòng lặp tối ưu `fit()`
- **Bước 1 (Tính dự đoán $\hat{p}$ từ $w$ hiện tại):**
  - **Bản chất:** Ở vòng lặp đầu tiên khi khởi tạo $w = 0$, toàn bộ khách hàng đều ra $z = 0 \implies \hat{p} = \sigma(0) = 0.5$ (**bằng nhau hết** — trung lập 50/50, tránh lỗi $\ln(0) = -\infty$). Nhưng ngay khi qua Bước 3 (ghép $\hat{p}_k$ với đáp án thật $y_k$ và đặc trưng $x_{k,i}$ để tính gradient), các trọng số $w$ sẽ được hiệu chỉnh tách khỏi `0`, khiến từ vòng 2 trở đi $\hat{p}_k$ của từng khách hàng khác nhau rõ rệt.
  - **Mục đích:** Tạo ra danh sách dự đoán $\hat{p}_1, \dots, \hat{p}_N$ để **cung cấp dữ kiện đầu vào cho Bước 2** (chấm điểm sai số Log Loss).
- **Bước 2 (Tính tổng Log Loss + phần phạt L2):**
  $$J(w) = -\sum_{k=1}^{N} \alpha_{y_k}\Big[ y_k \ln(\hat{p}_k) + (1 - y_k)\ln(1 - \hat{p}_k) \Big] + \frac{1}{2C}\sum_{j=1}^{11} w_j^2$$
  - **Vì sao dùng công thức này:**
    1. Không đếm đúng/sai `0/1` vì tạo bề mặt bậc thang phẳng lì, không biết nhích $w$ thế nào cho tốt hơn (`0.51` và `0.99` đều bị tính là 0 lỗi).
    2. Dùng `-ln(...)` thay vì bình phương `(y - p_hat)^2` vì phạt tăng vọt lên $\infty$ khi tự tin đoán sai (`0.01 -> 4.61`, `0.0001 -> 9.21`), đồng thời khi ghép với Sigmoid tạo thành **hàm lồi trơn có đúng 1 đáy duy nhất**. Dấu `-` ở trước dùng để lật giá trị âm của $\ln(p)$ ($0 < p < 1$) thành số dương; hai cụm `y*ln(p)` và `(1-y)*ln(1-p)` là cách viết gộp `if/else` cho 2 nhãn.
    3. $\alpha_{y_k}$ (`class_weight="balanced"`) phạt nặng hơn khi đoán sai lớp thiểu số, tránh model bỏ mặc nhóm ít.
    4. Phạt L2 ($\frac{1}{2C}\sum w_j^2$) đánh thuế bình phương lên độ lớn $w_j$ để tránh model vặn trọng số lên quá lớn gây vách đá dựng đứng (overfit).
  - **Bản chất con số $J(w)$ thu được:** Là **1 con số thực dương duy nhất** (chỉ dùng nội bộ lúc train) đại diện cho *"tổng hóa đơn tiền phạt (sai số đoán + độ cồng kềnh trọng số)"* — tức **độ cao hiện tại** trên cái bát tối ưu.
  - **Mục đích sử dụng:** Làm hàm gốc để Bước 3 tính độ dốc (gradient), làm cảm biến kiểm tra xem bước nhảy mới có hạ thấp được sai số không (line search), và làm tín hiệu báo đã chạm đáy cho Bước 4 (`tol`).
- **Tóm tắt tổng thể vòng lặp `fit()` (chốt bản chất & ranh giới `train` vs `test`):**
  > Model dựa vào **bộ `train`** để học ra bộ trọng số $w^*$ tối ưu rồi lưu lại thành model để dùng (còn bộ `test` bị khóa kín, chỉ dùng sau cùng để chấm điểm trên người dùng chưa từng gặp):
  > - **Bước 1:** Khởi tạo bộ $w$ ban đầu (thực tế `lbfgs` đặt $w = 0 \implies \hat{p} = 0.5$) để tính danh sách dự đoán $\hat{p}$ trên bộ `train`.
  > - **Bước 2:** Tính tổng `Log Loss + Phạt L2` trên bộ `train` (Log Loss đo độ đoán sai; phạt L2 hãm không cho $w$ phình quá to gây vách đá dựng đứng / học vẹt; tham số `class_weight="balanced"` tham gia tại đây để cân bằng sức nặng 2 lớp trên tập `train`).
  > - **Bước 3:** Dựa vào **độ dốc (gradient)** và **độ cong** của hàm phạt ở Bước 2 để điều chỉnh lại $w$, rồi lặp lại `Bước 1 → 2 → 3` cho tới khi tổng `Log Loss + Phạt L2` đạt **min** (bước thay đổi nhỏ hơn `tol = 1e-4` hoặc chạm `max_iter = 1000`) $\implies$ chốt bộ $w^*$ cuối cùng làm model.




