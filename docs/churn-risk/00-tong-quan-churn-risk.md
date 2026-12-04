# Tổng quan AI Churn Risk — Kiến thức nền & Bản đồ hệ thống

Tài liệu này là điểm xuất phát cho toàn bộ cây tri thức **AI Churn Risk**, tổng hợp chuẩn xác từ source code trên nhánh **`feat/final-integration`** (kèm đối chiếu kết quả thí nghiệm lịch sử từ nhánh `ai/behavoir` khi phân tích tiến hóa phương pháp).

Phạm vi của bộ tài liệu này tập trung **thuần túy vào phần lõi AI**: thiết kế bài toán, nhãn dữ liệu, tiền xử lý, hai mô hình học máy chạy song song, hiệu chỉnh xác suất và đánh giá/phản biện khoa học — không đi vào luồng thu thập event đầu vào hay luồng kích hoạt chiến dịch phía backend.

---

## 1. Bài toán AI Churn Risk là gì?

Trong thương mại điện tử, **Churn (rời bỏ)** là trạng thái khách hàng từng mua sắm nhưng ngừng quay lại đặt đơn trong một khoảng thời gian dài tiếp theo.

Thay vì gán nhãn bằng cảm tính hay viết vài câu `if/else` cứng, hệ thống AI Churn Risk giải quyết hai bài toán học máy trên **tập khách hàng đã từng mua lặp lại (`>= 2` đơn `DELIVERED`)**:

1. **Phân khúc hành vi (Segmentation — Không giám sát):** Khách hàng này thuộc nhóm hành vi nào (`At Risk`, `VIP Champions`, `Loyal Regulars`, `Lapsed`)?
2. **Dự đoán xác suất rời bỏ (Churn Probability — Có giám sát):** Xác suất khách hàng này **không đặt đơn nào** trong cửa sổ tương lai (`120` ngày theo cấu hình code mặc định, hoặc `60` ngày trong thí nghiệm REES46) là bao nhiêu?

Từ xác suất hiệu chỉnh $P(\text{churn})$ và tổng chi tiêu lịch sử `monetary`, AI tính ra đại lượng ưu tiên:

$$
\text{expected\_loss} = \text{churn\_probability} \times \text{monetary}
$$

*(Lưu ý phản biện: đây là điểm ưu tiên theo giá trị lịch sử có trọng số rủi ro dùng để xếp hạng tương đối khi ngân sách hạn chế, không phải số tiền chắc chắn sẽ mất trong tương lai — xem chi tiết ở phần Model 2.)*

---

## 2. Bức tranh kiến trúc lõi AI (Step đầu tiên cần nắm)

Toàn bộ phần lõi AI trong `AI/forecast-service` vận hành theo kiến trúc **2 model độc lập chạy song song** trên cùng một vector **11 đặc trưng** (`FEATURE_VERSION = "churn_v1"`):

```text
                      Vector 11 đặc trưng (churn_v1)
                (6 từ đơn hàng + 5 từ hành vi người dùng)
                          │                   │
         ┌────────────────┘                   └────────────────┐
         ▼                                                     ▼
[Model 1: churn_kmeans]                             [Model 2: churn_classifier]
 • Unsupervised (K-Means, k=4)                       • Supervised (Logistic Regression)
 • Scaler: QuantileTransformer                       • Scaler: MinMaxScaler
 • Gán nhãn cụm hậu nghiệm theo churn_rate           • Bọc CalibratedClassifierCV(isotonic)
         │                                                     │
         ▼                                                     ▼
   Đầu ra: segment                                   Đầu ra: churn_probability (0.0–1.0)
   ("At Risk", "VIP Champions", ...)                 → suy dẫn expected_loss = P × monetary
```

### Nguyên tắc thiết kế sống còn
- **Tách huấn luyện khỏi dự đoán:** Model chỉ được fit khi gọi huấn luyện tường minh (`POST /api/v1/models/train` → `train_and_evaluate()`), lưu artifact kèm metadata qua `shared_common/registry.py`. Khi phục vụ dự đoán (`RiskScoringService.predict()`), hệ thống **chỉ load model và predict, tuyệt đối không refit** để tâm cụm K-Means không bị dịch chuyển liên tục giữa các lần chạy.
- **Nhất quán dân số train và predict:** Model chỉ học trên khách hàng có `>= 2` đơn `DELIVERED` (`MIN_DELIVERED_ORDERS_FOR_CHURN = 2`). Mọi chấm điểm cho user `< 2` đơn là ngoại suy, không đáng tin.

---

## 3. Bản đồ điều hướng cây tri thức

Đọc theo thứ tự từ `01` → `02` → `03` để đi từ nền tảng bài toán tới thuật toán chi tiết và phản biện thực nghiệm:

| Thư mục con | Chủ đề | Điểm bắt đầu |
|---|---|---|
| **Chặng 1 — Bài toán & Dữ liệu huấn luyện** | 11 features đầu vào, Temporal Split (nhãn v2), guard chống nhiễm dữ liệu, xử lý `9999`/`NaN` và Grouped CV tách user | [`01-bai-toan-va-du-lieu-huan-luyen/00-tong-quan-du-lieu-huan-luyen.md`](01-bai-toan-va-du-lieu-huan-luyen/00-tong-quan-du-lieu-huan-luyen.md) |
| **Chặng 2 — Hai Model chạy song song** | Kiến trúc song song, K-Means (`QuantileTransformer` + gán nhãn hậu nghiệm), Logistic Regression (`Isotonic Calibration`, threshold, Retrain Gate, `expected_loss`) | [`02-hai-model-song-song/00-tong-quan-hai-model.md`](02-hai-model-song-song/00-tong-quan-hai-model.md) |
| **Chặng 3 — Đánh giá & Phản biện AI** | Benchmark Rule vs AI, Ablation + trần thông tin 11 features, giới hạn hệ thống & hướng phát triển | Thư mục [`03-danh-gia-va-phan-bien-ai/`](03-danh-gia-va-phan-bien-ai/rule-based-vs-ai-benchmark.md) |
