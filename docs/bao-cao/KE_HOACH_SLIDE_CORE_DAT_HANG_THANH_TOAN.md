# Kế hoạch 4 slide "core" Đặt hàng + Thanh toán: bản đã đối chiếu code

Ngày đối chiếu: 2026-12-23, branch `feat/final-integration`. Đường dẫn viết tắt: `OSI` = `BE/order-service/.../service/impl/OrderServiceImpl.java`,
`PSI` = `BE/payment-service/.../service/impl/PaymentServiceImpl.java`, `compose` = `BE/docker-compose.yml`.

## 0. Kết luận nhanh

Khung 4 slide của plan gốc vẫn đúng: cam kết → Saga → Outbox + CDC → IPN. Nhưng plan viết theo mẫu chung nên **lệch code ở 6 chỗ**.
Chạy y như plan thì thí nghiệm Slide 2 ra kết quả khác dự kiến, còn Slide 3 và 4 có câu chữ không đúng với code.
**Không cần sửa code**: chỉ sửa câu chữ slide và kịch bản thí nghiệm.

| # | Plan giả định | Code thật | Hệ quả |
|---|---|---|---|
| 1 | Bấm **Hủy** trên VNPay → trả kho, đơn `CANCELLED` | Hủy ở cổng **không hủy đơn**. Đơn giữ `AWAITING_PAYMENT`, hàng vẫn giữ để khách trả lại hoặc đổi COD (`PSI:589-601`, `PaymentKafkaConsumer.java:54-60`) | Thí nghiệm Slide 2 sẽ thấy tồn 8, không về 10. Phải đổi kịch bản |
| 2 | Nhánh timeout: quá 15 phút không có IPN thì Orchestrator trả kho | **Có** nhánh timeout, nhưng hạn 30 phút tính từ lúc tạo đơn, job chạy mỗi 5 phút (`OrderExpiryScheduler.java:23,30,42-44` → `OSI:875-903`). Không có orchestrator: Saga kiểu choreography qua Kafka | Đổi "15 phút" → "30 phút (hủy thật trong khoảng 30-35 phút)" |
| 3 | Camunda Operate, bảng `saga_state` | Không có. Camunda chỉ nằm ở promotion-service | Lịch sử Saga = sổ kho `inventory_transactions` (DEDUCT → RELEASE) + Kafka UI theo key = mã đơn |
| 4 | Tạo đơn: `orders` + `outbox_events` trong **cùng một** `@Transactional` | Tạo đơn = **2 transaction liền nhau**: lưu đơn (`OSI:338-346`) rồi ghi `OrderCreatedEvent` (`OSI:363-365`), vì bước gọi voucher/điểm (Feign) phải nằm ngoài transaction DB (`OSI:284-334`). Hủy, hết hạn, xác nhận, giao: cùng 1 transaction | Sửa câu chữ Slide 3 (mục 2) |
| 5 | Đặt `PAID` chỉ ở IPN, ReturnURL không ghi | **Một endpoint dùng chung** cho IPN và trình duyệt (`WebhookController.java:30-41`; return-url trỏ vào chính endpoint backend: `payment-service/.../application.yml:54`). Ai gọi cũng phải qua đủ các cửa kiểm. Khác nhau chỉ ở chỗ trả redirect hay JSON (header `Accept`, `:64-110`) | Câu đúng: "không ai ghi được kết quả nếu chưa qua đủ 3 cửa kiểm", không phải "chỉ IPN mới ghi" |
| 6 | Tên trạng thái/bảng: `PAYMENT_PENDING`, `PAID`, `COMPLETED`; bảng `inventory(available_stock, reserved_stock)`; `SKU-DEMO-01` | Đơn: `PENDING → AWAITING_PAYMENT → CONFIRMED / CANCELLED` (`OrderStatusMachine.java:11-17,38-39`). Thanh toán: `PENDING → SUCCESS / FAILED / EXPIRED`. Kho: `ecommerce_inventory_db.inventories(product_id, variant_id, quantity, updated_at)`, **không** tách available/reserved (`Inventory.java:9-34`). Mã đơn và mã sản phẩm là số tự tăng | Sửa toàn bộ SQL và nhãn trên slide |

