# Đặt hàng và thanh toán 04: Hệ thống sự kiện (producer, consumer, outbox, Debezium, Kafka)

> Tài liệu giải thích sâu, dùng để ôn và trả lời phản biện. Mọi `file:dòng` đều đã mở trong code (kiểm ngày 2026-12-21). Đường dẫn tính từ gốc repo.
>
> Phạm vi file này: **hạ tầng sự kiện**. Nghiệp vụ trạng thái đơn xem [01 Order](DAT_HANG_THANH_TOAN_01_ORDER.md). Nghiệp vụ thanh toán/hoàn tiền xem [02 Thanh toán](DAT_HANG_THANH_TOAN_02_THANH_TOAN.md). Bù trừ và saga xem [03 Rollback + saga](DAT_HANG_THANH_TOAN_03_ROLLBACK_SAGA.md).

---

## 1. Nằm ở đâu trong bài toán, trả lời câu hỏi gì

**Bài toán.** Một đơn hàng đi qua nhiều service, mỗi service có database riêng: order (tạo đơn), inventory (trừ kho), payment (thu tiền), notification (gửi email), promotion (phát voucher). Không có transaction nào bao được tất cả. Các service phải báo cho nhau biết "việc đã xảy ra" mà không gọi đồng bộ và không chờ nhau.

**Câu hỏi file này trả lời:** sự kiện được tạo ra thế nào để *không mất, không thừa*; đi qua Kafka thế nào; consumer xử lý trùng và xử lý lỗi thế nào.

**Vấn đề dual-write, neo vào ví dụ tạo đơn.** Khi khách đặt hàng, order-service phải làm hai việc ở hai hệ thống khác nhau:

1. Ghi đơn vào MariaDB.
2. Gửi `OrderCreatedEvent` lên Kafka để inventory trừ kho và payment biết.

Không có transaction chung giữa MariaDB và Kafka. Hai kịch bản lỗi:

- Ghi DB xong, gửi Kafka lỗi: đơn tồn tại nhưng kho không bao giờ biết. Đơn kẹt trạng thái chờ.
- Gửi Kafka xong, DB rollback: kho đã trừ cho một đơn không tồn tại.

Giải pháp của dự án: **Transactional Outbox + CDC**. Sự kiện được ghi vào bảng `outbox_events` *cùng database* với nghiệp vụ. Debezium đọc binlog của bảng đó rồi đẩy lên Kafka. Phần "sự kiện có được gửi hay không" quy về một việc duy nhất: bản ghi outbox có được commit hay không.

Quy ước trong `BE/CLAUDE.md:186-188` yêu cầu đúng mô hình này cho sự kiện cốt lõi (tạo đơn, thanh toán thành công).

> Lưu ý để nói đúng khi bị hỏi: outbox chỉ dùng cho **order-events** và **payment-events**. Các topic còn lại gửi thẳng bằng `KafkaTemplate` (mục 4).

---

## 2. Bản đồ sự kiện

```mermaid
flowchart LR
  subgraph OUT["Outbox + Debezium (CDC)"]
    OS["order-service<br/>bảng outbox_events"] -->|binlog| DZ["Debezium Connect<br/>EventRouter"]
    PS["payment-service<br/>bảng outbox_events"] -->|binlog| DZ
  end
  DZ -->|key = orderId| OE[("order-events")]
  DZ -->|key = paymentId| PE[("payment-events")]

  INV["inventory-service<br/>afterCommit send"] -->|key = orderId| IE[("inventory-events")]
  US["user-service<br/>send thẳng"] -->|key = userId| UC[("user-created-events")]
  PR["product-service<br/>send thẳng"] -->|key = productId| PRV[("product-reviewed-events")]
  PV["product-service<br/>send thẳng"] -->|key = productId| PVE[("product-viewed-events")]
  CT["order-service<br/>CartEventProducer"] -->|key = userId| CU[("cart-updated-events")]
  CH["chat-service<br/>send thẳng"] -->|key = roomId| NE[("notification-events")]
  FC["forecast-service<br/>send_and_wait"] -->|key = user_id| UR[("user-risk-events")]
  FB["forecast-service<br/>send"] -->|key = sessionId| UB[("user-behavior-events")]

  OE --> C1["inventory-service"]
  OE --> C2["payment-service"]
  OE --> C3["notification-service"]
  OE --> C4["promotion-service"]
  OE --> C5["forecast-service"]
  PE --> D1["order-service"]
  PE --> D2["notification-service"]
  PE --> D3["promotion-service"]
  IE --> E1["order-service"]
  UC --> F1["promotion-service"]
  PRV --> F2["promotion-service"]
  PVE --> F3["forecast-service"]
  CU --> F3
  UB --> F3
  NE --> N1["notification-service"]
  UR --> P1["promotion-service"]
```

### 2.1. Bảng topic

