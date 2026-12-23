# 01 - ĐẶT HÀNG (order-service)

> Tài liệu giải thích sâu để ôn và trả lời phản biện. Mọi `file:dòng` đã được mở kiểm ngày 2026-12-21.
> Viết tắt: `OS` = `BE/order-service/src/main/java/com/ecommerce/orderservice`.
>
> Bộ tài liệu: **01 Order (file này)** · [02 Thanh toán](DAT_HANG_THANH_TOAN_02_THANH_TOAN.md) · [03 Rollback + Saga](DAT_HANG_THANH_TOAN_03_ROLLBACK_SAGA.md) · [04 Hệ thống sự kiện](DAT_HANG_THANH_TOAN_04_HE_THONG_SU_KIEN.md)

---

## 1. Nằm ở đâu trong bài toán, trả lời câu hỏi gì

**Bài toán:** khách bấm "Đặt hàng". Hệ thống phải tạo ra một đơn đúng giá, đúng số lượng, giữ được hàng, không tạo trùng khi khách bấm hai lần, và sau đó đưa đơn đi hết vòng đời (thanh toán, giao hàng, hủy, hoàn hàng).

**Module order-service trả lời 3 câu hỏi:**

1. *Đơn này có hợp lệ và có giữ được hàng không?* (checkout: kiểm tra, giữ chỗ tồn kho, tạo đơn)
2. *Đơn đang ở trạng thái nào và ai được đổi nó?* (máy trạng thái, hết hạn, hủy, giao hàng, hoàn hàng)
3. *Nếu một bước giữa chừng lỗi thì đơn có bị kẹt không?* (chỉ nhắc ở đây, chi tiết ở file 03)

**Vì sao khó hơn một TMĐT dùng 1 database:**
Ở hệ thống một DB, "tạo đơn + trừ kho + ghi thanh toán" nằm trong một transaction: lỗi thì rollback tất cả. Ở ArecoX, ba việc này thuộc ba service và ba schema riêng:

| Dữ liệu | Service sở hữu | Ghi chú |
|---|---|---|
| Đơn hàng, chi tiết đơn, outbox | order-service | module này |
| Tồn kho (nguồn sự thật) | inventory-service | trừ kho bất đồng bộ qua sự kiện |
| Giao dịch thanh toán | payment-service | xem file 02 |

Không có transaction nào bao được cả ba. Vì vậy order-service dùng: khóa Redis chặn trùng, giữ chỗ nhanh ở Redis, ghi DB cục bộ, rồi phát sự kiện qua outbox để các service kia làm phần của họ. Lỗi giữa chừng được xử lý bằng bù trừ (compensation) chứ không bằng rollback toàn cục. Phần đó nằm ở [file 03](DAT_HANG_THANH_TOAN_03_ROLLBACK_SAGA.md); cơ chế outbox/Debezium/Kafka nằm ở [file 04](DAT_HANG_THANH_TOAN_04_HE_THONG_SU_KIEN.md).

---

## 2. Bức tranh luồng checkout

```mermaid
sequenceDiagram
    autonumber
    participant FE as Frontend (CheckoutPage)
    participant GW as API Gateway
    participant OS as order-service
    participant R as Redis
    participant PS as product-service (gRPC)
    participant IS as inventory-service
    participant DB as DB order
    participant K as Outbox / Kafka

    FE->>GW: POST /api/v1/orders/checkout + Idempotency-Key
    GW->>OS: thêm X-User-Id từ JWT
    OS->>R: SETNX checkout:lock:user:key = PROCESSING (15 phút)
    OS->>PS: gRPC lấy giá, tên, cân nặng theo productId
    OS->>OS: kiểm tra SĐT, số lượng, tối đa 3 đơn chưa trả
    loop từng món trong đơn
        OS->>R: Lua trừ tồn kho product:stock:p:v
        R-->>OS: còn lại, hoặc -1 cache miss, hoặc -2 thiếu hàng
        OS->>IS: gRPC nạp tồn kho (chỉ khi cache miss, có khóa)
    end
    OS->>DB: Transaction 1 lưu Order PENDING và OrderItems
    OS->>OS: voucher / điểm áp ngoài transaction, tính lại giá
    OS->>DB: Transaction 2 lưu outbox OrderCreatedEvent
    OS->>R: xóa giỏ (nếu không phải Mua ngay), cache kết quả 15 phút
    OS-->>FE: OrderResponse (PENDING)
    FE->>GW: POST khởi tạo thanh toán ngay sau đó (file 02)
    K-->>IS: OrderCreatedEvent
    IS-->>K: inventory-events status CONFIRMED / FAILED
    K-->>OS: InventoryKafkaConsumer
    OS->>DB: PENDING thành AWAITING_PAYMENT (hoặc CANCELLED nếu FAILED)
```

| Bước | Việc làm | Code |
|---|---|---|
| 1 | FE sinh `Idempotency-Key`, gửi request chỉ gồm địa chỉ, SĐT, voucher, điểm, ghi chú, `items` (chỉ Mua ngay) | `FE/src/features/checkout/pages/CheckoutPage.jsx:27,378-386` |
| 2 | Controller lấy `userId` từ JWT/header, gọi `createOrder` | `OS/controller/OrderController.java:41-49` |
| 3 | Khóa idempotency trên Redis | `OS/service/impl/OrderServiceImpl.java:97-115` |
| 4 | Dựng giỏ: giỏ Redis hoặc `items` Mua ngay; giá lấy qua gRPC | `OrderServiceImpl.java:122-125`, `OS/service/impl/CartServiceImpl.java:70-85,87-98,114` |
| 5 | Kiểm tra quy tắc nghiệp vụ | `OrderServiceImpl.java:133,491-511` |
| 6 | Giữ chỗ tồn kho bằng Lua | `OrderServiceImpl.java:136-232`, `OS/config/RedisLuaScripts.java:24-44` |
| 7 | Transaction 1 lưu đơn `PENDING` | `OrderServiceImpl.java:249-264,288-296,338-346` |
| 8 | Voucher, điểm, tính lại giá | `OrderServiceImpl.java:300-329,349-361,1194-1243` |
| 9 | Transaction 2 lưu outbox `OrderCreatedEvent` | `OrderServiceImpl.java:332-334,363-365,1645-1670` |
| 10 | Xóa giỏ (trừ Mua ngay), cache kết quả | `OrderServiceImpl.java:371-388` |
| 11 | inventory-service trừ kho DB rồi báo `CONFIRMED`; order đổi sang `AWAITING_PAYMENT` | `OS/event/consumer/InventoryKafkaConsumer.java:47-48` |