## 1. Chi tiết đối chiếu Phase 1

### 1.1 Saga (Slide 2)

- **Giữ hàng hai lớp.** Lúc checkout trừ nhanh trên Redis bằng script Lua (`OSI:207-232`, key `product:stock:{productId}:{variantId}`).
  Sau đó inventory-service nhận `OrderCreatedEvent` và trừ thật trong MariaDB: `quantity` 10 → 8 và ghi sổ `DEDUCT`
  (`InventoryDeductService.java:41-52` kiểm trùng, `:110` trừ, `:118` ghi sổ). Xong thì báo lại, đơn chuyển `AWAITING_PAYMENT`
  (`order-service/.../InventoryKafkaConsumer.java:48`).
- **Các đường bù trừ thật đều đi qua một sự kiện chung: `OrderCancelledEvent`.**
  1. Khách hủy đơn: `POST /api/v1/orders/{id}/cancel` (`OrderController.java:79-90`), bù ngay.
  2. Quá hạn 30 phút chưa trả tiền: job hủy với lý do `PAYMENT_TIMEOUT` (`OSI:888`).
  3. Kho MariaDB báo thiếu hàng: đơn bị hủy, đã trả tiền thì hoàn tiền (xem `DAT_HANG_THANH_TOAN_03_ROLLBACK_SAGA.md` §5c).
  4. Lỗi sau khi đã lưu đơn (voucher hỏng...): `OSI:390-451`.
- **Kho trả lại:** `processOrderCancelled` có kiểm trùng `RELEASE` (`InventoryDeductService.java:134-146`), cộng lại `quantity`, ghi sổ `RELEASE`.
- **Thanh toán có hạn riêng 15 phút** (`PSI:83-84`, `application.yml:61`). Hết 15 phút thì chỉ lượt thanh toán bị đánh `EXPIRED`, đơn vẫn còn
  (`PSI:1072-1079`). Đây là hạn của **lượt thanh toán**, khác hạn 30 phút của **đơn**. Dễ bị hỏi lẫn.

### 1.2 Outbox + CDC (Slide 3)

- Debezium **có thật**: `debezium-connect` (`compose:72-98`), 2 connector đăng ký bằng `debezium-init` (`compose:100-196`),
  SMT `EventRouter`, chỉ bắt INSERT (`skipped.operations: u,d,t`), topic `order-events` / `payment-events`, key = `aggregate_id`.
- Payment: `verifyVnPayCallback` là `@Transactional` (`PSI:459-461`), ghi `SUCCESS` và dòng outbox cùng nhau (`PSI:581-587`, `publishPaymentEvent` `PSI:1349-1381`).
- Trong luồng HTTP tạo đơn không gửi thẳng sự kiện nghiệp vụ nào. **Ngoại lệ phụ:** xóa giỏ sau checkout gửi thẳng `CartUpdatedEvent` (dữ liệu hành vi)
  (`OSI:372-374` → `CartServiceImpl.java:403` → `CartEventProducer.java:56`). Gửi kiểu "bắn rồi quên", lỗi không làm hỏng checkout.
  Nhưng khi Kafka tắt, Kafka client có thể **chờ tối đa 60 giây** (mặc định `max.block.ms`; `KafkaConfig.java:30-41` không đặt) rồi mới trả.
  → Thí nghiệm Kafka tắt **dùng "Mua ngay"** (chế độ này không xóa giỏ). Con số 60 giây là mặc định thư viện, chưa đo.
- **Bẫy 1, đo độ trễ:** timestamp message Kafka **lấy từ cột `created_at`** của dòng outbox (`compose:146`). Nhìn timestamp trên Kafka UI
  chỉ thấy lúc ghi outbox, không thấy lúc Debezium đẩy đi. **Không dùng nó để đo độ trễ CDC.** Đo đầu-cuối: outbox → dòng `DEDUCT` ở kho (SQL L2).
