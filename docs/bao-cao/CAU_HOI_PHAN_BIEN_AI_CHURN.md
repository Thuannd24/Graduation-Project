# Câu hỏi phản biện AI Churn Risk (Logistic Regression)

Tài liệu ôn tập bảo vệ đồ án dành cho dân Backend/Hệ thống — tập trung vào mô hình **Logistic Regression (`churn_classifier`)**.
Nguyên tắc viết: **loại bỏ thuật ngữ hàn lâm dễ bị xoáy**, chỉ giữ các khái niệm cốt lõi kèm giải thích 1–2 câu để tự tin trả lời nếu hội đồng hỏi tới.

---

## Phần 0: Giải thích nhanh các khái niệm cốt lõi có trong bài (Hỏi tới là trả lời được ngay)

| Khái niệm | Giải thích gọn (1–2 câu đủ phản biện) |
|---|---|
| **Logistic Regression** | Mô hình phân loại nhị phân: cộng điểm có trọng số từ các đặc trưng khách hàng, rồi nén thành **xác suất rời bỏ từ `0` đến `1`** (không chỉ trả Có/Không). |
| **AUC** | Thước đo khả năng **xếp hạng** (từ `0.5` đến `1.0`): lấy ngẫu nhiên 1 khách sắp bỏ và 1 khách ở lại, xác suất model chấm điểm cho người sắp bỏ cao hơn là bao nhiêu. Không phụ thuộc ngưỡng cắt. |
| **Precision / Recall / F1** | Tại 1 ngưỡng cắt: **Precision** = tỉ lệ báo đúng trong số bị gắn cờ (tránh phát nhầm voucher); **Recall** = tỉ lệ bắt được trong số thực sự rời bỏ (tránh bỏ sót); **F1** = điểm cân bằng giữa hai chỉ số trên. |
| **Sàn nhiễu (`±0.0138`)** | Khi chạy đánh giá trên 5 phần dữ liệu khác nhau, điểm AUC tự dao động khoảng `±0.0138`. Nếu model/đặc trưng mới chỉ tăng ít hơn mức dao động này thì chưa đủ bằng chứng nói nó tốt hơn thật. |
| **Đánh giá tách user + theo thời gian** | Cách chia tập kiểm tra công bằng: học từ dữ liệu **cũ hơn** của **nhóm khách này**, kiểm tra trên dữ liệu **gần hơn** của **nhóm khách khác hẳn** — tránh model "nhớ mặt khách cũ" hoặc nhìn trộm tương lai. |
| **Chuẩn hóa `[0, 1]` (`MinMaxScaler`)** | Đưa toàn bộ 11 đặc trưng về cùng thước đo `0` đến `1`, tránh việc biến giá trị hàng chục triệu (`monetary`) đè bẹp biến giá trị nhỏ (`frequency`, `cancel_rate`). |
| **`class_weight="balanced"` & Hiệu chỉnh `Isotonic`** | `balanced` ép model coi hai lớp ngang nhau (50/50) lúc học để không thiên vị nhóm đông $\rightarrow$ làm xác suất bị lệch khỏi tỉ lệ thật. `Isotonic` là bước uốn lại xác suất đầu ra sao cho khớp tỉ lệ rời bỏ thực tế ngoài đời. |
| **Thử xáo trộn cột** *(Permutation Importance)* | Cách đo biến nào quan trọng thật: xáo ngẫu nhiên giá trị của 1 cột trên tập kiểm tra xem `AUC` tụt bao nhiêu. Dùng cách này thay cho nhìn trọng số trực tiếp vì các biến như `số đơn` và `tổng tiền` thường đi cùng nhau, dễ chia trọng số lẫn lộn. |

---

## Câu 1: Tại sao lại chọn Logistic Regression mà không chọn mô hình khác? Bằng chứng cho việc đó?

### 1. Câu trả lời ngắn gọn (3 luận điểm chốt chặt)
1. **Không chọn mô hình phức tạp hơn (Random Forest, CatBoost, XGBoost, LightGBM, GradientBoosting)** vì thực nghiệm trên dữ liệu thật (REES46) cho thấy mức tăng **AUC** của chúng chỉ từ **`+0.0014` đến `+0.0082`**, hoàn toàn **nằm trong sàn nhiễu (`±0.0138`)** — tức không có bằng chứng thống kê cho thấy chúng tốt hơn. Với hệ thống web backend, không đáng đánh đổi sự đơn giản, tốc độ và tính ổn định của Logistic Regression lấy mức chênh lệch nằm trong nhiễu.
2. **Không chọn các thuật toán cổ điển khác (SVM, Decision Tree đơn, KNN, Naive Bayes)** vì tất cả đều **kém hơn Logistic Regression** về AUC (`-0.0122` đến `-0.0255`), trong đó SVM chạy mất `411,8 giây`.
3. **Không chọn Rule `if-else`** vì rule viết tay có F1 rất thấp (`0.0162–0.1870`). Ngay cả cây quyết định tốt nhất do máy dò ra có F1 ngang ngửa model (`0.8245` vs `0.8244`), rule cứng chỉ trả ra Có/Không, **không có xác suất liên tục** để nhân với giá trị khách hàng khi ngân sách voucher bị giới hạn.

