# Tổng quan: Bài toán & Dữ liệu huấn luyện AI Churn Risk

Trước khi đưa dữ liệu vào K-Means hay Logistic Regression, chất lượng của mô hình phụ thuộc quyết định vào **3 yếu tố**: (1) vector đầu vào có đại diện đúng hành vi không, (2) nhãn `churn_label` có bị rò rỉ tương lai hoặc tự lặp lại định nghĩa của feature không, và (3) cách chia tập train/test có bị lộ mặt người dùng không.

---

## 1. Vector 11 đặc trưng đầu vào (`FEATURE_VERSION = "churn_v1"`)

Cả hai mô hình nhận cùng bộ `FEATURE_COLUMNS` (11 chiều) được chuẩn hóa trong `AI/shared-common/shared_common/features/assembler.py`:

### Nhóm 1 — 6 đặc trưng từ lịch sử đơn hàng (`orders`)
| Tên feature | Ý nghĩa | Giá trị mặc định khi thiếu |
|---|---|---|
| `recency` | Số ngày từ đơn `DELIVERED` gần nhất tới mốc xét `as_of` | `9999` |
| `frequency` | Tổng số đơn `DELIVERED` tới mốc `as_of` | `0` |
| `monetary` | Tổng `total_amount` các đơn `DELIVERED` tới mốc `as_of` | `0.0` |
| `avg_order_value` | Giá trị trung bình mỗi đơn (`monetary / frequency`) | `0.0` |
| `cancel_rate` | Tỷ lệ đơn `CANCELLED` trên tổng số đơn mọi trạng thái | `0.0` |
| `discount_dependency` | Tỷ lệ đơn có sử dụng `coupon_code` trên tổng số đơn | `0.0` |

### Nhóm 2 — 5 đặc trưng từ hành vi tương tác (`user_events`)
| Tên feature | Ý nghĩa | Giá trị mặc định khi thiếu |
|---|---|---|
| `recent_view_count` | Số lượt xem sản phẩm trong `7` ngày gần nhất trước `as_of` | `0` |
| `days_since_last_activity` | Số ngày từ hành động gần nhất tới `as_of` | `9999` |
| `cart_abandon_count` | Số lần thêm giỏ trong `30` ngày gần nhất mà không có đơn trong `24h` sau đó | `0` |
| `view_to_cart_conversion_rate` | Tỷ lệ `(số lần thêm giỏ) / (số lượt xem)` trong `30` ngày gần nhất | `0.0` |
| `category_diversity_viewed` | Số danh mục riêng biệt đã xem trong `30` ngày gần nhất | `0` |

---

## 2. Hai kiểu học máy trên cùng tập panel

Khi huấn luyện (`AI/forecast-service/app/training/train.py`), hệ thống dựng một bảng **panel nhiều lát cắt thời gian** (`_build_training_panel()`), sau đó dùng cho 2 mục đích khác nhau:

- **Model 1 (K-Means — Unsupervised):** dùng 11 đặc trưng để gom cụm tương đồng hành vi; sau khi chia cụm xong mới dùng `churn_label` của panel để **đo tỷ lệ churn từng cụm** và đặt tên phân khúc.
- **Model 2 (Logistic Regression — Supervised):** học trực tiếp ánh xạ `11 đặc trưng → churn_label` (`0` hoặc `1`) và kiểm định qua **Grouped CV tách user + nhân quả thời gian**.

---

## 3. Các thư mục con đi sâu

| Thư mục | Nội dung chi tiết | Các file bên trong |
|---|---|---|
| [`01-dinh-nghia-nhan-temporal/`](01-dinh-nghia-nhan-temporal/temporal-split-va-nhan-v2.md) | Cách sinh nhãn không rò rỉ tương lai & guard chống trộn dữ liệu | `temporal-split-va-nhan-v2.md`, `guard-chong-nhiem-du-lieu.md` |
| [`02-tien-xu-ly-va-chia-tap/`](02-tien-xu-ly-va-chia-tap/xu-ly-nan-va-outlier-9999.md) | Hệ quả của giá trị mặc định `9999` lên scaler & giao thức Grouped CV | `xu-ly-nan-va-outlier-9999.md`, `grouped-cv-chong-leakage.md` |
