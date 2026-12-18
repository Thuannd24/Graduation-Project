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




---

## Phụ lục 2: Log Loss và phạt L2 (cốt lõi)

> **Nguồn:** `AI/forecast-service/app/training/train.py` (`_fit_classifier`, `C` mặc định `1.0`); thí nghiệm hiệu chỉnh REES46 ở `data/experiment-results/behavior_patterns/churn_design_choices_rees46_real.json`.

### 1. Cốt lõi: hóa đơn phạt có 2 dòng
Máy tìm bộ trọng số $w$ sao cho **tổng hóa đơn phạt nhỏ nhất**. Hai dòng phạt hai lỗi khác nhau và kéo ngược chiều:

| Dòng | Phạt lỗi gì | Muốn $w$ |
|---|---|---|
| **Log loss** | Đoán sai so với đáp án thật (nhất là tự tin mà sai) | Đủ lớn để khớp dữ liệu |
| **Phạt L2** $\tfrac12\sum w_j^2$ | $w$ quá lớn (cực đoan, học vẹt) | Nhỏ lại |

Hình dung: $w$ là núm vặn độ nhạy. *Giám khảo dữ liệu* (log loss) trừ điểm khi đoán sai nên muốn vặn to; *giám khảo thận trọng* (L2) trừ điểm khi vặn quá to. Máy chọn vị trí núm khiến tổng điểm trừ ít nhất.

### 2. Log loss
$$\text{loss} = -\big[\,y\ln\hat p + (1-y)\ln(1-\hat p)\,\big]$$

Khách thật sự rời bỏ ($y=1$): đoán $\hat p = 0{,}95$ phạt `0,05`; $0{,}5$ phạt `0,69`; $0{,}01$ phạt `4,61`. **Phạt sự tự tin sai, không chỉ phạt sai.** Dùng $-\ln$ vì ghép với sigmoid cho mặt phạt lồi (một đáy) và gradient lớn khi sai nhiều; đồng thời đây chính là $-\log$ likelihood (maximum likelihood).

### 3. Ví dụ tính tay (4 khách, 1 đặc trưng)
2 khách lâu chưa mua đều rời bỏ, 2 khách mới mua đều không rời bỏ; $z = w\cdot x$.

| $w$ | $P$ đoán khách lâu chưa mua | Log loss | L2 $=\tfrac12 w^2$ | **Tổng** |
|---|---|---|---|---|
| 0 | 50% | 2,77 | 0 | 2,77 |
| **1,0** | **73%** | 1,25 | 0,50 | **1,75** ← thấp nhất |
| 3 | 95% | 0,19 | 4,50 | 4,69 |
| 10 | 99,995% | 0,0002 | 50 | 50 |

Chỉ có log loss thì $w\to\infty$ (cực đoan); chỉ có L2 thì $w=0$ (không học). Cộng cả hai cân bằng ở $w\approx1$: có học nhưng không cực đoan.

### 4. Hàm mục tiêu thật của model
$$\min_w\ \tfrac12\lVert w\rVert^2 + C\sum_k \alpha_k\,\text{loss}_k \qquad (C=1{,}0)$$
- **$\alpha_k$ (`class_weight="balanced"`) không phải khoản phạt thứ ba**, chỉ là hệ số nhân làm đoán sai lớp thiểu số bị phạt nặng hơn.
- Hệ số chặn $w_0$ không bị phạt L2; $C$ không được tinh chỉnh (dùng mặc định).
- Log loss dùng để **huấn luyện**, AUC dùng để **đánh giá**.

### 5. Tham số $C$
$C$ là núm cân bằng hai dòng phạt: đứng trước log loss trong $\tfrac12\lVert w\rVert^2 + C\sum \text{loss}$ (còn gọi $\lambda = 1/C$ — nghịch đảo độ mạnh regularization).
- **$C$ lớn:** log loss nặng hơn → $w$ to, bám sát dữ liệu, dễ học vẹt.
- **$C$ nhỏ:** L2 nặng hơn → $w$ bị nén nhỏ, model khiêm tốn, đoán gần 50% hơn.

Ví dụ 4 khách ở mục 3, đổi $C$ (tìm $w$ làm hóa đơn nhỏ nhất, tính tay):