| Topic | Producer (cách gửi) | Consumer (group / service) | Key | file:dòng |
|---|---|---|---|---|
| `order-events` | order-service: **outbox + Debezium** | `inventory-service-group`, `payment-service-group`, `notification-group`, `promotion-service-group`, `forecast-service-behavior-group` | `aggregate_id` = mã đơn | producer: `BE/docker-compose.yml:122-156`, `OrderServiceImpl.java:1636-1643`; consumer: `InventoryKafkaConsumer.java:26` (inventory), `OrderKafkaConsumer.java:27` (payment), `NotificationKafkaConsumer.java:40`, `PromotionKafkaConsumer.java:85`, `behavior_consumer.py:151,155` |
| `payment-events` | payment-service: **outbox + Debezium** | `order-service-group`, `notification-group`, `promotion-service-group` | `aggregate_id` = **mã payment** (không phải mã đơn) | producer: `docker-compose.yml:159-193`, `PaymentServiceImpl.java:1349-1381`; consumer: `PaymentKafkaConsumer.java:23` (order), `NotificationKafkaConsumer.java:107`, `PromotionKafkaConsumer.java:51` |
| `inventory-events` | inventory-service: **gửi thẳng**, gọi trong `afterCommit` | `order-service-group` | `orderId` | `InventoryKafkaProducer.java:20,28`; `InventoryDeductService.java:76-87`; consumer `InventoryKafkaConsumer.java:20` (order) |
| `user-created-events` | user-service: **gửi thẳng** | `promotion-service-group` | `userId` | `UserEventProducer.java:19,37`; consumer `PromotionKafkaConsumer.java:23` |
| `product-reviewed-events` | product-service: **gửi thẳng** (trong transaction) | `promotion-service-group` | `productId` | `ProductEventProducer.java:19,38`; `ReviewServiceImpl.java:119`; consumer `PromotionKafkaConsumer.java:116` |
| `product-viewed-events` | product-service: gửi thẳng, "fire-and-forget" | `forecast-service-behavior-group` | `productId` | `ProductViewEventProducer.java:24,45`; `ProductController.java:74,87`; consumer `behavior_consumer.py:151` |
| `cart-updated-events` | order-service: gửi thẳng, bỏ qua khách `anonymous` | `forecast-service-behavior-group` | `userId` | `CartEventProducer.java:24,35-39,56`; consumer `behavior_consumer.py:151` |
| `notification-events` | chat-service: gửi thẳng | `notification-group` | `roomId` | `ChatMessageServiceImpl.java:107`; consumer `NotificationKafkaConsumer.java:172` |
| `user-risk-events` | forecast-service (Python): `send_and_wait` | `promotion-service-group` | `user_id` | `risk_producer.py:59-63`; consumer `PromotionKafkaConsumer.java:153` |
| `user-behavior-events` | forecast-service (Python): `send` (không chờ xác nhận) | `forecast-service-behavior-group` (chính service đó) | `sessionId`, fallback `userId` | `behavior_producer.py:62-67`; endpoint `forecast.py:260,288`; consumer `behavior_consumer.py:151` |

Ghi chú:

- Tên topic chung của AI nằm ở `AI/shared-common/shared_common/contracts.py:40-57`.
- `@KafkaListener(groupId = ...)` ghi đè `group-id` trong `application.yml`. Ví dụ notification có `group-id: notification-service-group` ở `notification-service/src/main/resources/application.yml:15`, nhưng thực tế chạy với `notification-group` (`NotificationKafkaConsumer.java:40`).
- Không tìm thấy `@KafkaListener` hay consumer nào đọc topic `*.DLT`.
- Công cụ quan sát: Kafka UI cổng 8090 (`docker-compose.yml:556-568`), Debezium REST cổng 8088 (`docker-compose.yml:75-76`).

---

## 3. Outbox + Debezium

### 3.1. Bảng `outbox_events`

Cả hai service dùng cùng tên bảng `outbox_events`, nhưng cấu trúc khác nhau.

| | order-service | payment-service |
|---|---|---|
| Entity | `OutboxEvent.java:8-52` (order) | `OutboxEvent.java:8-47` (payment) |
| `id` | `Long`, IDENTITY (`:16-18`) | `Long`, IDENTITY (`:19-21`) |
| `aggregate_id` | `String`, = mã đơn (`:20-21`) | `String`, = mã payment (`:23-24`; gán ở `PaymentServiceImpl.java:1368`) |
| `aggregate_type` | `"Order"` (`:23-24`; gán ở `OrderServiceImpl.java:1639`) | `"Payment"` (`:26-27`; gán ở `PaymentServiceImpl.java:1369`) |
| `event_type` | `:26-27` | `:29-30` |
| `payload` | `TEXT` chứa JSON (`:29-30`) | `TEXT` chứa JSON (`:32-33`) |
| `created_at` | `:32-33`, ghi UTC trong `@PrePersist` (`:46-51`) | `:38-39`, ghi UTC trong `@PrePersist` (`:41-46`) |
| Cột trạng thái | `status` (mặc định `PENDING`), `retry_count`, `processed_at` (`:35-44`) | `published` (boolean) + index `idx_published_created` (`:9-11`, `:35-36`) |

(Đường dẫn đầy đủ: `BE/order-service/src/main/java/com/ecommerce/orderservice/entity/OutboxEvent.java` và `BE/payment-service/src/main/java/com/ecommerce/paymentservice/entity/OutboxEvent.java`.)

Bảng được tạo bằng `ddl-auto: update` (`order-service/src/main/resources/application.yml:18`, `payment-service/src/main/resources/application.yml:18`). Không có file SQL tạo bảng outbox trong repo.

Vì sao `created_at` phải là UTC: comment ở `OutboxEvent.java:48-50` (order) giải thích. Debezium dùng cột này làm timestamp của message Kafka và coi `DATETIME` là UTC. Nếu ghi giờ JVM (Asia/Ho_Chi_Minh) thì consumer dùng timestamp (vd tạo hành vi PURCHASE ở `behavior_consumer.py:235-247`) sẽ lệch +7 giờ.

### 3.2. Ghi outbox cùng transaction với nghiệp vụ

- Order: `saveOutboxEvent(aggregateId, eventType, payload)` ở `OrderServiceImpl.java:1636-1643` chỉ gọi `outboxEventRepository.save(...)`. Các hàm nghiệp vụ như `updateOrderStatus` (`:905-991`) là `@Transactional`, nên trạng thái đơn và dòng outbox commit cùng nhau. Nếu lưu outbox lỗi, code ném `RuntimeException` để rollback (vd `:948-950`, `:986-988`).
- Payment: `publishPaymentEvent` (`PaymentServiceImpl.java:1349-1381`) tạo `OutboxEvent` và `save`. Lỗi thì ném `RuntimeException("... Rolling back database transaction.")` (`:1379`). Các điểm gọi nằm trong transaction: `initiatePayment` dùng `TransactionTemplate` (`:205-206`, COD ở `:251`), `verifyVnPayCallback` là `@Transactional` (`:460-461`, gọi ở `:587,597`), job hết hạn dùng `tx.executeWithoutResult` (`:1023`, gọi ở `:1052,1078`).
- Các loại sự kiện đi qua outbox của order: `OrderCreatedEvent`, `OrderCancelledEvent`, `OrderConfirmedEvent`, `OrderShippedEvent`, `OrderDeliveredEvent`, `OrderReturningEvent` (`OrderServiceImpl.java:771, 838, 983, 1028, 1113, 1665`). Payment: `PaymentSuccessEvent`, `PaymentFailedEvent`, `PaymentCODConfirmedEvent`, `RefundCompletedEvent` (`PaymentServiceImpl.java:251, 343, 597, 758`).

