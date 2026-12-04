# Gán nhãn cụm hậu nghiệm & Business Logic (`_assign_cluster_labels`)

> **Nguồn code tham chiếu (`feat/final-integration`):**
> `AI/forecast-service/app/training/train.py` (`_assign_cluster_labels`, `_segment_profiles`, `SEGMENT_PROFILE_DIMS`, `SEGMENT_CHURN_SPREAD_WARN`), `AI/forecast-service/tests/test_qa_ph9_features.py` (`test_tc_ph9_seg_01`, `test_tc_ph9_seg_02`).

Một điểm bản chất cần nắm vững: **K-Means chỉ gom nhóm khách hàng dựa trên sự tương đồng của 11 đặc trưng — thuật toán hoàn toàn không hiểu đâu là khách `VIP Champions` hay đâu là `At Risk`.**

---

## 1. Quy trình 3 giai đoạn từ cụm toán học tới nhãn nghiệp vụ

### Giai đoạn 1: K-Means phân cụm thuần dữ liệu
K-Means chia toàn bộ khách hàng thành 4 cụm (`cluster_id` từ `0` đến `3`) chỉ dựa vào 11 đặc trưng đầu vào (không đưa `churn_label` vào làm feature).

### Giai đoạn 2: Tính chỉ số mô tả hậu nghiệm cho từng cụm
Sau khi K-Means đã gán `cluster` xong, `_assign_cluster_labels(panel)` và `_segment_profiles()` mới đối chiếu với `churn_label` và `monetary` có sẵn trong `panel` để tính cho từng cụm:
- `churn_rate = mean(churn_label)` (tỷ lệ rời bỏ thực đo trong cụm)
- `size` (số dòng panel trong cụm)
- `monetary` trung bình
- Trung bình của 6 chiều đặc trưng tiêu biểu (`SEGMENT_PROFILE_DIMS`: `frequency`, `monetary`, `recency`, `days_since_last_activity`, `cart_abandon_count`, `recent_view_count`) để giải thích *"vì sao cụm này gọi là At Risk"* khi báo cáo.

### Giai đoạn 3: Business Logic gán tên phân khúc
Logic gán nhãn trong `_assign_cluster_labels`:
1. **Cụm có `churn_rate` cao nhất** (`stats["churn_rate"].idxmax()`) được gán nhãn **`"At Risk"`**.
2. **Các cụm còn lại** được sắp xếp theo `monetary` trung bình giảm dần và gán lần lượt:
   - Hạng 1: **`"VIP Champions"`**
   - Hạng 2: **`"Loyal Regulars"`**
   - Hạng 3: **`"Lapsed"`**
   - Nếu `k > 4` (nhiều cụm hơn danh sách nhãn): cụm dư được đặt tên **`"Value Tier {rank + 1}"`** (đảm bảo bởi `test_tc_ph9_seg_02_more_clusters_than_labels`).

### Cảnh báo độ phân tách rủi ro (`SEGMENT_CHURN_SPREAD_WARN = 0.10`)
Hệ thống đo `spread = max(churn_rate) - min(churn_rate)` giữa các cụm. Nếu `spread < 0.10`, logger sẽ cảnh báo rằng chiều `segment` gần như không phân biệt được rủi ro so với việc dùng xác suất thuần.

---

## 2. Kết quả đo thực tế trên dữ liệu REES46 (`31.458` dòng panel / `10.501` user)

| Phân khúc (`segment`) | Số dòng panel | `churn_rate` đo được | `monetary` TB (VNĐ) | `recency` TB (ngày) |
|---|---:|---:|---:|---:|
| **`At Risk`** | 8.570 | **`0.8426`** | 32.416.654 | **50.5** |
| `Loyal Regulars` | 10.265 | `0.6711` | 40.570.520 | 19.5 |
| `Lapsed` | 5.523 | `0.5602` | 15.175.844 | 16.2 |
| `VIP Champions` | 7.100 | `0.3731` | **75.312.825** | 11.0 |

- Cụm `At Risk` có tỷ lệ churn cao gấp **`2.26×`** nhóm `VIP Champions` (`spread = 46.95` điểm %, vượt xa ngưỡng `0.10`), chứng minh phân khúc K-Means thực sự tách được nhóm rủi ro cao chỉ từ cấu trúc 11 đặc trưng.

---

## 3. Vì sao loại bỏ cách gán nhãn bằng "4 Archetype tự vẽ" trước đây?

Ở các phiên bản đầu:
- **Lỗi 1 (gộp cụm):** Khai báo `k=4` nhưng logic cũ chỉ gán ra 2 tên (`VIP Champions` chiếm ~64% dân số, `At Risk` phần còn lại).
- **Lỗi 2 (khớp archetype bằng `linear_sum_assignment`):** Giả định luôn tồn tại 4 hình mẫu cứng (`VIP`, `At Risk`, `Hibernating`, `New Customers`). Sau khi siết dân số về `>= 2` đơn `DELIVERED`, nhóm `New Customers` (0–1 đơn) và `Hibernating` không còn tồn tại trong panel — khiến thuật toán ép ghép nhầm nhóm có **giá trị cao nhất** (`monetary` ~239 triệu trên dữ liệu cũ) thành `New Customers` và đẩy `At Risk` vào nhóm giá trị thấp nhất.

Giải pháp hiện tại dùng **chính `churn_rate` thực đo trên panel** để định danh cụm `At Risk`, hoàn toàn khách quan và thích ứng theo dữ liệu thật.