| $C$ | $w$ tối ưu | $P$ đoán khách lâu chưa mua |
|---|---|---|
| 0,1 | 0,18 | 54,5% |
| **1 (mặc định)** | **1,04** | **73,9%** |
| 10 | 2,65 | 93,4% |
| 100 | 4,5 | 98,9% |

- Code `_fit_classifier` **không truyền $C$**, dùng mặc định `C = 1.0` (model đã lưu: `C = 1.0`); dự án chưa tinh chỉnh.
- *Suy luận (chưa đo):* với hơn 31.000 dòng, log loss nặng hơn L2 rất nhiều nên $C = 1{,}0$ nhiều khả năng chỉ chịu tác động L2 nhẹ; muốn khẳng định phải thử đổi $C$ và xem AUC.

### 6. `class_weight="balanced"` làm xác suất lệch
- **Cơ chế:** nhân hệ số $\alpha = \dfrac{n}{2\,n_{\text{lớp}}}$ trước mỗi điểm log loss. REES46 (63,11% rời bỏ): lớp rời bỏ $\alpha \approx 0{,}79$, lớp còn lại $\alpha \approx 1{,}36$ → tổng trọng số mỗi lớp đều 50%.
- **Bản chất:** model học như thể tỉ lệ rời bỏ là 50/50 nên xác suất thô lệch. Chuyển về thế giới thật bằng cách nhân odds với $\pi/(1-\pi)$ ($= 1{,}711$ với $\pi = 0{,}6311$), tức cộng $\ln 1{,}711 = 0{,}537$ vào $z$.
- **Hệ quả:** mức lệch không đều ở các mức xác suất (P thật 0,90 → thô 0,84; 0,50 → 0,37) nên **AUC không đổi nhưng thứ hạng $P \times \text{monetary}$ đổi**. Ví dụ X (0,90; 10 triệu) và Y (0,50; 20 triệu): giá trị thật Y (10,0) > X (9,0), nhưng dùng xác suất thô thì X (8,4) > Y (7,4).
- **Số đo:** REES46 thô đoán `0,618` so với thực tế `0,688` (thấp); synthetic cũ `0,4217` so với `0,2420` (cao). AUC có và không `balanced`: `0,7354` và `0,7353`.

### 7. Câu hỏi phản biện
| Câu hỏi | Ý trả lời |
|---|---|
| Sao không dùng sai số bình phương? | Với sigmoid nó không lồi và học chậm đúng chỗ model sai mà tự tin; log loss lồi, một đáy, là likelihood của dữ liệu nhị phân |
| Có hai loại phạt à? | Đúng: log loss phạt đoán sai, L2 phạt $w$ quá lớn; `class_weight` chỉ là hệ số nhân |
| Vì sao xác suất ra bị lệch? | `class_weight="balanced"` đổi tiên nghiệm về 50/50. Trên REES46 (nền ~63%) model thô đoán thấp: `0,618` so với thực tế `0,688`; isotonic sửa ECE `0,081 → 0,035` |
| Log loss của model là bao nhiêu? | **Chưa đo.** Dự án đo ECE và Brier, chưa đo log loss làm chỉ số đánh giá |
| Sao không bỏ `balanced` cho khỏi phải hiệu chỉnh? | **Điểm yếu thật:** nền 63% không lệch nặng và AUC ngang nhau (0,7354 so với 0,7353), nên `balanced` không đem lại lợi ích đo được; **chưa đo** sai số hiệu chỉnh của bản không dùng `balanced`. Giữ nguyên vì isotonic dù sao cũng sửa lệch |
| $C$ để làm gì? | Cân bằng khớp dữ liệu (log loss) và giữ $w$ nhỏ (L2): $C$ lớn thì bám dữ liệu hơn và dễ cực đoan, $C$ nhỏ thì khiêm tốn hơn; đổi $C$ cũng làm xác suất ra gần 50% hơn hoặc cực đoan hơn (chồng lên bước hiệu chỉnh isotonic) |
| $C=1{,}0$ có tối ưu không? | Chưa tinh chỉnh; khác biệt giữa các thuật toán đã nhỏ hơn sai số đo (±0,0138) nên không đào sâu |

---

## Phụ lục 3: Ngưỡng xác suất (cốt lõi)

> **Nguồn:** `AI/forecast-service/app/training/train.py` (`_tune_threshold`, `_calibrated_oof`), `app/services/risk_scoring.py` (`effective_threshold`), kết quả REES46 (`retrain_rees46_real.json`, mục `threshold_tuning`).