### 3.3. Connector Debezium

Hai connector đăng ký bằng container `debezium-init` (image `curlimages/curl`): gọi `PUT /connectors/<tên>/config` tới Debezium Connect, thử tối đa 10 lần, cách 5 giây (`docker-compose.yml:100-196`). Container chỉ chạy sau khi `debezium-connect`, `order-service`, `payment-service` đã healthy (`:103-109`). Lý do hợp lý: bảng `outbox_events` do Hibernate tạo khi service khởi động. `restart: "no"` (`:114`), đăng ký xong thì thoát.

| Thuộc tính | Order connector | Payment connector | Ý nghĩa |
|---|---|---|---|
| Tên | `order-outbox-connector` (`:123`) | `payment-outbox-connector` (`:160`) | |
| Bảng theo dõi | `ecommerce_order_db.outbox_events` (`:134`) | `ecommerce_payment_db.outbox_events` (`:171`) | chỉ đúng một bảng |
| `snapshot.mode` | `schema_only` (`:138`) | `schema_only` (`:175`) | không đọc lại dữ liệu cũ, chỉ lấy schema |
| `skipped.operations` | `u,d,t` (`:139`) | `u,d,t` (`:176`) | **bỏ qua UPDATE, DELETE, TRUNCATE**: chỉ INSERT thành sự kiện |
| SMT | `io.debezium.transforms.outbox.EventRouter` (`:141`) | (`:178`) | biến một dòng outbox thành một message Kafka |
| `route.by.field` | `aggregate_type` (`:148`) | (`:185`) | cột dùng để định tuyến |
| `route.topic.replacement` | `order-events` (`:142`) | `payment-events` (`:179`) | hằng số, không chứa `${routedByValue}`, nên **mọi dòng đều vào một topic** bất kể `aggregate_type` |
| `table.field.event.key` | `aggregate_id` (`:143`) | (`:180`) | key của message |
| `table.field.event.id` / `type` / `timestamp` / `payload` | `id` / `event_type` / `created_at` / `payload` (`:144-147`) | (`:181-184`) | ánh xạ cột |
| `table.expand.json.payload` | `true` (`:149`) | (`:186`) | cột `payload` kiểu chuỗi JSON được mở thành object |
| `schema.history...topic` | `schema-changes.order` (`:136`) | `schema-changes.payment` (`:173`) | lưu lịch sử schema |
| `database.server.id` | `184054` (`:131`) | `184055` (`:168`) | định danh replica để đọc binlog, phải khác nhau |

Cấu hình trùng lặp trong `BE/docker-compose-infra.yml` (khoảng dòng 120-190, cùng nội dung).

Thông tin nền của Debezium Connect: image `quay.io/debezium/connect:2.5` (`:73`); lưu cấu hình/offset/trạng thái connector trong chính Kafka ở các topic `connect-configs`, `connect-offsets`, `connect-status` (`:83-85`); chuyển đổi JSON không kèm schema (`:86-89`).

### 3.4. MariaDB binlog

Debezium đọc **binlog**, nên MariaDB bật: `--log-bin=mysql-bin`, `--binlog-format=ROW`, `--binlog-row-image=FULL`, `--sync-binlog=1`, `--server-id=1` (`docker-compose.yml:10-17`). `ROW` ghi giá trị từng dòng thay vì câu SQL, Debezium cần dạng này. Không thấy cấu hình thời hạn giữ binlog trong compose.

### 3.5. Vì sao key = mã đơn thì đúng thứ tự cho một đơn

Kafka chỉ đảm bảo thứ tự **trong một partition**. Producer chọn partition bằng hash của key. Cùng key thì cùng partition. Với `order-events`, key là mã đơn (`aggregate_id`, `docker-compose.yml:143`), nên `OrderCreatedEvent` rồi `OrderCancelledEvent` của đơn 123 luôn vào cùng partition và được đọc theo thứ tự ghi vào binlog.

Hai điều cần nói thẳng khi bị hỏi:

- Với `payment-events`, key là **mã payment**, không phải mã đơn (`PaymentServiceImpl.java:1368` gán `aggregateId = payment.getId()`). Thứ tự được đảm bảo theo từng payment.
- Số partition: trong repo không có cấu hình tạo topic (không có `NewTopic` / `TopicBuilder`, compose không đặt `KAFKA_NUM_PARTITIONS`), nên số partition là mặc định của broker. Chưa kiểm chứng số thực tế trên broker đang chạy (xem mục 10).

### 3.6. Dọn outbox

Debezium bỏ qua DELETE (`skipped.operations: u,d,t`), nên dọn dẹp không sinh sự kiện.

- Order: `OutboxCleanupScheduler.java:22-39`. Cron `0 0 2 * * ?` (2 giờ sáng, `:22`). Khóa phân tán Redis `scheduler:lock:cleanupOrderOutboxEvents`, TTL 10 phút (`:24-25`). Xóa các dòng cũ hơn 2 ngày, tính theo UTC (`:33-34`).
- Payment: `PaymentScheduler.java:62-81`. Cùng cron (`:63`), khóa `scheduler:lock:cleanupOutboxEvents` (`:66-67`), ngưỡng 2 ngày UTC (`:75-76`).
- Cột `published` và truy vấn `findByPublishedFalseOrderByCreatedAtAsc` có trong `OutboxEventRepository.java:15` (payment), nhưng tìm trong code `main` của payment-service **không có nơi nào gọi** truy vấn này. Cột `status`, `retry_count`, `processed_at` của order cũng không thấy nơi nào đọc/ghi ngoài khai báo entity.

