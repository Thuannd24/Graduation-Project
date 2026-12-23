# Kế hoạch demo: Đặt hàng và Thanh toán — cho hội đồng thấy "phía sau giao diện"

Bản 18/12/2026, **không sửa code**. Mọi điểm dưới đây đã đối chiếu với code (order-service, inventory-service,
payment-service, `BE/docker-compose.yml`). Lần soạn này Docker đang tắt nên **chưa chạy thử trọn vòng**: buổi tập
phải chạy lại từng bước D1-D8 và ghi lại số thật.

Tài liệu này **bổ sung** cho [KICH_BAN_DEMO.md mục 4](KICH_BAN_DEMO.md) (luồng mua hàng trên giao diện, bước 3.1-3.27).
Kịch bản cũ cho thấy *giao diện chạy đúng*; tài liệu này cho thấy *vì sao hệ thống đúng* khi có tranh chấp, lỗi mạng,
bấm trùng, sửa giá, giao trùng sự kiện.

---

## 0. Bối cảnh: module này giải bài toán gì

Một đơn hàng chạm vào **3 service, 3 database riêng**: order (đơn), inventory (kho), payment (tiền).
Không có transaction chung giữa 3 database, nên bài toán là giữ được 4 điều khi các service nói chuyện qua mạng:

| Phải đảm bảo | Cơ chế chính |
|---|---|
| **Tiền đúng** | Server tự tính giá; link VNPay ký HMAC-SHA512; callback kiểm chữ ký và số tiền |
| **Kho đúng** | Redis trừ tạm bằng script Lua nguyên tử; MariaDB khóa dòng là sổ chính |
| **Sự kiện không mất, không trùng** | Transactional Outbox + Debezium; consumer chống trùng bằng trạng thái |
| **Lỗi giữa chừng thì tự sửa** | Saga có bướVc bù trừ; hết hạn thanh toán tự hủy; bước bù lỗi được thử lại |

Luồng đơn COD (đường đi đúng):

```
Khách bấm Đặt hàng
 → order-service: tính lại giá (gRPC product) → kiểm luật → trừ tạm kho trong Redis (Lua)
   → lưu đơn PENDING + ghi sự kiện OrderCreatedEvent vào bảng outbox_events
 → Debezium đọc binlog MariaDB → Kafka topic order-events
 → inventory-service: khóa dòng kho, trừ thật, ghi sổ DEDUCT → gửi inventory-events CONFIRMED
 → order-service: đơn AWAITING_PAYMENT
 → payment-service (COD): ghi PaymentCODConfirmedEvent vào outbox → Debezium → payment-events
 → order-service: đơn CONFIRMED
Hủy / hết hạn / kho thiếu → OrderCancelledEvent → kho trả lại, voucher, điểm, tự hoàn tiền VNPay
```

---

## 1. Tám điểm hay, xếp theo câu hỏi hội đồng hay hỏi