### 1. Ngưỡng để làm gì
Đổi xác suất thành quyết định có/không: **$P \ge$ ngưỡng thì coi là "có nguy cơ"**. Dùng ở tầng 1 của phễu (cùng điều kiện phân khúc `At Risk`).

### 2. Tính từ đâu
- **Dữ liệu:** xác suất (đã hiệu chỉnh) của khách ở tập kiểm tra từng fold, gộp lại (~10.500 khách) — khách model chưa từng thấy lúc học nên không bị làm đẹp.
- **Cách tính:** thử ngưỡng từ 0,05 đến 0,95 (bước 0,01); mỗi ngưỡng tính precision, recall và $F1 = \dfrac{2PR}{P+R}$; **chọn ngưỡng có F1 cao nhất**, lưu cùng model (khi chấm điểm đọc từ model, không đặt cứng).
- **Ví dụ 8 khách** (xác suất → thật): `0,9→1`, `0,8→1`, `0,7→0`, `0,6→1`, `0,5→1`, `0,4→0`, `0,3→1`, `0,2→0` (5 người rời bỏ thật):

| Ngưỡng | Precision | Recall | F1 |
|---|---|---|---|
| 0,65 | 0,67 | 0,40 | 0,50 |
| 0,45 | 0,80 | 0,80 | 0,80 |
| **0,25** | 0,71 | 1,00 | **0,83** |
| 0,15 | 0,63 | 1,00 | 0,77 |

- **REES46:** ngưỡng **0,38** cho recall `96,5%`, precision `72,1%`, F1 `0,825`; ngưỡng mặc định 0,5 cho `89,0%` / `75,0%` / `0,814`. Hạ ngưỡng → bắt nhiều hơn nhưng báo nhầm nhiều hơn.
- Tính **trên thang đã hiệu chỉnh** (trên điểm thô cho ~0,34). F1 gần như phẳng trong khoảng 0,30–0,46 (0,821–0,825).
- **Lưu ý:** tỉ lệ nền 63–69% nên ngưỡng 0,38 cho qua ~92% khách trong tập kiểm tra → bản thân nó lọc rất ít; phần lọc thật nằm ở các tầng sau (điều kiện bỏ giỏ 24 giờ, ngân sách).

### 3. Câu hỏi phản biện
| Câu hỏi | Ý trả lời |
|---|---|
| Ngưỡng để làm gì? | Đổi xác suất thành quyết định có/không (tầng 1 của phễu) |
| Ngưỡng tính thế nào? | Thử 0,05–0,95 trên khách tập kiểm tra chưa từng thấy, chọn ngưỡng cho F1 cao nhất; lưu cùng model |
| Sao 0,38 mà không 0,5? | Hạ ngưỡng bắt được nhiều khách rời bỏ hơn (96,5% so với 89,0%) đổi lại precision giảm nhẹ (72,1% so với 75,0%); chấp nhận được vì phía sau còn các tầng lọc |
| Sao chọn theo F1? | F1 cân bằng bắt đủ và báo đúng. **Hạn chế:** F1 không tính chi phí voucher hay giá trị khách, nên ngưỡng tối ưu F1 chưa chắc tối ưu về kinh doanh |
| Ngưỡng có nhạy không? | Không: F1 phẳng trong khoảng 0,30–0,46, chọn 0,38 hay 0,40 khác biệt rất nhỏ |
| Ngưỡng có lọc được nhiều không? | **Điểm yếu thật:** chỉ lọc ~8% khách (92% vượt ngưỡng) vì tỉ lệ rời bỏ nền cao; lọc thực sự đến từ các tầng sau |
| Vì sao tính trên thang đã hiệu chỉnh? | Ngưỡng tính trên điểm thô (~0,34) sai khi áp lên model đã hiệu chỉnh; code gắn cờ `calibrated` và lùi về 0,5 nếu model chưa hiệu chỉnh |
| Ngưỡng có đặt cứng trong code không? | Không: lưu cùng model và mỗi lần huấn luyện tính lại (đo từng thay đổi: nhãn v1 → 0,24, nhãn v2 → 0,26) |

---

## Phụ lục 4: Bộ Q&A cho hội đồng hệ thống/backend (mức khái niệm)

