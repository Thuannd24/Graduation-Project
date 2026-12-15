# Giải thích code AI Churn kèm output thật (nhóm 1 + nhóm 2)

Tài liệu ôn phản biện. Mỗi hàm có 4 phần: **làm gì**, **vào → ra**, **output ví dụ thật**, **điểm cần biết khi bị hỏi**.

## 0. Đọc trước

**Output lấy từ đâu.** Tôi chạy `train_and_evaluate()` thật trên DB `ecommerce_order_db` (MariaDB trong Docker, cổng 3308), rồi ghi lại đầu vào/đầu ra từng hàm. Ngày chạy: 2026-12-14.

**Cấu hình lần chạy này KHÁC mặc định trong code.** Dữ liệu chỉ có 152 ngày (2026-05-03 → 2026-10-01), mà mặc định ([train.py:99-100](../../AI/forecast-service/app/training/train.py#L99-L100)) cần hơn 390 ngày. Nên script chạy dùng cấu hình của thí nghiệm REES46 cũ:

| | Mặc định trong code | Lần chạy này |
|---|---|---|
| `CUTOFF_DAYS_AGO` | `[270, 240, 210, 180, 150]` | `[137, 118, 99, 80, 61]` |
| `LABEL_WINDOW_DAYS` | 120 | 60 |
| Mốc cắt thật (ngày) | — | 18/05, 06/06, 25/06, 14/07, 02/08 |

**Không ghi model nào.** `save_model` bị chặn trong script chạy, nên model production không đổi.

**Hệ quả với số liệu.** Số AUC, ngưỡng, kích thước cụm bên dưới là của bài toán 60 ngày. Không trích chúng như số của cấu hình mặc định.

**Số dòng** trong các link là của `train.py` tại thời điểm viết (sau khi sắp xếp lại hàm theo luồng chạy).

## 1. Bức tranh tổng

```
DB (orders, user_events)
  │  [Nhóm 1: đầu vào]
  ├─ rfm.py        → 6 đặc trưng đơn hàng
  ├─ behavior.py   → 5 đặc trưng hành vi
  ├─ assembler.py  → ghép thành 11 cột (FEATURE_COLUMNS)
  ├─ labels.py     → nhãn churn 0/1 cho từng user tại 1 mốc cắt
  └─ _build_training_panel → lặp 5 mốc cắt, gộp, lọc  ⇒  panel (31.857 dòng)
          │
          ├─ [Nhóm 2] K-Means 4 cụm → _assign_cluster_labels → _segment_profiles
          │
          └─ [Nhóm 1] _fit_classifier / _evaluate_grouped_cv / _fit_calibrated
                      / _calibrated_oof / _tune_threshold / _ranking_metrics
                          │
                          └─ [Nhóm 2] _retrain_gate → save_model (2 model)
```

Hai model **độc lập**: K-Means (phân khúc, không nhìn nhãn) và Logistic Regression (xác suất churn, có nhìn nhãn). Chúng chỉ dùng chung `panel` và chung `version`.

---

# PHẦN A: NHÓM 1 — dựng dữ liệu, học và đo model

## A1. Hằng số cấu hình

[train.py:99-116](../../AI/forecast-service/app/training/train.py#L99-L116) và [labels.py:40-47](../../AI/forecast-service/app/training/labels.py#L40-L47).

| Hằng số | Giá trị mặc định | Nghĩa |
|---|---|---|
| `CUTOFF_DAYS_AGO` | `[270, 240, 210, 180, 150]` | 5 mốc cắt, tính lùi từ "hiện tại" (ngày) |
| `LABEL_WINDOW_DAYS` | 120 | Sau mốc cắt bao nhiêu ngày không đặt đơn thì nhãn = 1 (churn) |
| `LABEL_SOURCE` | `"orders"` | Nhãn chỉ tính việc **đặt đơn**, không tính lượt xem |
| `MIN_DELIVERED_ORDERS_FOR_CHURN` | 2 | Chỉ giữ user có ≥ 2 đơn DELIVERED |
| `N_CLUSTERS` | 4 | Số phân khúc K-Means |
| `CV_SPLITS` | 5 | Chia khách kiểm tra thành tối đa 5 phần |
| `DEFAULT_THRESHOLD` | 0,5 | Ngưỡng dùng khi đo trong CV. **Không phải** ngưỡng production |
| `CALIBRATION_METHOD` / `CALIBRATION_CV` | `"isotonic"` / 5 | Cách hiệu chỉnh xác suất |
| `BUDGET_K_VALUES` | `[25, 50, 100, 200]` | Ngân sách giả định để đo top-K |

**Điểm cần biết:** comment ở [train.py:97-98](../../AI/forecast-service/app/training/train.py#L97-L98) tự ghi giới hạn đã chấp nhận: cửa sổ 120 ngày buộc mốc gần nhất phải ≥ 150 ngày trước, nên model học từ dữ liệu 5–9 tháng trước.

---

## A2. `FEATURE_COLUMNS` — 11 đặc trưng

[assembler.py:34-46](../../AI/shared-common/shared_common/features/assembler.py#L34-L46)

| # | Cột | Nhóm | Nguồn |
|---|---|---|---|
| 1 | `recency` | đơn hàng | số ngày từ đơn DELIVERED gần nhất |
| 2 | `frequency` | đơn hàng | số đơn DELIVERED |
| 3 | `monetary` | đơn hàng | tổng tiền các đơn DELIVERED |
| 4 | `avg_order_value` | đơn hàng | monetary / frequency |
| 5 | `cancel_rate` | đơn hàng | đơn CANCELLED / tổng đơn (mọi status) |
| 6 | `discount_dependency` | đơn hàng | đơn có coupon / tổng đơn (mọi status) |
| 7 | `recent_view_count` | hành vi | lượt VIEW_PRODUCT trong 7 ngày trước mốc |
| 8 | `days_since_last_activity` | hành vi | số ngày từ sự kiện gần nhất (mọi loại) |
| 9 | `cart_abandon_count` | hành vi | lần thêm giỏ (30 ngày) mà 24h sau không có đơn |
| 10 | `view_to_cart_conversion_rate` | hành vi | lần thêm giỏ / lượt xem (30 ngày) |
| 11 | `category_diversity_viewed` | hành vi | số category khác nhau đã xem (30 ngày) |

---

## A3. `fetch_order_features` — 6 đặc trưng đơn hàng

[rfm.py:22](../../AI/shared-common/shared_common/features/rfm.py#L22)

**Làm gì.** Chạy 2 câu SQL rồi ghép:
1. Trên đơn `DELIVERED` và `created_at <= as_of`: `recency`, `frequency`, `monetary`.
2. Trên **mọi** đơn: tổng đơn, số đơn huỷ, số đơn có coupon.

Ghép theo `user_id` (outer join), điền ô trống, rồi tính 3 tỉ lệ.

**Vào → ra.** `engine`, `as_of` → DataFrame index `user_id`, 6 cột.

**Điền mặc định cho user không có đơn DELIVERED:** `recency = 9999`, `frequency = 0`, `monetary = 0`.

**Output thật** (mốc cắt 2026-06-25 12:15:31, 17.290 user có đơn):

| user_id (rút gọn) | recency | frequency | monetary | avg_order_value | cancel_rate | discount_dependency |
|---|---|---|---|---|---|---|
| 251780b1… | 6 | 2 | 9.847.400 | 4.923.700 | 0,0 | 0,0 |
| 4aa0383f… | 43 | 2 | 11.693.700 | 5.846.850 | 0,0 | 0,0 |

Kiểm tra tay: 9.847.400 / 2 = 4.923.700 ✓.

**Điểm cần biết:**
- `as_of` chặn mọi thứ ở `created_at <= as_of`, đảm bảo đặc trưng **chỉ dùng dữ liệu trước mốc cắt** (không nhìn tương lai).
- Lần chạy này, câu SQL của hàm này mất 1,03 giây.
- Tôi so kết quả SQL với bản pandas ([fast_compute.py](../../AI/shared-common/shared_common/features/fast_compute.py), cùng công thức) trên 17.290 user: **chênh lệch tối đa = 0,0**.
- Mọi đơn trong dữ liệu đều `DELIVERED` và gần như không có coupon (xem A10), nên `cancel_rate` và `discount_dependency` không mang thông tin.

---

## A4. `fetch_behavior_features` — 5 đặc trưng hành vi

[behavior.py:32](../../AI/shared-common/shared_common/features/behavior.py#L32)

**Làm gì.** Chạy 6 câu SQL trên `user_events` (mỗi câu ra 1 cột), ghép theo `user_id`, điền 0 cho loại sự kiện chưa từng có, rồi tính `view_to_cart_conversion_rate = số lần thêm giỏ / số lượt xem`.

Hai cột phụ (`cart_add_count`, `view_count`) chỉ để tính tỉ lệ, không phải đặc trưng.

**Vào → ra.** `engine`, `as_of` → DataFrame index `user_id`, 5 cột.

**Điền mặc định:** user chưa có sự kiện nào → `days_since_last_activity = 360` (= 30 × 12). Sau khi ghép với bảng đơn ở A5, user không có sự kiện nào nhận `9999`.

**Điểm cần biết:**
- `cart_abandon_count` dùng correlated subquery `NOT EXISTS` (kiểm tra có đơn trong 24h sau lần thêm giỏ).
- Theo docstring của [fast_compute.py:10-13](../../AI/shared-common/shared_common/features/fast_compute.py#L10-L13), bản SQL này mất 25–40+ phút trên 7,3 triệu sự kiện. **Tôi không chạy bản SQL của hàm này**, nên con số đó là từ tài liệu, chưa kiểm chứng. Vì vậy pipeline chạy thật dùng bản pandas cùng công thức.

---

## A5. `build_feature_matrix` — ghép thành 11 cột

[assembler.py:49](../../AI/shared-common/shared_common/features/assembler.py#L49)

**Làm gì.** Gọi A3 và A4, ghép **outer join** theo `user_id`. User chỉ có đơn mà chưa từng xem, hoặc ngược lại, vẫn xuất hiện. Ô trống điền mặc định (`recency` và `days_since_last_activity` = 9999, còn lại = 0), rồi trả đúng thứ tự `FEATURE_COLUMNS`.

**Output thật** (cùng mốc cắt; qua bản pandas, tôi không chạy `build_feature_matrix` SQL):

| user (rút gọn) | recency | frequency | monetary | recent_view | days_since_last | abandon | v→c rate | category_div |
|---|---|---|---|---|---|---|---|---|
| 251780b1… | 6 | 2 | 9.847.400 | 1 | 6 | 0 | 0,1 | 6 |
| 4aa0383f… | 43 | 2 | 11.693.700 | 0 | 43 | 0 | 0,0 | 0 |
| 004bcd46… | **9999** | **0** | 0 | 0 | 29 | 0 | 0,0 | 5 |
| 2c55162c… | **9999** | **0** | 0 | 0 | 51 | 0 | 0,0 | 0 |

(Ẩn 3 cột `avg_order_value`, `cancel_rate`, `discount_dependency`, đều bằng hoặc suy ra từ các cột trên.)

**Kích thước:** (164.336 dòng × 11 cột) tại mốc này. Con số 164.336 lớn hơn nhiều so với 17.290 ở A3, vì ghép thêm toàn bộ user chỉ có sự kiện duyệt web.

**Điểm cần biết:** hai dòng cuối (`recency = 9999`, `frequency = 0`) là user **chưa từng mua**. Họ vẫn có hành vi duyệt web. Phần lớn sẽ bị loại ở bước lọc `frequency >= 2` (A8).

---

## A6. `compute_churn_labels` — nhãn churn 0/1

[labels.py:71](../../AI/forecast-service/app/training/labels.py#L71)

**Làm gì.** Với mốc cắt `as_of` và cửa sổ `window_days`: lấy tập user **có đặt đơn** trong khoảng `(as_of, as_of + window_days]`. User trong tập → nhãn **0** (còn mua). Không trong tập → nhãn **1** (churn).

**Vào → ra.** `engine`, danh sách `user_id`, `as_of`, `window_days`, `source` → dict `{user_id: 0|1}`.

**Output thật** (mốc 2026-06-25 12:15:31, cửa sổ 60 ngày, nguồn `orders`):

| user (rút gọn) | frequency tại mốc | Nhãn | Giải thích |
|---|---|---|---|
| 251780b1… | 2 | 0 | Có đặt đơn trong 60 ngày sau |
| 4aa0383f… | 2 | **1** | Không đặt đơn trong 60 ngày sau → churn |
| 004bcd46… | 0 | 0 | Chưa từng mua trước mốc, nhưng mua lần đầu trong cửa sổ |
| 2c55162c… | 0 | 0 | Như trên |

**Điểm cần biết:**
- Đặc trưng nhìn **quá khứ** (≤ mốc), nhãn nhìn **tương lai** (> mốc). Đây là nguyên tắc temporal split.
- Hai dòng cuối cho thấy vì sao phải lọc `frequency >= 2` (A8): với user chưa từng mua, "nhãn 0" nghĩa là **mua lần đầu**, không phải "ở lại".
- Có 2 nguồn nhãn: `activity` (xem hoặc mua) và `orders` (chỉ mua). Production dùng `orders`, vì nhãn `activity` trùng nguồn với đặc trưng duyệt web ([labels.py:28-32](../../AI/forecast-service/app/training/labels.py#L28-L32)).
- **Chỉ có ý nghĩa** khi `as_of + window_days` đã nằm trong quá khứ so với dữ liệu ([labels.py:16-17](../../AI/forecast-service/app/training/labels.py#L16-L17)).

---

## A7. `_build_training_panel` — dựng bảng học

[train.py:147](../../AI/forecast-service/app/training/train.py#L147)

**Làm gì.** 5 bước:
1. Đổi "số ngày trước" thành 5 ngày mốc cắt cụ thể.
2. Mỗi mốc: gọi A5 (đặc trưng ≤ mốc) và A6 (nhãn sau mốc), thêm cột `churn_label` và `cutoff`.
3. Gộp 5 bảng bằng `pd.concat`.
4. Lọc `frequency >= 2`.
5. Gọi `_assert_panel_not_contaminated` (B5).

**Vào → ra.** `engine` → DataFrame, 1 dòng = 1 user tại 1 mốc cắt; cột = 11 đặc trưng + `churn_label` + `cutoff`.

**Output thật** — số dòng đổi qua từng bước:

| Mốc cắt | Số user trước lọc | Nhãn 1 (churn) | Nhãn 0 | **Sau lọc ≥ 2 đơn** |
|---|---|---|---|---|
| 2026-05-18 | 62.425 | 54.407 | 8.018 | 1.718 |
| 2026-06-06 | 123.868 | 114.354 | 9.514 | 4.613 |
| 2026-06-25 | 165.114 | 154.078 | 11.036 | 6.612 |
| 2026-07-14 | 196.721 | 184.811 | 11.910 | 8.413 |
| 2026-08-02 | 232.849 | 219.899 | 12.950 | 10.501 |
| **Tổng** | **780.977** | | | **31.857** |

Sau `pd.concat`: `(780.977, 13)`, 232.849 user duy nhất. Sau lọc: `(31.857, 13)`, 10.501 user duy nhất. Tỉ lệ churn của `panel` cuối là **0,6299**.

3 dòng mẫu của `panel` cuối:

| frequency | monetary | recency | … | churn_label | cutoff |
|---|---|---|---|---|---|
| 3 | 12.955.300 | 6 | … | 0 | 2026-06-25 |
| 3 | 33.639.800 | 28 | … | 1 | 2026-08-02 |
| 2 | 19.871.300 | 13 | … | 0 | 2026-06-06 |

**Điểm cần biết:**
- Nhãn 1 chiếm 87–94% **trước lọc**, vì phần lớn user chưa từng mua nên "không có đơn trong 60 ngày sau". Bước lọc loại phần này, còn 4,1% số dòng (31.857 / 780.977).
- Mốc cắt cũ có ít user hơn sau lọc, vì ở thời điểm đó ít user đã có đủ 2 đơn.
- Một user xuất hiện ở nhiều mốc → nhiều dòng. Vì vậy khi đo model phải **tách theo user** (A10).
- Có tham số `reference_now`: mặc định dùng đồng hồ hệ thống. Với dữ liệu đóng băng (như dữ liệu này, kết thúc 2026-10-01) phải truyền tường minh, nếu không cửa sổ nhãn nằm ngoài dữ liệu ([train.py:164-168](../../AI/forecast-service/app/training/train.py#L164-L168)).

---

## A8. `_fit_classifier` — học Logistic Regression

[train.py:370](../../AI/forecast-service/app/training/train.py#L370)

**Làm gì.**
```python
scaler = MinMaxScaler()                       # cách đo: đưa mỗi cột về [0,1]
X = scaler.fit_transform(train_df[columns])   # áp cách đo vào data: fit tìm min/max, transform thay vào công thức
clf = LogisticRegression(class_weight="balanced", max_iter=1000)
clf.fit(X, train_df["churn_label"])           # học: đề bài X, đáp án churn_label
return scaler, clf
```

**Vào → ra.** Bảng học → `(scaler, clf)`. Trả cả `scaler` vì lúc chấm user mới phải đổi bằng **đúng min/max của lúc học**.

**Output thật:** hệ số đã học (hàm `_feature_importance`, B7):

| Cột | Hệ số | Hướng |
|---|---|---|
| frequency | −5,5012 | − (mua nhiều → ít churn) |
| category_diversity_viewed | −2,839 | − |
| recency | +2,3509 | + (lâu chưa mua → dễ churn) |
| cart_abandon_count | −2,118 | − |
| view_to_cart_conversion_rate | −1,9809 | − |
| recent_view_count | −1,565 | − |
| monetary | −1,4143 | − |
| avg_order_value | −0,8464 | − |
| days_since_last_activity | +0,7368 | + |
| discount_dependency | 0,0 | |
| cancel_rate | 0,0 | |

**Điểm cần biết:**
- `class_weight="balanced"` coi 2 lớp ngang nhau lúc học, nên xác suất thô bị lệch khỏi tỉ lệ thật. Đó là lý do cần hiệu chỉnh (A11).
- `max_iter=1000` chỉ là **trần** số vòng lặp, không phải số đã tinh chỉnh.
- `cancel_rate` và `discount_dependency` có hệ số 0,0. Suy luận (chưa kiểm cả cột): hai cột này toàn 0 trong dữ liệu. Log K-Means cũng cho thấy hai cột này ra đúng cùng một giá trị (−5,2), tức là cột hằng.
- Dấu hệ số `cart_abandon_count` là **âm** (bỏ giỏ nhiều → ít churn), ngược trực giác "bỏ giỏ = dấu hiệu xấu". Có thể vì user bỏ giỏ nhiều là user còn **đang hoạt động**. Tôi chưa kiểm chứng giải thích này.

---

## A9. `_score` và `_mean_std` — hai hàm tiện ích

[train.py:398](../../AI/forecast-service/app/training/train.py#L398) và [train.py:411](../../AI/forecast-service/app/training/train.py#L411)

**`_score`:** chấm một bộ dự đoán: precision, recall, F1 tại một `threshold`, và AUC (AUC chỉ nhìn thứ tự xác suất, không cần ngưỡng).

**Ví dụ chạy thật** với `threshold = 0,5`:

| | |
|---|---|
| `y_true` | `[0, 0, 1, 1, 1]` |
| `proba` | `[0,1, 0,6, 0,4, 0,7, 0,9]` |
| Dự đoán sau ngưỡng | `[0, 1, 0, 1, 1]` |
| **Output** | precision 0,6667 · recall 0,6667 · F1 0,6667 · **AUC 0,8333** |

Kiểm tra tay: đúng 2 trên 3 gắn cờ (precision 2/3), bắt 2 trên 3 churn thật (recall 2/3). AUC: có 6 cặp (churn, ở lại), đúng thứ tự 5 cặp → 5/6 = 0,8333 ✓.

**`_mean_std`:** trung bình và độ lệch chuẩn qua các fold, bỏ giá trị `None`.
- Vào: `[0.74, 0.72, None, 0.76]` → Ra: **(0,74, 0,0163)**.

---

## A10. `_evaluate_grouped_cv` — đo chất lượng thật

[train.py:422](../../AI/forecast-service/app/training/train.py#L422)

**Hàm này trả lời đúng một câu hỏi:** *"Đem model đi đoán những khách nó **chưa từng thấy**, ở thời điểm **sau** dữ liệu nó học, thì đúng được bao nhiêu?"* Con số nó trả ra (AUC 0,7353 ± 0,0139) là con số chất lượng chính thức của model.

### 1. Vì sao không chia ngẫu nhiên theo dòng?

Panel có **nhiều dòng cho cùng một user** (mỗi mốc cắt một dòng). Nếu chia ngẫu nhiên theo dòng, dòng của user U123 ở mốc cũ có thể rơi vào tập học, còn dòng của chính U123 ở mốc mới rơi vào tập kiểm tra → model "đã quen mặt" U123 → điểm kiểm tra đẹp giả.

Hàm đặt 2 luật để chặn việc đó:

| Luật | Tên gọi | Nghĩa | Chỗ thực hiện |
|---|---|---|---|
| 1 | *temporal* | Kiểm tra ở mốc **mới nhất**; học chỉ từ các mốc **cũ hơn** | [train.py:434-435](../../AI/forecast-service/app/training/train.py#L434-L435) |
| 2 | *grouped* | User nào đang bị kiểm tra thì **mọi dòng của user đó bị loại khỏi tập học** | [train.py:462](../../AI/forecast-service/app/training/train.py#L462) |

Đo thật trên dữ liệu này: 8.413 / 10.501 user ở mốc mới nhất cũng có dòng ở mốc cũ (mục B6), nên luật 2 có việc để làm. Tuy vậy cách chia "lỏng" (B6) cho AUC 0,7356, chỉ chênh 0,0003 so với 0,7353 — nghĩa là ở đây rò rỉ không thổi số lên đáng kể.

### 2. Sơ đồ dữ liệu

```
panel (31.857 dòng)
├─ train_pool  = các mốc CŨ      → 21.356 dòng   (dòng 435)
└─ test_pool   = mốc MỚI NHẤT    → 10.501 dòng = 10.501 user (dòng 434)
        │
        │ chia 5 phần theo user (StratifiedKFold, ~2.100 user/phần) (dòng 452)
        ▼
   phần A      phần B      phần C      phần D      phần E

Lượt 1:  KIỂM TRA = phần A (2.101 user)
         HỌC      = train_pool, BỎ mọi dòng của 2.101 user trong A  → 17.027 dòng
Lượt 2:  KIỂM TRA = phần B (2.100 user)
         HỌC      = train_pool, BỎ mọi dòng của user trong B        → 17.107 dòng
... (lượt 3, 4, 5 tương tự)
```

Số dòng bị loại ở lượt 1 = 21.356 − 17.027 = **4.329 dòng** (tôi tính từ bảng, không phải số in ra từ code): đó là các dòng ở mốc cũ của chính 2.101 user đang kiểm tra.

### 3. Từng bước trong code

| Bước | Việc | Dòng |
|---|---|---|
| 1 | Tách `test_pool` (mốc mới nhất) và `train_pool` (mốc cũ) | [434-435](../../AI/forecast-service/app/training/train.py#L434-L435) |
| 2 | Chọn số phần = `min(5, số user của lớp nhãn ít hơn)` để phần nào cũng có đủ 2 lớp | [438-441](../../AI/forecast-service/app/training/train.py#L438-L441) |
| 3 | Chia user kiểm tra thành các phần, giữ tỉ lệ churn như tổng thể | [452](../../AI/forecast-service/app/training/train.py#L452) |
| 4 | Mỗi lượt: lấy user của phần đó làm `fold_test`; `fold_train` = `train_pool` bỏ các user ấy | [458-462](../../AI/forecast-service/app/training/train.py#L458-L462) |
| 5 | Học trên `fold_train` bằng `_fit_classifier`; **chấm** `fold_test` bằng `scaler.transform` (không `fit` lại) | [469-471](../../AI/forecast-service/app/training/train.py#L469-L471) |
| 6 | Tính precision/recall/F1/AUC của lượt, cất dự đoán vào danh sách OOF | [473-493](../../AI/forecast-service/app/training/train.py#L473-L493) |
| 7 | Sau 5 lượt: lấy trung bình và độ lệch chuẩn của từng metric | [505-508](../../AI/forecast-service/app/training/train.py#L505-L508) |

**Chỗ dễ đọc nhầm:** dòng 458 viết `for fold_id, (_, holdout_idx) in ...`. `StratifiedKFold` trả về 2 mảng (phần học, phần kiểm tra); code **vứt phần học** (dấu `_`) và chỉ lấy `holdout_idx`. Lý do ghi ở comment dòng 457: tập học lấy từ `train_pool`, không lấy từ phần học của `StratifiedKFold`.

### 4. Ví dụ với một user

User **U123** có 2 dòng trong panel: một ở mốc cũ, một ở mốc mới nhất.
- Dòng ở mốc mới nhất nằm trong `test_pool`. Giả sử U123 rơi vào phần A.
- Lượt 1: dòng mốc mới của U123 thành `fold_test` (bị chấm). Dòng mốc cũ của U123 **bị loại** khỏi `fold_train`, nên model lượt 1 chưa từng thấy U123.
- Lượt 2–5: U123 không thuộc phần kiểm tra của các lượt này, nên dòng mốc cũ của U123 **quay lại tập học**, và U123 không bị chấm thêm lần nào. Dòng mốc mới của U123 không bao giờ vào tập học vì tập học chỉ lấy từ mốc cũ.
- Kết quả: mỗi user bị chấm **đúng một lần**, bởi một model chưa từng thấy user đó.

### 5. `_oof` và `_folds` là gì?

- **`_oof`** (out-of-fold): dự đoán của mỗi user **khi user đó đang bị kiểm tra**. 5 lượt × ~2.100 user = 10.501 dự đoán, mỗi user đúng một lần, và dự đoán nào cũng do model chưa thấy user đó tạo ra. Gộp lại thành một bảng ([train.py:510](../../AI/forecast-service/app/training/train.py#L510)) để dùng cho chọn ngưỡng (A12) và top-K (A13). Gộp được vì 5 phần không chung user.
- **`_folds`**: cất lại (scaler, model, tập học, tập kiểm tra) của từng lượt ([train.py:480-482](../../AI/forecast-service/app/training/train.py#L480-L482)) để A11 hiệu chỉnh xác suất đúng trong từng lượt.
- Hai khoá này được `train_and_evaluate` lấy ra bằng `cv.pop(...)` ở [840](../../AI/forecast-service/app/training/train.py#L840) và [843](../../AI/forecast-service/app/training/train.py#L843) nên không đi vào metadata.

### 6. Vào → ra

Bảng panel + mốc kiểm tra → dict gồm `precision/recall/f1/auc` mỗi cái `_mean` và `_std`, `per_fold`, `n_splits`, `eval_protocol`, kèm `_oof` và `_folds`. Nếu không đủ dữ liệu thì trả `{"error": ...}` ([dòng 443-449](../../AI/forecast-service/app/training/train.py#L443-L449)).

**Output thật** (precision/recall/F1 tính ở threshold 0,5; AUC không phụ thuộc ngưỡng):

| Fold | Số dòng học | User kiểm tra | AUC | F1 |
|---|---|---|---|---|
| 1 | 17.027 | 2.101 | 0,7522 | 0,7826 |
| 2 | 17.107 | 2.100 | 0,7476 | 0,7781 |
| 3 | 17.045 | 2.100 | 0,7297 | 0,7629 |
| 4 | 17.064 | 2.100 | 0,7337 | 0,7712 |
| 5 | 17.181 | 2.100 | 0,7132 | 0,7527 |
| **mean ± std** | | | **0,7353 ± 0,0139** | 0,7695 ± 0,0107 |

Còn lại: precision 0,7922 ± 0,0067, recall 0,7482 ± 0,0168.

**Điểm cần biết:**
- **Cách đọc `0,7353 ± 0,0139`:** 0,7353 là trung bình AUC của 5 lượt; 0,0139 là độ lệch chuẩn giữa 5 lượt (`ddof=0`, [train.py:416](../../AI/forecast-service/app/training/train.py#L416)). AUC từng lượt dao động từ 0,7132 đến 0,7522.
- `± 0,0139` là "sàn nhiễu" mà tài liệu phản biện nhắc: chênh lệch AUC nhỏ hơn mức này chưa đủ để kết luận.
- Một lượt bị bỏ qua nếu tập học hoặc tập kiểm tra của nó chỉ có 1 lớp nhãn ([dòng 464-466](../../AI/forecast-service/app/training/train.py#L464-L466)). Lần chạy thật không có lượt nào bị bỏ (n_splits = 5).
- `precision/recall/F1` ở đây dùng ngưỡng 0,5 ([`DEFAULT_THRESHOLD`](../../AI/forecast-service/app/training/train.py#L106)), **không phải** ngưỡng production 0,38. Ngưỡng production chọn ở A12.

---

## A11. `_fit_calibrated` và `_calibrated_oof` — hiệu chỉnh xác suất

[train.py:543](../../AI/forecast-service/app/training/train.py#L543) và [train.py:565](../../AI/forecast-service/app/training/train.py#L565)

**Làm gì.**
- `_fit_calibrated`: bọc Logistic Regression trong `CalibratedClassifierCV(method="isotonic", cv=5)`. Dùng `scaler` đã fit sẵn, không fit lại scaler.
- `_calibrated_oof`: với **mỗi fold** của A10, học lại bản có hiệu chỉnh trên phần học của fold, rồi dự đoán phần kiểm tra. Gộp lại → bảng dự đoán đã hiệu chỉnh của user "chưa từng thấy".

**Vì sao cần:** `class_weight="balanced"` làm xác suất thô lệch khỏi tỉ lệ thật. Ngưỡng và bảng xếp hạng phải tính trên **thang xác suất mà model xuất bản dùng**, tức thang đã hiệu chỉnh.

**Output thật** (`_calibrated_oof`): bảng `(10.501 dòng × 3 cột)`; 5 dòng đầu:

| user (rút gọn) | y_true | proba | monetary |
|---|---|---|---|
| 002f8a00… | 0 | 0,5162 | 9.999.900 |
| 004a861a… | 0 | 0,5221 | 50.812.900 |
| 005459cb… | 1 | 0,9035 | 20.214.200 |
| 00548e5e… | 1 | 0,9767 | 6.299.200 |
| 0057eb18… | 1 | 0,8500 | 16.731.400 |

Xác suất trung bình dự đoán = **0,7086**; tỉ lệ churn thật của các user này = **0,688**.

**Điểm cần biết:** `CALIBRATION_CV = 5` là cách chia **nội bộ** của bộ hiệu chỉnh, chia theo dòng thường, không tách theo user ([train.py:113](../../AI/forecast-service/app/training/train.py#L113)).

---

## A12. `_tune_threshold` — chọn ngưỡng

[train.py:598](../../AI/forecast-service/app/training/train.py#L598)

**Làm gì.** Thử ngưỡng từ 0,05 đến 0,95 (bước 0,01) trên bảng dự đoán, giữ ngưỡng cho **F1 cao nhất**.

**Vào → ra.** Bảng `(y_true, proba)` → `{suggested_threshold, điểm tại 0,5, điểm tại ngưỡng chọn}`.

**Output thật** (trên thang đã hiệu chỉnh):

| | Ngưỡng | Precision | Recall | F1 |
|---|---|---|---|---|
| Mặc định | 0,50 | 0,7460 | 0,9060 | 0,8183 |
| **Chọn** | **0,38** | 0,7208 | 0,9651 | 0,8253 |

Trên thang **chưa** hiệu chỉnh, cùng hàm này chọn **0,33** (precision 0,7175, recall 0,9709, F1 0,8252).

**Điểm cần biết:**
- Production đọc `suggested_threshold` từ metadata của model đang chạy (`risk_scoring.effective_threshold()`).
- Chuyển 0,5 → 0,38 tăng F1 chỉ 0,007 (0,8183 → 0,8253); đổi lại recall tăng và precision giảm.
- Docstring của [_calibrated_oof](../../AI/forecast-service/app/training/train.py#L566-L569) ghi "tính trên OOF thô sẽ cho ngưỡng ~0,61", còn lần chạy này cho 0,33. Đây là điểm lệch giữa comment và số đo hiện tại. Tôi chưa xác định nguyên nhân.

---

## A13. `_ranking_metrics` — đo theo ngân sách top-K

[train.py:626](../../AI/forecast-service/app/training/train.py#L626)

**Làm gì.** Nếu chỉ phát voucher cho K người đầu, so 2 cách xếp:
- `by_probability`: xếp theo xác suất churn.
- `by_expected_loss`: xếp theo xác suất × `monetary` (thiệt hại kỳ vọng).

Đo 2 số: `precision_at_k` (bao nhiêu % trong K người thật sự churn) và `revenue_recall_at_k` (K người đó chiếm bao nhiêu % doanh thu đang rủi ro).

**Output thật** (10.501 user; tổng doanh thu đang rủi ro = **283.950.553.000**):

| K | Xếp theo xác suất: precision / revenue recall | Xếp theo xác suất × tiền: precision / revenue recall |
|---|---|---|
| 25 | 0,96 / 0,0015 | 0,92 / **0,0881** |
| 50 | 0,98 / 0,0034 | 0,84 / **0,1149** |
| 100 | 0,97 / 0,0084 | 0,79 / **0,1636** |
| 200 | 0,95 / 0,0195 | 0,785 / **0,2322** |

**Điểm cần biết:**
- Xếp theo xác suất cho precision rất cao (0,95–0,98) nhưng chỉ giữ 0,15–2% doanh thu. Xếp theo xác suất × tiền giữ 8,8–23% doanh thu, đổi lại precision thấp hơn.
- Đây là cơ sở của luận điểm "xếp hạng theo giá trị".

---

# PHẦN B: NHÓM 2 — phân khúc, cổng bảo vệ, đối chiếu

## B1. K-Means — chia 4 cụm

[train.py:779-785](../../AI/forecast-service/app/training/train.py#L779-L785)

```python
scaler_km = QuantileTransformer(output_distribution="normal", ...)   # cách đo: đổi mỗi cột thành thứ hạng rồi ánh xạ sang hình chuông
X_km_scaled = scaler_km.fit_transform(panel[FEATURE_COLUMNS])        # áp vào data
kmeans = KMeans(n_clusters=4, random_state=42, n_init="auto")
panel["cluster"] = kmeans.fit_predict(X_km_scaled)                   # gán mỗi dòng một số 0-3
silhouette = silhouette_score(X_km_scaled, panel["cluster"])
```

**Vì sao `QuantileTransformer`, không dùng `MinMaxScaler`:** `recency = 9999` (user chưa mua) làm `max` rất lớn, kéo 99% dòng còn lại về sát 0 và các cụm không tách được. Ghi chú trong code: silhouette bản MinMax chỉ 0,286 ([train.py:773-775](../../AI/forecast-service/app/training/train.py#L773-L775)).

**Output thật:**

| | |
|---|---|
| Số dòng mỗi cụm | cụm 0: 8.603 · cụm 1: 8.087 · cụm 2: 6.576 · cụm 3: 8.591 (tổng 31.857) |
| **Silhouette** | **0,3123** |

Một user mẫu, **trước → sau** chuẩn hoá: `monetary` 8.865.100 → −0,58; `frequency` 4 → 0,63; `recency` 11 → −0,4; `cancel_rate` 0 → −5,2.

**Điểm cần biết:**
- K-Means **không nhìn** `churn_label`. Tên cụm được đặt sau, ở B2.
- Silhouette 0,3123 nằm trong khoảng 0–1; gần 0 là các cụm chồng lấn.

---

## B2. `_assign_cluster_labels` — đặt tên cụm

[train.py:289](../../AI/forecast-service/app/training/train.py#L289)

**Làm gì.**
1. Mỗi cụm: tính tỉ lệ churn thật (trung bình `churn_label`), số dòng, `monetary` trung bình.
2. Cụm có tỉ lệ churn **cao nhất** → `At Risk`.
3. 3 cụm còn lại xếp theo `monetary` giảm dần, lấy tên lần lượt `VIP Champions`, `Loyal Regulars`, `Lapsed` ([train.py:136](../../AI/forecast-service/app/training/train.py#L136)).
4. Nếu độ chênh tỉ lệ churn giữa các cụm < 0,10 → chỉ ghi cảnh báo, không đổi hành vi.

**Vào → ra.** `panel` (đã có cột `cluster`, `churn_label`) → `({số cụm: tên}, {tên: tỉ lệ churn})`.

**Output thật:**
```
labels      = {0: "At Risk", 1: "VIP Champions", 2: "Loyal Regulars", 3: "Lapsed"}
churn_rates = {"At Risk": 0.8433, "VIP Champions": 0.556, "Loyal Regulars": 0.3996, "Lapsed": 0.662}
```
Độ chênh `churn_rate_spread` = 0,4437 ≥ 0,10 → `segment_gate_informative = true`.

**Điểm cần biết:**
- Tên `At Risk` là **hợp đồng** với `risk_scheduler.AT_RISK_SEGMENT` và `pricing.py`: đổi tên là hỏng luồng ([train.py:133](../../AI/forecast-service/app/training/train.py#L133)).
- `labels` được lưu cùng K-Means; lúc chấm điểm thật, [risk_scoring.py:152](../../AI/forecast-service/app/services/risk_scoring.py#L152) dùng nó để ra `segment`.
- Tên "VIP Champions" và "Loyal Regulars" chỉ dựa vào `monetary` (62,49 triệu so với 61,55 triệu, chênh khoảng 1,5%), trong khi hai cụm này khác nhau rõ ở hành vi và churn (xem bảng B3). Tên "Lapsed" thuộc cụm có churn 0,662, thấp hơn `At Risk` nhưng cao hơn "VIP Champions".
- Lý do bỏ cách cũ (khớp archetype tự vẽ): giả định các archetype tồn tại trong dữ liệu sai, từng gán nhãn nhầm nhóm giá trị cao nhất ([train.py:290-310](../../AI/forecast-service/app/training/train.py#L290-L310)).

---

## B3. `_segment_profiles` — hồ sơ từng cụm

[train.py:348](../../AI/forecast-service/app/training/train.py#L348)

**Làm gì.**
```python
profiles = panel.groupby("cluster")[SEGMENT_PROFILE_DIMS].mean()
```
Gom `panel` theo `cluster`, giữ 6 cột (`SEGMENT_PROFILE_DIMS`, [train.py:124](../../AI/forecast-service/app/training/train.py#L124)), tính trung bình. Thêm `size` và `churn_rate`, rồi đổi số cụm thành tên.

**Vào → ra.** `panel`, `cluster_labels`, `churn_rates` → `{tên: {6 chiều, size, churn_rate}}`. Lưu vào metadata K-Means; [model_card.py:131](../../AI/forecast-service/app/training/model_card.py#L131) đọc ra.

**Mục đích** (theo docstring): trả lời "vì sao cụm này gọi là At Risk" bằng số thật.

**Output thật:**

| Cụm | frequency | monetary | recency | days_since_last | cart_abandon | recent_view | size | churn_rate |
|---|---|---|---|---|---|---|---|---|
| At Risk | 3,37 | 32,4 tr | 50,4 | 53,2 | 0,03 | 0,001 | 8.603 | **0,8433** |
| VIP Champions | 5,79 | 62,5 tr | 16,2 | 10,7 | 0,65 | 3,98 | 8.087 | 0,556 |
| Loyal Regulars | 5,72 | 61,6 tr | 11,9 | 1,8 | 2,74 | 24,78 | 6.576 | 0,3996 |
| Lapsed | 2,00 | 16,6 tr | 18,1 | 10,1 | 0,44 | 5,20 | 8.591 | 0,662 |

**Điểm cần biết:**
- Cụm `At Risk` gần như không hoạt động web gần đây (`recent_view_count` = 0,001; 53 ngày chưa có sự kiện nào).
- Cụm `Lapsed` có `frequency = 2,00` đúng bằng ngưỡng lọc.
- Chỉ 6 trong 11 cột được dùng để mô tả (comment [train.py:118-123](../../AI/forecast-service/app/training/train.py#L118-L123) giải thích hướng chọn). Việc chia cụm vẫn dùng đủ 11 cột.

---

## B4. `_retrain_gate` — cổng thay model

[train.py:666](../../AI/forecast-service/app/training/train.py#L666)

**Làm gì.** Quyết định model mới có được cập nhật con trỏ `latest` hay không. Quy tắc: qua cổng nếu **`AUC_mới ≥ AUC_cũ − std_cũ`** (dùng std của model **cũ** làm sàn nhiễu).

Luôn cho qua (không so AUC) khi: (1) chưa có model nào; (2) `label_version` khác (AUC của 2 định nghĩa nhãn không so được); (3) thiếu AUC để so.

**Vào → ra.** Metric mới → `{passed, reason, ...}`. `passed` đi thẳng vào `update_latest` của `save_model`. Rớt cổng: **vẫn lưu đủ file**, chỉ không đổi `latest`.

**Output thật** (4 tình huống; metadata "model cũ" tôi dựng giả để minh hoạ, AUC mới = 0,7353):

| Tình huống | AUC cũ ± std | Ngưỡng | `passed` | Lý do |
|---|---|---|---|---|
| Chưa có model | — | — | **true** | Chấp nhận làm model đầu tiên |
| Đổi nhãn | 0,80 ± 0,01 | — | **true** | Đổi định nghĩa nhãn → bỏ qua gate |
| Cùng nhãn, đạt | 0,74 ± 0,0139 | 0,7261 | **true** | 0,7353 ≥ 0,7261 |
| Cùng nhãn, không đạt | 0,80 ± 0,0139 | 0,7861 | **false** | 0,7353 < 0,7861 |

**Lần chạy thật:** `passed = true`, lý do "Đổi định nghĩa nhãn (`churn_label_v3_orders_60d_min2_rees46real` → `churn_label_v2_orders_120d_min2`) → AUC không so trực tiếp được, bỏ qua gate". Nghĩa là gate **không so AUC** lần này.

**Điểm cần biết:**
- Gate áp dụng **đồng thời** cho K-Means và classifier (cùng version) để production không chạy cặp model lệch nhau.
- Gate chỉ chặn khi metric **tụt**. Nó không chặn được trường hợp metric bị **thổi phồng** (xem B5).
- [PLAN.md:63](../AI/churn-coverage-redesign/PLAN.md#L63) ghi: gate chỉ so `label_version`; đổi dân số mà không đổi `LABEL_VERSION` thì gate so AUC của hai bài toán khác nhau.

---

## B5. `_assert_panel_not_contaminated` — chốt chặn dữ liệu bẩn

[train.py:238](../../AI/forecast-service/app/training/train.py#L238)

**Làm gì.** Tính 2 số trên `panel`:
- `churn_rate` = tỉ lệ nhãn 1.
- `stale_ratio` = tỉ lệ dòng có `recency` > (khoảng cách mốc sớm nhất → mốc muộn nhất + cửa sổ nhãn).

Có **cả 2** dấu hiệu (`churn_rate > 0,90` **và** `stale_ratio > 0,50`) → `raise RuntimeError`, dừng train. Chỉ 1 dấu hiệu → ghi cảnh báo rồi cho đi tiếp. Không trả gì.

**Vì sao cần:** trộn 2 nguồn dữ liệu lệch năm trong cùng 1 DB làm model chỉ học "user thuộc nguồn nào" → AUC cao giả. Đã xảy ra thật ngày 2026-08-04: AUC **0,9908** so với 0,8415 trên dữ liệu sạch ([train.py:246-250](../../AI/forecast-service/app/training/train.py#L246-L250)).

**Output thật:**

| Panel | `churn_rate` | `stale_ratio` | Kết quả |
|---|---|---|---|
| Panel thật của lần chạy | 0,6299 | 0,0 | Không raise, không cảnh báo (`span_days = 136`) |
| Panel tôi **cố ý làm bẩn** (gán `churn_label = 1`, `recency = 9999`) | 1,0 | 1,0 | **Raise** |

Thông báo lỗi: *"Panel huấn luyện có dấu hiệu NHIỄM dữ liệu lệch mốc thời gian: tỉ lệ churn 1.0000 (> 0.9) và 100.0% user có đơn cuối cùng còn cũ hơn cả mốc cắt sớm nhất (2026-05-18)…"*

**Điểm cần biết:** ngưỡng 0,90 và 0,50 do code chọn; comment ghi 0,90 "chọn cao có chủ đích" để không chặn oan.

---

## B6. `_evaluate_optimistic_split` — đo theo cách chia cũ để đối chiếu

[train.py:517](../../AI/forecast-service/app/training/train.py#L517)

**Làm gì.** Tái tạo **chủ đích** cách chia cũ: kiểm tra ở mốc mới nhất nhưng **chung user** với phần học. Chỉ để xem rò rỉ user thổi số lên bao nhiêu. Không dùng để kết luận chất lượng.

**Output thật:**

| | AUC | F1 |
|---|---|---|
| Chia cũ (chung user) | **0,7356** | 0,7705 |
| Grouped CV (A10) | **0,7353** | 0,7695 |

Số user kiểm tra cũng có mặt trong phần học: **8.413 / 10.501**.

**Điểm cần biết:** chênh AUC chỉ 0,0003, nằm trong sàn nhiễu 0,0139. Nghĩa là trên dữ liệu này, rò rỉ user **không** làm số đo đẹp hơn đáng kể.

---

## B7. Hai hàm metadata

**`_label_definition`** ([train.py:719](../../AI/forecast-service/app/training/train.py#L719)): ghi định nghĩa nhãn kèm mỗi model, để không so nhầm metric của hai định nghĩa khác nhau.

Output lần chạy: `label_version = "churn_label_v2_orders_120d_min2"`, `source = "orders"`, `window_days = 60`, `min_delivered_orders = 2`, `cutoffs_days_ago = [137, 118, 99, 80, 61]`.

**Điểm cần biết:** `label_version` ghi "120d" nhưng `window_days` ghi 60, vì script chạy chỉ ghi đè cửa sổ và mốc cắt, không ghi đè `LABEL_VERSION`. Chỉ ảnh hưởng nhãn tên của lần chạy này (model không được lưu).

**`_feature_importance`** ([train.py:734](../../AI/forecast-service/app/training/train.py#L734)): hệ số Logistic Regression sắp theo độ lớn giảm dần. Output ở bảng A8.

---

## B8. `train_and_evaluate` — hàm nối tất cả

[train.py:749](../../AI/forecast-service/app/training/train.py#L749)

Thứ tự chạy thật:

| Bước | Việc | Hàm / dòng |
|---|---|---|
| A1 | Dựng bảng học | [_build_training_panel](../../AI/forecast-service/app/training/train.py#L147) |
| A2 | K-Means + đặt tên cụm | [dòng 779-799](../../AI/forecast-service/app/training/train.py#L779) |
| A3 | Đo bằng grouped CV | [dòng 838](../../AI/forecast-service/app/training/train.py#L838) |
| A4 | Học model xuất bản trên **toàn bộ** panel | [dòng 869](../../AI/forecast-service/app/training/train.py#L869) |
| A5 | Chọn ngưỡng, xếp hạng (thang đã hiệu chỉnh) | `_calibrated_oof` → `_tune_threshold`, `_ranking_metrics` |
| A6 | Hiệu chỉnh isotonic cho model xuất bản | `_fit_calibrated` |
| A7 | Cổng thay model, lưu 2 model | [_retrain_gate](../../AI/forecast-service/app/training/train.py#L926), [save_model](../../AI/forecast-service/app/training/train.py#L936) |

**Hai model được lưu:**
- `churn_kmeans` = `{scaler, kmeans, cluster_labels}` + `segment_profiles`.
- `churn_classifier` = `classifier_bundle` (`scaler`, `model` đã hiệu chỉnh, `uncalibrated_model`, cờ `calibrated`) + `feature_importance`.

**Điểm cần biết:**
- Nguyên tắc "CV để đo, full-fit để dùng": metric đến từ grouped CV, còn model xuất bản học trên toàn bộ panel ([train.py:864-867](../../AI/forecast-service/app/training/train.py#L864-L867)).
- Cờ `calibrated = True` là **hợp đồng** với `risk_scoring.effective_threshold()`: bundle thiếu cờ này sẽ bị từ chối dùng ngưỡng đã tune.
- `cv.pop("_oof")` và `cv.pop("_folds")` ([dòng 840-843](../../AI/forecast-service/app/training/train.py#L840)) **bắt buộc**: hai khoá này chứa object sklearn và DataFrame, không JSON-hoá được; để lại thì `save_model` chết ở `json.dump`.

---

# PHẦN C: Tra nhanh cho phản biện

| Câu hỏi hay gặp | Hàm / mục trả lời |
|---|---|
| Vì sao chuẩn hoá? Vì sao MinMax cho LR, Quantile cho K-Means? | A8, B1 |
| 11 đặc trưng gồm gì, tính ra sao? | A2–A5 |
| Nhãn churn định nghĩa thế nào? Có nhìn tương lai không? | A6 |
| Vì sao chỉ giữ user ≥ 2 đơn? | A6, A7 |
| Kiểm tra model có công bằng không (rò rỉ)? | A10, B6 |
| `± 0,0139` nghĩa là gì? | A10 |
| Vì sao hiệu chỉnh xác suất? Ngưỡng 0,38 từ đâu? | A11, A12 |
| Chọn người phát voucher thế nào khi ngân sách có hạn? | A13 |
| 4 phân khúc từ đâu ra, đặt tên theo gì? | B1–B3 |
| Làm sao biết model mới không tệ hơn model cũ? | B4 |
| Làm sao biết dữ liệu không bị trộn nguồn? | B5 |

# PHẦN D: Điểm bất thường tôi thấy (dữ kiện, không kèm cách sửa)

1. **Permutation importance không có trong code.** [CAU_HOI_PHAN_BIEN_AI_CHURN.md](CAU_HOI_PHAN_BIEN_AI_CHURN.md) (phần 0) nhắc khái niệm này, nhưng tìm `permutation_importance` trong `AI/**/*.py` không ra gì. Code chỉ có `_feature_importance` (đọc hệ số LR).
2. **Tài liệu phản biện lệch code.** Nó nhắc `calibration.py` (đã xoá, theo `git status`) và số dòng cũ (vd "`train.py` dòng 317–327" cho `MinMaxScaler`, hiện nằm ở [train.py:386-389](../../AI/forecast-service/app/training/train.py#L386-L389)).
3. **Hai bộ số AUC khác nhau.** Tài liệu phản biện ghi 0,8414 ± 0,0299 (dòng 126); lần chạy này cho 0,7353 ± 0,0139 (cấu hình 60 ngày); `churn-risk-feature-overview.md` ghi 0,7354 ± 0,0138 (REES46, 31.458 dòng / 10.501 user). Lần chạy này có 31.857 dòng / 10.501 user.
4. **Ngưỡng thô.** Comment ghi ~0,61, lần chạy này đo 0,33 (A12).
5. **Đặt tên cụm.** "VIP Champions" và "Loyal Regulars" chỉ khác nhau khoảng 1,5% về `monetary`, nhưng churn lần lượt là 0,556 và 0,3996 (B2, B3).
6. **Tỉ lệ churn nền cao (0,6299).** Một cách gắn cờ "tất cả đều churn" đã có precision 0,6299 và recall 1,0 (F1 = 0,773). F1 của model ở ngưỡng 0,38 là 0,8253.
7. **`cart_abandon_count` có hệ số âm** (A8), ngược trực giác.
8. **`cancel_rate` và `discount_dependency` hệ số 0,0**, nhiều khả năng cột toàn 0 (A8).

---

*Output sinh bằng script ở thư mục scratchpad tạm của phiên làm việc (có thể bị dọn). Muốn lặp lại: dựng venv có `scikit-learn`, `pymysql`, `pandas<3`; bật Docker + `infra-mariadb` (cổng 3308); đặt cấu hình 60 ngày / 5 mốc như mục 0; chặn `save_model`.*
