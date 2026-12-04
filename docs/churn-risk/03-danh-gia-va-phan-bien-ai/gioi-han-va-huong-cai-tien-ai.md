# Giới hạn hệ thống AI & Hướng cải tiến tiếp theo

> **Nguồn code tham chiếu (`feat/final-integration` & đối chiếu `ai/behavoir`):**
> `AI/forecast-service/app/training/model_card.py` (`KNOWN_LIMITATIONS`), `docs/AI/churn-risk-feature-overview.md` (`feat/final-integration`), và `docs/canvas/churn-risk-roadmap.md` (`ai/behavoir`).

Để bảo vệ đồ án vững vàng, cần trình bày trung thực các giới hạn đã được chính codebase và thực nghiệm chỉ ra, thay vì chỉ báo cáo những con số đẹp nhất.

---

## 1. Các giới hạn đã biết của mô hình AI hiện tại

1. **Nguồn dữ liệu đánh giá (`REES46` vs dữ liệu sàn thật của hệ thống):**
   - Bộ số liệu định lượng chính (`AUC 0.7354 ± 0.0138`) đo từ thí nghiệm REES46 thật (`12/2019–4/2020`, ~151 ngày) được ánh xạ sang catalog Tiki — phản ánh hành vi người dùng thật của một sàn khác, không phải traffic thật tích lũy trên chính website đồ án.
   - Khi train mặc định trên dữ liệu seed synthetic, `AUC` dao động lớn theo từng lượt lấy mẫu (`~0.65–0.85`).
2. **Đánh đổi của cửa sổ nhãn dài (`120` ngày vs `60` ngày):**
   - Ở cấu hình mặc định trong `train.py` (`v2`, cửa sổ 120 ngày), mốc cắt gần nhất phải lùi `150` ngày (5 tháng) và xa nhất `270` ngày (9 tháng) → model không học được từ dữ liệu 5 tháng gần nhất.
   - Ở thí nghiệm REES46 (`v3`), do dữ liệu chỉ dài 151 ngày nên phải rút cửa sổ xuống 60 ngày → hai phiên bản nhãn `v2` và `v3` không so sánh trực tiếp AUC với nhau được.
3. **Giới hạn phạm vi dân số (`frequency >= 2` đơn `DELIVERED`):**
   - Model chỉ có ý nghĩa và được huấn luyện trên khách hàng đã mua lặp lại (`>= 2` đơn). Chấm điểm cho khách mới (0–1 đơn) là ngoại suy ngoài phân bố huấn luyện.
4. **Hạn chế của `expected_loss = churn_probability × monetary`:**
   - `monetary` là tổng tiền đã chi trong quá khứ chứ không phải doanh thu kỳ vọng tương lai (Future CLV); đồng thời công thức chưa tính đến xác suất voucher có tác dụng (`uplift`) và chi phí voucher.
5. **Không thể đọc trực tiếp độ lớn `coef_` của Logistic Regression:**
   - Do đa cộng tuyến cao giữa các feature (`frequency` ↔ `monetary`, `days_since_last_activity` ↔ `recent_view_count`), phải dùng `permutation_importance` thay cho `coef_` khi giải thích mức độ ảnh hưởng.
6. **Chưa có vòng phản hồi hiệu quả thực tế (Feedback Loop):**
   - Model hiện tại chỉ dự đoán *ai có nguy cơ rời bỏ*, chứ chưa biết *ai sẽ quay lại nhờ ưu đãi và ai vốn dĩ tự quay lại hoặc không cứu được* — vì chưa có dữ liệu thực nghiệm `campaign_outcomes` đủ lớn.
7. **Rủi ro sai khác môi trường thư viện:**
   - Từng ghi nhận sự cố lệch phiên bản `scikit-learn` / `numpy` giữa máy dev và container production (ví dụ khác biệt `numpy` gây lỗi kiểu dữ liệu phép cộng ngày giờ), nhắc nhở rằng test script cục bộ không thay thế hoàn toàn kiểm chứng trên môi trường đóng gói.

---

## 2. Hướng phát triển AI tiếp theo (theo lộ trình ưu tiên)

Theo khung lộ trình trong `docs/canvas/churn-risk-roadmap.md` và ghi chú trong `model_card.py`:

| Hạng mục | Mục tiêu AI | Điều kiện tiên quyết |
|---|---|---|
| **Vòng phản hồi & Uplift Modeling (Tầng 4)** | Học xác suất $P(\text{quay lại} \mid \text{có voucher}) - P(\text{quay lại} \mid \text{không voucher})$ để cá nhân hóa mức giảm giá và tính đúng giá trị ròng kỳ vọng | Phải thu thập được bảng kết quả `campaign_outcomes` đủ vài trăm mẫu thật trở lên |
| **Giám sát Feature Drift (Tầng 5)** | Tính chỉ số PSI / KS định kỳ trên 11 đặc trưng đầu vào để phát hiện sớm phân phối hành vi bị trôi so với tập lúc train | Có lịch chạy scoring định kỳ & log phân phối đầu vào |
| **Future CLV thay cho `monetary` thô** | Ước lượng chi tiêu kỳ vọng theo tốc độ mua trong cửa sổ tương lai thay vì tổng chi tiêu lịch sử | Có đủ lịch sử giao dịch dài hạn của người dùng thật |
| **Khai thác tín hiệu chuỗi ở bài toán ngắn hạn** | Tách riêng bài toán dự đoán bỏ giỏ/mua lại ngắn hạn (24h–7 ngày) sử dụng chuỗi vi hành vi 18–19 loại thay vì ép vào nhãn churn 60–120 ngày vốn đã chạm trần thông tin | Tích lũy đủ traffic người dùng thật từ FE tracker |