---

## 4. Gửi thẳng sau commit (và gửi thẳng không chờ commit)

Các sự kiện không đi qua outbox được gửi bằng `KafkaTemplate.send(...)` ngay trong code service.

| Sự kiện | Gửi khi nào | Lỗi gửi xử lý thế nào | file:dòng |
|---|---|---|---|
| `inventory-events` | Trong `afterCommit` của transaction trừ kho. Nếu không có transaction thì gửi ngay | Gửi bất đồng bộ, callback chỉ ghi log. Không thử lại ở tầng ứng dụng | `InventoryDeductService.java:76-87`; `InventoryKafkaProducer.java:27-41` |
| `product-reviewed-events` | Gọi trực tiếp trong `addReview` (hàm `@Transactional`), **trước commit**. Chỉ phần làm mới cache/ES mới chạy ở `afterCommit` | Bắt `Exception`, chỉ log | `ReviewServiceImpl.java:50-52, 119, 164-196`; `ProductEventProducer.java:37-42` |
| `user-created-events` | Gọi trực tiếp sau `userRepository.save(...)`. `adminCreateUser` là `@Transactional` | Bắt `Exception`, chỉ log | `UserServiceImpl.java:314-316, 355, 581`; `UserEventProducer.java:36-41` |
| `product-viewed-events`, `cart-updated-events` | Gọi trực tiếp, không gắn với transaction DB (cart nằm ở Redis) | Fire-and-forget, bắt `Exception`, chỉ log | `ProductViewEventProducer.java:44-50`; `CartEventProducer.java:55-62` |
| `notification-events` | chat-service gọi trực tiếp | Bắt `Exception`, chỉ log | `ChatMessageServiceImpl.java:106-111` |
| `user-risk-events` | `await send_and_wait(...)`: chờ broker xác nhận, lỗi thì ném ra cho `risk_scheduler` | Không bắt trong producer | `risk_producer.py:59-63` |
| `user-behavior-events` | `await send(...)`: chỉ xếp vào hàng đợi gửi | Endpoint bắt lỗi, vẫn trả 200 với `accepted: 0` | `behavior_producer.py:63-67`; `forecast.py:287-293` |

### Khác biệt về bảo đảm so với outbox (dữ kiện)

| | Outbox + Debezium | Gửi thẳng trong transaction | Gửi thẳng trong `afterCommit` |
|---|---|---|---|
| DB rollback nhưng sự kiện vẫn đi? | Không (dòng outbox rollback cùng) | Có thể (sự kiện đã ở hàng đợi producer, DB rollback sau) | Không |
| DB commit nhưng sự kiện không đi? | Không, miễn Debezium còn chạy và binlog còn | Có thể (Kafka lỗi, chỉ log) | Có thể (Kafka lỗi, chỉ log) |
| Ví dụ trong dự án | order-events, payment-events | product-reviewed, user-created | inventory-events |

`inventory-events` chọn `afterCommit` để tránh phát "CONFIRMED" cho việc trừ kho đã rollback. Chi phí: nếu Kafka lỗi đúng lúc đó, sự kiện mất và chỉ có dòng log (`InventoryKafkaProducer.java:38-40`). `BE/CLAUDE.md:186` chỉ bắt buộc outbox cho "sự kiện cốt lõi"; `inventory-events` không nằm trong hai ví dụ được nêu.

Cấu hình producer: chỉ order-service đặt tường minh `acks=all`, `retries=3`, `max.in.flight=1`, `enable.idempotence=true` (`order-service/.../config/KafkaConfig.java:30-41`). Producer này dùng cho `cart-updated-events` và DLT của order. Các service khác (inventory, user, product, chat) chỉ khai báo serializer trong `application.yml` (vd `inventory-service/src/main/resources/application.yml:38-40`), giá trị còn lại là mặc định của thư viện.

---

## 5. Consumer chống trùng (idempotent consumer)

Kafka giao **ít nhất một lần** (at-least-once), nên consumer có thể nhận cùng một message nhiều lần (rebalance, lỗi trước khi ack, retry). Mỗi service tự chống trùng bằng cơ chế riêng. Không consumer nào đọc `eventId` trong payload để chống trùng.

