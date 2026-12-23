# Đặt hàng + thanh toán (03): Rollback trong hệ thống phân tán và Saga pattern

> Tài liệu giải thích sâu, viết cho chính tác giả module để ôn và trả lời phản biện.
> Kiểm code ngày 2026-12-21. Mọi `file:dòng` bên dưới đã được mở lại trong lần viết này.
>
> Bộ tài liệu:
> [01 Order](DAT_HANG_THANH_TOAN_01_ORDER.md) ·
> [02 Thanh toán](DAT_HANG_THANH_TOAN_02_THANH_TOAN.md) ·
> **03 Rollback + Saga (file này)** ·
> [04 Hệ thống sự kiện](DAT_HANG_THANH_TOAN_04_HE_THONG_SU_KIEN.md)
>
> Tài liệu liên quan: [Kịch bản thuyết trình](KICH_BAN_THUYET_TRINH_DAT_HANG_THANH_TOAN.md),
> [Kế hoạch demo](KE_HOACH_DEMO_DAT_HANG_THANH_TOAN.md) (bước D7, D8).

## Quy ước viết tắt đường dẫn

| Viết tắt | Thư mục gốc (từ gốc repo) |
|---|---|
| `OS` | `BE/order-service/src/main/java/com/ecommerce/orderservice` |
| `IS` | `BE/inventory-service/src/main/java/com/ecommerce/inventoryservice` |
| `PAY` | `BE/payment-service/src/main/java/com/ecommerce/paymentservice` |
| `PS` | `BE/promotion-service/src/main/java/com/ecommerce/promotionservice` |
| `US` | `BE/user-service/src/main/java/com/ecommerce/userservice` |
| `NS` | `BE/notification-service/src/main/java/com/ecommerce/notificationservice` |

Ví dụ: `OS/service/impl/OrderServiceImpl.java:398` được viết gọn là `OrderServiceImpl:398`.
Các file trùng tên giữa service được ghi kèm tên service (vd. `inventory InventoryKafkaConsumer`).

---

## 1. Nằm ở đâu trong bài toán, trả lời câu hỏi gì

Một đơn hàng chạm vào 5 nơi lưu dữ liệu khác nhau: DB của order, DB của inventory (cùng Redis đếm tồn),
DB của payment (cộng với cổng VNPay), DB của promotion (voucher), DB của user (điểm thưởng). Mỗi service có
database riêng, không có khóa ngoại vật lý giữa chúng. Câu hỏi của tài liệu này: **khi một bước ở giữa thất bại,
những bước đã làm ở service khác được hoàn tác như thế nào, và làm sao chắc rằng không mất tiền, không mất hàng,
không mất voucher/điểm của khách.**

Bốn khái niệm cần nắm, mỗi khái niệm neo vào ví dụ thật:

- **Transaction cục bộ**: một transaction ACID trong một DB. Ví dụ: lưu `orders` + `order_items`
  trong `transactionTemplate.execute` (`OrderServiceImpl:288-295`). Lỗi thì DB tự rollback.
- **Giao dịch xuyên service**: chuỗi nhiều transaction cục bộ ở nhiều service (order lưu đơn, inventory trừ kho,
  payment ghi thanh toán). Không có "ROLLBACK" nào bao trùm được cả chuỗi.
- **Saga**: thay một transaction lớn bằng chuỗi transaction cục bộ; mỗi bước đã commit có một **bước bù**
  (compensating transaction) để đảo tác dụng nghiệp vụ nếu bước sau thất bại. Ví dụ: kho đã trừ thì bù bằng
  giao dịch `RELEASE`; voucher đã giữ thì bù bằng `restore`; tiền đã thu thì bù bằng refund.
  Bước bù không xóa bản ghi cũ; nó thêm một bản ghi mới có tác dụng ngược lại (sổ kho vẫn còn cả `DEDUCT` lẫn `RELEASE`).
- **Choreography và orchestration**: choreography là các service tự phản ứng với sự kiện của nhau, không có
  bộ điều phối trung tâm; orchestration là một service điều phối gọi từng bước và quyết định bù.
  Hệ thống này dùng **choreography**: order phát `OrderCreatedEvent` / `OrderCancelledEvent` lên topic `order-events`,
  inventory và payment tự nghe và tự làm phần của mình; order nghe lại `inventory-events` và `payment-events`.
  Không có class nào "chỉ huy" cả chuỗi. Riêng các bước gọi đồng bộ sang promotion và user (voucher, điểm)
  do chính order-service gọi bằng REST và tự giữ bảng `compensation_tasks` để thử lại.

Hai điểm sẽ lặp lại xuyên suốt: (1) **order-service là service duy nhất quyết định "hủy"**, các service khác chỉ
phản ứng; (2) **mọi nhánh hủy đều quy về cùng một sự kiện `OrderCancelledEvent`** (mục 4).

---

## 2. Vì sao không rollback như một DB, vì sao không dùng 2PC/XA

**Không rollback chung được** vì mỗi service commit vào DB riêng của mình, tại thời điểm riêng. Khi order commit
xong đơn `PENDING`, inventory còn chưa nhận được sự kiện. Khi inventory commit trừ kho, order đã commit từ trước
và không còn "đang mở" để rollback cùng. Có những tác động ra ngoài hệ thống không thể rollback bằng SQL
(tiền đã thu qua VNPay, email đã gửi). Chỉ có thể làm thêm một hành động ngược lại (hoàn tiền, trả kho).

**Không dùng 2PC/XA** vì các lý do sau (dữ kiện của hệ thống này):

- Cổng VNPay là dịch vụ ngoài, gọi qua HTTP và IPN. Nó không là resource manager XA nên không thể tham gia
  prepare/commit. Một giao dịch "đặt hàng + thanh toán" không thể bọc trong 2PC.