- **Bẫy 2, chụp màn hình:** `outbox_events.created_at` ghi **UTC** (`OutboxEvent.java:46-51`), còn `orders.created_at` ghi **giờ VN**
  (`Order.java:112-115` + `-Duser.timezone=Asia/Ho_Chi_Minh` ở `compose:291`). Ảnh "cùng created_at" sẽ lệch **7 tiếng**.
  Chụp theo `aggregate_id = mã đơn`, hoặc đổi giờ bằng `CONVERT_TZ` (SQL O3).
- Checkout trả **HTTP 200** với `code = SUCCESS` (`OrderController.java:41-49`), không phải 201.

### 1.3 VNPay IPN + idempotency (Slide 4)

Thứ tự kiểm trong `verifyVnPayCallback` khớp plan:

| Cửa | Kiểm gì | Trả | Code |
|---|---|---|---|
| 1 | Có `vnp_SecureHash` và HMAC-SHA512 khớp | `97` "Invalid Signature" | `PSI:471-508`, thông điệp `WebhookController.java:50-51` |
| 2 | Tìm thấy giao dịch theo `vnp_TxnRef` | `01` | `PSI:510-524` |
| 3 | `vnp_Amount` = số tiền × 100 | `04` | `PSI:526-545` |
| 4 | Lượt vẫn đang `PENDING` | `02` "Order already paid", **không ghi thêm outbox** | `PSI:551-579` (trả về trước `publishPaymentEvent`) |
| 5 | `vnp_ResponseCode = 00` | `00`, ghi `SUCCESS` + outbox `PaymentSuccessEvent` | `PSI:581-588` |

- **Sửa `vnp_Amount` sẽ ra `97`, không ra `04`**, vì `vnp_Amount` nằm trong chuỗi được ký. Thông điệp thật là "Invalid Signature", không phải "Invalid Checksum".
  Muốn thấy `04` phải ký lại bằng secret (tùy chọn, xem T4c).
- Phát lại y hệt sau khi đã thành công: `02` "Order already paid" (`WebhookController.java:56-57`), có thêm 1 dòng `webhook_logs`, **không** thêm dòng outbox.
- **Chạy localhost thì VNPay không gọi được IPN.** Lưới an toàn có sẵn trong code: job 5 phút hỏi lại VNPay (QueryDR) cho các lượt `PENDING` quá 15 phút.
  VNPay xác nhận đã trả thì ghi `SUCCESS` và phát `PaymentSuccessEvent` (`PaymentScheduler.java:24-40` → `PSI:1004-1053`).
  → Thí nghiệm "mất redirect" **không cần tunnel**.
- Trường hợp đặc biệt: tiền về muộn sau khi lượt đã `EXPIRED` hoặc `FAILED` → ghi `REFUND_PENDING` và tạo lệnh hoàn tiền tự động (`PSI:556-575`). Để dành trả lời khi bị hỏi.

## 2. Thông điệp 4 slide sau khi sửa

**Slide 1: Bài toán và 3 cam kết.** Đặt hàng đi qua 4 service, mỗi service một database: order, inventory, payment, promotion
(cộng notification). Nối với nhau bằng Kafka; Debezium đọc binlog MariaDB; Redis giữ chỗ nhanh. Ba cam kết:
1. Hỏng ở bước nào thì các bước trước tự hoàn tác (Saga).
2. Đã ghi đơn thì sự kiện không mất, kể cả khi Kafka sập (Outbox + CDC).
3. Tiền chỉ được ghi nhận một lần và đúng số (kiểm chữ ký, số tiền, trạng thái).

**Slide 2: Saga.** Chuỗi: giữ hàng Redis → lưu đơn → kho trừ thật → chờ thanh toán → xác nhận.
Bù trừ đi qua một sự kiện chung `OrderCancelledEvent`, từ 4 nguồn (mục 1.1).
Điểm thiết kế nên nói: **hủy ở cổng VNPay không hủy đơn**. Hàng giữ 30 phút để khách trả lại hoặc đổi COD; hết hạn thì hệ thống tự bù.