| Service / topic | Cơ chế | file:dòng | Khi nhận trùng |
|---|---|---|---|
| order, `inventory-events` | Khóa dòng đơn `findByIdForUpdate` + máy trạng thái: cùng trạng thái thì bỏ qua; chuyển không hợp lệ thì bỏ qua | `OrderServiceImpl.java:910-925` | Ghi log, return. Ack bình thường |
| order, `payment-events` | `PaymentFailedEvent` kiểu cũ chỉ hủy khi đơn còn ở nhóm chưa thanh toán; `PaymentSuccess/COD` gọi `updateOrderStatus` (đã idempotent như trên) | `PaymentKafkaConsumer.java:61-69, 79-87` | Bỏ qua + ack |
| inventory, `order-events` | **Sổ cái giao dịch kho**: tìm `InventoryTransaction` theo `(orderId, loại)`. `DEDUCT` đã có thì bỏ qua, phát lại `CONFIRMED`. `RELEASE` đã có thì bỏ qua. Có bản ghi "bia mộ" `CANCEL_RECEIVED` cho trường hợp hủy đến trước tạo | `InventoryDeductService.java:45-62, 138-145, 151-173`; `InventoryTransactionRepository.java:19` | Không trừ/trả kho lần hai; với `OrderCreated` trùng thì **gửi lại** `InventoryDeductedEvent CONFIRMED` (`:52`) |
| inventory, thêm khóa Redis theo đơn | `lock:inventory-consumer:<orderId>`, thử tối đa 50 lần x 100 ms (5 giây), TTL 10 giây. Không giành được thì ném lỗi để retry | `InventoryKafkaConsumer.java:50-70` | Chỉ tuần tự hóa xử lý song song cùng đơn. Không chống trùng tuần tự (việc đó do sổ cái) |
| payment, `order-events` | `OrderCancelledEvent`: khóa ghi payment `findByOrderIdWithLock`, tính phần **còn lại** chưa hoàn (trừ hoàn đã xong và đang chờ), hết thì bỏ qua. `OrderDeliveredEvent`: chỉ COD đang `PENDING` mới thành `SUCCESS` | `PaymentServiceImpl.java:1236-1280`; `OrderKafkaConsumer.java:55-84` | Không tạo thêm refund; ghi log "Skipping duplicate" |
| notification, `order-events` / `payment-events` | `existsByOrderIdAndEventType(orderId, eventType)` kiểm **trước** khi gửi, bản ghi `Notification` lưu **sau** khi gửi (Mongo). Không có `@Index`/unique trong `notification-service/src/main` | `NotificationKafkaConsumer.java:32-38, 53-56, 120-123`; `NotificationRepository.java:14`; `NotificationServiceImpl.java:151-163, 203-206` | Bỏ qua + ack, không gửi email thứ hai |
| notification, `notification-events` | `existsByEventType("SupportChatOfflineEvent:<roomId>")`: dùng cột `eventType` làm khóa chống trùng, một email mỗi phòng | `NotificationKafkaConsumer.java:186-191`; `NotificationRepository.java:17` | Bỏ qua + ack |
| promotion, các trigger | `businessKey = campaignId:triggerType:eventUniqueId`. Kiểm bằng khóa Redis `campaign-trigger:lock:<businessKey>` (TTL 30 giây) rồi đếm process instance Camunda active **và** history cùng businessKey | `CampaignTriggerService.java:39-44, 111-153` | Bỏ qua, ghi log "Skipping duplicate execution" |
| promotion, cấp voucher / điểm / email trong BPMN | `idempotency_key = processInstanceId:activityId`, cột unique trong `IssuedVoucher`; bảng `ExecutedAction` cho điểm thưởng và email | `IssuedVoucher.java:16, 93-94`; `IssueVoucherFixedDelegate.java:44`; `VoucherIssuanceServiceImpl.java:152-160`; `IdempotencyGuardService.java:30-49` | Trả lại voucher đã cấp, không cấp mới |
| forecast (Python), `order-events` | Không có cơ chế chống trùng riêng: mỗi lần nhận `OrderConfirmedEvent` lại `INSERT` thêm dòng `PURCHASE` | `behavior_consumer.py:243-261, 288-290`; `contracts.py:69` | Thêm dòng trùng vào `user_events` |

Điểm hay bị hỏi: cùng một đơn, `OrderConfirmedEvent` (từ `order-events`) và `PaymentSuccessEvent` (từ `payment-events`) đều kích hoạt `Trigger_Event_OrderSuccess` với `eventUniqueId = orderId`. Cùng `businessKey` nên chỉ một lần chạy. Comment ở `CampaignTriggerService.java:39-43` mô tả đúng tình huống này.

---

## 6. Lỗi khi xử lý: retry, DLT, ack

### 6.1. Bảng cấu hình theo service

| Service | Error handler | Retry | Ack | Khi hết retry |
|---|---|---|---|---|
| order | `DefaultErrorHandler` + `DeadLetterPublishingRecoverer` (`KafkaConfig.java:60-75`) | `FixedBackOff(2000L, 2L)`: 1 lần chạy + 2 lần thử lại, cách nhau 2 giây (`:66`) | `MANUAL_IMMEDIATE` (`:86-87`); consumer gọi `ack.acknowledge()` khi xử lý xong | Gửi sang `<topic>.DLT` |
| inventory | `DefaultErrorHandler` + `DeadLetterPublishingRecoverer` (`KafkaConfig.java:27-50`) | `ExponentialBackOff`: bắt đầu 2 giây, nhân 2, trần 10 giây, `maxAttempts=3` (`:33-37`) | `MANUAL_IMMEDIATE` (`:59-60`) | Gửi sang `<topic>.DLT` |
| payment | Không có cấu hình riêng (không tìm thấy `DefaultErrorHandler` trong `payment-service`) | Mặc định của Spring Kafka (chưa chạy kiểm chứng) | `manual_immediate` qua yml (`application.yml:26-27`) | Không có DLT |
| notification | Không có cấu hình riêng | Không có: consumer tự bắt mọi lỗi | `manual_immediate` (`application.yml:12-13`) | **Ack cả khi lỗi** |
| promotion | `KafkaConfig` không đặt error handler (`KafkaConfig.java:38-47`) | Không có: consumer tự bắt mọi lỗi | `MANUAL_IMMEDIATE` (`:44-45`) | **Ack cả khi lỗi** |
| forecast (Python) | Tự viết vòng lặp | Không | Commit thủ công trong `finally`, **sau mỗi message kể cả khi lỗi** (`behavior_consumer.py:170-181`) | Message lỗi bị bỏ |

### 6.2. Lỗi nào retry, lỗi nào vào DLT ngay

- Order: `JsonProcessingException` và `IllegalArgumentException` không retry, vào DLT ngay (`KafkaConfig.java:70-72`). `InventoryKafkaConsumer` (order) cố tình ném `IllegalArgumentException` khi thiếu `orderId`/`status` (`:36-40`). Lỗi JSON thì ném `RuntimeException` bọc ngoài (`:30`, `PaymentKafkaConsumer.java:35`). Việc lỗi bọc có được phân loại là "không retry" theo chuỗi nguyên nhân hay không do Spring quyết định, chưa chạy kiểm chứng.
- Inventory: `JsonProcessingException`, `NullPointerException`, `IllegalArgumentException` không retry (`KafkaConfig.java:43-47`).
- Mọi exception khác trong order/inventory: retry theo backoff rồi vào DLT.

### 6.3. Ngoại lệ có chủ đích ở inventory