> Hội đồng chuyên hệ thống, không hỏi toán. Mỗi câu: **kết luận trước, lý do sau**. Phần nào chưa đo thì nói thẳng "chưa đo".

| Câu hỏi | Ý trả lời |
|---|---|
| Xác suất P có đúng không? Kiểm tra thế nào, sao không phải "chấm bài trên đề đã học"? | Chia dữ liệu **theo khách** (Grouped CV): một khách không nằm đồng thời ở tập học và tập kiểm tra. Mọi số đo lấy trên khách **chưa từng thấy**; bước hiệu chỉnh cũng khớp lại trong từng fold. Kết quả: lệch trung bình (ECE) `0,081 → 0,035`, Brier `0,191 → 0,184`. **Hạn chế:** `cv=5` bên trong bước hiệu chỉnh chưa tách theo khách (chưa đo ảnh hưởng) |
| P = 0,9 nghĩa là gì? | Khoảng **90% khách có điểm tương tự đã rời bỏ**. Đây là xác suất của nhóm giống người đó, không khẳng định chắc cho riêng một người. "Khớp cụm At Risk" là việc của K-Means, không phải của P |
| AUC 0,735 là tốt hay dở? | Mức **vừa phải**. AUC đo xếp đúng thứ tự ai rủi ro hơn; ECE/Brier đo con số P có đúng. Cần cả hai. Dùng được vì giá trị nằm ở **xếp hạng theo ngân sách**, và phía sau còn các tầng lọc |
| Sao chọn Logistic Regression mà không dùng mô hình mạnh hơn? | Đã thử **9 thuật toán khác** trên cùng bộ fold: nhóm boosting/RF chỉ nhỉnh `+0,0014 → +0,0082` AUC, **nằm trong sàn nhiễu `±0,0138`**; SVM, KNN, Naive Bayes, cây đơn **kém hơn** (`-0,012 → -0,026`). Giới hạn nằm ở **thông tin của 11 đặc trưng**, không ở mô hình. LR: ít tham số, nhanh, ít quá khớp, giải thích được |
| Sao cần 2 mô hình? | Làm hai việc khác nhau. **K-Means** (không giám sát) chia khách thành phân khúc để hiểu và diễn giải. **Logistic Regression** (có giám sát) cho **xác suất rời bỏ riêng từng khách** để xếp hạng và tính tiền |
| Nhãn "rời bỏ" định nghĩa thế nào? | Khách đã mua lặp lại (≥ 2 đơn giao thành công) mà **không đặt đơn nào** trong cửa sổ tương lai: 120 ngày theo cấu hình mặc định, 60 ngày với REES46 vì dữ liệu chỉ dài ~151 ngày. Đã kiểm tra 11 đặc trưng vẫn đủ cho cả mốc 60 và 120 ngày |
| Dữ liệu lấy từ đâu, có phải dữ liệu giả không? | Hành vi và giao dịch lấy từ **REES46 thật (12/2019 → 4/2020)**, chuyển sang lược đồ của hệ thống (`10.501` khách, `31.458` dòng panel). Bộ sinh giả lập chỉ dùng cho unit test, không dùng để huấn luyện. Hai đặc trưng huỷ đơn và dùng voucher nguồn này không có nên model không dùng (hệ số bằng 0) |
| AI mang lại giá trị gì cho kinh doanh? | Xếp theo **`P × monetary`** thay vì chỉ xác suất: với ngân sách giữ chân K = 25..200 khách, giữ được doanh thu rủi ro gấp **`12,75× → 60,27×`**. Trình bày dưới dạng **tỉ lệ**, không neo số tiền tuyệt đối (tỉ giá giả định 25.000) |
| `P × monetary` có phải số tiền sẽ mất không? | **Không.** `monetary` là tiền **đã thu** trong quá khứ, dùng làm **đại lượng thay thế** cho giá trị khách. Đây là điểm ưu tiên để xếp hạng tương đối, không phải "cửa hàng sắp mất X triệu". Thiếu thêm khả năng khách quay lại nhờ ưu đãi và chi phí ưu đãi (chưa có dữ liệu phản hồi) |
| Model mới huấn luyện xong có tự thay model cũ không? | Không. Có **cổng kiểm tra** (giống quality gate khi triển khai): với cùng định nghĩa nhãn, model mới chỉ được thay khi `AUC_mới ≥ AUC_cũ − độ lệch chuẩn của model cũ`. Cả hai model (K-Means và Logistic Regression) luôn cùng được thay hoặc cùng giữ, không lệch phiên bản |
| Điểm yếu lớn nhất của phần AI? | (1) Chỉ ~8% khách bị ngưỡng loại, lọc thật nằm ở tầng sau. (2) `monetary` là tiền đã thu. (3) Chưa có dữ liệu phản hồi để đo hiệu quả ưu đãi. (4) Không đọc được độ quan trọng của đặc trưng trực tiếp từ hệ số (các đặc trưng tương quan mạnh) |
| (Nếu bị hỏi thẳng) K-Means có làm tăng độ chính xác không? | **Không tăng.** Đã đo: kết hợp "At Risk **và** P ≥ 0,38" (4.157 người) có precision `85,5%`, còn chọn 4.157 người có P cao nhất cho `86,6%`. K-Means có giá trị ở **diễn giải và phân khúc**, không phải ở độ chính xác. `k = 4` có căn cứ: cho chênh lệch tỉ lệ rời bỏ giữa các cụm lớn nhất, cụm At Risk ổn định (Jaccard TB `0,96` qua 10 lần chạy) |