**Slide 3: Outbox + CDC.** Câu chữ đúng với code: *"Đổi trạng thái đơn và sự kiện được ghi trong cùng một transaction.
Riêng lúc tạo đơn là 2 transaction liền nhau, có job hết hạn 30 phút làm lưới an toàn."* Không ghi "luôn cùng 1 transaction".

**Slide 4: IPN.** Ba cửa kiểm + chống trùng. Bảng 4 tình huống: thành công, phát lại, sửa tiền, mất redirect.

## 3. Phase 2: chuẩn bị môi trường (sửa so với plan)

- Đặt tồn sản phẩm demo = **10 qua Admin → Tồn kho**, không `UPDATE` SQL tay (Redis sẽ lệch MariaDB). Ghi lại `product_id`, `variant_id`.
- Dùng tài khoản tập riêng, **không** dùng 4 tài khoản demo churn K1-K4. Mỗi khách giữ tối đa **3 đơn chưa thanh toán** cùng lúc
  (`OrderPolicy.java:15`) và tối đa 5 cái mỗi món (`:13`): chạy lặp thì hủy từng đơn rồi mới tạo đơn tiếp.
- Công cụ: MariaDB cổng **3308** (không phải PostgreSQL), Kafka UI `http://localhost:8090` (`compose:556-565`, không cần AKHQ),
  trạng thái connector `http://localhost:8088/connectors?expand=status`.
- Quy ước màu của plan (xanh = mã đơn, đỏ = lỗi, xanh lá = đã phục hồi) và font 16px: giữ nguyên.

## 4. Phase 3: thí nghiệm sửa lại

### T2: Saga (Slide 2)
| Bước | Làm gì | Kỳ vọng theo code |
|---|---|---|
| a | Mua ngay 2 cái, chọn VNPay, tới trang VNPay | Redis giảm 2 ngay; sổ kho `DEDUCT` 10 → 8; đơn `AWAITING_PAYMENT` |
| b | Bấm **Hủy giao dịch** trên VNPay | Thanh toán `FAILED`, **đơn vẫn `AWAITING_PAYMENT`, tồn vẫn 8**. Chụp làm bằng chứng cho điểm thiết kế |
| c | Khách bấm **Hủy đơn** trên app | Đơn `CANCELLED`; sổ kho `RELEASE` 8 → 10 |
| d | Lặp a → c **10 lần** (có thể dùng curl) | KPI: 10/10 lần tồn về đúng 10; độ trễ bù = `RELEASE.created_at − orders.cancelled_at` (SQL L1): trung vị và max |
| e | 1 đơn để nguyên ≥ 35 phút (giống D7) | `CANCELLED`, `cancel_reason_code = PAYMENT_TIMEOUT`, có `RELEASE`. KPI: thời điểm hủy nằm trong 30-35 phút sau khi tạo |

Ảnh "lịch sử Saga": SQL I1 (DEDUCT → RELEASE, có `quantity_before/after`) và Kafka UI `order-events` lọc key = mã đơn
(`OrderCreatedEvent` → `OrderCancelledEvent`). Không dùng Camunda.

### T3: Outbox + CDC (Slide 3)
| Bước | Làm gì | Kỳ vọng |
|---|---|---|
| a | Bình thường: tạo 10 đơn Mua ngay **1 món** | KPI: độ trễ outbox → kho trừ (SQL L2), trung vị và max |
| b | `docker stop` container Kafka; tạo **5 đơn Mua ngay** | 5/5 trả 200; SQL O2: 5 dòng `OrderCreatedEvent`; đơn đứng ở `PENDING` (kho chưa nhận) |
| c | `docker start` Kafka; kiểm connector `RUNNING` (task `FAILED` thì restart, xem bảng sự cố ở `KE_HOACH_DEMO_DAT_HANG_THANH_TOAN.md` §7) | KPI: 5/5 đơn có `DEDUCT` và chuyển `AWAITING_PAYMENT`; thời gian bắt kịp = `DEDUCT` cuối − lúc Kafka lên lại |