| # | Câu hỏi hội đồng | Điểm hay | Code | Demo |
|---|---|---|---|---|
| 1 | "Khách sửa giá trong request được không?" | Client chỉ gửi `productId`, `variantId`, `quantity`. Giá lấy trực tiếp từ product-service qua gRPC. Trường `shippingFee` client gửi lên **bị bỏ qua**, server tự tính (30.000đ, miễn phí từ 500.000đ) | [CartItemRequest.java:16-23](../../BE/order-service/src/main/java/com/ecommerce/orderservice/dto/request/CartItemRequest.java#L16-L23), [OrderServiceImpl.java:301](../../BE/order-service/src/main/java/com/ecommerce/orderservice/service/impl/OrderServiceImpl.java#L301) | D2 |
| 2 | "Hai người cùng mua món cuối cùng?" | Redis chạy script Lua "kiểm rồi trừ" **trong một bước**, không ai chen vào giữa; thiếu hàng trả `-2` → báo hết hàng. Ở MariaDB, inventory khóa dòng (`FOR UPDATE`) **theo thứ tự sắp xếp** sản phẩm để tránh deadlock | [RedisLuaScripts.java:24-44](../../BE/order-service/src/main/java/com/ecommerce/orderservice/config/RedisLuaScripts.java#L24-L44), [OrderServiceImpl.java:207-228](../../BE/order-service/src/main/java/com/ecommerce/orderservice/service/impl/OrderServiceImpl.java#L207-L228), [InventoryDeductService.java:63-69](../../BE/inventory-service/src/main/java/com/ecommerce/inventoryservice/service/InventoryDeductService.java#L63-L69) | D3 |
| 3 | "Bấm Đặt hàng 2 lần / mạng chập gửi lại?" | Header `Idempotency-Key`: Redis `SETNX` khóa `checkout:lock:{user}:{key}`; đang xử lý → 409; xử lý xong → **trả lại đúng kết quả cũ** trong 15 phút | [OrderServiceImpl.java:97-114](../../BE/order-service/src/main/java/com/ecommerce/orderservice/service/impl/OrderServiceImpl.java#L97-L114), [:378-386](../../BE/order-service/src/main/java/com/ecommerce/orderservice/service/impl/OrderServiceImpl.java#L378-L386) | D1 |
| 4 | "Ghi DB xong mà gửi Kafka lỗi thì sao?" | **Transactional Outbox**: sự kiện ghi vào bảng `outbox_events` cùng transaction với thay đổi trạng thái. **Debezium** đọc binlog rồi đẩy lên Kafka, service không gửi Kafka trực tiếp. Khóa Kafka = mã đơn, nên mọi sự kiện của một đơn vào cùng partition, **đúng thứ tự**. Chỉ phát bản ghi INSERT | [docker-compose.yml:121-157](../../BE/docker-compose.yml#L121-L157), [OrderServiceImpl.java:709-737](../../BE/order-service/src/main/java/com/ecommerce/orderservice/service/impl/OrderServiceImpl.java#L709-L737) | D4 |
| 5 | "Kafka giao trùng một sự kiện?" | Mỗi consumer tự chống trùng: order dùng **máy trạng thái chỉ đi tới** + khóa dòng; inventory dùng **sổ kho** (đã có DEDUCT thì bỏ qua); payment trả `02` khi đã xử lý. Ack thủ công, lỗi thì thử lại rồi chuyển `.DLT` | [OrderStatusMachine.java:37-45](../../BE/order-service/src/main/java/com/ecommerce/orderservice/support/OrderStatusMachine.java#L37-L45), [InventoryDeductService.java:44-62](../../BE/inventory-service/src/main/java/com/ecommerce/inventoryservice/service/InventoryDeductService.java#L44-L62) | D5, D6b |
| 6 | "Sửa số tiền trên link VNPay / giả callback?" | Link ký HMAC-SHA512 trên tham số đã sắp xếp. Callback kiểm theo thứ tự: **chữ ký → đơn tồn tại → số tiền → trạng thái**. Trang kết quả **không tin tham số URL**, hỏi lại server tối đa 5 lần | [PaymentServiceImpl.java:1152-1211](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1152-L1211), [:471-579](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L471-L579), [OrderDetailPage.jsx:32-48](../../FE/src/features/profile/pages/OrderDetailPage.jsx#L32-L48) | D6 |
| 7 | "Thanh toán lỗi giữa chừng thì sao?" | Thất bại **không hủy đơn** (thanh toán lại hoặc đổi COD). Link VNPay **không sống quá hạn giữ hàng**. Tiền về muộn cho lượt đã hết hạn → **tự tạo yêu cầu hoàn tiền**. Đơn chưa trả sau 30 phút → tự hủy, trả kho | [PaymentKafkaConsumer.java:53-60](../../BE/order-service/src/main/java/com/ecommerce/orderservice/event/consumer/PaymentKafkaConsumer.java#L53-L60), [PaymentServiceImpl.java:1179-1184](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1179-L1184), [:556-575](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L556-L575) | 3.24-3.26, D7 |
| 8 | "Hủy đơn thì hoàn những gì, nếu bước hoàn bị lỗi?" | **Saga bù trừ**: trả kho (RELEASE), trả voucher, hoàn điểm, tự hoàn tiền VNPay. Bước gọi sang service khác mà lỗi → ghi bảng `compensation_tasks`, **thử lại mỗi 5 phút, tối đa 10 lần**. Hàng đang giao → chỉ cộng kho khi hàng hoàn về | [OrderServiceImpl.java:1386-1407](../../BE/order-service/src/main/java/com/ecommerce/orderservice/service/impl/OrderServiceImpl.java#L1386-L1407), [CompensationRetryScheduler.java:31-54](../../BE/order-service/src/main/java/com/ecommerce/orderservice/scheduler/CompensationRetryScheduler.java#L31-L54) | 3.15-3.21, D8 |

Ba điểm nhỏ nên nói khi có dịp:
- **Không giữ transaction DB trong lúc gọi mạng:** lưu đơn bằng `TransactionTemplate` ngắn, gọi voucher **ngoài** transaction
  ([OrderServiceImpl.java:284-303](../../BE/order-service/src/main/java/com/ecommerce/orderservice/service/impl/OrderServiceImpl.java#L284-L303)),
  để service chậm không làm cạn pool kết nối.
- **Webhook vận chuyển** ký HMAC-SHA256 trên `trackingCode|status`, so sánh thời gian hằng
  ([ShippingWebhookSigner.java](../../BE/order-service/src/main/java/com/ecommerce/orderservice/support/ShippingWebhookSigner.java)).
- **Các job định kỳ** (hết hạn đơn, thử lại bù trừ, dọn outbox) đều lấy khóa Redis trước, chạy nhiều bản service cũng chỉ 1 bản chạy job.

---

## 2. Chuẩn bị

### 2.1 Hôm trước: buổi tập
- Chạy trọn D1-D8 bằng tài khoản tập. Ghi lại: mã đơn, thời gian đơn chuyển trạng thái, thông báo lỗi thật hiện trên màn hình.
- Kiểm 2 connector Debezium đang `RUNNING`: mở `http://localhost:8088/connectors?expand=status`.
- Kiểm merchant VNPay sandbox còn hoạt động ([KICH_BAN_DEMO.md](KICH_BAN_DEMO.md), ghi chú dưới bước 3.27).

### 2.2 Sáng ngày demo
1. Khởi động hệ thống theo KICH_BAN_DEMO.md mục 0. Hủy các đơn chưa thanh toán còn treo (mỗi khách tối đa 3).
2. **Ít nhất 35 phút trước giờ demo** (chuẩn bị cho D7): bằng `customer`, đặt 1 đơn **VNPay, 1 món**; ở trang VNPay bấm
   **Hủy giao dịch**; để nguyên. Ghi mã đơn. Đơn sẽ bị job hết hạn (mỗi 5 phút, hạn 30 phút) tự hủy trước giờ demo.
3. Đăng ký thêm tài khoản `customer2` (cho D3). **Không dùng 4 tài khoản demo churn** (K1-K4): đơn mới phá kịch bản churn.
4. Chọn sản phẩm X (1 phiên bản, còn hàng) cho D3. Ghi tồn kho hiện tại để trả lại sau.
5. Mở sẵn:
   - Kafka UI `http://localhost:8090`: topic `order-events`, `inventory-events`, `payment-events`
   - RedisInsight `http://localhost:5540`
   - Công cụ SQL (MariaDB cổng 3308) đã dán sẵn các câu ở mục 4
   - Trình duyệt `customer`: mở DevTools → tab **Network**, bật **Preserve log**
   - Một cửa sổ Git Bash

---

## 3. Kịch bản (lồng vào KICH_BAN_DEMO.md mục 4)

Mỗi bước D gắn vào bước giao diện tương ứng. Không đủ giờ thì ưu tiên **D1, D3, D4, D6** (đánh dấu ⭐).

### D1 ⭐ Bấm trùng chỉ ra 1 đơn (sau bước 3.5, dùng "Mua ngay")
| Làm gì | Thấy gì | Nói gì |
|---|---|---|
| Đặt 1 đơn COD bằng nút **Mua ngay**, đơn dưới 500.000đ. Trong DevTools → Network, chuột phải request `checkout` → **Copy → Copy as cURL (bash)** | | |
| Dán vào Git Bash, chạy lại | JSON trả về **cùng `id` đơn** như trên màn hình. SQL O1: không có đơn mới | "Request mang `Idempotency-Key`. Lần đầu Redis giữ chỗ bằng SETNX, xong thì lưu kết quả. Gửi lại cùng khóa trong 15 phút nhận đúng kết quả cũ, không tạo đơn thứ hai." |

- Lệnh copy chứa token đăng nhập của trình duyệt. Token Keycloak sống ngắn: gặp `401` thì lấy header `Authorization`
  từ một request mới hơn (tải lại trang đơn hàng) thay vào.

### D2 Không sửa được giá (ngay sau D1)
| Làm gì | Thấy gì | Nói gì |
|---|---|---|
| Sửa lệnh curl: đổi giá trị `Idempotency-Key` thành chuỗi khác, thêm `"shippingFee":0` vào body JSON. Chạy | Tạo **đơn mới**, SQL O1: `shipping_fee` vẫn **30000** | "Client gửi phí ship 0, server bỏ qua và tự tính. Giá sản phẩm cũng vậy: request chỉ có mã sản phẩm và số lượng, giá lấy từ product-service." |

- Đơn này chỉ gọi `checkout`, không gọi bước chọn thanh toán, nên nằm ở **Chờ thanh toán** và sẽ tự hủy sau 30 phút (lại là D7).
- Phải dùng đơn **Mua ngay**: chỉ chế độ này gửi danh sách món trong body
  ([CheckoutPage.jsx:53-56](../../FE/src/features/checkout/pages/CheckoutPage.jsx#L53-L56)); đơn từ giỏ thì giỏ đã bị xóa sau lần đặt đầu.

### D3 ⭐ Hai người tranh món cuối cùng (trước bước 3.7)
| Làm gì | Thấy gì | Nói gì |
|---|---|---|
| Admin → **Tồn kho** → đặt X = **1** (nhập lý do) | RedisInsight: key `product:stock:{productId}:{variantId}` = 1 | |
| `customer` và `customer2` cùng **Mua ngay** X, số lượng 1, cùng mở trang thanh toán. Bấm **Đặt hàng** gần như cùng lúc | 1 người thành công. Người kia nhận lỗi `OUT_OF_STOCK`, nội dung "... đã hết hàng trên hệ thống (Redis check)" ([OrderServiceImpl.java:224-227](../../BE/order-service/src/main/java/com/ecommerce/orderservice/service/impl/OrderServiceImpl.java#L224-L227)). Key Redis = 0 | "Trừ kho ở Redis là một script Lua: đọc, so, trừ trong một bước, không ai chen vào giữa. Sau đó inventory-service khóa dòng trong MariaDB để trừ thật; MariaDB mới là sổ kho chính." |
| Admin trả X về số cũ | | |

- Bấm tay không bảo đảm hai request thật sự đồng thời; điều chứng minh được là **không bao giờ có 2 đơn thành công** khi kho = 1.
  Câu chữ lỗi hiện trên giao diện: ghi lại ở buổi tập.

### D4 ⭐ Outbox và Debezium (sau bước 3.6, dùng đơn D1)
| Làm gì | Thấy gì | Nói gì |
|---|---|---|
| SQL O2 với mã đơn D1 | Các dòng `OrderCreatedEvent`, `OrderConfirmedEvent`, `aggregate_id` = mã đơn | "Sự kiện được ghi vào bảng outbox cùng transaction với đơn. Không có chuyện lưu đơn xong mà sự kiện mất." |
| Kafka UI → `order-events` → tìm message có **Key** = mã đơn | Cùng các sự kiện đó, cùng một partition | "Debezium đọc binlog MariaDB rồi đẩy lên Kafka. Khóa là mã đơn nên các sự kiện của một đơn luôn đúng thứ tự." |
| SQL I1 với mã đơn D1 | 1 dòng `DEDUCT`, có `quantity_before` / `quantity_after` | "inventory-service nghe sự kiện, trừ kho thật và ghi sổ kho." |

### D5 Kafka giao trùng (tùy chọn, **chỉ dùng đơn 1 món**)
| Làm gì | Thấy gì | Nói gì |
|---|---|---|
| Kafka UI → `order-events` → mở message `OrderCreatedEvent` của đơn D1 → copy Key và Value → **Produce Message** gửi lại y hệt | SQL I1: **vẫn 1 dòng DEDUCT**, tồn kho không giảm thêm. Log inventory: "already processed. Skipping duplicate" | "Kafka bảo đảm giao ít nhất một lần, nên phía nhận phải chống trùng. Inventory dùng chính sổ kho làm dấu: đã có DEDUCT cho đơn này thì bỏ qua." |

- **Không dùng đơn nhiều món** cho D5: xem mục 6, câu "có bảng chống trùng không".

### D6 ⭐ VNPay: chữ ký, số tiền, callback lặp (cùng bước 3.22-3.25)
| Làm gì | Thấy gì | Nói gì |
|---|---|---|
| a. Ở bước 3.23, khi đang ở trang VNPay: chỉ thanh địa chỉ | `vnp_Amount` = số tiền × 100, `vnp_ExpireDate`, `vnp_SecureHash` | "Link được ký HMAC-SHA512. Hạn của link không vượt hạn giữ hàng của đơn." |
| Sửa 1 chữ số của `vnp_Amount` trên thanh địa chỉ, Enter | VNPay từ chối (ghi lại thông báo thật ở buổi tập) | "Sửa số tiền là chữ ký sai ngay." |
| b. Sau bước 3.25 (đã trả thành công): Ctrl+H, mở lại URL `.../api/v1/public/payments/vnpay-callback?...` | Quay về trang đơn, vẫn **Đã xác nhận**. SQL P2: thêm 1 dòng log. SQL P3: số dòng outbox **không đổi** | "VNPay có thể gọi lại nhiều lần. Đơn đã xử lý thì trả mã 02, không phát sự kiện lần hai." |
| c. Mở lại URL đó nhưng sửa `vnp_Amount` | SQL P2: dòng mới có `signature_valid = 0`. Trạng thái thanh toán không đổi | "Callback giả hoặc bị sửa bị chặn ở bước kiểm chữ ký, trước khi chạm vào dữ liệu." |

### D7 Hết hạn thanh toán tự hủy (đơn chuẩn bị ở 2.2 bước 2)
| Làm gì | Thấy gì | Nói gì |
|---|---|---|
| Mở đơn đã chuẩn bị (khách hoặc admin). SQL O1 | **Đã hủy**, `cancel_reason_code = PAYMENT_TIMEOUT`, lý do "Quá hạn thanh toán, hệ thống tự hủy đơn" ([OrderServiceImpl.java:888](../../BE/order-service/src/main/java/com/ecommerce/orderservice/service/impl/OrderServiceImpl.java#L888)) | "Thanh toán thất bại không hủy đơn ngay; hàng được giữ 30 phút để khách trả lại. Hết 30 phút job tự hủy và phát sự kiện bù trừ." |
| Admin → Tồn kho → lịch sử của món đó | Có dòng `RELEASE` | "Kho được trả lại bằng chính sự kiện hủy." |

### D8 Bù trừ khi service khác đang sập (tùy chọn, **chỉ làm nếu buổi tập chạy được**)
| Làm gì | Thấy gì | Nói gì |
|---|---|---|
| Đặt đơn COD **có voucher**. `docker stop promotion-service`. Khách hủy đơn | Đơn vẫn **Đã hủy** ngay. SQL C1: có dòng task trả voucher, `status = PENDING` | "Hủy đơn không phải chờ service khuyến mãi. Bước trả voucher lỗi được ghi lại để thử lại." |
| `docker start promotion-service`, chờ tối đa 5 phút, SQL C1 | Task chuyển `COMPLETED`, voucher trở lại ví | "Job thử lại mỗi 5 phút, tối đa 10 lần rồi đánh dấu cần xử lý tay." |

---

## 4. Các câu SQL dán sẵn (MariaDB, cổng 3308)

```sql
-- O1. 5 đơn mới nhất
SELECT id, status, final_amount, shipping_fee, cancel_reason_code, created_at
  FROM ecommerce_order_db.orders ORDER BY id DESC LIMIT 5;
SET @oid = <mã đơn>;

-- O2. Sự kiện outbox của đơn
SELECT id, aggregate_id, event_type, created_at
  FROM ecommerce_order_db.outbox_events WHERE aggregate_id = @oid ORDER BY id;

-- I1. Sổ kho của đơn (DEDUCT / RELEASE / CANCEL_RECEIVED)
SELECT order_id, product_id, variant_id, transaction_type, quantity_before, quantity_after, created_at
  FROM ecommerce_inventory_db.inventory_transactions WHERE order_id = @oid ORDER BY id;

-- P1. Thanh toán của đơn
SELECT id, payment_method, status, txn_ref, previous_txn_refs, paid_at
  FROM ecommerce_payment_db.payments WHERE order_id = @oid;

-- P2. Log callback VNPay mới nhất
SELECT id, signature_valid, processed, created_at
  FROM ecommerce_payment_db.webhook_logs ORDER BY id DESC LIMIT 5;

-- P3. Số sự kiện trong outbox của payment (đếm trước và sau D6b)
SELECT COUNT(*) FROM ecommerce_payment_db.outbox_events;

-- C1. Task bù trừ
SELECT id, order_id, task_type, status, last_error, updated_at
  FROM ecommerce_order_db.compensation_tasks ORDER BY id DESC LIMIT 5;
```

---

## 5. Không được làm trong lúc demo
- Không đặt đơn bằng 4 tài khoản demo churn.
- D5 chỉ dùng đơn 1 món.
- Không bấm "đồng bộ Redis" (`POST .../sync-redis`) ở trang quản trị kho: lệnh này ghi đè tuyệt đối số tồn trong Redis,
  có thể lệch với đơn đang xử lý.
- Không để lộ lệnh curl có token lên kênh chung sau buổi demo.
- Sau D3 nhớ trả lại tồn kho của X.

---

## 6. Câu hỏi khó và cách trả lời trung thực

| Câu hỏi | Trả lời |
|---|---|
| Sao không dùng transaction phân tán (2PC/XA)? | Mỗi service một database, Kafka không tham gia 2PC; 2PC giữ khóa trên nhiều database trong lúc chờ mạng. Chọn Saga + Outbox: chấp nhận nhất quán sau vài giây, đổi lại không service nào phải chờ service khác, và mọi lỗi đều có bước bù trừ. |
| Tạo đơn và ghi outbox có cùng transaction không? | Hủy đơn, đổi trạng thái, giao hàng: **cùng** transaction. Riêng lúc tạo đơn là **2 transaction** liền nhau (lưu đơn, rồi ghi sự kiện) ([OrderServiceImpl.java:338-365](../../BE/order-service/src/main/java/com/ecommerce/orderservice/service/impl/OrderServiceImpl.java#L338-L365)). Nếu service sập đúng giữa hai bước: đơn nằm ở PENDING không có sự kiện, job hết hạn 30 phút sẽ hủy và phát sự kiện hủy, inventory trả lại Redis. |
| Có bảng chống trùng sự kiện không? | Không có bảng riêng. Mỗi service chống trùng bằng dữ liệu nghiệp vụ: máy trạng thái chỉ đi tới (order), sổ kho (inventory), trạng thái thanh toán (payment). **Hạn chế đã biết:** inventory kiểm "đã có DEDUCT chưa" bằng truy vấn chỉ nhận 1 dòng ([InventoryTransactionRepository.java:19](../../BE/inventory-service/src/main/java/com/ecommerce/inventoryservice/repository/InventoryTransactionRepository.java#L19)), trong khi đơn N món có N dòng; nên sự kiện của đơn nhiều món **bị gửi lại** sẽ lỗi, thử lại rồi vào `order-events.DLT`. Lần xử lý đầu và lần hủy đầu vẫn đúng. |
| Redis và MariaDB lệch nhau thì sao? | MariaDB là sổ chính, có khóa dòng. Redis chỉ để chặn nhanh. Redis cho qua mà MariaDB thiếu → inventory báo FAILED → đơn hủy, Redis được trả lại. Mỗi đêm 2h có job đồng bộ lại Redis từ MariaDB. |
| Có circuit breaker không? | Có ở API Gateway cho payment-service ([application.yml:84](../../BE/api-gateway/src/main/resources/application.yml#L84)). Bên trong service, gọi VNPay chỉ có timeout; Feign có fallback nhưng chưa bật circuit breaker. Lỗi giữa các service được xử lý bằng try/catch, sự kiện bù trừ và bảng `compensation_tasks`. |
| Callback VNPay có lọc IP không? | Không lọc IP. An toàn dựa vào chữ ký HMAC-SHA512 với khóa bí mật chỉ server biết, cộng kiểm số tiền và trạng thái. |
| Chạy localhost thì VNPay gọi IPN được không? | Không. Trạng thái cập nhật khi trình duyệt quay về callback: cùng một endpoint, cùng kiểm chữ ký. Lên production cần URL công khai cho IPN. |
| Mã `04` (sai số tiền) trả về VNPay thế nào? | Server trả `RspCode = 04` đúng, nhưng phần thông báo kèm theo ghi "Unknown error" vì thiếu nhánh trong [WebhookController.java:46-62](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/controller/WebhookController.java#L46-L62). VNPay xử lý theo mã, không theo thông báo. |
| Webhook vận chuyển bị phát lại? | Không có timestamp/nonce chống phát lại. Phát lại vô hại vì trạng thái chỉ đi tới và đơn đã ở trạng thái đó thì bỏ qua. |
| Có MoMo không? | Chưa. Hiện chỉ VNPay và COD; MoMo bị từ chối ở backend. |

---

## 7. Sự cố

| Sự cố | Xử lý |
|---|---|
| Đơn đứng mãi ở **Chờ xác nhận** | Mở `http://localhost:8088/connectors?expand=status`; task FAILED thì restart (lệnh ở KICH_BAN_DEMO.md, bảng sự cố) |
| curl trả `401` | Token hết hạn: lấy header `Authorization` từ request mới hơn |
| curl trả `409` | Request đầu với cùng khóa vẫn đang xử lý; chờ vài giây rồi gửi lại |
| D3 cả hai đều báo lỗi | Đọc thông báo: `OUT_OF_STOCK` nghĩa là kho thật sự về 0 (kiểm Admin → Tồn kho và key Redis); lỗi "đang được cập nhật" nghĩa là Redis mất key đúng lúc trừ, bấm lại một lần (checkout tự nạp lại tồn kho từ DB khi thiếu key) |
| VNPay báo "Website này chưa được phê duyệt" | Merchant hết hạn: làm theo ghi chú dưới bước 3.27 của KICH_BAN_DEMO.md |