`InsufficientStockException` (hết hàng) **không** bị coi là lỗi hạ tầng. Consumer bắt lỗi, phát `InventoryDeductedEvent` với `status = FAILED`, rồi **ack** (`InventoryKafkaConsumer.java:99-118`). Đây là kết quả nghiệp vụ hợp lệ, không phải lỗi xử lý. Cách order phản ứng với `FAILED` xem [03 Rollback + saga](DAT_HANG_THANH_TOAN_03_ROLLBACK_SAGA.md). Các lỗi khác (DB, hệ thống) ném `RuntimeException` để retry (`:119-122`).

### 6.4. Service ack cả khi lỗi

- notification: cả ba listener có `catch (Exception) { ack.acknowledge(); }` kèm comment "tránh vòng lặp vô hạn với message độc" (`NotificationKafkaConsumer.java:100-104, 160-163, 206-209`).
- promotion: cả năm listener ack trong `catch` (`PromotionKafkaConsumer.java:45-48, 79-82, 110-113, 141-144, 199-202`). Comment ở `:197` ghi rõ "sự kiện không được phát bù về sau".
- payment (`OrderKafkaConsumer.java:37-41`): lỗi **parse JSON** thì ack rồi bỏ; lỗi **xử lý** thì ném `RuntimeException` (`:61, :83`).
- forecast: xem bảng trên.

### 6.5. DLT: có sinh, không ai xử lý

- Chỉ order và inventory gắn `DeadLetterPublishingRecoverer`. Đích là `<topic gốc>.DLT` (mặc định của Spring, comment ở `order KafkaConfig.java:62`, `inventory KafkaConfig.java:29`).
- Không tìm thấy trong repo (BE, AI, FE) consumer nào đọc topic `.DLT`, endpoint nào, hay công cụ nào replay DLT. Cách xem: mở Kafka UI (`:8090`) và đọc topic `.DLT` bằng tay.
- Không service nào khác có DLT.

---

## 7. Cấu trúc payload

### 7.1. Quy ước

`BE/CLAUDE.md:169-183` (mục 6.1): mỗi sự kiện có `eventId`, `eventType`, `timestamp`, và các trường nghiệp vụ nằm trong khối **`payload`** lồng bên trong.

### 7.2. Thực tế

| Sự kiện | Cấu trúc thực tế | Khớp quy ước? | file:dòng |
|---|---|---|---|
| `OrderCreatedEvent` | Phẳng: `eventId`, `eventType`, `timestamp`, `orderId`, `userId`, `email`, `items[]` | Có 3 trường metadata; **không có khối `payload` lồng** | `OrderCreatedEvent.java:20-26`; `OrderServiceImpl.java:1655-1663` |
| `OrderCancelledEvent` | Phẳng: metadata + `orderId`, `userId`, `email`, `items[]`, `reason`, `finalStatus` | Như trên | `OrderCancelledEvent.java:15-25`; `OrderServiceImpl.java:827-837` |
| `PaymentSuccessEvent` | Map phẳng: `eventId`, `eventType`, `timestamp`, `orderId`, `paymentId`, `userId`, `email`, `amount`, `message`, cộng thêm trường phụ như `failureType`, `retryable` ở sự kiện thất bại | Như trên | `PaymentServiceImpl.java:1352-1361`, `:1078-1079` |
| `InventoryDeductedEvent` | `eventType`, `orderId`, `status` (`CONFIRMED`/`FAILED`), `failReason`, `timestamp` | **Thiếu `eventId`**; không có khối `payload` | `InventoryDeductedEvent.java:14-18`; `InventoryDeductService.java:296-316` |
| `ChurnRiskDetectedEvent` (Python) | Phẳng: `eventId`, `eventType`, `timestamp`, `userId`, `segment`, `eventUniqueId` + các trường churn | Như trên | `risk_producer.py:49-57` |
| `UserBehaviorEvent` (Python) | `eventId`, `eventType`, **`publishedAt`** (không phải `timestamp`) + trường hành vi | Đặt tên thời gian khác quy ước | `behavior_producer.py:56-61` |
| `SupportChatOfflineEvent` | `eventId`, `eventType`, `timestamp`, **`payload` lồng** | **Khớp** quy ước | `ChatMessageServiceImpl.java:99-104` |

Kết luận dạng dữ kiện: chỉ `SupportChatOfflineEvent` có khối `payload` lồng như quy ước. Các sự kiện đơn/kho/thanh toán dùng dạng phẳng. Consumer cũng đọc dạng phẳng (vd `rootNode.get("orderId")` ở `PaymentKafkaConsumer.java:39`).

### 7.3. Giá trị thời gian

- Order, payment: `LocalDateTime.now().toString()` (giờ JVM, không có múi giờ) (`OrderServiceImpl.java:1658`, `PaymentServiceImpl.java:1355`).
- Cart, product-viewed: UTC tường minh (`CartEventProducer.java:46`, `ProductViewEventProducer.java:37`).
- Python: `datetime.now(timezone.utc).isoformat()` (`risk_producer.py:52`).
- Hệ quả đã được xử lý ở phía đọc: `behavior_consumer.py:235-239` không dùng `timestamp` trong payload của order mà dùng timestamp của message Kafka (do Debezium lấy từ `outbox_events.created_at`, ghi UTC).

### 7.4. Payload qua Debezium

`table.expand.json.payload: true` (`docker-compose.yml:149`) làm giá trị message trên Kafka chính là JSON của cột `payload`, không bọc thêm lớp. Tuy vậy mọi consumer đều có đoạn "nếu giá trị là chuỗi thì parse lần hai": `if (payload.isTextual()) readTree(payload.asText())` (vd `InventoryKafkaConsumer.java:36-38`, `PaymentKafkaConsumer.java:30-32`, `OrderKafkaConsumer.java:34-36`, `NotificationKafkaConsumer.java:45-47`, `PromotionKafkaConsumer.java:89-91`). Comment ở `behavior_consumer.py:233` ghi lý do: "payload từ outbox qua Debezium có thể bị mã hoá JSON 2 lần".