Trạng thái `CONFIRMED` do thanh toán đặt (VNPay thành công hoặc chọn COD), không phải do bước checkout: `OS/event/consumer/PaymentKafkaConsumer.java:79-81`.

---

## 3. Các cơ chế

### 3.1. Idempotency-Key (chống tạo trùng đơn)

**Vấn đề.** Khách bấm "Đặt hàng" hai lần, hoặc mạng chậm làm FE gửi lại. Không chặn thì tạo hai đơn và trừ kho hai lần.

**Cách code giải quyết.**
- FE sinh một UUID cho mỗi lần đặt (`CheckoutPage.jsx:27`) và gửi trong header `Idempotency-Key`.
- BE dùng `SETNX` (`setIfAbsent`) trên Redis, khóa gồm cả `userId` nên khóa của hai khách không đụng nhau.
- Ba kết cục khi khóa đã tồn tại: giá trị là `PROCESSING` thì ném `DuplicateRequestException` (HTTP 409, mã `DUPLICATE_REQUEST`); giá trị là JSON thì trả lại đúng kết quả cũ; không đọc được JSON cũ thì vẫn 409.
- Khi thành công, ghi đè giá trị khóa bằng JSON `OrderResponse`, TTL 15 phút. Khi lỗi, xóa khóa để khách thử lại được.

```java
lockKey = "checkout:lock:" + userId + ":" + idempotencyKey;
Boolean success = stringRedisTemplate.opsForValue().setIfAbsent(lockKey, "PROCESSING",
        Duration.ofMinutes(15));
if (Boolean.FALSE.equals(success)) {
    String existingValue = stringRedisTemplate.opsForValue().get(lockKey);
    if ("PROCESSING".equals(existingValue)) {
        throw new DuplicateRequestException("Request is already being processed");
```
(`OrderServiceImpl.java:98-104`)

**Phía FE** (cùng một mục đích): khóa được tạo mới mỗi khi khách đổi voucher/điểm/địa chỉ (`CheckoutPage.jsx:252-262`). Khi BE từ chối rõ ràng bằng 4xx (trừ 409) thì đổi khóa; khi lỗi mạng hoặc 5xx thì giữ khóa để gửi lại không tạo đơn trùng (`CheckoutPage.jsx:417-424`).

**Bằng chứng.** Ghi kết quả vào khóa: `OrderServiceImpl.java:378-386`. Xóa khóa khi lỗi: `OrderServiceImpl.java:482-485`. Ánh xạ 409: `OS/exception/GlobalExceptionHandler.java:53-59`.

### 3.2. Không tin client

**Vấn đề.** Nếu BE nhận giá, phí ship hay `userId` từ FE thì khách sửa request là mua rẻ hoặc mua dưới tên người khác.

**Cách code giải quyết.**

| Dữ liệu | Nguồn thật | Bằng chứng |
|---|---|---|
| Sản phẩm/số lượng | Request chỉ có `productId`, `variantId`, `quantity` | `OS/dto/request/CartItemRequest.java:17,19,23` |
| Giỏ hàng | Redis hash lưu đúng `CartItemRequest` (không lưu giá) | `CartServiceImpl.java:70-85` |
| Giá, tên, cân nặng, ngừng bán | gRPC `product-service` (`getPriceInfo`); giá biến thể ghi đè giá gốc | `CartServiceImpl.java:114,136,153-155` |
| Phí ship | `ShippingFeeCalculator` (30.000đ, miễn phí từ 500.000đ sau giảm giá sản phẩm) | `OS/support/ShippingFeeCalculator.java:13-15,29-39`; gọi ở `OrderServiceImpl.java:301`, `OS/support/OrderPricingHelper.java:44` |
| `userId` | Gateway xóa mọi header `x-user-*` của client rồi đặt lại từ claim `sub` của JWT; order-service ưu tiên `sub` của JWT, header chỉ là phương án sau | `BE/api-gateway/.../filter/UserHeaderFilter.java:61-64,72,87`; `OS/support/AuthenticatedUserResolver.java:17-29` |
| Giới hạn số lượng | Tối đa 5 cái/món; kiểm ở Mua ngay và ở giỏ | `OS/support/OrderPolicy.java:13,38-43`; `CartServiceImpl.java:95`; `OrderServiceImpl.java:494-498` |
| Số đơn chưa thanh toán | Tối đa 3 đơn `PENDING`/`AWAITING_PAYMENT` mỗi khách | `OrderPolicy.java:15`; `OrderServiceImpl.java:504-509` |
| Hạn mức COD | Không kiểm ở order-service khi tạo đơn. payment-service ghi đè số tiền bằng `finalAmount` lấy từ order rồi mới so với 20.000.000đ | `PaymentServiceImpl.java:181,193-196`; `OrderPricingHelper.java:15` |

