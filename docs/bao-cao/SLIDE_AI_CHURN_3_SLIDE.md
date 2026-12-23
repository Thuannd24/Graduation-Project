# AI dự đoán khách rời bỏ — 3 slide chính (bản chữ)

Deck: https://claude.ai/artifact/UoAX3zcEjoHk4LXS8vbAPH (3 slide đầu là slide chiếu; 14 slide sau đã ẩn, chỉ mở khi hội đồng hỏi sâu).
Trang số liệu trả lời phản biện: https://claude.ai/artifact/58kgbtMNJoytFioabYYej9

---

## Slide 1 · Bài toán

**Giữ chân khách sắp rời bỏ với ngân sách có hạn**

> **63,1%** trường hợp khách đã có từ 2 đơn trở lên không mua lại trong 60 ngày tiếp theo.
> Dữ liệu thật REES46, 10.501 khách. Khách không báo trước; chỉ nhận ra qua hành vi.

| Yêu cầu 1 | Yêu cầu 2 | Yêu cầu 3 |
|---|---|---|
| **Giữ chân khách hàng** | **Tiền đúng chỗ, không lãng phí** | **Tích hợp linh hoạt** |
| Biết sớm ai sắp ngừng mua, từ lịch sử đơn và hành vi duyệt web. | Không tặng cho khách vẫn sẽ mua; ưu tiên người đáng giữ nhất, đúng lúc, trong ngân sách. | Bộ phận kinh doanh tự đổi chính sách giữ chân trong hệ thống khuyến mãi, không sửa code. |

**Lời thoại:**
Phần AI giải quyết một bài toán kinh doanh cụ thể: khách không báo trước khi ngừng mua, mình chỉ nhận ra qua hành vi của họ. Trên dữ liệu thật REES46, 63% trường hợp khách đã mua từ 2 đơn trở lên không quay lại trong 60 ngày tiếp theo. Cách dễ nhất là tặng voucher cho tất cả, nhưng như vậy là đốt tiền, vì khách đang mua đều vẫn sẽ mua. Nên em đặt ra ba yêu cầu. Một là giữ chân: biết sớm ai sắp rời bỏ. Hai là tiền đúng chỗ: chỉ chi cho người đáng giữ nhất, đúng lúc, trong ngân sách. Ba là tích hợp linh hoạt: bộ phận kinh doanh tự đổi chính sách giữ chân mà không cần sửa code.

---

## Slide 2 · Cách giải quyết

**Chấm xác suất, lọc 4 tầng, nối vào khuyến mãi**

Ba khối nối nhau (trái → phải), mỗi khối ứng một yêu cầu:

**① Giữ chân khách hàng — AI chấm xác suất**
1. Hành vi: xem hàng, sửa giỏ, đặt đơn
2. 11 đặc trưng mỗi khách, làm mới mỗi giờ
3. K-Means: 4 nhóm hành vi
4. **Logistic Regression + hiệu chỉnh → P từ 0 đến 1**

**② Tiền đúng chỗ — Phễu lọc 4 tầng**
1. Tầng 0 · Có ít nhất 2 đơn đã giao
2. Tầng 1 · Nhóm At Risk và P ≥ 0,38 *(chỗ duy nhất dùng AI)*
3. Tầng 2 · Vừa thao tác giỏ trong 24 giờ, chưa đặt đơn
4. **Tầng 3 · Xếp theo P × giá trị khách, cắt theo ngân sách**

**③ Tích hợp linh hoạt — Nối vào khuyến mãi**
1. Sự kiện Kafka mang P, tổn thất kỳ vọng, thứ hạng
2. Trigger "Nguy cơ rời bỏ (AI)" trong trình tạo chiến dịch
3. Ví dụ: P ≥ 0,8 voucher 20%; 0,5–0,8 voucher 10%; còn lại gửi email
4. **Đổi chính sách bằng kéo-thả, không sửa code**

*Chân trang: forecast-service quét mỗi giờ.*

**Lời thoại:**
Ba yêu cầu tương ứng ba khối, nối nhau thành một vòng tự động chạy mỗi giờ. Khối thứ nhất là AI: hệ thống tính sẵn 11 đặc trưng cho mỗi khách từ đơn hàng và hành vi duyệt web; K-Means chia khách thành 4 nhóm hành vi; Logistic Regression cho xác suất rời bỏ từ 0 đến 1, đã hiệu chỉnh để con số đúng nghĩa xác suất. Khối thứ hai là phễu 4 tầng để tiền đúng chỗ: tầng 0 chỉ giữ khách có ít nhất 2 đơn đã giao, đúng nhóm mô hình đã học; tầng 1 là chỗ duy nhất dùng AI, khách phải thuộc nhóm At Risk và có xác suất từ 0,38 trở lên; tầng 2 là điều kiện thời điểm, khách vừa quay lại giỏ trong 24 giờ mà chưa đặt đơn; tầng 3 xếp theo xác suất nhân giá trị khách rồi cắt theo ngân sách. Khối thứ ba là tích hợp: ai qua phễu thì một sự kiện Kafka mang xác suất sang dịch vụ khuyến mãi; trong trình kéo-thả chiến dịch, admin chọn trigger Nguy cơ rời bỏ và rẽ nhánh theo xác suất, ví dụ từ 0,8 trở lên tặng voucher 20%. Vì AI trả về xác suất chứ không trả có hoặc không, đổi chính sách chỉ là kéo-thả.