---

## 8. Câu hỏi hội đồng hay hỏi và trả lời

**1. Vì sao không gửi Kafka trực tiếp sau khi lưu đơn?**
Vì không có transaction chung giữa MariaDB và Kafka. Gửi thẳng sau commit thì DB đã commit mà Kafka lỗi, sự kiện mất (kho không biết đơn). Gửi trước commit thì DB rollback mà sự kiện đã đi. Với outbox, "ghi nghiệp vụ" và "ghi sự kiện" là hai dòng trong cùng một transaction MariaDB: cùng commit hoặc cùng rollback (`OrderServiceImpl.java:1636-1643`, `PaymentServiceImpl.java:1367-1380`). Việc đưa lên Kafka do Debezium làm sau.

**2. Debezium chết thì sao?**
Dòng outbox vẫn nằm trong bảng và binlog. Connector lưu vị trí đã đọc trong topic `connect-offsets` (`docker-compose.yml:84`), nên khi chạy lại sẽ đọc tiếp từ vị trí đó (theo cơ chế của Debezium, chưa chạy thử trong dự án). Trong lúc chết, đơn vẫn tạo được nhưng các service khác không nhận sự kiện (kho không trừ, không email). `debezium-connect` có `restart: always` (`:92`) và healthcheck (`:93-98`). Điều kiện để không mất: binlog chưa bị xóa trước khi connector đọc; compose không đặt thời hạn giữ binlog.

**3. Kafka giao trùng thì sao?**
Hệ thống thừa nhận at-least-once nên mỗi consumer tự chống trùng (bảng ở mục 5): máy trạng thái ở order, sổ cái `InventoryTransaction` ở inventory, phần "còn lại chưa hoàn" ở payment, `(orderId, eventType)` ở notification, `businessKey` + `idempotency_key` ở promotion.

**4. Thứ tự sự kiện có được đảm bảo không?**
Chỉ trong phạm vi một partition, tức cùng key: các sự kiện của một đơn trên `order-events` cùng key = mã đơn. Không đảm bảo giữa hai topic khác nhau: ví dụ `inventory-events` và `payment-events` của cùng đơn có thể đến order-service theo thứ tự bất kỳ. Cho nên order dùng máy trạng thái để bỏ qua sự kiện đến muộn (`OrderServiceImpl.java:919-925`) và inventory có bản ghi bia mộ cho trường hợp hủy đến trước tạo (`InventoryDeductService.java:56-62`).

**5. Có exactly-once không?**
Không. Có at-least-once ở tầng giao + idempotent consumer ở tầng xử lý, hiệu ứng nhìn từ ngoài gần với exactly-once cho từng thao tác có chống trùng. Producer của order bật `enable.idempotence=true` (`KafkaConfig.java:39`) chỉ loại trùng do producer retry trong một phiên, không phải chống trùng end-to-end.

**6. DLT dùng làm gì, ai xử lý?**
Order và inventory gửi message lỗi (sau retry, hoặc lỗi không retry được) sang `<topic>.DLT` để không chặn partition. Hiện **không có consumer hay công cụ replay** topic DLT trong repo; việc xem xét là thủ công qua Kafka UI. Nên trả lời thẳng: DLT mới dừng ở bước "giữ lại bằng chứng".

**7. Sao không dùng scheduler poll outbox rồi tự gửi Kafka?**
`BE/CLAUDE.md:188` ghi rõ Debezium "thay cho scheduler poll 5 giây". Lý do: gần real-time (đọc binlog thay vì quét bảng định kỳ), không tải thêm câu truy vấn lên bảng, không phải tự viết logic đánh dấu "đã gửi". Dấu vết cách làm cũ còn trong code: cột `published` và truy vấn `findByPublishedFalseOrderByCreatedAtAsc` (`payment OutboxEventRepository.java:15`), hiện không có chỗ gọi.

**8. Tại sao Debezium chỉ phát INSERT?**
Bảng outbox chỉ thêm dòng, không sửa; `skipped.operations: u,d,t` (`docker-compose.yml:139`) đảm bảo việc xóa dòng cũ lúc 2 giờ sáng (`OutboxCleanupScheduler.java:22`) không tạo sự kiện.

**9. Tạo đơn có thật sự "một transaction" với outbox không?**
Không hoàn toàn. Khi tạo đơn, đơn và order item lưu ở transaction 1 (`OrderServiceImpl.java:338-345`), dòng outbox `OrderCreatedEvent` lưu ở transaction 2 riêng (`:363-365`; nhánh có coupon ở `:332-334`). Nếu transaction 2 lỗi, code chạy đường bù trừ (hủy đơn, ghi `OrderCancelledEvent`, `:390-451`). Chi tiết bù trừ ở [03 Rollback + saga](DAT_HANG_THANH_TOAN_03_ROLLBACK_SAGA.md). Các thay đổi trạng thái về sau (`updateOrderStatus`, ship, deliver) thì ghi trạng thái và outbox trong **cùng** transaction.

**10. Nếu inventory trừ kho xong mà Kafka lỗi lúc gửi `CONFIRMED`?**
Kho đã trừ, DB đã commit, nhưng `inventory-events` mất (chỉ có log, `InventoryKafkaProducer.java:38-40`). Đơn không nhận được `CONFIRMED`. Nếu `OrderCreatedEvent` được giao lại, inventory phát lại `CONFIRMED` (`InventoryDeductService.java:49-54`), nhưng điều đó chỉ xảy ra khi có giao lại.

**11. Một event type lạ đến thì sao?**
Mỗi consumer lọc theo `eventType` và bỏ qua loại không quan tâm rồi ack (vd inventory `:83-85`, payment `OrderKafkaConsumer.java:55-85`, promotion `:60-63, 93-96`). Vì vậy thêm loại sự kiện mới vào cùng topic không làm consumer cũ lỗi.