Điểm cần nói chính xác khi bị hỏi: `CheckoutRequest` vẫn có trường `shippingFee` ("Phí ship ước tính", `OS/dto/request/CheckoutRequest.java:31`) nhưng `createOrder` không đọc nó; phí ship luôn tính lại ở server (`OrderServiceImpl.java:301`, `1235-1238`). FE cũng không gửi trường này (`CheckoutPage.jsx:378-386`).

Màn hình xem trước (`previewCheckout`, `OrderServiceImpl.java:521-583`) dùng cùng hàm tính giá, nên số khách thấy trước bằng số đơn được tạo (comment FE ở `CheckoutPage.jsx:248`).

### 3.3. Giữ chỗ tồn kho bằng Redis Lua

**Vấn đề.** Nhiều khách mua cùng lúc món hàng còn ít. Đọc tồn kho rồi trừ ("đọc rồi ghi") bị race: hai request cùng thấy còn 1 và cùng trừ. Hỏi DB inventory mỗi request thì chậm.

**Cách code giải quyết.** Redis giữ tồn kho tạm ở khóa `product:stock:{productId}:{variantId}` (`variantId` rỗng thì dùng `0`, `OrderServiceImpl.java:137-138`). Trừ bằng Lua script để "kiểm tra đủ hàng + trừ" là một thao tác nguyên tử.

```java
"local stock = redis.call('get', key) " +
"if not stock then " +
"    return -1 " +
"end " +
"local stockNum = tonumber(stock) " +
"if stockNum >= demand then " +
"    local remaining = stockNum - demand " +
"    redis.call('set', key, tostring(remaining)) " +
"    return remaining " +
"else " +
"    return -2 " +
"end"
```
(`OS/config/RedisLuaScripts.java:30-41`)

Điểm thiết kế cần hiểu:

1. **Script chỉ xử lý 1 key mỗi lần.** Mã gọi lần lượt từng món trong vòng `for` (`OrderServiceImpl.java:136-232`, gọi script ở `207-211`). Lý do: đơn nhiều món có thể rơi vào nhiều slot của Redis Cluster; script một key tránh lỗi "cross-slot". Hệ quả: *không* nguyên tử giữa các món, nên phải có bước cộng trả (xem dưới). (Lý do cluster là suy luận về thiết kế, không có comment trong code xác nhận.)
2. **Mã trả về:** `>= 0` là số còn lại; `-1` là cache miss; `-2` là thiếu hàng (`RedisLuaScripts.java:17-22`). Mã xử lý: `-1` thành `ServiceUnavailableException` (503), `-2` thành `InsufficientStockException` (`OrderServiceImpl.java:213-228`).
3. **Cache miss thì khóa rồi nạp từ inventory-service qua gRPC.** Trước khi gọi Lua, mã `GET` key; nếu rỗng thì lấy khóa `product:stock:lock:{p}:{v}` (TTL 5 giây, thử tối đa 10 lần, mỗi lần chờ 100ms), trong khóa kiểm lại key một lần nữa (double-check) rồi mới gọi `inventoryGrpcClient.getInventory` và `SET` vào Redis. Không có hàng trong inventory thì ghi `0`. Mục đích: một cache miss không làm hàng trăm request cùng đổ xuống inventory-service (`OrderServiceImpl.java:141-205`; gRPC ở `176-177`). Khóa được xóa trong `finally` chỉ khi giá trị còn là của chính request này (`195-200`).
4. **Món sau thiếu thì cộng trả món trước.** Mỗi món trừ xong được thêm vào `successfullyDecrementedItems` (`231`). Nếu lỗi xảy ra và Transaction 1 *chưa commit*, vòng lặp ở `458-480` gọi Lua `stockIncrementScript` cộng lại (`RedisLuaScripts.java:53-66`; nếu key đã bị đẩy khỏi Redis thì bỏ qua, lần sau nạp lại từ DB, `470-474`).
5. **Nếu Transaction 1 đã commit thì KHÔNG cộng trả ở đây.** Khi đó đơn đã tồn tại, mã hủy đơn và phát `OrderCancelledEvent`; inventory-service sẽ cộng lại Redis. Cộng ở cả hai nơi sẽ cộng đôi (comment `OrderServiceImpl.java:453-457`). Phía inventory: `BE/inventory-service/.../service/InventoryDeductService.java:151-196` (không tìm thấy giao dịch DEDUCT thì ghi tombstone `CANCEL_RECEIVED` và cộng Redis sau khi commit).

**Redis là lớp chặn sớm, DB inventory là nguồn sự thật.** Redis chỉ trả lời nhanh "có vẻ còn hàng". Lần trừ kho chính thức nằm ở DB inventory khi xử lý `OrderCreatedEvent` (`InventoryDeductService.java:42-47`, giao dịch `DEDUCT` ở `118`). Nếu DB báo thiếu hàng, inventory phát `FAILED` và đơn bị hủy (`InventoryKafkaConsumer.java:49-50`).

### 3.4. Tạo đơn: TransactionTemplate, voucher/điểm ngoài transaction, hai transaction

**Vấn đề.** Gọi promotion-service (voucher) và user-service (điểm) là gọi mạng. Gọi trong một transaction DB thì giữ connection DB suốt thời gian chờ mạng, cạn connection pool khi tải cao.

**Cách code giải quyết.** Dùng `TransactionTemplate` thủ công thay vì `@Transactional` cho cả hàm. Comment trong code: "Execute DB writes outside/inside transactions to protect pool" (`OrderServiceImpl.java:284`).

Thứ tự khi có voucher (`288-334`):