- Ở bước b, VNPay vẫn khởi tạo được cho đơn `PENDING` (`PSI:156-158`), nhưng **đừng** trả tiền trong lúc Kafka tắt: giữ thí nghiệm đơn giản.
- Tên container Kafka: lấy từ `docker ps`. Chỉ dừng Kafka, không dừng MariaDB hay Debezium.

### T4: IPN (Slide 4)
| Ca | Làm gì | Kỳ vọng |
|---|---|---|
| a. Thành công | Trả tiền sandbox bình thường | Thanh toán `SUCCESS`, đơn `CONFIRMED`, 1 dòng `PaymentSuccessEvent` trong outbox payment |
| b. Phát lại | Postman GET đúng URL callback của ca a (header `Accept: */*`) | JSON `{"RspCode":"02","Message":"Order already paid"}`; SQL P3: số dòng outbox **không đổi**; P2: thêm 1 log |
| c. Sửa tiền | Như b nhưng đổi 1 chữ số `vnp_Amount` | `97` "Invalid Signature"; P2: `signature_valid = 0`; trạng thái không đổi. (Tùy chọn: ký lại bằng hash secret sandbox để thấy `04`) |
| d. Mất redirect | Chrome DevTools → Network request blocking, chặn mẫu `vnpay-callback`; trả tiền | Ngay sau đó: thanh toán vẫn `PENDING`. Sau 15-20 phút: log "VNPAY QueryDR confirmed success", `SUCCESS`, đơn `CONFIRMED`. KPI: thời gian tự đối soát (theo code ≤ 20 phút) |

- Ca d phụ thuộc API QueryDR của sandbox: **phải chạy thử ở buổi tập**. Không chạy được thì bỏ ca d khỏi slide, giữ trong phần hỏi đáp.
- Ca b/c không cần tunnel: gọi thẳng `http://localhost:8080/api/v1/public/payments/vnpay-callback?...`.
  Tunnel + IPN thật cần cấu hình URL IPN ở merchant sandbox. Chưa kiểm tra được bước này, nên không đưa vào plan.

## 5. SQL dán sẵn (MariaDB 3308)

Dùng lại O1, O2, I1, P1, P2, P3 trong `KE_HOACH_DEMO_DAT_HANG_THANH_TOAN.md` §4, thêm:

```sql
-- S1. Tồn kho sản phẩm demo
SELECT product_id, variant_id, quantity, updated_at
  FROM ecommerce_inventory_db.inventories WHERE product_id = @pid;

-- O3. Đơn + outbox trên cùng múi giờ (outbox ghi UTC)
SELECT o.id, o.status, o.created_at AS order_vn,
       CONVERT_TZ(e.created_at, '+00:00', '+07:00') AS outbox_vn, e.event_type
  FROM ecommerce_order_db.orders o
  JOIN ecommerce_order_db.outbox_events e ON e.aggregate_id = o.id
 WHERE o.id = @oid ORDER BY e.id;

-- L1. Độ trễ bù trừ: khách hủy → kho trả lại (cả hai cột đều giờ VN)
SELECT o.id, o.cancelled_at, t.created_at AS release_at,
       TIMESTAMPDIFF(MICROSECOND, o.cancelled_at, t.created_at) / 1000 AS ms
  FROM ecommerce_order_db.orders o
  JOIN ecommerce_inventory_db.inventory_transactions t
    ON t.order_id = o.id AND t.transaction_type = 'RELEASE'
 WHERE o.id BETWEEN @from AND @to;

-- L2. Độ trễ đầu-cuối: ghi outbox → kho trừ thật (đơn 1 món)
SELECT e.aggregate_id,
       TIMESTAMPDIFF(MICROSECOND, CONVERT_TZ(e.created_at, '+00:00', '+07:00'), t.created_at) / 1000 AS ms
  FROM ecommerce_order_db.outbox_events e
  JOIN ecommerce_inventory_db.inventory_transactions t
    ON t.order_id = e.aggregate_id AND t.transaction_type = 'DEDUCT'
 WHERE e.event_type = 'OrderCreatedEvent' AND e.aggregate_id BETWEEN @from AND @to;
```

