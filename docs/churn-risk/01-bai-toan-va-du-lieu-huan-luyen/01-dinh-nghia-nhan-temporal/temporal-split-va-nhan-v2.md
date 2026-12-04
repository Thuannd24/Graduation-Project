# Temporal Split & Định nghĩa nhãn Churn (`v1` vs `v2` / `v3`)

> **Nguồn code tham chiếu (`feat/final-integration`):**
> `AI/forecast-service/app/training/labels.py`, `AI/forecast-service/app/training/label_diagnostics.py`, `AI/forecast-service/app/training/train.py`.

Trong bài toán churn, **nhãn `churn_label` không được con người gán thủ công** (làm vậy sẽ tạo suy luận vòng tròn khi model chỉ học lại chính quy tắc gán nhãn). Thay vào đó, nhãn được sinh tự động từ dữ liệu lịch sử theo nguyên tắc **Temporal Split (chia tách theo dòng thời gian)**.

---

## 1. Nguyên tắc Temporal Split

Tại mỗi thời điểm cắt `cutoff` nằm trong quá khứ:

```text
◄───────── Cửa sổ QUÁ KHỨ (<= cutoff) ─────────► │ ◄── Cửa sổ TƯƠNG LAI (cutoff, cutoff + window_days] ──►
  Tính vector 11 đặc trưng X(as_of = cutoff)     │   Quan sát thực tế hành vi tiếp theo:
  (tuyệt đối không dùng dữ liệu sau cutoff)      │    • Có đặt đơn     -> churn_label = 0
                                                 │    • Không đặt đơn  -> churn_label = 1
```

**Điều kiện bắt buộc:** Mốc `cutoff + window_days` phải nằm hoàn toàn ở **quá khứ** so với thời điểm cuối cùng có dữ liệu (hoặc hiện tại) để nhãn quan sát được là sự thật đã xảy ra, không rò rỉ tương lai.

---

## 2. Cấu hình mặc định trong code (`LABEL_VERSION = "churn_label_v2_orders_120d_min2"`)

Trong `train.py` và `labels.py`:
- **`CUTOFF_DAYS_AGO = [270, 240, 210, 180, 150]`:** Lấy 5 lát cắt cách hiện tại từ 150 đến 270 ngày (mỗi mốc cách nhau 30 ngày).
- **`LABEL_WINDOW_DAYS = 120`:** Khoảng quan sát sau mốc cắt là 120 ngày. Mốc gần nhất phải là `150` ngày trước (`120 + 30` ngày đệm) để đảm bảo đủ cửa sổ quan sát 120 ngày trong quá khứ.
- **`LABEL_SOURCE = "orders"`:** Chỉ xét việc **có đặt đơn hàng** trong `(cutoff, cutoff + 120 ngày]` hay không (kiểm tra trên bảng `orders`, bất kể trạng thái đơn).
- **`MIN_DELIVERED_ORDERS_FOR_CHURN = 2`:** Sau khi ghép 5 mốc thành `panel`, chỉ giữ các dòng mà tại `cutoff` tương ứng, user đã có **`frequency >= 2` đơn `DELIVERED`**.
  - *Ý nghĩa nghiệp vụ:* Khách chưa từng mua hoặc mới mua 1 lần chưa hình thành thói quen lặp lại để gọi là "khách mua hàng đã rời bỏ" (đó là bài toán kích hoạt khách mới / onboarding).

*(Lưu ý kiểm thử `test_tc_ph9_label_01_window_boundaries` trong `tests/test_qa_ph9_features.py`: đơn tạo **đúng tại mốc `as_of`** không được tính vào cửa sổ nhãn tương lai `(as_of, as_of + window]`, còn đơn tạo đúng mốc `as_of + window` vẫn được tính là `churn_label = 0`.)*

---

## 3. Tiến hóa định nghĩa nhãn: Vì sao bỏ `v1`, chọn `v2` và có `v3`?

### 3.1. Vấn đề của nhãn `v1` (`source = "activity"`, cửa sổ 30 ngày, mọi user)
Ở bản đầu tiên, nhãn được định nghĩa là *"không có hoạt động nào (xem **HOẶC** mua) trong 30 ngày tới"* (`orders ∪ user_events`).
- **Hệ quả đo được trong `label_diagnostics.py`:** Feature mạnh nhất là `category_diversity_viewed` (số danh mục **xem** trong 30 ngày qua) đạt permutation importance tới **`0.2253`**, áp đảo hạng nhì (`0.0285`).
- **Nguyên nhân:** Cả nhãn và feature cùng đọc từ nguồn `user_events`, ở hai cửa sổ 30 ngày kề nhau, cùng đo khái niệm "có hoạt động". Bài toán bị biến thành câu hỏi gần như hiển nhiên (*tautology*): *"User đang hoạt động hôm nay có tiếp tục hoạt động ngày mai không?"* → AUC thổi lên ~`0.93`, nhưng mọi nỗ lực thêm feature đều vô dụng.

### 3.2. Vì sao `v2` chọn 120 ngày trên `orders` (không chọn 60 ngày trên dữ liệu synthetic)?
Qua lưới chẩn đoán `label_diagnostics.py` (`[60, 90, 120]` ngày × `["activity", "orders"]` × lọc `[0, 2]` đơn):
- Nhãn `orders` **tách rời nguồn nhãn (`orders`) khỏi nguồn feature hành vi (`user_events`)**, buộc hành vi duyệt web phải dự đoán xuyên nguồn về khả năng đặt đơn.
- Trên dữ liệu synthetic ban đầu (`lambdaBase ~ lognormal(log 0.5, 0.9)`, trung vị ~0.5 đơn/tháng), cửa sổ 60 ngày cho $P(\text{không đơn} \mid \lambda=0.5) = e^{-1} \approx 0.37$ — khoảng **37% user khỏe mạnh bị gắn nhầm nhãn churn** do nhiễu Poisson ngẫu nhiên. Cửa sổ **120 ngày** cho tỷ lệ churn ổn định (~`0.2624`) và AUC grouped CV vững hơn.

### 3.3. Cấu hình `v3` trong thí nghiệm dữ liệu thật REES46 (`churn_label_v3_orders_60d_min2_rees46real`)
Khi chuyển sang kiểm chứng trên dữ liệu hành vi thật REES46 (`12/2019–4/2020`, tổng chiều dài chỉ ~151 ngày), khoảng thời gian không đủ để đặt 5 mốc cắt cho cửa sổ 120 ngày (cần $\ge 390$ ngày). Do đó thí nghiệm REES46 (`retrain_on_real_rees46.py`, ghi nhận trong `docs/AI/churn-risk-feature-overview.md` và `model_card.py`) ghi đè cửa sổ xuống **60 ngày** (mốc cắt `61–137` ngày trước cuối dữ liệu), thu được panel **31.458 dòng / 10.501 user / tỷ lệ churn `0.6311`**.
- Vì khác cửa sổ nhãn (`60d` vs `120d`), **tuyệt đối không so sánh trực tiếp chỉ số AUC** giữa run `v2` và run `v3`.