---

## Phụ lục 5: AUC và ECE (cốt lõi)

> **Nguồn số:** `data/experiment-results/behavior_patterns/retrain_rees46_real.json` (AUC, F1, xếp hạng) và `churn_design_choices_rees46_real.json`, mục `E5_calibration` (ECE, Brier).

### 1. Hai chỉ số, hai câu hỏi khác nhau
| Chỉ số | Trả lời câu hỏi | Cách đọc | Số của đồ án |
|---|---|---|---|
| **AUC** | Người rời bỏ thật có được xếp **cao hơn** người ở lại không? | Trong 100 cặp (một người rời bỏ, một người ở lại), mô hình xếp đúng ~73 cặp. 0,5 = ngẫu nhiên, 1 = hoàn hảo. Chỉ nhìn **thứ tự**, không nhìn giá trị P | `0,735 ± 0,014` |
| **ECE** | Con số **P có khớp thực tế** không? | Gom khách theo P thành nhóm, so P trung bình với tỉ lệ rời bỏ thật của nhóm, lấy độ lệch trung bình. 0 = khớp hoàn toàn | `0,0814 → 0,0353` (sau isotonic) |

- **AUC không nằm trong luồng chấm điểm khách**, nó chỉ là bảng điểm dùng lúc huấn luyện (so 10 thuật toán, cổng thay model). Khách mới chưa có kết quả thật thì không tính được.
- **AUC cao không đảm bảo P đúng:** isotonic làm ECE giảm `0,0814 → 0,0353` mà AUC gần như không đổi (`0,7352 → 0,7350`), vì hiệu chỉnh chỉ đổi giá trị P, không đổi thứ tự.
- **Người rời bỏ thật không cần có P gần 1:** nhóm P = 0,8 thì khoảng 80% rời bỏ, người rời bỏ trong nhóm đó vẫn mang P = 0,8.

### 2. Cặp Q&A
**Hội đồng:** Em nói xác suất của mô hình đáng tin. Làm sao em chứng minh? Cho xem một con số và nói nó nằm trong file nào.

**Trả lời:** "Em dùng hai chỉ số. AUC `0,735`: trong 100 cặp một người rời bỏ và một người ở lại, mô hình xếp đúng khoảng 73 cặp. ECE: P của mô hình lệch thực tế trung bình `8,1%`, sau hiệu chỉnh isotonic còn `3,5%`. Cả hai đo trên khách chưa từng thấy lúc học (`eval_protocol = grouped_cv__user_disjoint__train_on_earlier_cutoffs`; file còn lưu sẵn bản chung khách để đối chiếu, AUC gần như bằng nhau). ECE nằm trong `churn_design_choices_rees46_real.json`, AUC nằm trong `retrain_rees46_real.json`."

### 3. Quy trình tính (từ code)

> **Nguồn:** `AI/forecast-service/app/training/train.py` (`_evaluate_grouped_cv`, `_score`), `calibration.py` (`_reliability_curve`, `_ece`).