Trước khi tin số mili-giây: chạy `SHOW COLUMNS FROM ecommerce_order_db.outbox_events LIKE 'created_at'`.
Cột là `datetime` (không có `(6)`) thì chỉ chính xác tới giây: báo KPI theo giây.

## 6. Việc cần user làm (không tự động được)

- Đăng nhập VNPay sandbox và nhập OTP (T2a, T4a, T4d).
- Xác nhận được phép `docker stop/start` Kafka trên máy (T3).
- Chọn sản phẩm demo và tài khoản tập.

## 7. Nhật ký

- 2026-12-23: đối chiếu plan 4 slide với code (đọc `OrderServiceImpl`, `PaymentServiceImpl`, `WebhookController`, `PaymentKafkaConsumer`,
  `OrderExpiryScheduler`, `PaymentScheduler`, `InventoryDeductService`, `InventoryKafkaConsumer`, entity `Order`/`OutboxEvent`/`Inventory`,
  `docker-compose.yml`). Tìm ra 6 chỗ lệch (mục 0) và 2 bẫy đo đạc (mục 1.2). Không sửa code. Chưa chạy thí nghiệm nào.
- 2026-12-23 (chiều): bắt đầu thực hiện. Build lại jar (JDK 17) cho order, payment, inventory, product, promotion: thành công
  (jar cũ build từ tháng 8–10, cũ hơn code). Bật Docker Desktop, chạy `docker compose -f docker-compose-infra.yml up -d` bản tối thiểu.
  **Dừng lại vì ổ C: hết sạch dung lượng (0 GB)**, Docker CLI treo. Chưa có số KPI nào.
  Kiểm tra chỉ đọc: `Temp\claude\s\615149526642` chiếm 11,5 GB (image Elasticsearch/Elastic Agent của một phiên khác, ngày 4–10/12),
  các thư mục `Temp\trivy-*` khoảng 2,3 GB. Chưa xóa gì; chờ user quyết định.
- Đã xác định được cách chạy tự động phần lớn thí nghiệm (chờ ổ C: có chỗ trống):
  token lấy qua client `ecommerce-frontend` của Keycloak (password grant). Callback VNPay giả lập được ký bằng `VNPAY_HASH_SECRET` trong
  `BE/.env`, mô phỏng đúng tham số VNPay gửi: mã 00 = trả thành công, 24 = khách hủy. Trên slide sẽ ghi rõ là callback giả lập.
  Ca QueryDR (mất redirect) và một lần trả tiền thật trên sandbox vẫn cần user nhập OTP.
- 2026-12-23 (tiếp): user cho xóa `Temp\claude\s\615149526642` → ổ C: trống 11,5 GB. Phải khởi động lại Docker Desktop (treo sau lúc đầy ổ).
  MariaDB tự phục hồi sau sự cố ("Recovering after a crash", sẵn sàng bình thường).
  **Phát hiện về dữ liệu:** volume `be_mariadb_data` có dữ liệu thật (332.348 user, 6.526 sản phẩm) nhưng **chưa có**
  `ecommerce_inventory_db` và `ecommerce_payment_db`, và bảng `orders` chưa có cột `cancelled_at` (jar order cũ chưa từng chạy trên DB này).
  Inventory/payment tự tạo DB khi khởi động (`createDatabaseIfNotExist=true`), nhưng sản phẩm sẽ **chưa có tồn kho** →
  trước buổi demo phải chạy `tools/catalog-import/seed-inventory.mjs` (xem README ở đó).