1. **Transaction 1**: lưu `Order` (trạng thái `"PENDING"`, `finalAmount = totalAmount` tạm thời, `252-253`) và `OrderItem` (`288-295`). Đặt `transaction1Committed = true` (`296`).
2. **Ngoài transaction**: tính phí ship bằng `ShippingFeeCalculator` (`301`), gọi `applyCouponToOrder` (`302-303`, định nghĩa `1194-1231`) rồi tính lại giá bằng `applyPricingToOrder` (`1233-1243`).
3. Nếu có điểm thưởng: `applyPointsToOrder` (`320-329`, định nghĩa `1254-1294`).
4. **Transaction 2**: lưu bản ghi outbox `OrderCreatedEvent` (`332-334`).

Không dùng voucher thì cùng khuôn: Transaction 1 (`338-346`), điểm hoặc `applyPricingToOrder(...ZERO)` (`349-361`), Transaction 2 (`363-365`).

```java
transactionTemplate.executeWithoutResult(status -> {
    saveOrderCreatedOutboxEvent(finalSavedOrder, finalOrderItems, userId, email);
});
```
(`OrderServiceImpl.java:332-334`; lỗi lưu outbox ném `RuntimeException("Order creation failed due to outbox error")`, `1669`)

**Khi bước sau lỗi** (vào khối `catch` ở `390`):

- Voucher lỗi: đơn đã lưu bị đặt `CANCELLED` trong một transaction riêng (`305-318`) rồi ném `InvalidCouponException`.
- Điểm lỗi: `markOrderCancelledAndReleaseVoucher` (`326`, định nghĩa `1339-1345`) rồi ném `InvalidOrderStateException`.
- Bất kỳ lỗi nào sau khi Transaction 1 commit (kể cả outbox lỗi): khối bù ở `397-451` đặt đơn `CANCELLED` (nếu chưa), ghi `OrderCancelledEvent` vào outbox trong *cùng transaction bù*, sau đó trả voucher và hoàn điểm (`446-447`). Nếu việc ghi outbox lúc bù cũng lỗi thì transaction bù rollback, đơn giữ nguyên `PENDING` và `OrderExpiryScheduler` sẽ hủy sau 30 phút (comment `411-412`).
- Chưa commit Transaction 1: cộng trả Redis (mục 3.3).

Chi tiết bù trừ, `CompensationTask`, retry: [file 03](DAT_HANG_THANH_TOAN_03_ROLLBACK_SAGA.md).

> Đây là điểm yếu nên chuẩn bị trước: lưu đơn và outbox là **hai transaction**, không phải một. Xem phụ lục A.

### 3.5. Mua ngay và giỏ hàng

**Vấn đề.** "Mua ngay" mua một sản phẩm mà không đụng giỏ đang có; checkout giỏ thì phải dọn giỏ sau khi đặt.

**Cách code giải quyết.**
- FE chỉ gửi `items` ở chế độ Mua ngay; chế độ giỏ thì `directApiItems` là `undefined` (`CheckoutPage.jsx:53-64`).
- BE xem `items` có dữ liệu là Mua ngay (`isDirectBuy`, `OrderServiceImpl.java:122`), dựng giỏ tạm bằng `buildDirectCart` (`CartServiceImpl.java:87-98`) thay vì đọc giỏ Redis. Hàm này kiểm tra số lượng/`productId` và với Mua ngay (`strictDirectBuy`) từ chối sản phẩm đã ngừng bán (`CartServiceImpl.java:91-96,132-135`).
- Xóa giỏ chỉ khi *không* phải Mua ngay: `if (!isDirectBuy) cartService.clearCart(...)` (`OrderServiceImpl.java:371-374`).

Việc kiểm tra "sản phẩm ngừng bán" của đường giỏ nằm ở `validateCheckoutRules` (`OrderServiceImpl.java:499-502`).

### 3.6. Máy trạng thái đơn

**Vấn đề.** Đơn bị đổi trạng thái từ nhiều nguồn cùng lúc (Kafka từ inventory/payment, scheduler hết hạn, khách hủy, admin, webhook vận chuyển). Không có quy tắc thì đơn có thể lùi trạng thái hoặc nhảy bậc (ví dụ `PENDING` thẳng sang `DELIVERED`).

**Cách code giải quyết.** `OS/support/OrderStatusMachine.java` là nơi duy nhất định nghĩa chuyển hợp lệ (Javadoc `8-25`, bảng `37-45`):

```java
private static final Map<String, Set<String>> TRANSITIONS = Map.of(
        PENDING, Set.of(AWAITING_PAYMENT, CONFIRMED, CANCELLED),
        AWAITING_PAYMENT, Set.of(CONFIRMED, CANCELLED),
        CONFIRMED, Set.of(SHIPPED, CANCELLED),
        SHIPPED, Set.of(DELIVERED, RETURNING),
        RETURNING, Set.of(RETURNED),
        DELIVERED, Set.of(),
        CANCELLED, Set.of(),
        RETURNED, Set.of());
```

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> AWAITING_PAYMENT: kho báo CONFIRMED
    PENDING --> CONFIRMED: thanh toán/COD tới trước
    PENDING --> CANCELLED
    AWAITING_PAYMENT --> CONFIRMED: VNPay thành công / COD
    AWAITING_PAYMENT --> CANCELLED
    CONFIRMED --> SHIPPED: admin giao vận / webhook
    CONFIRMED --> CANCELLED
    SHIPPED --> DELIVERED
    SHIPPED --> RETURNING: hủy khi đang giao / giao thất bại
    RETURNING --> RETURNED: admin xác nhận hàng về kho