### 2. Bằng chứng thực nghiệm trực tiếp trong repo

#### Bằng chứng A: Đối chứng 10 thuật toán ML
- Nguồn: `data/experiment-results/algorithm_comparison_full_real.log` (cùng 5 lần chia tách user + theo thời gian, `31.458` dòng / `10.501` khách trên REES46 thật, sàn nhiễu `0.0138`).
- Lưu ý: dùng **AUC** làm thước đo so sánh chung vì AUC không phụ thuộc ngưỡng cắt (ở file log này, baseline LR đo F1 ở ngưỡng mặc định `0.50` chưa hiệu chỉnh là `0.7643`, còn 9 thuật toán kia tự chọn ngưỡng tối ưu theo từng lần chia).

| Thuật toán | AUC | Chênh lệch AUC vs LR | Thời gian chạy | Kết luận |
|---|---:|---:|---:|---|
| **Logistic Regression (đang dùng)** | **0.7354 ± 0.0138** | — | — | **Giữ** |
| Random Forest | 0.7436 | +0.0082 | 4,6s | Loại (< sàn nhiễu `0.0138`) |
| CatBoost | 0.7430 | +0.0076 | 23,2s | Loại (< sàn nhiễu `0.0138`) |
| XGBoost | 0.7381 | +0.0027 | 4,2s | Loại (< sàn nhiễu `0.0138`) |
| GradientBoosting (sklearn) | 0.7372 | +0.0018 | 29,6s | Loại (< sàn nhiễu `0.0138`) |
| LightGBM | 0.7368 | +0.0014 | 2,1s | Loại (< sàn nhiễu `0.0138`) |
| Decision Tree đơn | 0.7232 | **-0.0122** | 0,3s | Loại (kém hơn LR) |
| KNN | 0.7194 | **-0.0160** | 2,4s | Loại (kém hơn LR) |
| Gaussian Naive Bayes | 0.7155 | **-0.0199** | 0,3s | Loại (kém hơn LR) |
| SVM RBF | 0.7099 | **-0.0255** | 411,8s | Loại (kém hơn LR & quá chậm) |

#### Bằng chứng B: So với Rule `if-else` & giá trị xếp hạng ngân sách
- Nguồn: `data/experiment-results/rule_benchmark_real.log` và `data/experiment-results/retrain_real.log`.
- **So với Rule trên cùng dữ liệu**:
  - Rule viết tay (`recency >= 90` / `classic_rfm` / `days_inactive > 7 AND cart_abandon >= 1`): F1 chỉ **`0.0162` – `0.1870`**.
  - Rule tốt nhất do máy tìm (cây quyết định sâu 3 tầng): F1 = `0.8245`, AUC = `0.7330`.
  - **Logistic Regression (đã hiệu chỉnh + tối ưu ngưỡng `0.374`)**: F1 = **`0.8244`** (ngang ngửa), nhưng **AUC = `0.7352` cao nhất** và xuất ra xác suất liên tục.
- **Lợi thế xếp hạng khi ngân sách có hạn**:
  Khi chỉ đủ tiền phát `K` voucher, xếp ưu tiên theo **`P(churn) × monetary`** giúp giữ phần giá trị đơn hàng rủi ro cao hơn hẳn so với xếp theo `P(churn)` thuần:
  - `K = 25`: `9,04%` so với `0,15%` (**gấp 60,27×**)
  - `K = 50`: `11,40%` so với `0,34%` (**gấp 33,53×**)
  - `K = 100`: `15,44%` so với `0,84%` (**gấp 18,38×**)
  - `K = 200`: `23,46%` so với `1,84%` (**gấp 12,75×**)

*(Lưu ý trung thực: `monetary` là tổng tiền đã mua trong quá khứ dùng làm đại diện giá trị khách hàng, chưa phải doanh thu tương lai chắc chắn thu lại sau khi tặng voucher vì hệ thống chưa có dữ liệu đo kết quả sau chiến dịch).*

---