- **Chặn vì RAM:** máy 16 GB, VS Code 3,4 GB, Chrome 1,5 GB, VM Docker 2,3 GB. Mỗi service Java mất 6–10 phút khởi động
  (payment 405 giây, order 593 giây). Bật Elasticsearch (product-service cần, vì checkout lấy giá qua gRPC của product-service)
  làm Docker Desktop sập (API trả 500). Đã dừng 3 service Java do mình bật. Chưa có số KPI nào.
- Deck 4 slide: https://claude.ai/artifact/2XQi327hHfXnpEM29jdyty (4 slide chính + 1 slide ẩn ghi vị trí code).
  Các ô KPI ghi "Chờ đo" và sẽ điền sau khi chạy thí nghiệm. Script thí nghiệm nằm trong scratchpad (`core/common.py`, `core/launch.py`).
- 2026-12-23 (tối): **user chốt "không cần test, viết thôi"** → bỏ Phase 3 (T2, T3, T4). Mục 4–6 giữ lại để tham khảo nếu sau này muốn đo.
  Deck đã sửa: bỏ hết ô "Chờ đo", thay bằng cam kết đọc thẳng từ code, không có số đo nào:
  - Slide 2: "30 phút" giữ hàng chờ trả tiền, job mỗi 5 phút tự hủy (`OrderExpiryScheduler:23,30`);
    "1 lần" kho trả lại mỗi đơn, sự kiện lặp không cộng thêm (`InventoryDeductService` kiểm sổ `RELEASE` trước khi cộng).
  - Slide 3: 4 ô chữ "Không gọi Kafka", "Không bỏ sót", "Đúng thứ tự", "Không trừ hai lần"; chú thích Debezium chỉ bắt dòng thêm mới.
  - Slide 4: bảng 3 cột (tình huống, hệ thống xử lý, số sự kiện phát thêm), 5 dòng, theo đúng thứ tự cửa trong `PSI:471-601`.
  - Viết "không trừ/cộng thêm" thay cho "bỏ qua": đơn nhiều món bị lặp sự kiện sẽ lỗi và vào DLT (giới hạn đã biết, để ở phụ lục).
  Đã tắt Docker Desktop do mình bật để trả RAM. Nhắc lại: **trước buổi demo phải seed tồn kho** (xem dòng nhật ký ở trên).
- 2026-12-23 (khuya): user nói "thực hiện kế hoạch". Mình hiểu nhầm là chạy thí nghiệm nên đã bắt đầu bật Docker, và user dừng lại:
  "không phải chạy test nữa chỉ viết thôi". Không có service nào được bật, không có dữ liệu nào bị thay đổi.
  Phần viết đã làm:
  - Bản chữ của 4 slide: `SLIDE_CORE_DAT_HANG_THANH_TOAN_4_SLIDE.md`. Gồm nội dung slide, lời thoại, bảng vị trí code cho từng slide,
    phụ lục A (12 câu hỏi hay gặp) và phụ lục B (5 giới hạn đã biết, không tự nêu).
  - Sửa 3 chỗ chữ trên deck cho khớp code. (1) Lời thoại slide 1 bỏ "cách em kiểm chứng". (2) Ô "Không gọi Kafka" ở slide 3 đổi thành
    "để ghi đơn", vì checkout từ giỏ vẫn gửi thẳng `CartUpdatedEvent` (phụ lục B.3). (3) Slide ẩn bỏ chữ "bỏ qua", vì đơn nhiều món
    bị giao lặp sẽ vào DLT (phụ lục B.2).
  - Kiểm lại code khi viết: `CompensationRetryScheduler.java:31-32` (voucher, điểm thử lại mỗi 5 phút);
    `IDS:56-62` và `:151-185` (đơn hủy trước khi kho kịp trừ: ghi `CANCEL_RECEIVED`, trả Redis);
    `PSI:1063-1067` (QueryDR không rõ thì không hủy); vị trí 2 transaction lúc tạo đơn có voucher: `OSI:288-295` → `:332-334`.
