# Phản biện và câu hỏi bảo vệ: Giỏ hàng, Đặt hàng và Thanh toán

> **Nguồn code tham chiếu (`feat/final-integration`):**
> `BE/order-service/.../service/impl/CartServiceImpl.java`, `entity/Order.java`, `entity/UserEvent.java`, `support/OrderPricingHelper.java`, `support/ShippingFeeCalculator.java`, `FE/src/context/CartContext.jsx`, `BE/docker-compose-infra.yml`, `BE/docker-compose.prod.yml`.

---

## 1. "Giỏ hàng (Cart) chỉ lưu ở Redis, không lưu bảng DB — vậy Redis hỏng là mất hết à?"

**Thực trạng đối chiếu từ code:**
- `CartServiceImpl` lưu giỏ hàng hoàn toàn trong **Redis Hash** (`cart:<userId>`, TTL 30 ngày, mỗi field là `<productId>:<variantId>` hoặc `<productId>` chứa JSON `CartItemRequest` chỉ gồm `productId`, `variantId`, `quantity`; giá và thông tin sản phẩm được gọi gRPC lấy mới mỗi lần đọc).
- DB của `order-service` **không có bảng `carts`**: bảng `user_events` chỉ dùng cho `forecast-service` consume Kafka `cart-updated-events` ghi log hành vi thô phục vụ churn-risk, không phải nguồn lưu trạng thái giỏ hàng.
- `FE/src/context/CartContext.jsx` không lưu `localStorage`, chỉ giữ React state đồng bộ qua `/api/v1/cart`.
- Hạ tầng trong `BE/docker-compose-infra.yml` và `BE/docker-compose.prod.yml` đang chạy `redis:7.0-alpine` mặc định **chưa mount volume `/data`** và **chưa bật AOF (`--appendonly yes`)**.

**Điểm yếu cần thừa nhận thẳng:**
- Đúng: với cấu hình hạ tầng hiện tại, nếu container Redis bị recreate hoặc crash mất RAM trước khi kịp snapshot, **giỏ hàng hiện tại của khách sẽ bị mất** (chỉ các đơn đã qua bước `createOrder` mới nằm bền vững trong bảng `orders` / `order_items` của PostgreSQL).

**Cách lập luận & hướng thiết kế chuẩn công nghiệp:**
1. **Tại sao vẫn chọn Redis Hash làm hot path (thay vì ghi thẳng SQL mọi thao tác giỏ)?**
   - Giỏ hàng có tần suất đọc/ghi cao và tỷ lệ bỏ giỏ lớn; Redis đạt độ trễ `< 1ms`, cập nhật từng món nguyên tử qua Hash field và tự dọn giỏ rác sau 30 ngày bằng **TTL**, tránh phình bảng SQL hay nghẽn lock khi flash sale. (Đồng thời tuân thủ nguyên tắc *không khóa tồn kho* khi mới add-to-cart).
2. **Cách khắc phục độ bền đúng chuẩn thế giới:**
   - **Mức hạ tầng (nhẹ nhất):** mount volume bền vững + bật **Redis AOF (`appendfsync everysec`)** kết hợp RDB snapshot (khi crash chỉ mất tối đa ~1 giây ghi cuối).
   - **Mức kiến trúc Hybrid (kiểu Amazon/hệ thống lớn):** giữ Redis làm hot path, nhưng dùng chính Kafka event (`cart-updated-events` vốn đã có) để đồng bộ bất đồng bộ sang một bảng `carts` dự phòng làm backup (hoặc dùng NoSQL bền vững như DynamoDB), khi Redis miss thì khôi phục lại từ DB.

---

## 2. "Tại sao trong code tính tiền dùng nhiều `BigDecimal` thay vì `double`?"

**Bản chất kỹ thuật:**
- `double` dùng dấu phẩy động **hệ nhị phân (IEEE 754 base-2)** nên không biểu diễn chính xác được nhiều số thập phân quen thuộc (ví dụ `0.1 + 0.2 = 0.30000000000000004`).
- `BigDecimal` lưu số theo **hệ thập phân (base-10)** (`BigInteger` + `scale`), nên cộng/trừ/nhân tiền tệ **chính xác tuyệt đối**.

**4 lý do bắt buộc dùng `BigDecimal` trong luồng Đặt hàng – Thanh toán:**
1. **Khớp đối soát cổng thanh toán:** `payment-service` đối chiếu số tiền đơn hàng với callback VNPay; chỉ cần lệch phần lẻ do sai số `double` khi áp voucher/VAT là giao dịch bị từ chối hoặc lệch đối soát.
2. **Không sai điều kiện ngưỡng nghiệp vụ:** Tránh tình huống phép tính trước đó ra `499999.99999999994` thay vì `500000`, làm khách mất oan ngưỡng freeship `>= 500.000đ` (`ShippingFeeCalculator`) hoặc sai ngưỡng hạn mức COD `<= 20.000.000đ` (`OrderPricingHelper`).
3. **Kiểm soát làm tròn tường minh:** Phép chia (như tách VAT `10/110` trong `OrderPricingHelper.calculate`) bắt buộc chỉ rõ `scale = 0` và `RoundingMode.HALF_UP`, tránh làm tròn ngầm khó kiểm soát.
4. **Ánh xạ 1-1 xuống DB:** Các cột tiền trong `Order.java` khai báo `precision = 15, scale = 2` khớp trực tiếp với kiểu `NUMERIC(15, 2)` của PostgreSQL.

> **Lưu ý khi đọc/viết code:** So sánh hai `BigDecimal` phải dùng `.compareTo(...)` (không dùng `.equals()`), vì `.equals()` so sánh cả `scale` (`100.0` khác `100.00`) trong khi `.compareTo()` so sánh đúng giá trị số học.