- Redis (đếm tồn nhanh lúc checkout) và Kafka cũng không nằm trong cùng giao thức XA với các DB.
- 2PC giữ khóa suốt vòng prepare/commit và cần bộ điều phối sống; một service sập làm treo các transaction đang mở.
  Hệ thống chọn mô hình ngược lại: commit nhanh từng bước, chấp nhận trạng thái trung gian
  (đơn `PENDING`, kho chưa xác nhận), rồi bù nếu sai.
- Cái giá đã chấp nhận: **nhất quán cuối cùng (eventual consistency)**. Có khoảng thời gian ngắn mà các service
  nhìn khác nhau (ví dụ đơn COD đã `CONFIRMED` nhưng kho chưa trừ). Các mục sau mô tả hệ thống đảm bảo hội tụ
  về trạng thái đúng như thế nào.

---

## 3. Saga đường đi đúng

Dữ kiện cần nhớ trước khi đọc sơ đồ:

- Checkout lưu đơn `PENDING` rồi lưu `OrderCreatedEvent` vào outbox
  ([OrderServiceImpl:338-365](../../BE/order-service/src/main/java/com/ecommerce/orderservice/service/impl/OrderServiceImpl.java),
  hàm tạo sự kiện ở `:1645-1665`).
- **Payment không chờ kho.** `initiatePayment` chỉ gọi order-service lấy tóm tắt đơn và chấp nhận đơn ở `PENDING`
  hoặc `AWAITING_PAYMENT` ([PaymentServiceImpl:145-161](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java)).
  Frontend gọi `initiatePayment` ngay sau checkout. Hai nhánh (kho và thanh toán) chạy song song.
- Máy trạng thái cho phép `PENDING → CONFIRMED` trực tiếp ([OrderStatusMachine:38](../../BE/order-service/src/main/java/com/ecommerce/orderservice/support/OrderStatusMachine.java)).
  Vì vậy **đơn COD có thể sang `CONFIRMED` trước khi kho xác nhận**. Khi `InventoryDeductedEvent CONFIRMED` đến muộn,
  order thử chuyển sang `AWAITING_PAYMENT`; `CONFIRMED → AWAITING_PAYMENT` không hợp lệ nên bị bỏ qua, không làm lùi trạng thái
  ([OrderServiceImpl:919-925](../../BE/order-service/src/main/java/com/ecommerce/orderservice/service/impl/OrderServiceImpl.java),
  consumer ở [order InventoryKafkaConsumer:47-48](../../BE/order-service/src/main/java/com/ecommerce/orderservice/event/consumer/InventoryKafkaConsumer.java)).

```mermaid
sequenceDiagram
    autonumber
    participant FE as Frontend
    participant O as order-service
    participant K as Kafka (order-events, inventory-events, payment-events)
    participant I as inventory-service
    participant P as payment-service
    participant V as VNPay

    FE->>O: POST checkout
    Note over O: Redis DECR tồn → lưu đơn PENDING (transaction 1)<br/>voucher: RESERVED, điểm: trừ → outbox OrderCreatedEvent (transaction 2)
    O-->>FE: đơn PENDING
    O->>K: OrderCreatedEvent (order-events)
    par Nhánh kho
        K->>I: OrderCreatedEvent
        Note over I: trừ kho (DEDUCT) trong 1 transaction
        I->>K: InventoryDeductedEvent status=CONFIRMED (inventory-events)
        K->>O: InventoryDeductedEvent CONFIRMED
        Note over O: PENDING → AWAITING_PAYMENT<br/>(bỏ qua nếu đơn đã CONFIRMED)
    and Nhánh thanh toán
        FE->>P: initiatePayment (không chờ kho)
        P->>O: lấy tóm tắt đơn (status, finalAmount)
        alt COD
            P->>K: PaymentCODConfirmedEvent (payment-events)
        else VNPay
            P-->>FE: redirect URL
            FE->>V: khách thanh toán
            V->>P: IPN thành công
            P->>K: PaymentSuccessEvent (payment-events)
        end
        K->>O: PaymentCODConfirmedEvent / PaymentSuccessEvent
        Note over O: updateOrderStatus(CONFIRMED)<br/>sau commit: redeem voucher; outbox OrderConfirmedEvent
    end
    O->>K: OrderConfirmedEvent (order-events)
```

Hai đầu mối phía order: `PaymentKafkaConsumer` nhận `PaymentSuccessEvent` / `PaymentCODConfirmedEvent` và gọi
`updateOrderStatus(orderId, "CONFIRMED")` ([PaymentKafkaConsumer:79-82](../../BE/order-service/src/main/java/com/ecommerce/orderservice/event/consumer/PaymentKafkaConsumer.java));
voucher chuyển `RESERVED → USED` khi đơn `CONFIRMED` hoặc khi giao vận
([OrderServiceImpl:937-939](../../BE/order-service/src/main/java/com/ecommerce/orderservice/service/impl/OrderServiceImpl.java), `:1037-1039`).

---

## 4. Một luồng hủy dùng chung: `OrderCancelledEvent`

Mọi nhánh hủy đều ghi `OrderCancelledEvent` vào outbox **trong cùng transaction với việc đổi trạng thái** thành `CANCELLED`
(hoặc `RETURNED`). Ai nghe sự kiện này:

| Service | Việc làm khi nhận `OrderCancelledEvent` | File:dòng |
|---|---|---|
| inventory | trả kho (`RELEASE`) hoặc ghi tombstone + hoàn Redis | [InventoryDeductService:134-214](../../BE/inventory-service/src/main/java/com/ecommerce/inventoryservice/service/InventoryDeductService.java) |
| payment | `initiateAutoRefund` | [payment OrderKafkaConsumer:55-58](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/event/consumer/OrderKafkaConsumer.java) |
| notification | gửi email hủy (1 email cho mỗi cặp `orderId, eventType`) | [NotificationKafkaConsumer:68-77](../../BE/notification-service/src/main/java/com/ecommerce/notificationservice/event/consumer/NotificationKafkaConsumer.java), chống trùng `:32-38`, `:53-56` |