```

**Ai đổi trạng thái nào** (trạng thái đích, nguồn kích hoạt, hàm):

| Đích | Nguồn | Hàm / vị trí |
|---|---|---|
| `AWAITING_PAYMENT` | Kafka `inventory-events` status `CONFIRMED` | `InventoryKafkaConsumer.java:47-48` -> `updateOrderStatus`. Đây là **nơi duy nhất** đặt trạng thái này (grep `AWAITING_PAYMENT` trong BE chỉ thấy chỗ này đặt giá trị) |
| `CONFIRMED` | Kafka `payment-events`: `PaymentSuccessEvent` / `PaymentCODConfirmedEvent` | `PaymentKafkaConsumer.java:79-81` -> `updateOrderStatus` |
| `CANCELLED` | kho báo `FAILED`; scheduler hết hạn; khách/admin hủy; webhook; lỗi checkout | `InventoryKafkaConsumer.java:49-50`; `expireOrder` `874-903`; `cancelBeforeShipping` `706-746`; xem 3.7-3.8 |
| `SHIPPED` | admin `PUT /{id}/ship` hoặc `delivery-status=SHIPPED`; webhook | `shipOrder` `993-1008`; `markShipped` `1011-1041` |
| `DELIVERED` | admin hoặc webhook | `updateDeliveryStatusByAdmin` `1181-1185`; `handleShippingWebhook` `1095-1097` |
| `RETURNING` | admin/hãng vận chuyển hủy đơn đang `SHIPPED` | `startReturn` `752-778` |
| `RETURNED` | admin `PUT /{id}/return-received` | `confirmReturnReceived` `780-808` |

**Nhãn tiếng Việt.** BE có `OrderStatusMachine.label()` (`OrderStatusMachine.java:69-86`) dùng cho thông báo lỗi; FE có bản riêng ở `FE/src/utils/orderStatus.js:3-13` (file ghi chú "Phải khớp OrderStatusMachine", dòng 1). Hai bản **không khớp hoàn toàn** (xem phụ lục A).

**Hai tập hằng dùng chung:**
- `UNPAID = {PENDING, AWAITING_PAYMENT}`: trạng thái "đang giữ hàng, chưa trả tiền" - định nghĩa ở `OrderStatusMachine.java:50`; dùng cho giới hạn 3 đơn (`OrderServiceImpl.java:504`) và kiểm tra trong `expireOrder` (`882`). Scheduler tự liệt kê hai chuỗi `"PENDING"`, `"AWAITING_PAYMENT"` khi truy vấn (`OrderExpiryScheduler.java:43-44`), không dùng hằng này.
- `CUSTOMER_CANCELLABLE = {PENDING, AWAITING_PAYMENT, CONFIRMED}`: khách còn tự hủy được; sau khi bàn giao vận chuyển (`SHIPPED`) thì không (`OrderStatusMachine.java:48`; kiểm ở `OrderServiceImpl.java:715-722`). FE có bản sao ở `orderStatus.js:39`.

**Chuyển sai từ Kafka bị bỏ qua, không ném lỗi.** Sự kiện đến muộn hoặc phát lại không được làm lùi trạng thái:

```java
if (!OrderStatusMachine.canTransition(order.getStatus(), status)) {
    log.warn("Invalid status transition: cannot update Order ID {} from {} to {}", orderId, order.getStatus(),
            status);
    return;
}
```
(`OrderServiceImpl.java:921-925`)

Ví dụ thực tế: COD xác nhận làm đơn thành `CONFIRMED` trước khi kho kịp báo `CONFIRMED`; sự kiện kho đến sau bị bỏ qua (comment `919-920`). Trả về bình thường (không ném) nghĩa là consumer vẫn `ack` và không đẩy vào DLQ.

**`updateOrderStatus` có khóa và idempotent.**
- Khóa bi quan `findByIdForUpdate` (`910`; `OS/repository/OrderRepository.java:31-33`) để webhook, khách hủy, Kafka không ghi chồng lên nhau.
- Đã ở đúng trạng thái đích thì bỏ qua (`913-917`).
- Hiệu ứng phụ chỉ chạy sau khi chuyển hợp lệ: ghi outbox `OrderConfirmedEvent` khi `CONFIRMED` (`952-989`), `OrderCancelledEvent` khi `CANCELLED` (`941-951`), voucher/điểm chạy *sau commit* bằng `runAfterCommit` (`843-861`, dùng ở `938,942-943`).

### 3.7. Hết hạn thanh toán (30 phút)

**Vấn đề.** Đơn chưa thanh toán đang giữ hàng. Khách bỏ đi mà không hủy thì hàng bị giữ mãi.

**Cách code giải quyết.** `OS/scheduler/OrderExpiryScheduler.java`:
- Hằng `PAYMENT_WINDOW_MINUTES = 30` (`:23`).
- `@Scheduled(cron = "0 */5 * * * *")`, chạy mỗi 5 phút (`:30`). Vì vậy đơn thật sự bị hủy trong khoảng 30 đến 35 phút sau khi tạo.
- Khóa Redis `scheduler:lock:cleanupExpiredOrders` với TTL 4 phút (`:32-33`): nhiều instance order-service chạy song song thì chỉ một instance làm (`:34-37`).
- Lấy các đơn `PENDING`/`AWAITING_PAYMENT` có `createdAt` trước ngưỡng (`:42-44`), gọi `orderService.expireOrder` từng đơn, lỗi từng đơn chỉ ghi log và đi tiếp (`:49-54`).

`expireOrder` (`OrderServiceImpl.java:874-903`): khóa bi quan (`878`); nếu đơn không còn thuộc `UNPAID` thì bỏ qua (`881-885`, tránh hủy nhầm đơn vừa thanh toán xong); đặt `CANCELLED` với mã lý do `PAYMENT_TIMEOUT` (`887-889`); trả voucher và hoàn điểm sau commit (`892-893`); ghi `OrderCancelledEvent` vào outbox (`897`) để inventory cộng lại kho và payment hoàn tiền nếu cần.

Hạn thanh toán cũng được payment-service kiểm tra: order-service trả `paymentDeadline = createdAt + 30 phút` (`OS/controller/InternalOrderController.java:95-97`), payment-service từ chối khởi tạo thanh toán sau hạn (`PaymentServiceImpl.java:163-167`).

Một lượt VNPay thất bại, khách hủy ở cổng, hay lượt hết hạn **không** hủy đơn: đơn vẫn chờ để khách thử lại hoặc đổi COD, chỉ scheduler hủy khi hết 30 phút (`PaymentKafkaConsumer.java:54-60`).

### 3.8. Hủy đơn của khách, hoàn hàng, webhook vận chuyển, admin cập nhật giao hàng

**a) Khách hủy đơn** (`POST /api/v1/orders/{id}/cancel`, `OrderController.java:79-91`):
1. Bắt buộc có lý do: mã trong `OrderPolicy.CANCEL_REASONS` (`OrderPolicy.java:18`), mã `OTHER` phải kèm mô tả, tối đa 500 ký tự (`OrderServiceImpl.java:641-658`).
2. Kiểm chủ đơn hoặc admin/staff (`665-676`).
3. `cancelBeforeShipping` (`706-746`) làm trong một transaction ngắn: khóa bi quan (`711`), kiểm `CUSTOMER_CANCELLABLE` (`715-722`; đơn `SHIPPED` thì báo "vui lòng liên hệ CSKH"), đặt `CANCELLED` + lý do + người hủy, ghi `OrderCancelledEvent` vào outbox **trong cùng transaction** (`724-735`). Sau commit mới gọi trả voucher và hoàn điểm (`742-745`).
4. Admin/staff hủy đơn đang `SHIPPED` thì không hoàn kho ngay mà sang `RETURNING` (`678-686`).

Không có đường nào cho khách hủy đơn đã `SHIPPED`: kiểm bằng *trạng thái* ở BE, không dựa vào mốc thời gian trên giao diện (comment `688-689`).

**b) Hoàn hàng**:
- `startReturn` (`752-778`): kiểm `canTransition(..., RETURNING)` (`753`), đặt `RETURNING`, ghi `OrderReturningEvent` vào outbox. **Không** phát `OrderCancelledEvent` nên kho chưa được cộng lại và voucher đã dùng không được trả (Javadoc `748-751`).
- `confirmReturnReceived` (`PUT /{id}/return-received`, chỉ ADMIN/STAFF theo `@PreAuthorize`, `OrderController.java:110-117`; hàm `OrderServiceImpl.java:780-808`): khóa bi quan (`783`), chỉ nhận đơn đang `RETURNING` (`785-788`), đặt `RETURNED`, rồi mới phát `OrderCancelledEvent` (`799`) để inventory cộng kho theo giao dịch DEDUCT và payment hoàn tiền nếu đã trả; hoàn điểm sau commit (`805`).

**c) Webhook vận chuyển** (`POST /api/v1/public/orders/shipping-webhook`, `OS/controller/PublicShippingWebhookController.java:28-41`):
- Là endpoint công khai (không có JWT) nên phải xác thực bằng chữ ký.
- Header `X-Shipping-Signature` = HMAC-SHA256(secret, `trackingCode|status`) dạng hex (`:26,30`; `OS/support/ShippingWebhookSigner.java:17-22`).
- Chưa cấu hình secret thì trả 503 (`:32-35`); chữ ký sai trả 401 (`:36-38`). Secret đọc từ cấu hình `app.shipping.webhook-secret` (`BE/order-service/src/main/resources/application.yml:51`, giá trị không in ở đây; `PublicShippingWebhookController.java:21-22`).
- So sánh **hằng thời gian** để tránh lộ chữ ký qua chênh lệch thời gian phản hồi:

```java
private static boolean constantTimeEquals(String a, String b) {
    if (a.length() != b.length()) {
        return false;
    }
    int result = 0;
    for (int i = 0; i < a.length(); i++) {
        result |= a.charAt(i) ^ b.charAt(i);
    }
    return result == 0;
}
```
(`ShippingWebhookSigner.java:36-45`; `verify` ở `28-34`)

- Sau khi qua chữ ký, `handleShippingWebhook` (`OrderServiceImpl.java:1043-1100`) tìm đơn theo mã vận đơn với khóa bi quan (`1048`), chỉ nhận `DELIVERED`/`SHIPPED`/`CANCELLED` (`1053-1055`). Hãng báo `CANCELLED` khi đơn đang `SHIPPED` thì sang `RETURNING` (`1057-1061`). Trạng thái trùng thì bỏ qua (`1063-1066`); chuyển không hợp lệ thì `log.warn` và bỏ qua (`1068-1072`), nghĩa là gửi lại cùng một webhook không gây hiệu ứng thêm.

**d) Admin cập nhật giao hàng** (`PUT /{id}/delivery-status`, `@PreAuthorize ROLE_ADMIN/STAFF`, `OrderController.java:125-132`; hàm `OrderServiceImpl.java:1130-1192`):
- Khóa bi quan (`1135`), chỉ nhận `DELIVERED`/`SHIPPED`/`CANCELLED` (`1139-1142`).
- Khác webhook: chuyển sai trạng thái thì **ném** `InvalidOrderStateException` (`1157-1161`) để admin thấy lỗi; webhook và Kafka thì bỏ qua vì không có người xem lỗi.
- `SHIPPED`: `markShipped` sinh mã vận đơn giả lập `MOCK-GHTK-...`, phát `OrderShippedEvent`, và redeem voucher (`1011-1040`). `DELIVERED`: ghi `OrderDeliveredEvent` (`1102-1122`).

---

## 4. Câu hỏi hội đồng hay hỏi + trả lời

**1. Khách bấm đặt hàng hai lần thì sao?**
Khóa Redis `checkout:lock:{userId}:{Idempotency-Key}` bằng SETNX (`OrderServiceImpl.java:98-100`). Lần hai trong lúc lần một đang chạy: 409. Sau khi lần một xong: trả lại đúng kết quả đã cache 15 phút (`103-107`, `378-386`). FE đổi khóa khi dữ liệu đơn đổi (`CheckoutPage.jsx:252-262`).

**2. Sửa request để đổi giá được không?**
Không. Request không có giá (`CartItemRequest.java:17-23`). Giá lấy qua gRPC từ product-service (`CartServiceImpl.java:114,136`). Phí ship tính ở server (`OrderServiceImpl.java:301`; `ShippingFeeCalculator.java:29-39`). `userId` lấy từ JWT, gateway xóa header `x-user-*` của client (`UserHeaderFilter.java:61-64`).

**3. Hai người mua cùng món cuối cùng thì ai được?**
Lua script kiểm tra và trừ nguyên tử trên Redis nên chỉ một người trừ thành công, người kia nhận `-2` (`RedisLuaScripts.java:30-41`; xử lý `OrderServiceImpl.java:224-228`). Redis chỉ là lớp chặn sớm; DB inventory mới là nguồn sự thật và trừ kho chính thức khi xử lý `OrderCreatedEvent` (`InventoryDeductService.java:42-47`).

**4. Sao script Lua chỉ nhận một key mà không gộp cả đơn?**
Script xử lý một key mỗi lần và code gọi lần lượt từng món (`OrderServiceImpl.java:207-211`). Đổi lại, các món không nguyên tử với nhau nên có đoạn cộng trả khi món sau thiếu hàng, chỉ khi Transaction 1 chưa commit (`458-480`). Nếu hỏi lý do Redis Cluster: đó là suy luận thiết kế, code không ghi comment về cluster.

**5. Cache Redis mất hết (restart) thì sao?**
Trừ kho gặp cache miss (`-1`) thì khóa rồi nạp tồn kho thật qua gRPC từ inventory-service (`OrderServiceImpl.java:141-205`). Không lấy được khóa hoặc gRPC lỗi thì trả 503 "thử lại sau" chứ không bán vượt (`193-194,202-203`).

**6. Redis trừ rồi nhưng ghi DB lỗi thì mất hàng ảo không?**
Lỗi trước khi commit Transaction 1: cộng trả Redis ngay (`458-480`). Lỗi sau khi commit: đơn bị hủy và phát `OrderCancelledEvent`; inventory cộng lại Redis (`397-451`, `InventoryDeductService.java:175-195`). Nếu cả bước bù cũng lỗi, scheduler hủy đơn sau tối đa khoảng 35 phút (`OrderServiceImpl.java:411-412`; `OrderExpiryScheduler.java:23,30`).

**7. Vì sao áp voucher ngoài transaction?**
Gọi promotion-service là gọi mạng; để trong transaction thì giữ connection DB suốt thời gian chờ (comment `OrderServiceImpl.java:284`, `299`). Đổi lại phải có đường bù nếu voucher lỗi sau khi đơn đã lưu: đặt `CANCELLED` (`305-318`).

**8. Hai transaction (lưu đơn, rồi outbox) có vi phạm outbox pattern không?**
Có lệch với quy ước nội bộ: `BE/CLAUDE.md` mục VI yêu cầu ghi outbox cùng transaction với nghiệp vụ. Ở `createOrder` lưu đơn ở Transaction 1 (`288-295`) và outbox ở Transaction 2 (`332-334`) vì ở giữa có gọi voucher/điểm. Các luồng khác (hủy, giao hàng, hết hạn) ghi outbox cùng transaction với đổi trạng thái (`724-735`, `1018-1035`, `887-898`). Rủi ro nằm ở khoảng giữa hai transaction (đơn `PENDING` đã có nhưng chưa có sự kiện); khoảng đó được bao bằng khối bù (`397-451`) và scheduler hết hạn.

**9. Đơn bị đổi trạng thái từ nhiều nơi cùng lúc thì ai thắng?**
Mọi đường đổi trạng thái đều khóa bi quan dòng đơn (`findByIdForUpdate`, `OrderRepository.java:31-33`; dùng ở `711,783,878,910,998,1135`; webhook dùng `findByTrackingCodeForUpdate` `1048`) rồi kiểm lại trạng thái bằng `OrderStatusMachine` sau khi có khóa. Người đến sau thấy trạng thái mới và hoặc bỏ qua hoặc báo lỗi.

**10. Webhook vận chuyển bị giả mạo/gửi lại thì sao?**
Giả mạo: cần biết secret để ký `trackingCode|status`; so sánh hằng thời gian (`ShippingWebhookSigner.java:28-45`), sai trả 401 (`PublicShippingWebhookController.java:36-38`). Gửi lại đúng bản cũ: chữ ký vẫn hợp lệ (không có timestamp/nonce), nhưng máy trạng thái bỏ qua chuyển trùng/không hợp lệ (`OrderServiceImpl.java:1063-1072`). Đây là điểm không nói chủ động (phụ lục A).

**11. Khách hủy đơn đã giao cho vận chuyển được không? Tiền, kho đi đâu?**
Khách không hủy được đơn `SHIPPED` (`OrderStatusMachine.java:48`; `OrderServiceImpl.java:715-722`). Admin hủy đơn `SHIPPED` thì sang `RETURNING`, kho **chưa** cộng lại. Khi admin bấm "nhận hàng hoàn" mới sang `RETURNED` và phát `OrderCancelledEvent` để cộng kho và hoàn tiền nếu đã trả (`752-778`, `780-808`).

**12. Đơn chưa thanh toán giữ hàng bao lâu, khách đặt vô hạn đơn để giữ hàng được không?**
Giữ 30 phút, hủy tự động (`OrderExpiryScheduler.java:23,30`). Mỗi khách tối đa 3 đơn chưa thanh toán (`OrderPolicy.java:15`; `OrderServiceImpl.java:504-509`) và mỗi món tối đa 5 cái (`OrderPolicy.java:13`).

**13. Vì sao trạng thái chỉ chuyển sang `AWAITING_PAYMENT` khi kho đã xác nhận?**
Để "chờ thanh toán" nghĩa là kho đã trừ thật ở DB (Javadoc `OrderStatusMachine.java:17`). Chỉ một nơi đặt trạng thái này là `InventoryKafkaConsumer.java:47-48`. Nhưng FE gọi khởi tạo thanh toán ngay sau khi tạo đơn (`CheckoutPage.jsx:397-400`) khi đơn có thể còn `PENDING`, nên payment-service chấp nhận cả `PENDING` và `AWAITING_PAYMENT` (`PaymentServiceImpl.java:158`) và bảng chuyển cho phép `PENDING` -> `CONFIRMED` (`OrderStatusMachine.java:38`).

---

## Phụ lục A. Hạn chế đã biết (không nói chủ động)

Chỉ ghi dữ kiện đã kiểm trong code. Chỉ dùng khi hội đồng hỏi trúng.

1. **Lưu đơn và outbox là hai transaction** trong `createOrder` (Transaction 1 `OrderServiceImpl.java:288-295` / `338-345`; Transaction 2 `332-334` / `363-365`). `BE/CLAUDE.md` mục VI (6.2.1) quy định ghi outbox trong cùng transaction nghiệp vụ.
2. **Nhãn trạng thái BE và FE không khớp.** `PENDING`: BE "Chờ xử lý" (`OrderStatusMachine.java:75`) và FE "Chờ xác nhận" (`FE/src/utils/orderStatus.js:4`). Tương tự `SHIPPED`: BE "Đang giao" (`OrderStatusMachine.java:78`) và FE "Đang giao hàng" (`orderStatus.js:7`); `DELIVERED`: BE "Đã giao" (`:79`) và FE "Đã giao hàng" (`orderStatus.js:8`). FE còn có thêm `COMPLETED` (`orderStatus.js:9`) mà BE không có.
3. **Chuông thông báo admin không đếm đơn `AWAITING_PAYMENT`.** Bộ lọc là `["PENDING", "CONFIRMED", "RETURNING"]` (`FE/src/features/admin/components/AdminHeader.jsx:31-33`).
4. **Sự kiện kho `FAILED` đến khi đơn đã `SHIPPED` bị bỏ qua** (`CANCELLED` không phải đích hợp lệ của `SHIPPED`, `OrderStatusMachine.java:41`; nhánh bỏ qua `OrderServiceImpl.java:921-925`). Consumer vẫn `ack` vì `updateOrderStatus` trả về bình thường (`InventoryKafkaConsumer.java:49-50,56`).
5. **Webhook vận chuyển không có timestamp hay nonce** trong dữ liệu được ký (`ShippingWebhookSigner.java:17`: chỉ `trackingCode|status`), nên bản webhook đã bắt được có thể gửi lại; chỉ có máy trạng thái làm lớp chặn (`OrderServiceImpl.java:1063-1072`).
6. **Hạn mức COD không được kiểm tại order-service khi tạo đơn.** Chỉ `previewCheckout` tính cờ `codAvailable` (`OrderServiceImpl.java:579`); việc chặn thật nằm ở payment-service (`PaymentServiceImpl.java:193-196`). Đơn lớn vẫn được tạo, chỉ không thanh toán COD được.
7. **`CheckoutRequest` còn trường `shippingFee` do client gửi** (`CheckoutRequest.java:31`) nhưng không được dùng khi tạo đơn.
8. **Kết quả idempotency lưu nguyên JSON `OrderResponse` 15 phút** (`OrderServiceImpl.java:378-386`): trả lại bản chụp lúc tạo đơn, không phản ánh trạng thái hiện tại nếu đơn đã đổi trong 15 phút đó.
9. **Đơn bị hủy do hết hạn trong khoảng 30 đến 35 phút**, không đúng 30 phút, do scheduler chạy mỗi 5 phút (`OrderExpiryScheduler.java:30,42`), trong khi `paymentDeadline` trả cho payment-service tính đúng `createdAt + 30` phút (`InternalOrderController.java:95-97`).
10. **Mã vận đơn là giả lập** (`MOCK-GHTK-...`, `OrderServiceImpl.java:1013`); chưa tích hợp hãng vận chuyển thật.
11. **Redis giữ tồn kho là bản sao tạm**: script trừ kho ghi lại bằng `SET` (`RedisLuaScripts.java:37`) và key được nạp lại từ gRPC khi mất (`OrderServiceImpl.java:176-180`). Số trong Redis có thể lệch DB inventory giữa hai lần đồng bộ.

## Phụ lục B. Liên kết

- Thanh toán, VNPay, COD, hoàn tiền: [DAT_HANG_THANH_TOAN_02_THANH_TOAN.md](DAT_HANG_THANH_TOAN_02_THANH_TOAN.md)
- Bù trừ, saga, `CompensationTask`: [DAT_HANG_THANH_TOAN_03_ROLLBACK_SAGA.md](DAT_HANG_THANH_TOAN_03_ROLLBACK_SAGA.md)
- Outbox, Debezium, Kafka, consumer/producer: [DAT_HANG_THANH_TOAN_04_HE_THONG_SU_KIEN.md](DAT_HANG_THANH_TOAN_04_HE_THONG_SU_KIEN.md)
- Kịch bản thuyết trình gộp: [KICH_BAN_THUYET_TRINH_DAT_HANG_THANH_TOAN.md](KICH_BAN_THUYET_TRINH_DAT_HANG_THANH_TOAN.md)