**AUC** (dùng `roc_auc_score` của scikit-learn):
1. Lấy mốc thời gian **mới nhất** làm tập kiểm tra; các mốc **cũ hơn** làm tập học.
2. Chia khách mốc mới thành 5 phần (chia giữ tỉ lệ nhãn). Mỗi lần một phần là tập kiểm tra, khách phần đó **bị loại hẳn** khỏi tập học.
3. Học mô hình trên tập học, cho P với khách kiểm tra (`predict_proba`).
4. So P với **nhãn thật** (có đặt đơn trong 60 ngày sau mốc không), tính AUC của lần chia đó.
5. Lặp 5 lần, lấy trung bình và độ lệch chuẩn: `0,7354 ± 0,0138`.

**ECE** (10 nhóm đều theo P: `[0;0,1)`, `[0,1;0,2)`, ...):
1. Gộp P của khách kiểm tra từ cả 5 lần chia (mỗi khách xuất hiện đúng 1 lần, ~10.501 khách). Với bản hiệu chỉnh, bước hiệu chỉnh khớp lại **trong tập học của từng lần chia**, không dùng dữ liệu toàn bộ.
2. Xếp khách vào 10 nhóm theo P.
3. Mỗi nhóm lấy **P trung bình** và **tỉ lệ rời bỏ thật**, tính độ lệch tuyệt đối giữa hai số.
4. ECE = trung bình độ lệch của các nhóm, **có trọng số theo số khách mỗi nhóm**: $\text{ECE} = \dfrac{\sum_b n_b \cdot |P̄_b - y̅_b|}{N}$.

**Điểm khác nhau của hai quy trình:** AUC tính riêng từng lần chia rồi lấy trung bình; ECE tính một lần trên P đã gộp. AUC chỉ dùng thứ tự P, ECE dùng giá trị P.

### 4. Lỗi đã mắc khi tập trả lời
- Nói "AUC 0,73 là lấy đúng 7/10 khách rời bỏ" (đó là **recall**, không phải AUC).
- Nói "ECE cho thấy AUC lệch" (ECE đo **P** lệch thực tế).
- Dùng số 6,7% (số trong ví dụ minh họa) thay vì số thật `3,5%`.
- Quên nêu **đo trên dữ liệu nào** và **số nằm ở file nào**.

---

## Phụ lục 6: Sau khi chia tập học/kiểm tra, mỗi lần chấm làm gì (cốt lõi)

> **Nguồn:** `AI/forecast-service/app/training/train.py` (`_evaluate_grouped_cv` dòng 457-541, `_fit_classifier` dòng 314-330, `_score` dòng 440-447).

### 1. Bốn bước của mỗi lần chấm (lặp 5 lần)
| Bước | Việc | Code |
|---|---|---|
| 1 | Chuẩn hóa 11 đặc trưng về thang 0–1 (`MinMaxScaler`), khớp **chỉ trên tập học** | `train.py:326-327` |
| 2 | Học trọng số w bằng `LogisticRegression(class_weight="balanced", max_iter=1000)` | `train.py:328-329` |
| 3 | Cho P thô với khách kiểm tra: `clf.predict_proba(scaler.transform(fold_test[columns]))` | `train.py:499-500` |
| 4 | Chấm lần này (precision, recall, F1 ở ngưỡng 0,5, AUC), gom P và nhãn thật vào bảng chung | `train.py:503`, `440-447`, `514-523` |

Sau 5 lần: lấy trung bình ± độ lệch chuẩn (`train.py:534-537`). **Chưa có isotonic và ngưỡng ở giai đoạn này**; hai việc đó làm sau trên bảng P đã gom (hiệu chỉnh trước, ngưỡng sau).

### 2. Cơ chế chuẩn hóa `MinMaxScaler`
- Công thức mỗi cột: $x' = \dfrac{x - \min}{\max - \min}$; nhỏ nhất thành 0, lớn nhất thành 1.
- `fit_transform` ở tập học (`train.py:327`): đo min/max **trên tập học** rồi áp công thức.
- Tập kiểm tra chỉ `transform` (`train.py:500`): dùng đúng min/max của tập học, **không** đo lại. Đo lại trên tập kiểm tra là dùng thông tin của khách chưa từng thấy.
- Vì sao cần: phạt L2 cộng bình phương các w nên phụ thuộc thang của đặc trưng; cùng một thang thì phạt công bằng giữa các đặc trưng.