Hàm tạo sự kiện là `saveOrderCancelledEvent` ([OrderServiceImpl:817-840](../../BE/order-service/src/main/java/com/ecommerce/orderservice/service/impl/OrderServiceImpl.java)):
lấy các món từ `order_items`, gắn `reason` = `cancelReason` và `finalStatus` = trạng thái đơn, rồi `saveOutboxEvent`.

### 6 nơi gọi `saveOrderCancelledEvent`

| # | Dòng gọi | Hàm | Kịch bản | Ai kích hoạt |
|---|---|---|---|---|
| 1 | `:730` | `cancelBeforeShipping` | khách hủy, admin hủy đơn chưa giao, hủy do `PaymentFailedEvent` kiểu cũ | khách / admin / sự kiện payment cũ (`cancelOrder` 3 tham số `:627-631`) |
| 2 | `:799` | `confirmReturnReceived` | hàng hoàn về kho (`RETURNING → RETURNED`) | admin xác nhận nhận hàng hoàn |
| 3 | `:897` | `expireOrder` | quá 30 phút chưa thanh toán (`PAYMENT_TIMEOUT`) | `OrderExpiryScheduler` |
| 4 | `:946` | `updateOrderStatus` (target `CANCELLED`) | kho báo `FAILED` (không đủ tồn) | `order InventoryKafkaConsumer:49-50` |
| 5 | `:1088` | `handleShippingWebhook` | hãng vận chuyển hủy khi đơn chưa `SHIPPED` | webhook vận chuyển |
| 6 | `:1176` | `updateDeliveryStatusByAdmin` | admin chuyển trạng thái sang `CANCELLED` | admin |

Nơi thứ 7 **không** đi qua hàm dùng chung: nhánh bù lỗi checkout tự dựng `OrderCancelledEvent` ngay trong khối `catch`
([OrderServiceImpl:414-433](../../BE/order-service/src/main/java/com/ecommerce/orderservice/service/impl/OrderServiceImpl.java)),
vì lúc đó có thể chưa đọc được `order_items` nhất quán, nên dùng danh sách món đã trừ Redis (`successfullyDecrementedItems`).
Sự kiện này không có `reason` và `finalStatus`.

Ba việc bù ngoài Kafka (voucher, điểm) được gọi **sau commit** ở từng nhánh:
`returnVoucherForOrder` + `refundPointsForOrder`
(nhánh 1: `:743-744`; nhánh 3: `:892-893`; nhánh 4: `:941-943`; nhánh 5: `:1085-1086`; nhánh 6: `:1173-1174`;
nhánh 2 chỉ hoàn điểm: `:805`). Chi tiết lỗi của hai bước này ở kịch bản f.

---

## 5. Các kịch bản lỗi và chuỗi bù trừ

Mỗi bảng là dòng thời gian: bước nào xảy ra, ở service nào, hành động bù là gì.

### 5a. Thiếu hàng ngay ở checkout (Redis trả `-2`)

Chưa có đơn, chưa có sự kiện, nên chỉ cần cộng trả phần Redis đã trừ.

| Bước | Service | Hành động / bù | file:dòng |
|---|---|---|---|
| 1 | order | Với từng món: Lua script `DECRBY` nguyên tử. Món 1 và 2 trừ được, `successfullyDecrementedItems` ghi nhớ | `OrderServiceImpl:208-231` |
| 2 | order | Món 3 trả `-2` (không đủ) → ném `InsufficientStockException` | `OrderServiceImpl:224-228` |
| 3 | order | `catch`: `transaction1Committed == false` nên không có đơn để hủy | `OrderServiceImpl:390-397` |
| 4 | order | **Bù**: với từng món đã trừ, chạy Lua script cộng trả (`stockIncrementScript`); key bị evict (`-1`) chỉ ghi log vì lần checkout sau sẽ nạp lại từ DB | `OrderServiceImpl:458-480` |
| 5 | order | Xóa khóa idempotency của request, ném lỗi cho khách | `OrderServiceImpl:482-487` |

Cùng cơ chế áp dụng khi lỗi xảy ra ở các bước trước khi commit transaction 1 (ví dụ lưu đơn lỗi, lỗi Redis ở món sau).
Lưu ý: nhánh này chỉ chạy khi `transaction1Committed == false` (`:458`). Nếu đã lưu đơn rồi thì **không** cộng Redis tại chỗ
mà để sự kiện hủy làm (xem 5b), tránh cộng hai lần (comment ở `:453-457`).

### 5b. Lỗi sau khi đã lưu đơn (transaction 1 đã commit)

Ví dụ: voucher không áp được, trừ điểm lỗi, hoặc lưu outbox `OrderCreatedEvent` (transaction 2) lỗi.

