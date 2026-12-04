# Tổng quan: Kiến trúc Hai Model chạy Song song

> **Nguồn code tham chiếu (`feat/final-integration`):**
> `AI/forecast-service/app/training/train.py`, `AI/forecast-service/app/services/risk_scoring.py`, `AI/shared-common/shared_common/registry.py`, `AI/forecast-service/tests/test_qa_ph9_registry_pricing.py`.

---

## 1. "Chạy 2 model song song" nghĩa là gì?

Trong `RiskScoringService.predict()` (`risk_scoring.py`), từ **cùng một ma trận 11 đặc trưng `X[FEATURE_COLUMNS]`**, hệ thống đưa vào **hai mô hình độc lập nhau** (đầu ra của mô hình này **không** làm đầu vào cho mô hình kia):

```text
                Ma trận 11 đặc trưng X[FEATURE_COLUMNS]
                          │                   │
         ┌────────────────┘                   └────────────────┐
         ▼                                                     ▼
[Model 1: churn_kmeans]                             [Model 2: churn_classifier]
 • QuantileTransformer -> KMeans (k=4)               • MinMaxScaler -> LogisticRegression
 • Output: segment (nhãn chữ phân khúc)              • CalibratedClassifierCV(isotonic)
                                                     • Output: churn_probability (0.0–1.0)
                                                               │
                                                               ▼
                                                       expected_loss = churn_probability × monetary
```

### Vì sao tách 2 nhánh độc lập?
- **K-Means (`churn_kmeans`)** trả lời câu hỏi định tính: *"User thuộc nhóm hành vi nào?"* (`At Risk`, `VIP Champions`, `Loyal Regulars`, `Lapsed`).
- **Logistic Regression (`churn_classifier`)** trả lời câu hỏi định lượng: *"Xác suất rời bỏ của user là bao nhiêu?"* (`0.0–1.0`), từ đó tính được `expected_loss` để xếp thứ tự ưu tiên.
- Không đẩy nhãn K-Means làm feature vào Logistic Regression để tránh mất độ mịn của 11 đặc trưng gốc; đồng thời không bỏ K-Means vì cần nhãn phân khúc hành vi phục vụ phân tích/lựa chọn loại hành động.

---

## 2. Nguyên tắc "Chỉ Predict, Không Refit" & Model Registry

Một lỗi kinh điển trong phiên bản cũ (`rfm.py`) là fit lại K-Means mỗi khi nhận request: chỉ vì khởi tạo lại ngẫu nhiên, tâm cụm bị dịch chuyển liên tục khiến một user ở giờ này bị gán `At Risk` nhưng giờ sau lại thoát khỏi `At Risk` dù hành vi không đổi.

Hệ thống hiện tại tách bạch hoàn toàn hai pha thông qua `shared_common/registry.py`:
1. **Pha Train (`train_and_evaluate()`):** Fit cả hai model và scaler, gắn cùng một mã `version` (độ phân giải micro-giây `%Y%m%dT%H%M%S%f`), lưu xuống `{MODELS_DIR}/{name}/{version}/model.joblib` kèm `metadata.json` và ghi lịch sử vào `run_log.jsonl`.
2. **Pha Predict (`RiskScoringService.predict()`):** Nạp lại đúng cặp artifact đang trỏ bởi `latest.json` và **chỉ gọi `transform()` + `predict()` / `predict_proba()`**. Nếu chưa từng train, hàm ném `ModelNotTrainedError` thay vì bịa kết quả giả (`test_tc_ph9_thr_04_predict_requires_trained_model`).

---

## 3. Các thư mục con đi sâu

| Thư mục | Mô hình | Các file bên trong |
|---|---|---|
| [`01-model-1-kmeans-phan-cum/`](01-model-1-kmeans-phan-cum/quantile-scaler-va-kmeans.md) | Model 1 — K-Means (Không giám sát) | `quantile-scaler-va-kmeans.md`, `gan-nhan-cum-va-business-logic.md` |
| [`02-model-2-logistic-regression/`](02-model-2-logistic-regression/mo-hinh-tuyen-tinh-va-he-so.md) | Model 2 — Logistic Regression + Calibration (Có giám sát) | `mo-hinh-tuyen-tinh-va-he-so.md`, `hieu-chinh-xac-suat-calibration.md`, `threshold-retrain-gate-va-expected-loss.md`, `phan-bien.md` |