## Câu 2: Tại sao lại chọn 11 đặc trưng đó? Bằng chứng cho việc đó?

### 1. Câu trả lời ngắn gọn (3 luận điểm chốt chặt)
1. **Lấy từ đúng 2 bảng sẵn có trong cùng database**: 6 đặc trưng mua hàng từ `orders` (theo mô hình RFM mở rộng) + 5 đặc trưng hành vi web từ `user_events` — tính nhanh, không cần gọi chéo sang các service khác (`product-service`, `promotion-service`).
2. **Vì sao không thêm nhiều đặc trưng hơn?**: Đã thử thêm **7 nhóm (17 đặc trưng mới, nâng lên 28 cột)** trên dữ liệu thật REES46 (nhịp khoảng cách giữa các lần mua, số phiên truy cập, tỉ lệ bỏ giỏ chi tiết, đánh giá sản phẩm, lịch sử voucher, nhịp giờ/ngày, và nhóm cột nhiễu đối chứng). Tất cả chỉ tăng **`+0.0000` đến `+0.0044` AUC**, đều **nhỏ hơn sàn nhiễu (`0.0138`)** — nên **11 đặc trưng hiện tại là đủ**.
3. **Đặc trưng nào thực sự gánh tín hiệu & vì sao vẫn giữ đủ 11 cột?**:
   - Khi thử xáo trộn từng cột trên tập kiểm tra, tín hiệu tập trung chủ yếu vào **độ mới hoạt động và tần suất mua**: `days_since_last_activity`, `recency`, `frequency`, `category_diversity_viewed`.
   - Khi thử ép lọc biến tự động bằng mô hình rút gọn, chỉ giữ 3 biến chính đã đạt `0.7316` AUC, nhưng giữ `6–8` biến vẫn nhỉnh hơn và ổn định hơn (`0.7365 ± 0.0133`). Hệ thống giữ chung bộ **11 cột** (`churn_v1`) cho cả model phân cụm KMeans lẫn Logistic Regression để đồng bộ một bảng vector tính sẵn duy nhất, còn chi phí tính toán của 11 cột trên LR không đáng kể.

### 2. Bằng chứng thực nghiệm trực tiếp trong repo

#### Danh sách 11 đặc trưng (`FEATURE_COLUMNS`)
- Nguồn: `AI/shared-common/shared_common/features/assembler.py`, `rfm.py`, `behavior.py`:
  - **Từ `orders` (6 cột)**: `recency` (ngày từ đơn giao cuối), `frequency` (số đơn đã giao), `monetary` (tổng tiền đã giao), `avg_order_value` (giá trị đơn TB), `cancel_rate` (tỉ lệ hủy đơn), `discount_dependency` (tỉ lệ đơn dùng mã giảm giá).
  - **Từ `user_events` (5 cột)**: `recent_view_count` (lượt xem 7 ngày gần nhất), `days_since_last_activity` (số ngày im lặng), `cart_abandon_count` (số lần bỏ giỏ hàng 30 ngày), `view_to_cart_conversion_rate` (tỉ lệ xem→thêm giỏ), `category_diversity_viewed` (số danh mục đã xem).

#### Kết quả thử nghiệm thêm/bớt đặc trưng
- Nguồn: `data/experiment-results/ablation_real.log` (baseline 11 cột `AUC = 0.7354 ± 0.0138`, sàn nhiễu `0.0138`):
  - **Thử thêm 7 nhóm ứng viên**: nhóm cao nhất (`noise_control` — cột nhiễu đối chứng) chỉ tăng `+0.0032`; `gap_dispersion` (khoảng cách giữa các lần mua) tăng `+0.0016`; `session` `+0.0007`; `abandon_shape` `+0.0004`; `review` / `voucher` / `temporal_rhythm` `+0.0000`; gộp cả 28 cột tăng `+0.0044` $\rightarrow$ **đều loại**.
  - **Thử xáo trộn từng cột xem AUC tụt bao nhiêu**:
    1. `days_since_last_activity`: tụt **`0.1441 ± 0.011`** (mạnh nhất, áp đảo).
    2. `recency`: tụt **`0.0134 ± 0.005`**.
    3. `frequency`: tụt **`0.0045 ± 0.0008`**.
    4. `category_diversity_viewed`: tụt **`0.0032 ± 0.0009`**.
    5. 7 cột còn lại: mức tụt `0.0000 – 0.0003`.

---

## Câu 3: Các tham số truyền vào model Logistic Regression là gì?