| Bước | Service | Hành động / bù | file:dòng |
|---|---|---|---|
| 1 | order | Transaction 1 commit: đơn `PENDING` + `order_items`; `transaction1Committed = true` | `OrderServiceImpl:288-296` (có voucher), `:338-346` (không voucher) |
| 2 | order → promotion | `applyCouponToOrder` lỗi → đơn được đặt `CANCELLED` ngay trong 1 transaction riêng rồi ném `InvalidCouponException` | `OrderServiceImpl:300-317` |
| 2' | order → user | `applyPointsToOrder` lỗi → `markOrderCancelledAndReleaseVoucher` (đặt `CANCELLED` + nhả voucher) rồi ném lỗi | `OrderServiceImpl:320-328`, `:349-357`, `:1339-1345` |
| 2'' | order | Lưu outbox `OrderCreatedEvent` lỗi → ngoại lệ nổi lên khối `catch` | `OrderServiceImpl:331-334`, `:363-365` |
| 3 | order | `catch` thấy `transaction1Committed && savedOrder != null` → mở transaction bù | `OrderServiceImpl:397-401` |
| 4 | order | Đặt `CANCELLED` nếu chưa; ghi outbox `OrderCancelledEvent` (kèm danh sách món đã trừ Redis) cùng transaction. Ghi outbox lỗi thì ném lỗi làm **rollback cả transaction bù** | `OrderServiceImpl:402-445` |
| 5 | order → promotion, user | Sau commit: `returnVoucherForOrder`, `refundPointsForOrder` (lỗi thì vào `compensation_tasks`, mục 5f) | `OrderServiceImpl:446-447` |
| 6 | inventory | Nhận `OrderCancelledEvent`; chưa có `DEDUCT` nên ghi tombstone `CANCEL_RECEIVED` và cộng trả Redis sau commit | `InventoryDeductService:151-196` |
| 7 | payment | Nhận cùng sự kiện: chưa có payment nên "Skipping refund" | `PaymentServiceImpl:1277-1279` |
| 8 | order | Khách nhận lỗi; khóa idempotency được xóa | `OrderServiceImpl:482-487` |