**12. Vì sao dùng Debezium mà không dùng Kafka transaction?**
Kafka transaction chỉ bảo đảm nguyên tử *trong Kafka*. Nó không bao được ghi vào MariaDB. Vấn đề dual-write nằm ở ranh giới DB và broker, nên cần outbox.

---

## 9. Phụ lục: Hạn chế đã biết (ghi "không nói chủ động")

Chỉ dữ kiện kèm vị trí, không kèm hướng sửa.

1. **Chỉ order và inventory có retry + DLT.** Payment không có `DefaultErrorHandler` riêng (không tìm thấy trong `payment-service`). Notification, promotion không retry, ack cả khi lỗi (`NotificationKafkaConsumer.java:100-104`, `PromotionKafkaConsumer.java:45-48, 197-202`). Forecast commit sau mỗi message kể cả lỗi (`behavior_consumer.py:178-181`).
2. **Không có consumer hay công cụ xử lý DLT** trong repo.
3. **Notification coi bản ghi `FAILED` là đã xử lý.** `NotificationServiceImpl.java:163` lưu bản ghi trước khi gửi, `:203-206` ghi `SENT`/`FAILED`/`SKIPPED`; `existsByOrderIdAndEventType` chỉ kiểm tồn tại bản ghi, không kiểm trạng thái (`NotificationRepository.java:14`). Email gửi lỗi một lần thì giao lại cũng không gửi lại. Khóa chống trùng là `(orderId, eventType)`, nên `PaymentFailedEvent` thứ hai của cùng đơn không có email thứ hai (comment về hoàn một phần ở `:146-148`).
4. **Chống trùng notification không có unique index** và việc kiểm tra tách khỏi việc lưu (kiểm `:33`, lưu trong `sendNotification` `:163`).
5. **Kiểm trùng `DEDUCT` bằng `Optional`.** `findByOrderIdAndTransactionType` trả `Optional<InventoryTransaction>` (`InventoryTransactionRepository.java:19`), trong khi `deductInventory` ghi **một dòng `DEDUCT` cho mỗi sản phẩm** (`InventoryDeductService.java:114-125`). Với đơn nhiều món, khi `OrderCreatedEvent` bị giao lại thì truy vấn có nhiều hơn một dòng; theo hành vi của Spring Data thì ném lỗi chứ không trả `Optional`, và lỗi này không nằm trong danh sách không-retry nên đi qua retry rồi vào DLT. Suy luận từ code, chưa chạy thử.
6. **Lưu đơn và outbox ở hai transaction** khi tạo đơn (`OrderServiceImpl.java:338-365`).
7. **Gửi thẳng, chỉ log khi lỗi**: `inventory-events` (`InventoryKafkaProducer.java:38-40`), `user-created-events` (`UserEventProducer.java:39-41`), `product-reviewed-events` (`ProductEventProducer.java:40-42`), `cart-updated-events`, `product-viewed-events`, `notification-events`.
8. **`product-reviewed-events` và `user-created-events` gửi trong lúc transaction chưa commit** (`ReviewServiceImpl.java:119` nằm trong `@Transactional` `:50-52`; `UserServiceImpl.java:355` nằm trong `@Transactional` `:314-316`).
9. **`payment-events` dùng mã payment làm key**, không phải mã đơn (`PaymentServiceImpl.java:1368`).
10. **Payload không theo quy ước `BE/CLAUDE.md` mục 6.1** ở các sự kiện đơn/kho/thanh toán (mục 7). `InventoryDeductedEvent` thiếu `eventId` (`InventoryDeductedEvent.java:14-18`). `UserBehaviorEvent` dùng `publishedAt` (`behavior_producer.py:59`).
11. **Không consumer nào dùng `eventId`** để chống trùng.
12. **Forecast ghi trùng khi giao lại**: `INSERT INTO user_events` không có kiểm trùng (`behavior_consumer.py:46-57, 288-290`).
13. **Cột `published` (payment) và `status`/`retry_count`/`processed_at` (order) trong bảng outbox không được dùng** ngoài khai báo.
14. **Kafka 1 node, KRaft**, replication factor các topic nội bộ = 1 (`docker-compose.yml:52, 55-60`). Debezium Connect 1 node. Không thấy cấu hình số partition, retention, `auto.create.topics` trong compose hay code.
15. **Payload qua Debezium có thể thành chuỗi JSON lồng**: cả 5 consumer Java đều có nhánh `isTextual()` để bóc lớp (mục 7.4).
16. **`concurrency = 3`** ở order-service (`KafkaConfig.java:85`) chỉ phát huy khi topic có từ 3 partition; số partition chưa kiểm chứng.
17. **`snapshot.mode: schema_only`**: dòng outbox đã có trước khi connector được tạo lần đầu sẽ không được phát (`docker-compose.yml:138, 175`).
18. **Debezium kết nối bằng tài khoản root** của MariaDB (`docker-compose.yml:128`, `:165`). Giá trị mật khẩu không ghi trong tài liệu này.

---

## 10. Chưa kiểm chứng được (nói rõ khi bị hỏi)

- Số partition thực tế của từng topic và việc `<topic>.DLT` đã được tạo hay chưa: cần xem Kafka UI trên môi trường đang chạy.
- Hành vi mặc định của `DefaultErrorHandler` khi service không khai báo (payment, notification, promotion) và cách Spring phân loại exception bọc ngoài: dựa vào hiểu biết về Spring Kafka 3.x, chưa chạy thử.
- Hành vi Debezium sau khi chết và khởi động lại (đọc tiếp từ offset): theo tài liệu Debezium, chưa thử trong dự án.
- Kiểu của key trên Kafka sau EventRouter (chuỗi có dấu nháy hay không) khi dùng `JsonConverter`: không consumer nào đọc key nên không ảnh hưởng, chưa mở message thực tế.
- Việc ném lỗi của `Optional` khi có nhiều dòng `DEDUCT` (hạn chế số 5): suy luận từ Spring Data, chưa tái hiện bằng test.