Chia thành **2 nhóm**:
1. **Tham số truyền vào thuật toán** (`AI/forecast-service/app/training/train.py`):
   - `MinMaxScaler()` (chuẩn hóa về `[0, 1]`).
   - `LogisticRegression(class_weight="balanced", max_iter=1000)` (còn loại phạt `l2` và độ mạnh `C=1.0` giữ mặc định của thư viện).
   - `CalibratedClassifierCV(..., method="isotonic", cv=5)` (hiệu chỉnh xác suất).
2. **Tham số cấu hình bài toán & đầu vào** (`train.py`, `labels.py`, `assembler.py`):
   - Đầu vào: vector 11 đặc trưng `FEATURE_COLUMNS` đã điền đủ giá trị (không rỗng).
   - Lọc dân số: `MIN_DELIVERED_ORDERS_FOR_CHURN = 2`.
   - Nhãn: `LABEL_SOURCE = "orders"`, mặc định code `120` ngày với 5 mốc cắt `[270, 240, 210, 180, 150]` (`v2`); bản active REES46 dùng `60` ngày với `[137, 118, 99, 80, 61]` (`v3`).
   - Đánh giá & Ngưỡng cắt: chia `5` phần (`CV_SPLITS = 5`, `random_state=42`); quét ngưỡng `0.05..0.95` tối ưu F1 trên tập kiểm tra đã hiệu chỉnh (`suggested_threshold = 0.38` ở bản active).

---

## Câu 4: Giải thích từng tham số một: Nó là gì? Tại sao chọn giá trị đó? Bằng chứng đâu?

### 1. Nhóm tham số thuật toán

| Tham số & Giá trị | Nó là gì? | Tại sao chọn giá trị đó? | Bằng chứng / Ghi chú trung thực |
|---|---|---|---|
| `MinMaxScaler()` | Đưa 11 đặc trưng về cùng đoạn `[0, 1]`. | Các cột chênh đơn vị rất lớn (`monetary` hàng chục triệu vs `cancel_rate` 0–1); đưa về `[0, 1]` giúp thuật toán tối ưu ổn định. | `train.py` (dòng 317–327): giữ nguyên bản gốc của LR để đo công bằng mức rò rỉ dữ liệu. **Thừa nhận thẳng**: nếu user chưa có event web nào, `days_since_last_activity` nhận mặc định `360`/`9999` làm nén dải user thường, và nhóm chưa thử nghiệm riêng các bộ chuẩn hóa khác cho LR. |
| `class_weight="balanced"` | Cân bằng trọng số hai lớp `0` và `1` bằng nhau (`50/50`) khi học. | Tránh model thiên vị lớp đông hơn khi tỉ lệ nhãn bị lệch (nhất là ở cấu hình gốc chỉ có 18–26% churn). | `train.py`, `calibration.py`: vì ép tỉ lệ học về `50/50`, xác suất thô bị lệch khỏi tỉ lệ thực tế (đẩy lên khi churn thật `< 0.5`, kéo xuống khi churn thật `> 0.5` như `0.6311` ở REES46) $\rightarrow$ dẫn tới quyết định phải thêm bước hiệu chỉnh `isotonic`. |
| `max_iter=1000` | Số vòng lặp tối đa khi tìm bộ trọng số tối ưu. | Mặc định của thư viện là `100`, dễ bị thiếu vòng lặp chưa hội tụ; nâng lên `1000` để hội tụ sạch. | `train.py` (dòng 328, 403) — cấu hình kỹ thuật tiêu chuẩn. |
| `penalty="l2"`, `C=1.0` *(mặc định)* | Cơ chế kìm trọng số chống học vẹt và ổn định khi các cột tương quan nhau. | Giữ chuẩn mặc định làm nền ổn định, tránh tinh chỉnh quá sát vào một tập dữ liệu. | `ablation_real.log` (dòng 282–288): thử nghiệm đổi kiểu phạt khác với `C=1.0` cho AUC `0.7365 ± 0.0133`, chỉ lệch `+0.0011` so với mặc định (`0.7354 ± 0.0138`, nhỏ hơn nhiều so với sàn nhiễu `0.0138`) nên giữ nguyên mặc định. |
| `method="isotonic"` | Bước hiệu chỉnh uốn lại xác suất đầu ra theo hàm đơn điệu không giảm. | Khử độ lệch do `class_weight="balanced"` gây ra, đưa xác suất về sát tỉ lệ thật ngoài đời để xếp hạng `P × monetary` và đặt ngưỡng cắt chuẩn. | 2 bằng chứng:<br>1. Trên bộ nghiên cứu gốc (`calibration.py`, 2026-07-31): `isotonic` giảm sai số xác suất đi **4,6 lần** (từ `0.1797` xuống `0.0391`) mà không làm giảm AUC.<br>2. Trực tiếp trên **REES46** (`retrain_real.log`): sau hiệu chỉnh `isotonic`, tỉ lệ giữ doanh thu rủi ro ở `by_expected_loss` tăng rõ rệt ở mọi mức ngân sách (`k=25`: `0.0527` $\rightarrow$ **`0.0904`**; `k=200`: `0.1893` $\rightarrow$ **`0.2346`**). |
| `cv=5`, `random_state=42` | Chia dữ liệu thành `5` phần bằng nhau khi kiểm tra chéo và khi học hiệu chỉnh; cố định hạt ngẫu nhiên `42`. | `5` phần vừa đủ ổn định ước lượng (`mean ± std`) vừa giữ đủ số mẫu mỗi lớp trong từng phần; `42` để các lần chạy tái lập giống nhau. | `train.py` (dòng 79, 87, 474–484) — quy ước chuẩn kỹ thuật, kèm cơ chế tự hạ số phần nếu dữ liệu quá ít. |