**Nếu chính bước bù (bước 4) cũng lỗi**: khối `catch` ngoài chỉ ghi log (`:448-450`). Khi đó đơn vẫn ở trạng thái
chưa-hủy (`PENDING`) thì `OrderExpiryScheduler` (mỗi 5 phút, lọc `PENDING`/`AWAITING_PAYMENT` tạo trước 30 phút) sẽ gọi `expireOrder`
và chạy lại luồng hủy đầy đủ (kịch bản 5d), bao gồm `OrderCancelledEvent` với danh sách món lấy từ DB
([OrderExpiryScheduler:23, 30-50](../../BE/order-service/src/main/java/com/ecommerce/orderservice/scheduler/OrderExpiryScheduler.java)).
Comment ở `OrderServiceImpl:411-412` ghi đúng ý này. Trường hợp ngoại lệ (đơn đã bị đặt `CANCELLED` ở bước 2/2' rồi bước 4 vẫn lỗi)
được ghi ở Phụ lục.

### 5c. Kho báo `FAILED` (không đủ tồn), kể cả khi đơn đã thanh toán

Đây là kịch bản "thanh toán xong kho mới báo thiếu". Nó xảy ra được vì payment không chờ kho (mục 3).
Ở đây đã `CONFIRMED` (COD hoặc VNPay thành công) vẫn hủy được vì `CONFIRMED → CANCELLED` hợp lệ
([OrderStatusMachine:40](../../BE/order-service/src/main/java/com/ecommerce/orderservice/support/OrderStatusMachine.java)).

| Bước | Service | Hành động / bù | file:dòng |
|---|---|---|---|
| 1 | inventory | `processOrderCreated`: thiếu tồn → `InsufficientStockException`, **toàn bộ transaction rollback** (không trừ dở dang món nào) | `InventoryDeductService:41-74`, `:104-106` |
| 2 | inventory | Consumer bắt đúng loại lỗi này, phát `InventoryDeductedEvent status=FAILED` rồi ack (không retry) | `inventory InventoryKafkaConsumer:99-118` |
| 3 | order | `updateOrderStatus(orderId, "CANCELLED")`; máy trạng thái cho phép từ `PENDING`, `AWAITING_PAYMENT`, `CONFIRMED` | `order InventoryKafkaConsumer:49-50`, `OrderServiceImpl:921-925` |
| 4 | order | Ghi thông tin hủy: mã `SYSTEM`, lý do "Không đủ tồn kho", bởi `SYSTEM` | `OrderServiceImpl:929-931` |
| 5 | order | Sau commit: `returnVoucherForOrder` (nhả `RESERVED` hoặc khôi phục `USED` nếu là COD đã `CONFIRMED`) và `refundPointsForOrder` | `OrderServiceImpl:941-943`, `:1351-1354` |
| 6 | order | Cùng transaction đổi trạng thái: ghi outbox `OrderCancelledEvent` (nhánh 4 ở mục 4). Ghi lỗi thì ném lỗi, rollback cả đổi trạng thái | `OrderServiceImpl:945-951` |
| 7 | payment | `initiateAutoRefund`: nếu payment `SUCCESS` → tạo `Refund PENDING` cho phần còn lại, payment sang `REFUND_PENDING`. Job mỗi phút gọi VNPay hoàn tiền. Nếu payment còn `PENDING` (COD hoặc VNPay chưa trả) → đánh `FAILED`, mã `ORDER_CANCELLED` | `PaymentServiceImpl:1241-1272`, `PaymentScheduler:44-45` |
| 8 | inventory | Nhận `OrderCancelledEvent`: không có `DEDUCT` → tombstone `CANCEL_RECEIVED` + hoàn Redis sau commit (Redis đã bị trừ lúc checkout) | `InventoryDeductService:151-196` |
| 9 | notification | Gửi email hủy | `NotificationKafkaConsumer:68-77` |

Nếu **VNPay thanh toán thành công sau khi đơn đã hủy**: payment đã bị đánh `FAILED` ở bước 7 (nhánh `PENDING`), IPN thành công đến sau
đi vào nhánh "late payment": chuyển `REFUND_PENDING` và tạo `Refund PENDING` ([PaymentServiceImpl:556-575](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java)).
Hai thứ tự đến (hủy trước hay tiền về trước) đều dẫn tới hoàn tiền. Cơ chế VNPay/hoàn tiền chi tiết xem
[02 Thanh toán](DAT_HANG_THANH_TOAN_02_THANH_TOAN.md).

### 5d. Quá 30 phút không thanh toán (`PAYMENT_TIMEOUT`)

Thất bại một lượt VNPay **không hủy đơn**: `PaymentFailedEvent` có `failureType` `GATEWAY_DECLINED` hoặc `ATTEMPT_EXPIRED`
chỉ được ghi log, đơn giữ hàng để khách trả lại hoặc đổi COD
([PaymentKafkaConsumer:53-60](../../BE/order-service/src/main/java/com/ecommerce/orderservice/event/consumer/PaymentKafkaConsumer.java)).
Việc hủy thuộc về job hết hạn.

| Bước | Service | Hành động / bù | file:dòng |
|---|---|---|---|
| 1 | order | Job mỗi 5 phút, khóa Redis 4 phút để chỉ 1 instance chạy; tìm đơn `PENDING`/`AWAITING_PAYMENT` tạo trước 30 phút | `OrderExpiryScheduler:23, 30-44` |
| 2 | order | `expireOrder`: khóa dòng đơn (`FOR UPDATE`); nếu không còn ở trạng thái chưa thanh toán thì bỏ qua | `OrderServiceImpl:874-885` |
| 3 | order | Đặt `CANCELLED`, mã `PAYMENT_TIMEOUT`, bởi `SYSTEM` | `OrderServiceImpl:887-889` |
| 4 | order | Đăng ký sau commit: `releaseVoucherForOrder` (voucher mới `RESERVED`, chưa `USED`) và `refundPointsForOrder` | `OrderServiceImpl:891-893` |
| 5 | order | Ghi outbox `OrderCancelledEvent` cùng transaction (lỗi thì rollback, job thử lại ở lượt sau) | `OrderServiceImpl:896-902` |
| 6 | inventory | `RELEASE` theo từng `DEDUCT`, hoàn Redis sau commit | `InventoryDeductService:199-260` |
| 7 | payment | `initiateAutoRefund`: payment `PENDING` → `FAILED` (`ORDER_CANCELLED`) | `PaymentServiceImpl:1268-1272` |

Một job phía payment cũng chạy mỗi 5 phút để hết hạn từng lượt VNPay (`ATTEMPT_EXPIRED`), nhưng như trên nó không hủy đơn
([PaymentScheduler:25-26](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/scheduler/PaymentScheduler.java), `PaymentServiceImpl:1071-1079`).

### 5e. Hủy trước khi giao, hoàn hàng, webhook vận chuyển, admin

**Khách hoặc admin hủy đơn chưa giao.** `cancelBeforeShipping` làm hai pha rõ ràng:

| Bước | Service | Hành động / bù | file:dòng |
|---|---|---|---|
| 1 | order | Pha 1 (transaction ngắn): khóa dòng đơn `FOR UPDATE`; chỉ cho hủy khi ở `PENDING`, `AWAITING_PAYMENT`, `CONFIRMED` (`SHIPPED` bị từ chối kèm gợi ý liên hệ CSKH) | `OrderServiceImpl:709-722`, `OrderStatusMachine:48` |
| 2 | order | Đặt `CANCELLED`, ghi thông tin hủy và outbox `OrderCancelledEvent` trong **cùng transaction** | `OrderServiceImpl:724-735` |
| 3 | order | Pha 2 (sau commit, ngoài transaction): `returnVoucherForOrder`, `refundPointsForOrder` | `OrderServiceImpl:739-745` |
| 4 | inventory, payment, notification | như mục 4 | |

Admin hủy đơn đang `SHIPPED` hoặc hãng vận chuyển báo hủy khi đơn đã `SHIPPED` **không hủy ngay**
mà chuyển `RETURNING` ([OrderServiceImpl:683-688](../../BE/order-service/src/main/java/com/ecommerce/orderservice/service/impl/OrderServiceImpl.java),
`:1056-1061`, `:1150-1153`):

| Bước | Service | Hành động / bù | file:dòng |
|---|---|---|---|
| 1 | order | `startReturn`: `SHIPPED → RETURNING`, ghi outbox `OrderReturningEvent`. **Không** phát `OrderCancelledEvent`, nên chưa cộng kho; voucher đã dùng không trả | `OrderServiceImpl:752-778` |
| 2 | order | Khi hàng về kho, admin xác nhận: `RETURNING → RETURNED`, ghi outbox `OrderCancelledEvent` (nhánh 2 ở mục 4) | `OrderServiceImpl:780-803` |
| 3 | order | Sau commit: hoàn điểm | `OrderServiceImpl:804-806` |
| 4 | inventory | `RELEASE` theo `DEDUCT` (hàng thật đã về kho) | `InventoryDeductService:199-211` |
| 5 | payment | `initiateAutoRefund`: hoàn phần còn lại nếu đã trả (kể cả đã hoàn một phần lúc đang giao) | `PaymentServiceImpl:1243-1253` |

Hãng vận chuyển báo hủy khi đơn chưa `SHIPPED` và admin chuyển `CANCELLED` đi vào nhánh hủy thường kèm
trả voucher và hoàn điểm (`:1078-1092` và `:1165-1180`).

### 5f. Service khác đang sập khi bù: `compensation_tasks`

Hai việc bù đi qua REST (không qua Kafka) và có thể thất bại vì service đích đang sập: trả voucher (promotion) và hoàn điểm (user).
Hủy đơn **không bị chặn** bởi lỗi này: trạng thái `CANCELLED` và `OrderCancelledEvent` đã commit trước.

| Bước | Service | Hành động / bù | file:dòng |
|---|---|---|---|
| 1 | order → promotion | `releaseVoucherForOrder` gọi REST; lỗi → `scheduleCompensationRetry(RELEASE_VOUCHER)` | `OrderServiceImpl:1371-1384` |
| 2 | order → promotion | `restoreVoucherForOrder`; phản hồi không `SUCCESS` cũng coi là lỗi → `RESTORE_VOUCHER` | `OrderServiceImpl:1356-1369` |
| 3 | order → user | `refundPointsForOrder`: luôn gọi theo `orderId` (không dựa vào `pointsRedeemed`); lỗi hoặc không lấy được profile → `REFUND_POINTS` | `OrderServiceImpl:1309-1337` |
| 4 | order | `scheduleCompensationRetry`: ghi dòng `compensation_tasks` (`PENDING`, `attempts = 0`, `last_error`), bỏ qua nếu đã có dòng `PENDING` cùng `orderId` + loại | `OrderServiceImpl:1386-1407` |
| 5 | order | Job mỗi 5 phút (khóa Redis 4 phút) lấy mọi task `PENDING` và gọi `retryCompensationTask` | `CompensationRetryScheduler:31-54` |
| 6a | order | Thành công → `COMPLETED` | `OrderServiceImpl:1445` |
| 6b | order | Lỗi → `attempts + 1`; chưa đủ 10 → vẫn `PENDING`; đủ 10 (`COMPENSATION_MAX_ATTEMPTS`) → `FAILED_PERMANENT`, log "Manual intervention required" | `OrderServiceImpl:1307`, `:1448-1461` |

Hệ quả cần nhớ cho demo D8 ([Kế hoạch demo](KE_HOACH_DEMO_DAT_HANG_THANH_TOAN.md)): `docker stop promotion-service` → hủy đơn vẫn thành công →
`compensation_tasks` có dòng `PENDING` → bật lại service, tối đa 5 phút sau dòng chuyển `COMPLETED`. Tối đa 10 lần thử lại cách nhau 5 phút
(khoảng 50 phút) trước khi `FAILED_PERMANENT`. Task đầu tiên có `attempts = 0`: lần lỗi ban đầu không tính vào 10 lần.

Chỉ có 3 loại task: `RELEASE_VOUCHER`, `RESTORE_VOUCHER`, `REFUND_POINTS` ([OrderServiceImpl:1301-1303](../../BE/order-service/src/main/java/com/ecommerce/orderservice/service/impl/OrderServiceImpl.java)).
Việc bù ở inventory và payment không dùng bảng này: chúng đi qua `OrderCancelledEvent`, và việc thử lại do Kafka
(retry rồi dead-letter topic `.DLT`) đảm nhiệm; chi tiết ở [04 Hệ thống sự kiện](DAT_HANG_THANH_TOAN_04_HE_THONG_SU_KIEN.md).

---

## 6. Bước bù phải idempotent

Bước bù có thể bị chạy nhiều lần: Kafka giao lại, job thử lại, hai nhánh hủy cùng lúc (webhook và admin). Nếu bù không idempotent
thì "bù hai lần" là một lỗi mới (cộng kho hai lần, hoàn tiền hai lần). Từng cơ chế:

| Bước bù | Cơ chế chống chạy lặp | file:dòng |
|---|---|---|
| Đổi trạng thái đơn | Khóa dòng `FOR UPDATE`; cùng trạng thái thì bỏ qua; chuyển sai (không có trong bảng chuyển) thì cảnh báo và bỏ qua thay vì ném lỗi | `OrderServiceImpl:910-925`, `:878-885`; bảng chuyển `OrderStatusMachine:37-45` |
| Kho: trả hàng | Đã có giao dịch `RELEASE` của đơn thì bỏ qua. Mỗi `RELEASE` đi kèm cộng DB bằng `FOR UPDATE` trong cùng transaction với ghi sổ | `InventoryDeductService:138-145`, `:216-243` |
| Kho: hủy trước khi trừ | Tombstone `CANCEL_RECEIVED`: ghi nhận "đơn này đã hủy". Nếu `OrderCreatedEvent` đến sau thì **không trừ** nữa | `InventoryDeductService:56-62`, `:151-173` |
| Kho: hoàn Redis | Chỉ chạy **sau commit** của DB; nếu transaction ghi tombstone/RELEASE rollback thì Kafka giao lại và Redis chưa bị cộng, nên không cộng hai lần | `InventoryDeductService:175-195`, `:245-256` |
| Kho: nhận sự kiện trùng đồng thời | Khóa Redis `lock:inventory-consumer:{orderId}` (chờ tối đa 5 giây); chỉ instance giành được khóa mới xóa khóa | `inventory InventoryKafkaConsumer:50-70`, `:123-130` |
| Kho: kiểm trùng khi tạo | Đã có `DEDUCT` của đơn thì không trừ lại, chỉ phát lại `CONFIRMED` | `InventoryDeductService:45-54` |
| Voucher: nhả | Chỉ đổi khi voucher đang `RESERVED`; còn lại không làm gì | `PS/service/impl/VoucherRedemptionServiceImpl.java:68-81` |
| Voucher: khôi phục | Chỉ khi `RESERVED` hoặc `USED` → `UNUSED`; voucher quá hạn chuyển `EXPIRED`; không tìm thấy trả `NOT_FOUND`; gọi lại là không đổi gì thêm | `VoucherRedemptionServiceImpl:85-111` |
| Điểm: hoàn | Hoàn theo `orderId`: không có giao dịch đổi điểm thì không hoàn; đã có giao dịch `REFUND` của đơn thì trả "đã hoàn" | `US/service/impl/LoyaltyPointServiceImpl.java:207-228` |
| Điểm: trừ lúc checkout | Gọi lại cùng `orderId` trả đúng kết quả cũ (idempotent) | `LoyaltyPointServiceImpl:156-168` |
| Hoàn tiền | Khóa ghi `payment`; tính phần còn lại = số tiền − (các refund đã `SUCCESS` + đang `PENDING`); còn lại ≤ 0 thì bỏ qua | `PaymentServiceImpl:1238-1254` |
| Xử lý refund chờ | Khóa dòng refund, kiểm lại `PENDING` mới xử lý (chống 2 instance cùng làm) | `PaymentServiceImpl:1312-1325` |
| Email hủy | Kiểm `(orderId, eventType)` đã xử lý | `NotificationKafkaConsumer:32-38`, `:53-56` |
| Task bù | Không tạo trùng task `PENDING` cùng loại; task đã `COMPLETED` không bị lấy lại | `OrderServiceImpl:1389-1393`, `:1411-1414` |

Một ý đáng nói với hội đồng: tính idempotent ở đây dựa vào **chính dữ liệu nghiệp vụ** (sổ kho, trạng thái voucher, giao dịch điểm,
bảng refund) chứ không dựa vào một bảng "đã xử lý message" chung. Nhờ vậy bước bù cũng an toàn khi được gọi từ một con đường khác
ngoài Kafka (job thử lại gọi REST).

---

## 7. Câu hỏi hội đồng hay hỏi và cách trả lời

**1. Sao không dùng 2PC/XA?**
VNPay là dịch vụ ngoài không tham gia được 2PC; Redis và Kafka cũng không nằm trong cùng giao thức. 2PC còn giữ khóa suốt vòng
prepare/commit và phụ thuộc bộ điều phối. Hệ thống chọn commit cục bộ nhanh + bù, chấp nhận nhất quán cuối cùng (mục 2).

**2. Choreography hay orchestration? Vì sao?**
Choreography. Các bước chính (kho, thanh toán) tự phản ứng với `order-events`; order chỉ nghe kết quả. Lý do: ít điểm tập trung, dễ thêm
người nghe mới (notification, promotion nghe cùng topic mà order không cần biết). Cái giá: không có một chỗ duy nhất xem toàn bộ saga;
để lần theo một đơn phải xem outbox của order, sổ kho, bảng payment và `compensation_tasks` (các câu SQL O2, I1, P1 trong kế hoạch demo).
Các bước gọi REST (voucher, điểm) có tính "điều phối cục bộ" nằm trong order-service vì cần phản hồi đồng bộ để quyết định hủy đơn.

**3. Nếu bước bù lỗi thì sao?**
Phụ thuộc loại bước. Bước đi qua Kafka (kho, hoàn tiền): consumer lỗi thì retry rồi chuyển dead-letter topic, và bước bù idempotent nên giao lại an toàn.
Bước gọi REST (voucher, điểm): ghi `compensation_tasks`, thử lại 5 phút/lần tối đa 10 lần, hết thì `FAILED_PERMANENT` và cần xử lý tay (5f).
Bù lỗi ở chính order trong lúc checkout: nếu bước bù không lưu được thì đơn còn `PENDING` và job hết hạn dọn trong 30 phút (5b).

**4. Thanh toán xong kho mới báo thiếu thì sao?**
Đơn `CONFIRMED` vẫn chuyển được sang `CANCELLED` với lý do "Không đủ tồn kho"; `OrderCancelledEvent` làm payment tạo refund
tự động, job mỗi phút gọi VNPay hoàn tiền (5c). Khách bị trừ tiền rồi được hoàn, không phải liên hệ thủ công.

**5. Có mất tiền khách không?**
Các đường đã kiểm: (a) hủy khi đã thanh toán → refund phần còn lại; (b) IPN thành công đến muộn sau khi hủy/hết hạn → chuyển
`REFUND_PENDING` và tạo refund (`PaymentServiceImpl:556-575`); (c) khách trả ở tab VNPay cũ sau khi đổi phương thức → hoặc nhận lượt cũ là thành công,
hoặc tạo yêu cầu hoàn tiền thủ công (`:307-361`). Phần "hoàn tiền thủ công" cần người xử lý. Hạn chế đã biết nằm ở Phụ lục.

**6. Sinh cả flow lớn cho case hiếm có đáng không?**
Chi phí thực tế nhỏ hơn vẻ ngoài: có **một** sự kiện hủy dùng chung, 6 nơi gọi cùng một hàm (mục 4), và mỗi service chỉ viết một nhánh xử lý
`OrderCancelledEvent`. Case "hiếm" thật ra không hiếm: hết hạn thanh toán xảy ra với mọi đơn khách bỏ dở, và khách hủy đơn là thao tác thường ngày.
Tiền, kho, voucher là dữ liệu mà sai một lần là mất uy tín hoặc mất tiền thật.

**7. Điều gì ngăn trừ kho hai lần hoặc trả kho hai lần?**
Sổ `inventory_transactions` làm bằng chứng: `DEDUCT`, `RELEASE`, `CANCEL_RECEIVED`; kiểm trước khi làm; `SELECT FOR UPDATE` dòng tồn;
hoàn Redis chỉ sau commit; khóa Redis theo `orderId` ở consumer (mục 6).

**8. Hủy đến trước khi `OrderCreatedEvent` được xử lý thì sao?**
Tombstone `CANCEL_RECEIVED`. Khi `OrderCreatedEvent` đến, inventory thấy tombstone và bỏ qua, không trừ kho
(`InventoryDeductService:56-62`). Redis đã trừ lúc checkout được trả bởi nhánh tombstone.

**9. Vì sao order lưu đơn rồi mới gọi voucher, không gọi voucher trước?**
Voucher cần `orderId` để giữ chỗ và để tra ngược khi bù (`findWithLockByUsedOrderId`). Lưu đơn trước (transaction ngắn),
gọi REST ngoài transaction để không giữ kết nối DB khi chờ mạng (comment `OrderServiceImpl:299`). Cái giá là cần nhánh bù 5b.

**10. Hàng đang giao bị hủy, kho có được cộng ngay không?**
Không. `SHIPPED → RETURNING`, chưa phát `OrderCancelledEvent`. Chỉ khi admin xác nhận hàng hoàn về (`RETURNED`) mới cộng kho và hoàn tiền,
vì tồn kho phải phản ánh hàng vật lý.

**11. Làm sao chứng minh saga chạy đúng?**
Demo D7 (hết hạn → `RELEASE` trong sổ kho) và D8 (tắt promotion-service → có task `PENDING` → bật lại → `COMPLETED`),
kèm câu SQL O2/I1/P1/C1 trong [Kế hoạch demo](KE_HOACH_DEMO_DAT_HANG_THANH_TOAN.md).

---

## Phụ lục. Hạn chế đã biết (không nói chủ động)

Chỉ ghi dữ kiện và vị trí. Nêu khi hội đồng hỏi trúng.

1. **Kho báo `FAILED` khi đơn đã `SHIPPED` bị bỏ qua.** `SHIPPED` chỉ chuyển được sang `DELIVERED` hoặc `RETURNING`
   (`OrderStatusMachine:41`), nên `updateOrderStatus(…, "CANCELLED")` ghi cảnh báo "Invalid status transition" rồi `return`
   (`OrderServiceImpl:921-925`). Consumer vẫn ack (`order InventoryKafkaConsumer:56`).
2. **Kiểm trùng bằng `Optional` với đơn nhiều món.** `findByOrderIdAndTransactionType` trả `Optional`
   (`InventoryTransactionRepository:19`) nhưng một đơn nhiều món có nhiều dòng `DEDUCT`, và sau hủy có nhiều dòng `RELEASE`;
   entity không khai báo ràng buộc unique (`InventoryTransaction` chỉ có `@Table(name = "inventory_transactions")`).
   Dùng ở `InventoryDeductService:46-47` (DEDUCT) và `:139-140` (RELEASE). Khi sự kiện của đơn nhiều món bị giao lại, truy vấn
   trả nhiều dòng; suy ra từ chữ ký phương thức, nên ném lỗi rồi đi qua retry và dead-letter topic (**chưa chạy thực tế để xác nhận**).
   Đơn một món không bị ảnh hưởng. Việc không cộng/trừ hai lần vẫn được giữ vì lỗi xảy ra trước khi ghi sổ.
3. **Lưu đơn và lưu outbox là 2 transaction khác nhau** (có voucher: `OrderServiceImpl:288-295` rồi `:331-334`; không voucher: `:338-345` rồi `:363-365`).
   Giữa hai transaction đơn đã `PENDING` mà chưa có `OrderCreatedEvent`. Nếu process chết đúng lúc này (khối `catch` không chạy),
   đơn không có sự kiện tạo; job hết hạn sẽ hủy sau 30 phút bằng luồng 5d.
4. **Consumer promotion ack cả khi lỗi**: ba listener bắt `Exception`, ghi log rồi `ack.acknowledge()`
   (`PS/event/consumer/PromotionKafkaConsumer.java:45-48`, `:79-82`, `:110-113`). Các listener này kích hoạt chiến dịch khuyến mãi khi đơn thành công;
   việc trả voucher khi hủy **không** đi qua consumer này (đi bằng REST từ order, mục 5f).
5. **Việc bù voucher/điểm sau commit không bền theo tiến trình.** `runAfterCommit` chạy bằng `CompletableFuture.runAsync`, lỗi chỉ ghi log
   (`OrderServiceImpl:843-861`); dòng `compensation_tasks` chỉ được tạo khi lệnh gọi **ném ngoại lệ** (`:1327-1336`, `:1365-1368`, `:1375-1383`).
   Nếu tiến trình dừng giữa lúc commit và lúc chạy bước này thì không có dòng task nào ghi lại.
6. **Ghi `compensation_tasks` thất bại chỉ ghi log** (`OrderServiceImpl:1403-1406`).
7. **`FAILED_PERMANENT` chỉ có `log.error`**, không thấy cơ chế thông báo khác trong các file đã đọc (`OrderServiceImpl:1450-1455`).
8. **Bù lỗi checkout khi đơn đã bị đặt `CANCELLED` từ trước.** Ở lỗi voucher/điểm, đơn được commit `CANCELLED` trước (`OrderServiceImpl:309-315`, `:1339-1343`).
   Sau đó khối bù ghi outbox `OrderCancelledEvent`; nếu bước ghi này lỗi thì transaction bù rollback (`:436-443`) nhưng trạng thái
   `CANCELLED` đã commit trước đó nên `OrderExpiryScheduler` (chỉ lọc `PENDING`/`AWAITING_PAYMENT`, `:43-44`) không nhặt lại.
   Khi ấy không có `OrderCancelledEvent` nên Redis đã trừ lúc checkout không được cộng trả. Trong các file đã đọc **chưa thấy** cơ chế đối soát Redis với DB cho trường hợp này
   (chỉ tìm trong các file có chuỗi `product:stock:`; chưa chạy kiểm chứng).
9. **Inventory phát `InventoryDeductedEvent` trực tiếp lên Kafka, không qua outbox**; lỗi gửi chỉ ghi log
   (`inventory InventoryKafkaProducer:19-39`; gọi từ `InventoryDeductService:76-87`, `:307-316`). Nếu gửi lỗi, order không nhận kết quả kho; đơn dừng ở `PENDING`
   cho tới khi job hết hạn dọn (nếu chưa thanh toán).
10. **Comment lệch với code về thời điểm "dùng hẳn" voucher.** Javadoc `cancelBeforeShipping` nói voucher chỉ bị dùng hẳn khi giao vận
    (`OrderServiceImpl:702-703`), trong khi `updateOrderStatus` redeem voucher ngay khi đơn `CONFIRMED` (`:937-939`) và `markShipped` redeem thêm lần nữa (`:1037-1039`).
    Hành vi hủy vẫn đúng nhờ `restore` nhận cả `RESERVED` lẫn `USED`.
11. **Hoàn hàng không trả voucher.** `startReturn` ghi rõ "voucher đã dùng không được trả" (`OrderServiceImpl:750`);
    `confirmReturnReceived` chỉ hoàn điểm (`:805`).
12. **Chú thích entity lệch**: `CompensationTask.taskType` ghi `RELEASE_VOUCHER, REFUND_POINTS` (`OS/entity/CompensationTask.java:32`),
    thực tế có thêm `RESTORE_VOUCHER` (`OrderServiceImpl:1303`).