### 3. Ghi chú: giá trị tập kiểm tra vượt max của tập học
- Khách kiểm tra có giá trị lớn hơn max của tập học sẽ ra x' **lớn hơn 1** (ví dụ `frequency = 14` khi max học là 12 và min là 2: `(14−2)/10 = 1,2`). MinMaxScaler mặc định **không cắt** về [0, 1].
- Logistic Regression là mô hình tuyến tính nên cứ **ngoại suy theo đường thẳng**: giá trị vượt càng xa thì $z$ càng lệch xa, P càng cực đoan. Không gây lỗi chạy, nhưng có thể làm P của khách đó kém đáng tin.
- **Chưa đo:** chưa kiểm tra có bao nhiêu khách kiểm tra vượt max của tập học, và ảnh hưởng tới AUC/ECE. Khi chấm điểm khách thật (thang khớp trên toàn bộ dữ liệu học) cùng vấn đề này xảy ra với khách có giá trị lớn hơn mọi khách trong tập học.
- Liên quan: mục 6 phía trên (giá trị mặc định 9999 làm max của `days_since_last_activity` rất lớn, nén các giá trị bình thường về sát 0).
- Hướng cải thiện có thể cân nhắc: cắt (clip) về [0, 1] hoặc dùng `QuantileTransformer`; chưa thử.

---

## Tiến độ học (cập nhật 2026-12-09)

| Trạng thái | Nội dung |
|---|---|
| **Đã xong (đã xác nhận hiểu)** | Model 1 K-Means; Logistic Regression: hai bước `z` rồi sigmoid, log loss, phạt L2; chọn ngưỡng xác suất (Phụ lục 3); AUC và ECE (Phụ lục 5, đã tập trả lời một lượt, còn mắc lỗi nhầm số) |
| **Đã học, chưa xác nhận** | Gradient (điều chỉnh $w$ theo độ dốc), tham số $C$, `class_weight="balanced"` làm xác suất lệch; hiệu chỉnh isotonic (đã qua: vì sao cần sửa, bảng tra điểm thô → xác suất thật, xác suất nhóm vs từng người; chưa học kỹ cách gộp khối vi phạm PAV) |
| **Đã có Q&A, chưa tập trả lời** | Phụ lục 4: các câu hội đồng mức khái niệm (kiểm chứng P, vì sao Logistic Regression, vì sao 2 mô hình, nhãn, dữ liệu, giá trị kinh doanh, `expected_loss`, cổng thay model, điểm yếu) |
| **Chưa học sâu** | Đọc hệ số `coef_` và permutation importance (mới có Q&A mục 3 phía trên); `MinMaxScaler` với giá trị mặc định 9999 (mục 6) |

**Lỗi hay mắc khi trả lời (rút từ buổi tập):** (1) sai thứ tự: phải hiệu chỉnh isotonic **trước**, chọn ngưỡng **sau**; (2) quên phạt L2, và nhầm `class_weight` là khoản phạt (thực ra là hệ số nhân theo từng mẫu); (3) nói `balanced` "cần khi data nhiều" (thực ra phụ thuộc mức mất cân bằng lớp); (4) nói "AUC không quan trọng" (AUC đo xếp hạng, ECE đo độ đúng của P, cần cả hai); (5) nhầm P = 0,9 với "khớp cụm At Risk".

**Điểm mở, chưa kiểm chứng (cần chuẩn bị khi phản biện):**
- Hệ số `days_since_last_activity` trong model production rất nhỏ (thang chuẩn hóa tới 9999), trong khi permutation importance nói đặc trưng này áp đảo; có thể hai con số đo trên hai model khác nhau (bản fold và bản fit toàn bộ).
- `cv=5` bên trong `CalibratedClassifierCV` là chia fold thường, không tách theo khách hàng; ảnh hưởng tới model production chưa được kiểm chứng (số đo ECE khi đánh giá vẫn sạch).
- Doanh thu bao phủ K = 25: isotonic `9,0%` so với Platt `5,3%` dù ECE ngang nhau; mới có giả thuyết (isotonic gom khách điểm cao về xác suất sát 1 nên `monetary` quyết định thứ hạng), chưa đo.
- Chưa đo log loss làm chỉ số đánh giá; chưa đo sai số hiệu chỉnh của bản không dùng `class_weight="balanced"`.