### 2. Nhóm tham số bài toán & ngưỡng quyết định

| Tham số & Giá trị | Nó là gì? | Tại sao chọn giá trị đó? | Bằng chứng / Ghi chú trung thực |
|---|---|---|---|
| `MIN_DELIVERED_ORDERS_FOR_CHURN = 2` | Chỉ học và áp dụng trên khách có tối thiểu `2` đơn đã giao (`DELIVERED`). | Khách chưa mua hoặc mới mua 1 lần không phải "khách mua lặp rồi rời bỏ" và không phải đối tượng gửi voucher cứu khách. | `labels.py` (dòng 25–29), `retrain_real.log` (dòng 11): lọc giúp giữ đúng `31.458` dòng từ `10.501` user mua lặp, loại nhiễu từ khách vãng lai; trên bộ chuẩn cho AUC ổn định nhất (`0.8414 ± 0.0299`). |
| `LABEL_SOURCE = "orders"` | Chỉ tính **có đặt đơn** để xác định khách chưa rời bỏ (không gộp lượt xem web). | Trước đây gộp cả lượt xem khiến nhãn trùng nguồn với các đặc trưng duyệt web (bài toán bị lặp nghĩa: "đang xem thì tháng sau có xem không"). | `labels.py` (dòng 14–23), `churn-risk-log.md` (Tầng 0.2): đổi sang `orders` buộc hành vi xem web phải dự đoán được hành vi mua hàng thật, và giúp biến đơn hàng (`frequency`) phát huy vai trò (lên hạng 2 độ quan trọng). |
| `LABEL_WINDOW_DAYS` & `CUTOFF_DAYS_AGO`:<br>- Code mặc định: `120` ngày, `[270, 240, 210, 180, 150]`<br>- REES46 active: `60` ngày, `[137, 118, 99, 80, 61]` | Số ngày theo dõi tương lai để gán nhãn churn, và 5 mốc thời gian cắt trong quá khứ. | - **Mặc định `120` ngày**: thử 60/90/120 ngày thấy `60` ngày quá ngắn so với chu kỳ mua nên đánh nhầm nhiều khách mua chậm; `120` ngày cho tỉ lệ churn hợp lý (`26,24%`).<br>- **REES46 `60` ngày**: do dữ liệu REES46 thật chỉ dài `151` ngày (`2026-05-03 → 2026-10-01`), không đủ $\ge 390$ ngày cho cửa sổ `120` ngày nên buộc phải hạ xuống `60` ngày để đủ 5 mốc cắt. | `train.py` (dòng 65–75), `retrain_real.log` (dòng 2–4), `churn-risk-feature-overview.md` (dòng 176–178). **Thừa nhận thẳng**: vì dùng `60` ngày trên REES46 nên tỉ lệ churn `0.6311` cao hơn mức mục tiêu ban đầu. |
| `suggested_threshold = 0.38` *(thay cho `0.50`)* | Ngưỡng xác suất đã hiệu chỉnh để gắn cờ rủi ro cao (`P >= 0.38`). | Ngưỡng `0.50` mặc định không tối ưu sau khi hiệu chỉnh xác suất và đổi theo từng tập dữ liệu, nên quét `0.05..0.95` chọn ngưỡng có **F1 cao nhất** rồi lưu kèm vào metadata của model. | `retrain_real.log` / `metadata.json` (dòng 160–173): tại `0.50` đạt `F1 = 0.8142` (`Recall = 0.8902`), còn tại `0.38` đạt **`F1 = 0.8253`** (`Precision = 0.7208`, `Recall = 0.9653`). |
