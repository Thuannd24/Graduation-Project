# Xử lý `NaN` đầu vào & Hệ quả của giá trị ngoại lai `9999`

> **Nguồn code tham chiếu (`feat/final-integration`):**
> `AI/shared-common/shared_common/features/assembler.py`, `AI/forecast-service/app/training/train.py`, `AI/forecast-service/tests/test_qa_ph9_features.py` (`test_tc_ph9_feat_02`, `test_tc_ph9_feat_05`, `test_tc_ph9_feat_06`).

Các mô hình học máy của `scikit-learn` (`KMeans`, `LogisticRegression`) không chấp nhận `NaN`. Do hai nhóm feature đến từ hai nguồn độc lập (`orders` và `user_events`), bài toán tiền xử lý phải giải quyết triệt để trường hợp thiếu dữ liệu ở một phía mà **không làm sai lệch ngữ nghĩa**.

---

## 1. Chiến lược điền mặc định trong `assembler.py`

Khi ghép vector 11 đặc trưng qua `outer join` theo `user_id` (`build_feature_matrix()`):
- **Các cột đếm, tiền, tỷ lệ** (`frequency`, `monetary`, `avg_order_value`, `cancel_rate`, `discount_dependency`, `recent_view_count`, `cart_abandon_count`, `view_to_cart_conversion_rate`, `category_diversity_viewed`) → điền `0` hoặc `0.0`.
- **Các cột khoảng thời gian "bao lâu chưa xảy ra"** (`recency`, `days_since_last_activity`) → **KHÔNG được điền `0`** (vì `0` nghĩa là *"vừa mới xảy ra hôm nay"*, ngược hẳn với *"chưa từng xảy ra"*!). Code điền **`9999`** (nghĩa là *"rất lâu rồi / chưa từng có"*).

Ngoài ra, khi tính các tỷ lệ (`avg_order_value = monetary / frequency`, `cancel_rate`, `discount_dependency`, `view_to_cart_conversion_rate`), code dùng `denominator.replace(0, np.nan)` rồi `.fillna(0.0)` thay vì `pd.NA` để tránh pandas biến cột thành `dtype=object` và phát sinh `FutureWarning`.

---

## 2. Tác động đối lập của giá trị `9999` lên 2 nhánh Model

Chính con số mặc định `9999` tạo ra một bài học kỹ thuật quan trọng về chọn **Scaler**:

### 2.1. Với K-Means (`churn_kmeans`): `9999` phá hỏng `MinMaxScaler` → Phải dùng `QuantileTransformer`
Nếu dùng `MinMaxScaler` trên dữ liệu có giá trị lớn nhất là `9999`:

$$
x_{\text{scaled}} = \frac{x - x_{\min}}{9999 - x_{\min}}
$$

- Một khách mua cách đây 5 ngày và một khách mua cách đây 90 ngày sau khi chia cho `9999` đều bị ép sát về gần `0` (`0.0005` vs `0.009`), trong khi user có `9999` nằm ở tận `1.0`.
- Khoảng cách Euclid trong K-Means bị thống trị bởi khoảng trống tới `9999`, khiến 99% user bình thường dồn vào 1 cụm và Silhouette ban đầu chỉ đạt `~0.286`.
- **Cách sửa trong `train.py`:** Dùng `QuantileTransformer(n_quantiles=min(1000, len(panel)), output_distribution="normal", random_state=42)`. Vì biến đổi theo **thứ hạng phân vị (rank-transform)**, `QuantileTransformer` hoàn toàn miễn nhiễm với khoảng cách tuyệt đối của outlier `9999` và trải đều phân phối thành dạng chuẩn.

### 2.2. Với Logistic Regression (`churn_classifier`): vẫn dùng `MinMaxScaler`
- Đầu tiên, tập huấn luyện (và dân số chấm điểm production) đã lọc **`frequency >= 2` đơn `DELIVERED`**, nên `recency = 9999` **không xuất hiện** trong tập dữ liệu của classifier.
- Chỉ còn khả năng `days_since_last_activity = 9999` nếu một khách có $\ge 2$ đơn hàng nhưng không có bất kỳ log hành vi nào trong `user_events` trước `cutoff` (những người im lặng hoàn toàn trên kênh web/app, có độ rủi ro khác biệt rõ).
- Do đó `_fit_classifier` giữ nguyên `MinMaxScaler()`, giúp đưa các feature về cùng đoạn `[0, 1]` và giữ nguyên ý nghĩa tuyến tính của hệ số `coef_`.
