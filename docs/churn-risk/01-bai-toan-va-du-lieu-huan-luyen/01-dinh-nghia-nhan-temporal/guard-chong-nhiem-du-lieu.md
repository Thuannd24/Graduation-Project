# Guard chống nhiễm dữ liệu & Tham số `reference_now`

> **Nguồn code tham chiếu (`feat/final-integration`):**
> `AI/forecast-service/app/training/train.py` (`_assert_panel_not_contaminated`, `_build_training_panel`), `AI/forecast-service/tests/test_qa_ph9_features.py` (`test_tc_ph9_seg_03_contamination_guard`).

---

## 1. Vì sao cần Guard chống nhiễm dữ liệu?

Trong quá trình phát triển (2026-08-04), từng xảy ra sự cố trộn dữ liệu lịch sử Olist (giai đoạn `2016–2018`) với dữ liệu synthetic (`2025–2026`) trong cùng một database trước khi train:
1. Các user thuộc tập dữ liệu cũ có đơn hàng cuối cùng cách các mốc cắt hiện tại nhiều năm.
2. Toàn bộ nhóm user cũ đều bị gán `churn_label = 1` và mang giá trị `recency` / `days_since_last_activity` lên tới hàng nghìn ngày.
3. Mô hình Logistic Regression chỉ cần phân biệt *"user thuộc nguồn dữ liệu nào"* là đã đạt **AUC ảo `0.9908`** (so với ~`0.84` trên dữ liệu sạch).
4. **Điểm nguy hiểm nhất:** `_retrain_gate()` chỉ chặn khi AUC mới **tụt** so với model cũ; trong trường hợp này AUC **tăng vọt bất thường**, nên gate sẽ cho model rác đè thẳng lên production nếu không chặn từ bước dựng panel.

---

## 2. Cơ chế kiểm tra của `_assert_panel_not_contaminated(panel, cutoffs)`

Ngay sau khi dựng `panel` và lọc `frequency >= 2`, `train.py` tính 2 chỉ số cảnh báo:

- **`CONTAMINATION_CHURN_RATE_MAX = 0.90`:** Tỷ lệ nhãn churn (`panel["churn_label"].mean()`) vượt 90% cho thấy nhãn gần như sụp về một lớp duy nhất.
- **`CONTAMINATION_STALE_RATIO_MAX = 0.50`:** Đo tỷ lệ user "chết từ lâu" bằng công thức:

```python
span_days = (max(cutoffs) - earliest_cutoff).days + LABEL_WINDOW_DAYS
stale_ratio = float((panel["recency"] > span_days).mean())
```

Vì `recency` là số ngày từ đơn `DELIVERED` gần nhất tới mốc cắt của chính dòng đó, nếu `recency > span_days` (lớn hơn cả khoảng cách từ mốc cắt sớm nhất tới mốc cắt muộn nhất cộng thêm toàn bộ cửa sổ nhãn 120 ngày), đơn hàng cuối cùng của user đó nằm trước cả mốc sớm nhất một khoảng rất xa.

### Quy tắc xử lý
| Tình huống | Hành động trong code | Ý nghĩa |
|---|---|---|
| `churn_rate > 0.90` **VÀ** `stale_ratio > 0.50` | **`raise RuntimeError(...)` chặn train ngay lập tức** | Xác nhận panel bị nhiễm 2 nguồn lệch mốc thời gian hoặc mốc cắt sai thời đại |
| Chỉ **1 trong 2** điều kiện vượt ngưỡng | **Ghi `logger.warning(...)` và cho chạy tiếp** | Có thể là tập dữ liệu lịch sử hợp lệ có churn rate cao thật |

*(Kiểm chứng bởi `test_tc_ph9_seg_03_contamination_guard` trong `tests/test_qa_ph9_features.py`: panel có 100% `churn_label = 1` và `recency = 2000` bị ném `RuntimeError`; panel sạch hơn không bị chặn.)*

---

## 3. Vai trò của `reference_now` khi train trên dữ liệu đóng băng

Mặc định `reference_now = None` trong `_build_training_panel()`, tức các mốc cắt `CUTOFF_DAYS_AGO` sẽ tính lùi từ `datetime.now()`.

Nếu cố ý train trên một bộ dữ liệu lịch sử đã đóng băng (ví dụ Olist 2016–2018 hoặc tập REES46 12/2019–4/2020) mà quên truyền `reference_now`, toàn bộ mốc cắt sẽ rơi vào năm hiện tại (nơi không có bất kỳ giao dịch tương lai nào), khiến mọi user đều nhận `churn_label = 1` và kích hoạt guard chặn train. Truyền `reference_now` neo đúng về ngày cuối cùng có dữ liệu của tập lịch sử giúp Temporal Split vận hành chính xác.
