# Log: module Đặt hàng và Thanh toán

## 2026-12-18 — Research điểm hay + hướng dẫn demo (không sửa code)

- User: research điểm hay của module đặt hàng và thanh toán, lên hướng dẫn demo, rồi commit toàn bộ lên remote.
- Cách làm: 3 agent đọc song song (order-service, payment-service, inventory-service + Debezium/Kafka), sau đó tự mở
  code kiểm lại từng điểm sẽ đưa lên sân khấu.
- Điểm hay đã xác nhận trong code:
  - Server tự tính giá, `CheckoutRequest.shippingFee` bị bỏ qua (OrderServiceImpl.java:301, CartItemRequest.java:16-23).
  - Idempotency-Key: Redis SETNX `checkout:lock:{user}:{key}`, cache response 15 phút (OrderServiceImpl.java:97-114, 378-386).
  - Chống bán vượt: script Lua kiểm-và-trừ nguyên tử (RedisLuaScripts.java:24-44); inventory khóa dòng theo thứ tự
    sắp xếp chống deadlock (InventoryDeductService.java:63-69).
  - Outbox + Debezium EventRouter, key = aggregate_id, chỉ phát INSERT (docker-compose.yml:121-157).
  - VNPay: ký HMAC-SHA512 trên TreeMap (PaymentServiceImpl.java:1152-1211); callback kiểm chữ ký → đơn → số tiền →
    trạng thái, trả 02 khi lặp, tiền về muộn tự tạo hoàn tiền (471-579); hạn link không vượt hạn giữ hàng (1179-1184).
  - FE không tin URL kết quả, hỏi server tối đa 5 lần (OrderDetailPage.jsx:32-48).
  - Thanh toán thất bại không hủy đơn (order PaymentKafkaConsumer.java:53-60); hết 30 phút tự hủy với PAYMENT_TIMEOUT
    (OrderServiceImpl.java:888); bù trừ lỗi ghi compensation_tasks, thử lại 5 phút/lần, tối đa 10 lần.
- Điểm bất thường (dữ kiện, không sửa):
  - `InventoryTransactionRepository.findByOrderIdAndTransactionType` trả Optional nhưng đơn N món có N dòng DEDUCT →
    sự kiện của đơn nhiều món bị gửi lại sẽ lỗi rồi vào order-events.DLT. Lần xử lý đầu và lần hủy đầu vẫn đúng
    (hủy dùng `findByOrderId` trả List, InventoryDeductService.java:139-149).
  - Tạo đơn: lưu đơn và ghi outbox là 2 transaction (OrderServiceImpl.java:338-365); job hết hạn che khoảng hở.
  - WebhookController thiếu nhánh "04" nên message là "Unknown error" (WebhookController.java:46-62).
  - Feign fallback có nhưng chưa bật circuit breaker; gọi VNPay chỉ có timeout. Gateway có `payment-service-cb`.
- Kết quả: `docs/bao-cao/KE_HOACH_DEMO_DAT_HANG_THANH_TOAN.md` (8 điểm hay theo câu hỏi hội đồng, 8 bước demo D1-D8
  lồng vào KICH_BAN_DEMO.md mục 4, SQL dán sẵn, câu hỏi khó, sự cố). Chưa chạy thử vì Docker tắt.
- Lưu ý demo: D2 (sửa phí ship bằng curl) phải dùng đơn "Mua ngay" vì chỉ chế độ này gửi `items` trong body
  (CheckoutPage.jsx:53-56); D5 (gửi lại sự kiện) chỉ dùng đơn 1 món.
