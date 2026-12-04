# Mô hình tuyến tính Logistic Regression & Giải thích hệ số `coef_`

> **Nguồn code tham chiếu (`feat/final-integration`):**
> `AI/forecast-service/app/training/train.py` (`_fit_classifier`, `_feature_importance`), `AI/forecast-service/app/training/ablation.py`, `AI/forecast-service/app/training/model_card.py`.

Model 2 (`churn_classifier`) dùng **Logistic Regression** làm bộ phân loại nền (base estimator) để học mối quan hệ giữa 11 đặc trưng và nhãn `churn_label` (`0` / `1`).

---

## 1. Cấu trúc `_fit_classifier` trong `train.py`

```python
scaler = MinMaxScaler()
X = scaler.fit_transform(train_df[columns])
clf = LogisticRegression(class_weight="balanced", max_iter=1000)
clf.fit(X, train_df["churn_label"])
```

### Công thức dự đoán xác suất thô
Sau khi `MinMaxScaler` đưa 11 đặc trưng $x_1, \dots, x_{11}$ về đoạn $[0, 1]$, mô hình tính tổng có trọng số (log-odds) rồi đi qua hàm Sigmoid:

$$
z = w_0 + \sum_{i=1}^{11} w_i x_i \qquad \Longrightarrow \qquad P_{\text{raw}}(y = 1 \mid x) = \frac{1}{1 + e^{-z}}
$$

- **Hệ số dương ($w_i > 0$):** Feature càng lớn thì xác suất churn càng tăng (ví dụ `recency`, `days_since_last_activity`).
- **Hệ số âm ($w_i < 0$):** Feature càng lớn thì xác suất churn càng giảm (ví dụ `frequency`).
- **Tham số `class_weight="balanced"`:** `scikit-learn` tự động gán trọng số lớp $w_c = \frac{n_{\text{samples}}}{2 \times n_c}$ để lớp thiểu số không bị lấn át khi tỷ lệ churn thực tế bị lệch (ví dụ ~26% ở synthetic v2 hoặc ~63% ở REES46 v3). *(Chính tham số này lại gây méo thang xác suất thô — xem bài tiếp theo về Calibration.)*

---

## 2. Vì sao chọn Logistic Regression thay vì mô hình cây phức tạp?

Trên tập dữ liệu REES46 thật (`10.501` user), nhóm tác giả đã thử nghiệm thêm **9 thuật toán khác** (CatBoost, LightGBM, XGBoost, GradientBoosting, RandomForest, SVM, Decision Tree đơn, KNN, Gaussian Naive Bayes) trên cùng bộ fold Grouped CV (`docs/AI/churn-risk-feature-overview.md` mục 3.2):
- Nhóm boosting hiện đại (LightGBM/XGBoost/CatBoost) chỉ nhỉnh hơn `+0.0014` đến `+0.0082` AUC — **nằm trong sàn nhiễu (`±0.0138`)**, không thắng có ý nghĩa thống kê.
- Nhóm cổ điển (SVM, KNN, Naive Bayes, cây đơn) **kém hơn rõ rệt** (`-0.012` đến `-0.026` AUC).
- Trên dữ liệu synthetic trước đó, LightGBM (`0.7340`) còn **thấp hơn** Logistic Regression (`0.7521`).

Vì ranh giới quyết định trên 11 đặc trưng vốn gần tuyến tính, Logistic Regression ít tham số, chống overfit tốt, tốc độ nhanh và dễ kiểm soát hơn.

---

## 3. Lưu ý cực quan trọng khi đọc hệ số `coef_` (Đa cộng tuyến)

Trong `train.py`, `classifier_bundle` vẫn lưu kèm `"uncalibrated_model": clf` (vì `CalibratedClassifierCV` không có thuộc tính `.coef_`) để `_feature_importance(clf)` ghi nhận hướng `+`/`-` của từng hệ số.

Tuy nhiên, **`KNOWN_LIMITATIONS` trong `model_card.py` và `ablation.py` cảnh báo rõ:**
> **Không được đọc trị tuyệt đối $|w_i|$ của Logistic Regression như "độ quan trọng thật" của feature.**

Lý do: các đặc trưng trong bộ `churn_v1` có **đa cộng tuyến nặng** (đo tương quan Spearman: `frequency ↔ monetary = 0.877`, `days_since_last_activity ↔ recent_view_count = -0.847`, `category_diversity_viewed ↔ recent_view_count = 0.751`). Khi hai feature tương quan mạnh, Logistic Regression có thể chia trọng số tùy ý giữa chúng (thậm chí đẩy một feature lên rất cao và dìm feature kia xuống gần 0 hoặc đảo dấu).

Để biết feature nào thực sự đóng góp vào khả năng phân tách, phải dùng **`permutation_importance`** trên holdout trong `ablation.py` (đo mức sụt giảm AUC khi xáo trộn từng cột).
