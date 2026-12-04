# Giao thức đánh giá Grouped CV chống rò rỉ theo User (`_evaluate_grouped_cv`)

> **Nguồn code tham chiếu (`feat/final-integration`):**
> `AI/forecast-service/app/training/train.py` (`_evaluate_grouped_cv`, `_evaluate_optimistic_split`).

---

## 1. Bẫy rò rỉ dữ liệu khi chia Panel nhiều mốc thời gian

Panel huấn luyện gồm tối đa 5 lát cắt thời gian cho cùng một tập khách hàng (`panel_rows` lớn gấp ~3–4 lần số `panel_users`).

Ở bản thiết kế đầu tiên (`_evaluate_optimistic_split` — hiện vẫn giữ lại để đo độ lớn của leakage), tập test lấy toàn bộ dòng ở `test_cutoff = panel["cutoff"].max()`, còn tập train lấy toàn bộ dòng ở các mốc `cutoff != test_cutoff`:
- **Vấn đề:** Hầu hết user nằm ở tập test **cũng xuất hiện trong tập train** (chỉ khác mốc cắt 30 ngày trước đó).
- Các chỉ số ổn định của cùng một user (như `frequency`, `monetary`, `avg_order_value`, `discount_dependency`) ở hai mốc kề nhau có tương quan rất cao và nhãn churn thường giống hệt nhau.
- **Hệ quả:** Model dễ học thuộc lòng *"nhận diện mặt user đã thấy"* thay vì học *quy luật churn tổng quát*. Trong trường hợp dữ liệu nhỏ (~340–500 user), cỡ mẫu hiệu dụng chỉ bằng số user độc lập chứ không phải số dòng panel; thêm feature gây nhiễu thậm chí có thể làm AUC trên split cũ tăng giả tạo.

---

## 2. Cách `_evaluate_grouped_cv` giải quyết triệt để

Hàm `_evaluate_grouped_cv(panel, test_cutoff)` (`CV_SPLITS = 5`) kết hợp đồng thời **2 điều kiện chặt**:
1. **User-disjoint (tách theo người dùng):** Tập user dùng để đánh giá ở một fold bị loại bỏ hoàn toàn khỏi tập train của fold đó.
2. **Temporal causality (nhân quả thời gian):** Tập test chỉ lấy ở mốc cắt mới nhất (`test_cutoff`), tập train chỉ lấy ở các mốc cắt cũ hơn (`cutoff != test_cutoff`).

```text
Tách toàn bộ user tại test_cutoff thành 5 fold (StratifiedKFold theo churn_label):

Ở mỗi Fold k:
  ├─ holdout_users = nhóm user thuộc fold k tại test_cutoff
  ├─ fold_test  = các dòng thuộc holdout_users tại test_cutoff
  └─ fold_train = các dòng KHÔNG thuộc holdout_users tại các mốc CŨ HƠN test_cutoff
```

### Lợi ích của thiết kế này
- **Không lộ danh tính user:** Model luôn bị kiểm tra trên những người dùng nó chưa từng nhìn thấy ở bất kỳ mốc cắt nào.
- **Không nhìn vào tương lai:** Mọi mẫu train đều nằm trước mốc thời gian của mẫu test.
- **Báo cáo `mean ± std` qua 5 fold:** Thay vì tin vào 1 lần chia holdout đơn lẻ (dễ dao động ±0.02–0.05), `std` giữa 5 fold đóng vai trò làm **sàn nhiễu (noise floor)** — mọi cải thiện ở mô hình hoặc feature mới phải vượt qua sàn nhiễu này mới được coi là có ý nghĩa thống kê.
- **Sinh Out-Of-Fold (`_oof`) sạch:** Vì các `holdout_users` giữa 5 fold rời nhau hoàn toàn, ghép 5 tập `fold_test` lại thu được tập dự đoán OOF mà mỗi user chỉ xuất hiện đúng 1 lần — dùng làm đầu vào an toàn cho việc hiệu chỉnh xác suất và tune ngưỡng.

---

## 3. Quy ước Production: "CV để đo, Full-fit để dùng"

Sau khi `_evaluate_grouped_cv` hoàn tất việc đo `auc_mean ± auc_std` và tính các ngưỡng trên tập OOF, model **xuất bản cho production** được fit lại trên **toàn bộ `panel`** (`_fit_classifier(panel)` và `_fit_calibrated(panel, scaler_clf)`) để tận dụng tối đa dữ liệu hiện có. Các metric ghi trong `metadata.json` luôn là metric trung thực từ Grouped CV, không phải metric tự kiểm trên tập full-fit.