---

## Slide 3 · Kết quả

**Kết quả: so với khi chưa có hệ thống**

| Yêu cầu | Đo gì | Khi chưa có hệ thống | → Có hệ thống | Nghĩa là |
|---|---|---|---|---|
| **Giữ chân khách hàng** | Tỉ lệ rời bỏ thật trong nhóm được chọn | 63,1% *(chọn ngẫu nhiên)* | **84,3%** *(nhóm At Risk, AI)* | AI chọn 100 khách thì 84 người rời bỏ thật. AUC 0,735 trên khách chưa từng thấy. |
| **Tiền đúng chỗ** | Giá trị nhắm trúng với 200 voucher | 1,9% *(phát ngẫu nhiên)* | **23,5%** *(xếp theo P × giá trị)* | Phát cho chưa tới 2% số khách mà nhắm trúng gần một phần tư giá trị đang có nguy cơ mất. |
| **Tích hợp linh hoạt** | Cách đổi chính sách giữ chân | Sửa code *(build, deploy lại)* | **Kéo-thả** *(trong trình tạo chiến dịch)* | AI trả xác suất 0–1, nên ngưỡng, mức voucher, kênh gửi đều là cấu hình. |

> **Chạy thật:** chấm 332.349 khách trong 25,4 giây (cách cũ treo hơn 53 phút), quét mỗi giờ, kết quả vào chiến dịch qua Kafka.

*Chân trang: Số liệu: REES46, 332.347 khách, 12/2019–4/2020 · kiểm định 5 lượt tách khách.*

**Lời thoại:**
Em so mỗi yêu cầu với cách làm khi chưa có hệ thống. Giữ chân: nếu chọn ngẫu nhiên, 63% khách được chọn sẽ rời bỏ; nhóm At Risk do AI tách ra có 84% rời bỏ thật, tức là AI chọn 100 khách thì 84 người đúng là sắp đi. AUC của mô hình là 0,735, đo trên khách mô hình chưa từng thấy. Tiền đúng chỗ: giả sử có 200 voucher cho hơn mười nghìn khách. Phát ngẫu nhiên thì chỉ nhắm trúng khoảng 1,9% giá trị đang có nguy cơ mất, đúng bằng tỉ lệ số người được phát. Xếp theo xác suất nhân giá trị khách thì 200 người đó nắm 23,5% giá trị đang có nguy cơ mất, gấp khoảng 12 lần. Điều đáng chú ý là nếu chỉ xếp theo xác suất thì kết quả gần như ngẫu nhiên, 1,84%, vì người chắc chắn rời bỏ nhất thường là khách chi nhỏ; nên phải nhân với giá trị. Tích hợp linh hoạt: trước đây muốn đổi chính sách giữ chân thì phải sửa code và deploy lại; giờ AI chỉ phát ra xác suất, còn ngưỡng, mức voucher, kênh gửi đều do admin kéo-thả trong trình tạo chiến dịch. Cuối cùng, cả vòng đã chạy thật: chấm 332 nghìn khách trong 25 giây nhờ feature store, quét mỗi giờ, kết quả đi qua Kafka vào chiến dịch.

**Nguồn số và cách trả lời nếu bị hỏi:**
- 63,1% và 84,3%: cùng tính trên 31.458 dòng (10.501 khách × 5 mốc cắt), `retrain_rees46_real.json` → `metrics.segmentation`.
- 23,5% (= 23,46%): `retrain_rees46_real.json` → `metrics.classifier.ranking`, `k=200`, xếp theo tổn thất kỳ vọng. Chỉ xếp theo P: 1,84%; ở 25 voucher gấp 60 lần (số này kém vững vì nhiều khách trùng giá trị P).
- 1,9% (phát ngẫu nhiên): **không phải số đo mà là kỳ vọng tính tay**. Chọn ngẫu nhiên 200 trên 10.501 khách thì trung bình nhắm trúng 200 / 10.501 = 1,9% giá trị. Nói rõ điều này nếu bị hỏi.
- "Giá trị đang có nguy cơ mất" = tổng chi trước đây của những khách thật sự rời bỏ (không phải doanh thu chắc chắn thu lại sau khi tặng voucher).
- Sửa code → kéo-thả: so sánh thiết kế, không phải số đo; bằng chứng là demo trực tiếp (đổi ngưỡng trong trình tạo chiến dịch).
- 25,4 giây và hơn 53 phút: `docs/AI/churn-risk-log.md` mục 2026-10-06.
- Sai lệch xác suất (ECE 0,081 → 0,035) đã chuyển sang slide ẩn và trang số liệu dự phòng.
