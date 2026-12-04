# `QuantileTransformer` & Thuật toán K-Means trong `churn_kmeans`

> **Nguồn code tham chiếu (`feat/final-integration`):**
> `AI/forecast-service/app/training/train.py` (`N_CLUSTERS`, `train_and_evaluate`), `AI/forecast-service/app/services/risk_scoring.py`.

---

## 1. Bước chuẩn hóa: Vì sao dùng `QuantileTransformer`?

Trước khi chạy K-Means (thuật toán dựa trên khoảng cách Euclid), 11 đặc trưng có thang đo và độ lệch rất khác nhau (ví dụ `monetary` lên tới hàng trăm triệu VNĐ, `view_to_cart_conversion_rate` nằm trong `[0, 1]`, còn `days_since_last_activity` có thể mang giá trị mặc định `9999`).

Code trong `train.py` cấu hình:

```python
scaler_km = QuantileTransformer(
    n_quantiles=min(1000, len(panel)),
    output_distribution="normal",
    random_state=42,
)
X_km_scaled = scaler_km.fit_transform(panel[FEATURE_COLUMNS])
```

### Tác dụng kỹ thuật
1. **Miễn nhiễm với outlier (`9999` hoặc khách VIP chi tiêu đột biến):** Vì chuyển đổi dựa trên **thứ hạng phân vị** thay vì khoảng cách tuyến tính min–max, một giá trị `9999` không thể kéo nén 99% điểm dữ liệu còn lại về sát `0`.
2. **Đưa về phân phối chuẩn (`output_distribution="normal"`):** Giúp các chiều có trọng lượng tương đương nhau khi K-Means tính khoảng cách Euclid trong không gian 11 chiều.
3. **Giữ hợp đồng bundle:** Dù đổi sang `QuantileTransformer`, đối tượng vẫn lưu vào key `"scaler"` trong `model.joblib` nên `risk_scoring.py` chỉ cần gọi `kmeans_bundle["scaler"].transform(...)` mà không phải thay đổi logic suy luận.

---

## 2. Cấu hình K-Means & Đánh giá độ tách cụm (`Silhouette`)

Sau khi chuẩn hóa, K-Means được fit trực tiếp trên toàn bộ `panel`:

```python
kmeans = KMeans(n_clusters=N_CLUSTERS, random_state=42, n_init="auto")  # N_CLUSTERS = 4
panel["cluster"] = kmeans.fit_predict(X_km_scaled)
silhouette = float(silhouette_score(X_km_scaled, panel["cluster"]))
```

- **`N_CLUSTERS = 4`:** Chia tập khách hàng thành 4 cụm theo hình học dữ liệu (tâm cụm tự dịch chuyển theo phân phối dữ liệu mỗi lần retrain).
- **Độ tách cụm đo được (`silhouette_score`):**
  - Trên dữ liệu synthetic ban đầu (trước khi sửa scaler): `0.286` (với `MinMaxScaler`).
  - Trên tập dữ liệu REES46 thật (`31.458` dòng panel, dùng `QuantileTransformer`): **`0.3484`**.

---

## 3. Bảo vệ trường hợp cụm rỗng lúc Predict (`risk_scoring.py`)

Khi K-Means fit với `n_clusters = 4`, có trường hợp hiếm một `cluster_id` không có mẫu nào rơi vào hoặc bị thiếu key khi groupby gán nhãn ở `_assign_cluster_labels`.

Tại `risk_scoring.py`:
```python
result["segment"] = [cluster_labels.get(int(c), "Unknown") for c in cluster_ids]
```
Dùng `.get(int(c), "Unknown")` thay vì truy cập trực tiếp `cluster_labels[int(c)]` giúp quá trình dự đoán **không bị crash bởi `KeyError`** — user rơi vào cụm đó chỉ đơn giản nhận `"Unknown"` và không khớp nhóm `At Risk`.
