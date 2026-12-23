# Đặt hàng - Thanh toán (02): payment-service và VNPay

> Tài liệu giải thích sâu, dùng để ôn và trả lời phản biện. Mọi `file:dòng` đã được mở và đối chiếu với code ngày 2026-12-21.
> Bộ tài liệu gồm 4 file:
> [01 Order](DAT_HANG_THANH_TOAN_01_ORDER.md) · **02 Thanh toán (file này)** · [03 Rollback + Saga](DAT_HANG_THANH_TOAN_03_ROLLBACK_SAGA.md) · [04 Hệ thống sự kiện](DAT_HANG_THANH_TOAN_04_HE_THONG_SU_KIEN.md).
> File này không giải thích outbox/Debezium/Kafka (xem 04) và không giải thích vòng bù trừ xuyên service (xem 03); chỉ nêu phần payment-service tham gia.

Ký hiệu đường dẫn:
- `PSI` = `BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java`
- `PAY` = `BE/payment-service/src/main/java/com/ecommerce/paymentservice`
- `OS` = `BE/order-service/src/main/java/com/ecommerce/orderservice`

---

## 1. Nằm ở đâu trong bài toán, trả lời câu hỏi gì

payment-service trả lời một câu hỏi: **"đơn này đã được trả tiền chưa, và nếu phải trả lại tiền thì trả thế nào?"**. Service này:
- nhận yêu cầu thanh toán cho một đơn đã tạo ở order-service (VNPay hoặc COD);
- dựng link thanh toán VNPay có chữ ký;
- nhận kết quả từ VNPay (IPN + trình duyệt quay về), cập nhật bảng `payments`;
- phát sự kiện (`PaymentSuccessEvent`...) để order-service chuyển trạng thái đơn;
- hoàn tiền khi đơn bị hủy hoặc khi tiền về muộn.

Service này không quyết định trạng thái đơn. Nó chỉ ghi trạng thái **thanh toán** và phát sự kiện; order-service tự quyết định đơn đi tiếp hay không ([PaymentKafkaConsumer.java:53-87](../../BE/order-service/src/main/java/com/ecommerce/orderservice/event/consumer/PaymentKafkaConsumer.java#L53-L87)).

### Vì sao cổng thanh toán bên ngoài phải coi là không tin cậy

Cổng thanh toán nằm ngoài hệ thống, và kết quả thanh toán đến từ 2 đường mà ta không kiểm soát (trình duyệt khách và máy chủ VNPay). Hậu quả với thiết kế:

| Tình huống | Hệ quả nếu không phòng | Code phòng bằng gì |
|---|---|---|
| Callback **giả** hoặc bị sửa tham số (đổi `vnp_Amount`, đổi mã phản hồi) | Đơn được ghi "đã trả" dù chưa trả | Kiểm chữ ký HMAC-SHA512 trước mọi thao tác ([PSI:471-508](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L471-L508)); so số tiền với DB ([PSI:526-545](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L526-L545)) |
| Callback **lặp** (VNPay gọi lại, khách F5) | Phát sự kiện 2 lần, xác nhận đơn 2 lần | Chỉ xử lý khi Payment còn `PENDING`, ngược lại trả `02` ([PSI:551-578](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L551-L578)) |
| Callback đến **muộn** (sau khi lượt thanh toán đã hết hạn / đơn đã hủy) | Khách mất tiền mà đơn không còn | Chuyển `REFUND_PENDING` + tạo bản ghi Refund ([PSI:556-575](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L556-L575)) |
| Callback **không đến** (mạng, IPN không gọi được) | Payment kẹt `PENDING` mãi | Job quét lượt quá hạn và hỏi lại VNPay bằng `querydr` ([PSI:1004-1088](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1004-L1088)) |
| Trình duyệt khách **nói dối** (sửa tham số URL trang kết quả) | Trang báo "thành công" sai | FE không tin URL, hỏi lại server ([OrderDetailPage.jsx:14-15, 32-48](../../FE/src/features/profile/pages/OrderDetailPage.jsx#L14-L48)) |

Một điểm cần nhớ: trong code này **IPN và return URL là cùng một endpoint** (`GET /api/v1/public/payments/vnpay-callback`, [WebhookController.java:30](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/controller/WebhookController.java#L30)). `vnp_ReturnUrl` trỏ về endpoint đó ([PSI:1167](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1167), [application.yml:54](../../BE/payment-service/src/main/resources/application.yml#L54)); code phân biệt "trình duyệt" và "IPN" bằng header `Accept` ([WebhookController.java:64-66](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/controller/WebhookController.java#L64-L66)). Địa chỉ IPN do VNPay gọi được cấu hình bên merchant portal của VNPay, không nằm trong repo (chưa kiểm chứng giá trị thực).

---

## 2. Bức tranh luồng

### 2.1 VNPay thành công

```mermaid
sequenceDiagram
    autonumber
    participant FE as FE (Checkout / OrderDetail)
    participant GW as API Gateway
    participant PAY as payment-service
    participant ORD as order-service
    participant VNP as VNPay
    participant K as Kafka (outbox -> payment-events)

    FE->>GW: POST /payments/initiate {orderId, VNPAY}
    GW->>PAY: initiatePayment
    PAY->>PAY: khóa Redis payment:initiate:lock:{orderId}
    PAY->>ORD: GET /api/internal/orders/{id}/summary
    ORD-->>PAY: status, userId, finalAmount, paymentDeadline
    PAY->>PAY: lưu Payment PENDING, dựng URL ký HMAC-SHA512
    PAY-->>FE: redirectUrl
    FE->>VNP: window.location = redirectUrl
    VNP->>VNP: khách nhập thẻ / OTP
    par IPN (máy chủ VNPay)
        VNP->>PAY: GET vnpay-callback?vnp_... (Accept không phải text/html)
        PAY->>PAY: 97 > 01 > 04 > 02 > 00
        PAY->>K: PaymentSuccessEvent (qua outbox)
        PAY-->>VNP: {"RspCode":"00"}
    and Return URL (trình duyệt khách)
        VNP-->>FE: 302 về vnpay-callback?vnp_...
        FE->>PAY: GET vnpay-callback (Accept: text/html)
        PAY->>PAY: chạy cùng verifyVnPayCallback
        PAY-->>FE: 302 /order/{id}?paymentStatus=..&paymentResult=..
    end
    K->>ORD: PaymentSuccessEvent -> CONFIRMED
    FE->>GW: GET /payments/order/{id}/status (lặp tối đa 5 lần cách 2s, chỉ khi PENDING và !canRetry)
    GW->>PAY: getPaymentStatus
    PAY-->>FE: result = SUCCESS
```

Cách đọc: bước 10-13 (IPN) và 14-17 (return URL) có thể đến theo thứ tự bất kỳ. Cái đến sau gặp Payment đã `SUCCESS` nên chỉ nhận mã `02`, không phát sự kiện lần hai.

### 2.2 COD

```mermaid
sequenceDiagram
    autonumber
    participant FE as FE
    participant PAY as payment-service
    participant ORD as order-service
    participant K as Kafka

    FE->>PAY: POST /payments/initiate {orderId, COD}
    PAY->>ORD: GET summary (status, finalAmount)
    PAY->>PAY: amount <= hạn mức COD ? (mặc định 20.000.000)
    PAY->>PAY: lưu Payment PENDING (method COD)
    PAY->>K: PaymentCODConfirmedEvent (outbox)
    PAY-->>FE: redirectUrl = ""
    K->>ORD: PaymentCODConfirmedEvent -> CONFIRMED
    Note over PAY,ORD: Khi giao thành công, OrderDeliveredEvent -> Payment COD PENDING thành SUCCESS
```

### 2.3 Bảng trạng thái Payment (theo code)

Hằng số: [PSI:104-110](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L104-L110). Cột `status` dài 20 ký tự ([Payment.java:49-51](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/entity/Payment.java#L49-L51)).

| Trạng thái | Khi nào vào | Từ đâu | Ra đi đâu |
|---|---|---|---|
| `PENDING` | Vừa khởi tạo (VNPay hoặc COD) | [PSI:226, 239](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L226) | SUCCESS / FAILED / EXPIRED |
| `SUCCESS` | IPN `00`; querydr trả `00`; COD khi giao xong | [PSI:582](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L582), [PSI:400](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L400), [OrderKafkaConsumer.java:70](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/event/consumer/OrderKafkaConsumer.java#L70) | REFUND_PENDING, REFUNDED, PARTIALLY_REFUNDED |
| `FAILED` | VNPay báo mã khác `00`; đơn bị hủy khi lượt còn PENDING (`failureCode = ORDER_CANCELLED`) | [PSI:590-591](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L590), [PSI:1270-1271](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1270) | PENDING (thanh toán lại), REFUND_PENDING (tiền về muộn) |
| `EXPIRED` | Job quá hạn (15 phút) và VNPay xác nhận chưa/không thành công | [PSI:1072](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1072) | PENDING (thanh toán lại), REFUND_PENDING |
| `REFUND_PENDING` | Đơn hủy khi đã trả; hoặc tiền về muộn | [PSI:561](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L561), [PSI:1258](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1258) | REFUNDED (khi scheduler hoàn xong) |
| `REFUNDED` | Hoàn đủ số tiền | [PSI:756](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L756) | cuối |
| `PARTIALLY_REFUNDED` | Hoàn một phần | [PSI:756](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L756) | REFUND_PENDING (hoàn nốt phần còn lại) |

Trạng thái của bản ghi **Refund** (bảng riêng `refunds`): `PENDING` (chờ gửi VNPay hoặc lỗi tạm), `SUCCESS`, `PENDING_MANUAL` (VNPay từ chối, cần người xử lý) ([PSI:111-113](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L111-L113)).

Giá trị `result` mà FE nhận là phiên bản gom lại: `SUCCESS | FAILED | PENDING | REFUNDED | NOT_INITIATED`. `EXPIRED` và `FAILED` đều thành `FAILED`; `REFUND_PENDING`, `REFUNDED`, `PARTIALLY_REFUNDED` đều thành `REFUNDED` ([PSI:925-955](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L925-L955)).

---

## 3. Các cơ chế

### 3.1 Khởi tạo thanh toán

**Vấn đề.** Khách bấm 2 lần, hoặc 2 tab cùng khởi tạo, hoặc giá bị sửa phía client. Cần đúng một bản ghi Payment cho mỗi đơn, đúng số tiền.

**Cách code giải quyết** (`initiatePayment`, [PSI:115-278](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L115-L278)):

1. **Chuẩn hóa phương thức**: chỉ `VNPAY` và `COD`; phương thức khác bị từ chối ngay ([PSI:119, 416-423](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L416-L423), danh sách ở [PSI:96](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L96)).
2. **Khóa chống khởi tạo trùng** bằng Redis `SETNX` + TTL 15 giây; không lấy được khóa thì ném lỗi "đang xử lý":

```java
String payLockKey = "payment:initiate:lock:" + request.getOrderId();
String lockValue = UUID.randomUUID().toString();
Boolean acquired = stringRedisTemplate.opsForValue()
        .setIfAbsent(payLockKey, lockValue, PAYMENT_LOCK_TTL);
if (!Boolean.TRUE.equals(acquired)) {
    throw new IllegalStateException(
            "Payment initiation already in progress for order " + request.getOrderId() + ". Please try again.");
}
```
([PSI:128-136](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L128-L136); TTL 15s ở [PSI:60](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L60)). Khối `finally` chỉ xóa khóa khi giá trị còn là của mình, tránh xóa nhầm khóa của request khác sau khi TTL hết ([PSI:270-277](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L270-L277)).
3. **Hỏi order-service** (gọi mạng, nằm ngoài transaction DB) để lấy trạng thái đơn, chủ đơn, số tiền thật ([PSI:145-181](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L145-L181), `fetchOrderSummary` ở [PSI:280-288](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L280-L288)):
   - số tiền lấy từ `finalAmount` của order-service, **không tin** `amount` do client gửi ([PSI:181](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L181));
   - sai chủ đơn: `IllegalArgumentException` ([PSI:151-154](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L151-L154));
   - chỉ nhận đơn ở **`PENDING` hoặc `AWAITING_PAYMENT`**: thanh toán không phải chờ kho xong ([PSI:158-161](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L158-L161));
   - quá `paymentDeadline` (hạn giữ hàng của đơn): từ chối ([PSI:163-167](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L163-L167)). Order-service tính hạn này bằng `createdAt + 30 phút` ([InternalOrderController.java:95-98](../../BE/order-service/src/main/java/com/ecommerce/orderservice/controller/InternalOrderController.java#L95-L98), `PAYMENT_WINDOW_MINUTES = 30` ở [OrderExpiryScheduler.java:23](../../BE/order-service/src/main/java/com/ecommerce/orderservice/scheduler/OrderExpiryScheduler.java#L23)).
4. **`guardInFlightVnPayAttempt`**: nếu lượt VNPay trước còn PENDING thì hỏi VNPay trước khi tạo lượt mới (xem mục 3.7) ([PSI:200](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L200)).
5. **Transaction DB ngắn**, không có lời gọi mạng bên trong ([PSI:202-269](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L202-L269)):
   - `findByOrderIdWithLock` khóa pessimistic bản ghi Payment của đơn ([PSI:214](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L214), [PaymentRepository.java:28-30](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/repository/PaymentRepository.java#L28-L30)). Comment trong code nêu lý do: IPN có thể vừa ghi `SUCCESS` sau bước kiểm tra ở trên, nên kiểm tra lại trên bản ghi đã khóa ([PSI:211-213](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L211-L213)).
   - **`rejectIfAlreadySettled`**: Payment đã `SUCCESS` thì ném "đã thanh toán"; đã `REFUNDED`, `PARTIALLY_REFUNDED`, `REFUND_PENDING` thì ném "đã hoàn tiền" ([PSI:363-374](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L363-L374)).
   - **Tái sử dụng bản ghi**: nếu Payment đã có (PENDING / FAILED / EXPIRED) thì dùng lại, đổi `txnRef` mới, đặt lại `PENDING`, xóa `failureCode`, `gatewayTxnId`, ghi `attemptAt` mới ([PSI:215-230](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L215-L230)). Lý do: mỗi đơn một dòng `payments`; `attemptAt` để hạn của lượt mới tính từ lần khởi tạo gần nhất chứ không từ `createdAt` ([Payment.java:62-68](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/entity/Payment.java#L62-L68)).
   - Trước khi thay `txnRef`, lưu `txnRef` cũ vào `previousTxnRefs` ([PSI:218, 290-299](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L290-L299)) để xử lý IPN muộn của lượt cũ (mục 3.8).

**Bằng chứng**: các dòng nêu trên. Test đơn vị: `BE/payment-service/src/test/java/com/ecommerce/paymentservice/service/PaymentServiceImplTest.java` (có tồn tại; không mở từng ca).

### 3.2 COD

**Vấn đề.** COD không qua cổng, nên không có callback. Cần giới hạn rủi ro "bom hàng" (đơn giá trị lớn, khách không nhận) và vẫn báo cho order-service để đơn đi tiếp.

**Cách code giải quyết:**
- **Hạn mức COD**: `app.payment.cod-max-amount`, mặc định 20.000.000 ([PSI:89-91, 98](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L89-L98)). Giá trị này **không có trong `application.yml`** của payment-service (đã tìm `cod-max`), nên chạy bằng mặc định trong code trừ khi đặt biến môi trường. Vượt hạn mức thì từ chối ngay ([PSI:193-196](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L193-L196)). FE đọc hạn mức qua `GET /payments/config` ([PaymentController.java:92-96](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/controller/PaymentController.java#L92-L96)).
- **Sự kiện xác nhận COD**: Payment lưu `PENDING` (method COD) rồi ghi `PaymentCODConfirmedEvent` vào outbox trong **cùng transaction**:

```java
if (METHOD_COD.equalsIgnoreCase(request.getPaymentMethod())) {
    payment.setStatus(STATUS_PENDING);
    paymentRepository.save(payment);
    publishPaymentEvent("PaymentCODConfirmedEvent", payment, payment.getAmount(),
            "COD payment pending delivery");
    return PaymentInitiateResponse.builder()
            .paymentId(payment.getId()).txnRef(txnRef).redirectUrl("").build();
}
```
([PSI:246-259](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L246-L259); outbox ở [PSI:1349-1381](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1349-L1381)). Order-service nhận sự kiện này và chuyển đơn sang `CONFIRMED` ([PaymentKafkaConsumer.java:79-82](../../BE/order-service/src/main/java/com/ecommerce/orderservice/event/consumer/PaymentKafkaConsumer.java#L79-L82)). Tức đơn COD được xác nhận **ngay khi chọn COD**, chưa phải khi giao.
- **Khi giao xong**: payment-service nghe `OrderDeliveredEvent`; nếu Payment là COD và còn `PENDING` thì chuyển `SUCCESS` và ghi `paidAt` ([OrderKafkaConsumer.java:63-73](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/event/consumer/OrderKafkaConsumer.java#L63-L73)). Đường này không phát sự kiện nào.
- Job quá hạn **bỏ qua COD** ([PSI:1038-1041](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1038-L1041)).

### 3.3 Dựng URL VNPay và ký

**Vấn đề.** Khách có thể sửa tham số trên thanh địa chỉ (đổi số tiền). VNPay phải phát hiện được.

**Cách code giải quyết** (`buildVnPayUrl`, [PSI:1152-1211](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1152-L1211)):
- Tham số cho vào **`TreeMap`** để tự sắp theo tên (VNPay yêu cầu ký trên chuỗi đã sắp xếp) ([PSI:1153](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1153)).
- **Số tiền × 100** (VNPay dùng đơn vị nhỏ nhất): `vnp_Amount = amount * 100` ([PSI:1158-1160](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1158-L1160)).
- **Hạn của link**: mặc định `now + payment-expiry-minutes` (15 phút), nhưng không vượt hạn giữ hàng của đơn:

```java
LocalDateTime expireAt = now.plusMinutes(paymentExpiryMinutes);
if (orderDeadline != null && orderDeadline.isBefore(expireAt)) {
    // Không cho URL VNPay sống lâu hơn hạn giữ hàng của đơn (đơn hết hạn sẽ bị hủy).
    expireAt = orderDeadline;
}
vnpParams.put("vnp_ExpireDate", expireAt.format(formatter));
```
([PSI:1179-1184](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1179-L1184); `payment-expiry-minutes` ở [application.yml:61](../../BE/payment-service/src/main/resources/application.yml#L61)). Lý do: nếu link sống lâu hơn đơn thì khách trả tiền cho một đơn đã bị hủy.
- **Ký**: ghép `key=value` (value qua `URLEncoder`) theo thứ tự đã sắp, nối bằng `&`, rồi `HmacSHA512` với `vnpay.hash-secret`; cuối URL thêm `&vnp_SecureHash=` ([PSI:1186-1210](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1186-L1210), hàm HMAC [PSI:1213-1232](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1213-L1232)). Secret đọc từ cấu hình, không nằm trong tài liệu này.
- IP khách: IPv6 hoặc null thì thay bằng `127.0.0.1` ([PSI:1169-1174](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1169-L1174)).

**Vì sao sửa số tiền là vô ích**: đổi `vnp_Amount` làm chữ ký VNPay tính lại khác `vnp_SecureHash` nên VNPay từ chối. Muốn ký lại phải có hash secret, mà secret chỉ nằm ở server.

### 3.4 Callback / IPN: thứ tự kiểm tra

**Vấn đề.** Endpoint công khai (không cần đăng nhập, [SecurityConfig.java:28-29](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/config/SecurityConfig.java#L28-L29)) nên ai cũng gọi được. Phải từ chối giả mạo trước khi chạm DB, và xử lý lặp an toàn.

**Cách code giải quyết** (`verifyVnPayCallback`, [PSI:459-603](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L459-L603), chạy trong `@Transactional`):

| Thứ tự | Kiểm tra | Mã trả | Dòng |
|---|---|---|---|
| 1 | Thiếu `vnp_SecureHash` | `97` | [PSI:471-475](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L471-L475) |
| 2 | Tính lại HMAC-SHA512 trên mọi tham số `vnp_*` (trừ `vnp_SecureHash`, `vnp_SecureHashType`, giá trị rỗng), so với hash nhận được; lệch thì `97` | `97` | [PSI:477-508](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L477-L508) |
| 3 | Tìm Payment theo `vnp_TxnRef` (khóa ghi). Không thấy: thử tìm trong `previousTxnRefs` (lượt đã bị thay, mục 3.8). Vẫn không thấy | `01` | [PSI:510-524](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L510-L524) |
| 4 | `vnp_Amount` thiếu, không phải số, hoặc khác `amount × 100` trong DB | `04` | [PSI:526-545](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L526-L545) |
| 5 | Payment không còn `PENDING`: nếu là tiền về muộn thì xử lý riêng (mục 3.6), còn lại | `02` | [PSI:551-579](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L551-L579) |
| 6 | `vnp_ResponseCode = 00`: `SUCCESS` + `PaymentSuccessEvent`. Khác `00`: `FAILED` + `PaymentFailedEvent` | `00` | [PSI:581-602](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L581-L602) |

Thứ tự này có chủ đích: kiểm chữ ký đứng đầu để dữ liệu giả không chạm DB; kiểm số tiền trước kiểm trạng thái để một callback hợp lệ về chữ ký nhưng sai tiền (lỗi cấu hình, hoặc `txnRef` bị dùng sai) không làm đổi trạng thái.

Trích đoạn cốt lõi ở bước ký ([PSI:488-502](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L488-L502)):

```java
signData.append(entry.getKey());
signData.append('=');
// Spring URL-decodes params; re-encode to match VNPay's server-side hash computation
signData.append(URLEncoder.encode(entry.getValue(), StandardCharsets.UTF_8));
...
String computedHash = hmacSha512(vnpHashSecret, signData.toString());
boolean signatureValid = computedHash.equalsIgnoreCase(secureHash);
```

**Mã `02` và idempotency.** Khi VNPay (hoặc khách F5) gọi lại một callback đã xử lý, Payment đã không còn `PENDING` nên đi vào nhánh `02`, không phát thêm sự kiện. Đây là lớp chống trùng cho phía payment; số dòng outbox không đổi (đối chiếu bước D6b trong [KE_HOACH_DEMO_DAT_HANG_THANH_TOAN.md](KE_HOACH_DEMO_DAT_HANG_THANH_TOAN.md)). Nhờ khóa ghi ở `findByTxnRefWithLock` ([PSI:511](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L511)), nếu IPN và return URL đến **cùng lúc**, một bên phải chờ bên kia commit rồi mới thấy trạng thái mới.

**Log webhook.** Mỗi lần gọi ghi một dòng `webhook_logs` với `raw_payload`, `signature_valid`, `processed` ([PSI:1142-1150](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1142-L1150), [WebhookLog.java](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/entity/WebhookLog.java)):
- thiếu hash hoặc sai chữ ký: `signature_valid = false`, `processed = false` ([PSI:473, 506](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L473));
- đúng chữ ký nhưng không tìm thấy đơn / sai số tiền: `true / false` ([PSI:522, 529, 538, 543](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L522));
- xử lý được (kể cả `02`, kể cả thất bại ở cổng): `true / true`.

Đây là dấu vết để đối soát: cho thấy mọi callback giả đều bị ghi lại.

**Một điểm hay bị hỏi**: khi thanh toán **thất bại ở cổng** (mã khác `00`), code vẫn trả `00` cho VNPay ([PSI:601](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L601)). Mã trả VNPay nghĩa là "tôi đã nhận và xử lý xong thông báo", không phải "thanh toán thành công". Nếu trả lỗi thì VNPay sẽ gọi lại IPN nhiều lần.

### 3.5 Return URL (trình duyệt) và FE xác nhận kết quả

**Vấn đề.** URL quay về nằm trên trình duyệt khách nên có thể bị sửa (ví dụ đổi `paymentResult=SUCCESS`). Không được dùng nó để quyết định "đã trả".

**Cách code giải quyết:**
1. **Phía server (WebhookController)**: sau khi gọi `verifyVnPayCallback` (xử lý thật), nếu request có `Accept: text/html` thì redirect `302` về FE. Mã hiển thị lấy **theo trạng thái Payment trong DB**: `00` chỉ khi Payment là `SUCCESS`; còn lại là mã VNPay (ví dụ `24` = khách hủy) hoặc `99` ([WebhookController.java:64-96](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/controller/WebhookController.java#L64-L96)). Không tìm thấy Payment thì về `/profile` ([WebhookController.java:98-102](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/controller/WebhookController.java#L98-L102)). Comment ở [WebhookController.java:69-74](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/controller/WebhookController.java#L69-L74) nêu lỗi cũ: trước đây hiển thị thẳng `RspCode` nên khách hủy ở VNPay vẫn thấy "thành công".
2. **Phía FE (OrderDetailPage)**: có tham số `paymentStatus`/`paymentResult` chỉ để biết "vừa quay về từ VNPay"; kết quả luôn lấy từ `GET /payments/order/{id}/status`:

```js
// Vừa quay về từ VNPay: IPN có thể đến chậm vài giây -> hỏi lại server tối đa ~10 giây khi còn PENDING.
const poll = async () => {
  const info = await loadPaymentStatus();
  attempts += 1;
  if (info && info.result === "PENDING" && !info.canRetry && attempts < 5) {
    timer = setTimeout(poll, 2000);
  } else if (info) { orderApi.getOrder(orderId)...; }
};
```
([OrderDetailPage.jsx:14-15, 32-48](../../FE/src/features/profile/pages/OrderDetailPage.jsx#L32-L48)). Tối đa 5 lần, cách 2 giây.
3. **API trạng thái** (`getPaymentStatus`, [PSI:881-977](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L881-L977)): kiểm chủ đơn hoặc ADMIN/STAFF (chống IDOR, [PSI:900-903](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L900-L903)); trả `result`, `message`, `canRetry`, `canSwitchToCod`, `codMaxAmount`.

**Điều cần nói chính xác khi bị hỏi "IPN đến chậm thì sao"**: vì return URL **chạy cùng hàm xử lý** với IPN (mục 1), trong đường chạy bình thường Payment đã được ghi trạng thái trước khi trình duyệt được redirect. Vòng hỏi lại 5 lần là lớp dự phòng. Xem thêm Phụ lục A.7: vòng hỏi lại dừng sớm khi `canRetry = true`.

### 3.6 Thất bại ở cổng không hủy đơn: `canRetry` và `canSwitchToCod`

**Vấn đề.** Khách bấm "Hủy" ở VNPay, hoặc nhập sai OTP. Nếu hủy đơn ngay thì khách mất đơn vì một lần lỡ tay, kho phải trả lại hàng rồi lấy lại.

**Cách code giải quyết:**
- Thất bại ở cổng: Payment thành `FAILED`, phát `PaymentFailedEvent` kèm `failureType = GATEWAY_DECLINED`, `retryable = true` ([PSI:589-600](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L589-L600)). Lượt quá hạn: `failureType = ATTEMPT_EXPIRED` ([PSI:1075-1079](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1075-L1079)). Hai hằng số ở [PSI:100-101](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L100-L101).
- **order-service bỏ qua** hai loại này: chỉ ghi log, đơn vẫn chờ thanh toán; đơn bị hủy khi hết hạn giữ hàng 30 phút bởi `OrderExpiryScheduler` ([PaymentKafkaConsumer.java:53-60](../../BE/order-service/src/main/java/com/ecommerce/orderservice/event/consumer/PaymentKafkaConsumer.java#L53-L60)).
- API trạng thái báo cho FE được làm gì tiếp:

```java
boolean paymentRetryable = STATUS_FAILED.equals(st) || STATUS_EXPIRED.equals(st)
        || (STATUS_PENDING.equals(st) && GATEWAY_VNPAY.equalsIgnoreCase(p.getPaymentMethod()));
boolean canRetry = orderAwaitingPayment && paymentRetryable;
boolean canSwitchToCod = canRetry && p.getAmount() != null && p.getAmount().compareTo(codMaxAmount) <= 0;
```
([PSI:957-960](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L957-L960); `orderAwaitingPayment` ở [PSI:905-906](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L905-L906)). Đơn đã hủy thì `canRetry = false`.
- **Thanh toán lại / đổi COD**: FE gọi `POST /payments/order/{orderId}/retry` ([PaymentController.java:57-70](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/controller/PaymentController.java#L57-L70)). Endpoint này dựng một `PaymentInitiateRequest` rồi gọi lại **cùng** `initiatePayment`, nên mọi kiểm tra (chủ đơn, trạng thái đơn, hạn giữ hàng, hạn mức COD, khóa) áp dụng như lần đầu. FE: [OrderDetailPage.jsx:59-77](../../FE/src/features/profile/pages/OrderDetailPage.jsx#L59-L77), nút ở [OrderDetailPage.jsx:171-199](../../FE/src/features/profile/pages/OrderDetailPage.jsx#L171-L199).
- Cũng ở Checkout: nếu khởi tạo thanh toán lỗi sau khi đơn đã tạo, FE đưa khách tới trang đơn để thanh toán lại thay vì báo thất bại ([CheckoutPage.jsx:398-413](../../FE/src/features/checkout/pages/CheckoutPage.jsx#L398-L413)).

Nhánh "kiểu cũ" của order-service (PaymentFailedEvent không có `failureType` thì hủy đơn chưa trả, [PaymentKafkaConsumer.java:61-78](../../BE/order-service/src/main/java/com/ecommerce/orderservice/event/consumer/PaymentKafkaConsumer.java#L61-L78)) hiện không còn producer nào dùng: cả hai chỗ phát `PaymentFailedEvent` trong payment-service đều gắn `failureType` ([PSI:597, 1078](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L597)).

### 3.7 `querydr` trước khi thay lượt đang dở

**Vấn đề.** Khách đang ở trang VNPay (lượt A, `PENDING`), mở tab khác bấm "đổi sang COD" hoặc "thanh toán lại" (lượt B). Nếu thay `txnRef` ngay, khách vẫn có thể trả tiền ở lượt A; tiền đã trừ nhưng không còn bản ghi nào khớp.

**Cách code giải quyết** (`guardInFlightVnPayAttempt`, [PSI:376-414](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L376-L414)), chạy **ngoài** transaction:
1. Chỉ áp dụng khi Payment hiện tại là VNPay, `PENDING`, và lượt còn trong hạn (`attemptAt` chưa quá `payment-expiry-minutes`) ([PSI:387-394](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L387-L394)). Quá hạn thì link đã chết, không cần hỏi.
2. Gọi VNPay `querydr` ([PSI:1090-1140](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1090-L1140)): POST JSON ký HMAC-SHA512 theo chuỗi `RequestId|Version|Command|TmnCode|TxnRef|TransDate|CreateDate|IpAddr|OrderInfo` ([PSI:1104-1108](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1104-L1108)).
3. Kết quả:
   - `00` (đã trả): ghi `SUCCESS` + `PaymentSuccessEvent`, rồi **từ chối** tạo lượt mới bằng lỗi "đã được thanh toán" ([PSI:396-407](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L396-L407));
   - `01` (chưa xong), `02` (thất bại), `NOT_FOUND`: an toàn, cho tạo lượt mới ([PSI:413](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L413));
   - `null` (lỗi mạng hoặc IP chưa whitelist): ghi cảnh báo và **vẫn cho** tạo lượt mới, dựa vào `previousTxnRefs` để cứu nếu có IPN muộn ([PSI:408-412](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L408-L412)).

Cùng hàm `checkVnPayTransactionStatus` được job hết hạn dùng (mục 3.10). Gọi VNPay qua `standardRestTemplate` với timeout kết nối 3s, đọc 5s ([RestTemplateConfig.java:42-47](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/config/RestTemplateConfig.java#L42-L47)).

### 3.8 Lượt bị thay thế (superseded) và IPN muộn

**Vấn đề.** Trường hợp 3.7 trả về `null`, hoặc khách trả ở tab cũ ngay sau khi lượt mới được tạo. IPN của `txnRef` cũ sẽ đến, nhưng `payments.txn_ref` đã là mã mới, nên tra theo `txnRef` không ra (trả `01`, tiền mất dấu).

**Cách code giải quyết**: `previousTxnRefs` lưu danh sách `txnRef` cũ (phân tách bằng dấu phẩy, [Payment.java:70-76](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/entity/Payment.java#L70-L76)). Khi không tìm được theo `txnRef`, callback tra tiếp `findBySupersededTxnRefWithLock` (dùng `LIKE '%txnRef%'`, [PaymentRepository.java:24-26](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/repository/PaymentRepository.java#L24-L26)), rồi vào `handleSupersededVnPayCallback` ([PSI:307-361](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L307-L361)):

| Điều kiện | Xử lý | Dòng |
|---|---|---|
| IPN không phải `00` | Bỏ qua, ghi log, trả `00` | [PSI:309-315](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L309-L315) |
| Số tiền khác | Trả `04` | [PSI:316-321](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L316-L321) |
| `00`, đơn **chưa trả** (Payment hiện tại `PENDING`, kể cả đã đổi sang COD) | **Nhận lượt cũ làm giao dịch thành công**: gán lại `txnRef`, đổi method về VNPAY, `SUCCESS`, phát `PaymentSuccessEvent` | [PSI:328-346](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L328-L346) |
| `00`, đơn **đã trả bằng lượt khác** hoặc đã hủy | Tạo Refund `PENDING_MANUAL` ghi rõ mã giao dịch cũ + `vnp_TransactionNo`, để người xử lý hoàn tay | [PSI:348-360](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L348-L360) |

Lý do thiết kế: tiền đã bị trừ nên không được bỏ qua; ưu tiên cứu đơn nếu đơn còn cần thanh toán, nếu không thì phải có dấu vết để hoàn tiền.

### 3.9 Tiền về muộn: Payment `EXPIRED` / `FAILED` nhận IPN `00`

**Vấn đề.** Job đã đánh dấu `EXPIRED` (hoặc đơn bị hủy nên Payment thành `FAILED/ORDER_CANCELLED`), sau đó VNPay mới báo thành công (khách trả sát giờ, hoặc IPN trễ).

**Cách code giải quyết**: trong nhánh "Payment không còn `PENDING`", nếu mã `00` và trạng thái là `EXPIRED` hoặc `FAILED`:

```java
payment.setStatus(STATUS_REFUND_PENDING);
payment.setPaidAt(LocalDateTime.now());
paymentRepository.save(payment);
Refund refund = Refund.builder()
        .paymentId(payment.getId())
        .refundAmount(payment.getAmount())
        .reason("Auto-refund: Late payment received for expired/failed order")
        .status(STATUS_PENDING)
        .build();
refundRepository.save(refund);
```
([PSI:556-575](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L556-L575)). Trả `00` cho VNPay. Sau đó scheduler hoàn tiền (mục 3.10) gửi lệnh hoàn thật. Ý nghĩa: **mọi đồng tiền thu về mà không có đơn hợp lệ đều có một bản ghi Refund tương ứng**. Nhánh này không phát sự kiện nào ra ngoài.

### 3.10 Hoàn tiền tự động (chi tiết)

Đây là cơ chế hay bị hỏi nhất. Có 3 nguồn tạo Refund `PENDING` và một nơi duy nhất gửi lệnh hoàn cho VNPay (scheduler).

```mermaid
flowchart TD
    A[OrderCancelledEvent] --> B{Payment của đơn}
    B -->|SUCCESS / PARTIALLY_REFUNDED| C[Tính phần còn lại<br/>đã hoàn + đang chờ hoàn bị trừ ra]
    C -->|còn > 0| D[Payment = REFUND_PENDING<br/>tạo Refund PENDING phần còn lại]
    C -->|còn <= 0| Z[Bỏ qua, đã đủ]
    B -->|PENDING| E[Payment = FAILED<br/>failureCode = ORDER_CANCELLED]
    B -->|trạng thái khác| Y[Bỏ qua]
    B -->|không có Payment| X[Bỏ qua]
    L[IPN 00 trên Payment EXPIRED/FAILED] --> D2[Payment = REFUND_PENDING<br/>tạo Refund PENDING]
    D --> S
    D2 --> S
    S[Scheduler mỗi phút] --> G{Gọi VNPay refund}
    G -->|00| OK[Refund SUCCESS<br/>Payment REFUNDED<br/>RefundCompletedEvent]
    G -->|91, 99, lỗi mạng| R[giữ Refund PENDING<br/>lần sau thử lại]
    G -->|mã khác| M[Refund PENDING_MANUAL<br/>cần người xử lý]
```

**a) `initiateAutoRefund`** (kích hoạt bởi `OrderCancelledEvent` trong [OrderKafkaConsumer.java:55-62](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/event/consumer/OrderKafkaConsumer.java#L55-L62); hàm ở [PSI:1234-1280](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1234-L1280)), `@Transactional`:
- Khóa ghi bản ghi Payment theo đơn (chống hoàn trùng khi nhận sự kiện lặp) ([PSI:1237-1238](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1237-L1238)).
- `SUCCESS` hoặc `PARTIALLY_REFUNDED`: cộng các Refund `SUCCESS` và `PENDING` hiện có, hoàn **phần còn lại**; còn `<= 0` thì bỏ qua. Đây là tính idempotent: nhận 2 lần `OrderCancelledEvent` chỉ tạo một Refund ([PSI:1243-1267](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1243-L1267)). Đổi Payment sang `REFUND_PENDING`.
- `PENDING` (khách chưa trả, ví dụ COD hoặc VNPay đang dở): **không có tiền để hoàn**, đổi `FAILED` với `failureCode = ORDER_CANCELLED` ([PSI:1268-1272](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1268-L1272)). Nếu sau đó VNPay báo thành công muộn cho lượt này thì rơi vào mục 3.9 và được hoàn.
- Trạng thái khác hoặc không có Payment: ghi log, bỏ qua ([PSI:1273-1279](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1273-L1279)).

**b) `processPendingRefunds`** (scheduler mỗi phút gọi, [PaymentScheduler.java:43-60](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/scheduler/PaymentScheduler.java#L43-L60); hàm ở [PSI:1282-1343](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1282-L1343)). Với mỗi Refund `PENDING`:
1. **Ngoài transaction**: đọc Payment, nếu method là VNPay thì gọi `callVnPayRefundApi` (người tạo là `system-scheduler`); COD thì không gọi cổng ([PSI:1294-1309](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1294-L1309)).
2. **Trong transaction ngắn**: khóa lại Refund và Payment, kiểm tra Refund **vẫn còn `PENDING`** (nếu đã bị instance khác xử lý thì bỏ qua), tính lại hoàn đủ hay một phần, rồi `applyGatewayResult` ([PSI:1311-1338](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1311-L1338)).
3. Lỗi ở một Refund được bắt riêng, không chặn các Refund còn lại ([PSI:1339-1341](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1339-L1341)).

**c) Kết quả từ cổng** (`callVnPayRefundApi`, [PSI:767-838](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L767-L838), và `applyGatewayResult`, [PSI:734-761](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L734-L761)):

| Kết quả | Phân loại | Refund | Payment |
|---|---|---|---|
| `vnp_ResponseCode = 00` | thành công | `SUCCESS` + `gatewayRefundId` | `REFUNDED` (hoặc `PARTIALLY_REFUNDED`) + phát `RefundCompletedEvent` |
| `91` (không tìm thấy GD), `99`, không có phản hồi, exception, timeout | **lỗi tạm** (`retryable`) | giữ `PENDING`, ghi lý do thử lại | giữ nguyên `REFUND_PENDING`; phút sau thử lại |
| Mã khác (ví dụ `94` đã xử lý, `95` không đủ điều kiện) | **bị từ chối** | `PENDING_MANUAL` | giữ nguyên `REFUND_PENDING` |

Phân loại lỗi tạm/từ chối: [PSI:828-833, 834-837](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L828-L837); quyết định trạng thái Refund: [PSI:736-752](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L736-L752). Lý do tách `PENDING_MANUAL` khỏi `PENDING`: scheduler chỉ lấy `PENDING` ([PSI:1284](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1284)), nên một yêu cầu bị từ chối không bị gửi lặp vô hạn ([PSI:111-112](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L111-L112)).

**Chỉ phát `RefundCompletedEvent` khi tiền thật sự đã đi**: comment ở [PSI:728-733](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L728-L733) nêu rõ yêu cầu này; code phát sự kiện chỉ khi `refund.status = SUCCESS` ([PSI:755-760](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L755-L760)).

**d) Chữ ký lệnh hoàn tiền** khác chữ ký tạo link: ghép bằng dấu `|` theo thứ tự `RequestId|Version|Command|TmnCode|TransactionType|TxnRef|Amount|TransactionNo|TransactionDate|CreateBy|CreateDate|IpAddr|OrderInfo`, `TransactionType` là `02` (hoàn toàn phần) hoặc `03` (hoàn một phần) ([PSI:773-792](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L773-L792)). `RequestId` mới mỗi lần gọi ([PSI:770](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L770)).

**e) Hoàn tay của admin** (`POST /api/v1/admin/payments/refund`, chỉ `ROLE_ADMIN`, [AdminPaymentController.java:30-41](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/controller/AdminPaymentController.java#L30-L41)) dùng `processRefund` ([PSI:605-689](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L605-L689)): cùng mẫu "gọi cổng ngoài transaction, ghi DB trong transaction ngắn dưới khóa". Nếu VNPay đã hoàn nhưng kiểm tra lại dưới khóa thất bại (admin khác vừa hoàn), code vẫn ghi Refund kèm mã giao dịch hoàn và ghi chú "cần đối soát" thay vì ném lỗi làm mất dấu ([PSI:650-670](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L650-L670)).

**f) Hoàn COD**: Payment COD đã `SUCCESS` (đã giao, thu tiền) mà bị hoàn hàng thì cũng đi qua `initiateAutoRefund`; ở scheduler, COD không có lời gọi cổng nên `gatewayResult = null` và Refund được coi là hoàn thành "xác nhận thủ công ngoài hệ thống" ([PSI:736-738, 1306-1309](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L736-L738)).

### 3.11 Sự kiện payment phát ra

Tất cả đi qua `publishPaymentEvent` → bảng `outbox_events` **trong cùng transaction** với thay đổi Payment ([PSI:1345-1381](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1345-L1381)); Debezium đẩy lên topic `payment-events` (xem file 04). Payload có `eventId`, `eventType`, `orderId`, `paymentId`, `userId`, `email`, `amount`, `message` và các trường thêm.

| Sự kiện | Phát khi | Order-service làm gì |
|---|---|---|
| `PaymentSuccessEvent` | IPN `00`; querydr `00`; nhận lượt cũ (superseded) | Đơn thành `CONFIRMED` |
| `PaymentCODConfirmedEvent` | Chọn COD | Đơn thành `CONFIRMED` |
| `PaymentFailedEvent` (`GATEWAY_DECLINED`) | VNPay báo thất bại / khách hủy | Bỏ qua, đơn vẫn chờ |
| `PaymentFailedEvent` (`ATTEMPT_EXPIRED`) | Job hết hạn lượt | Bỏ qua, đơn vẫn chờ |
| `RefundCompletedEvent` | Refund `SUCCESS` ([PSI:758](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L758)) | Order-service không xử lý trong consumer đã mở (`PaymentKafkaConsumer` chỉ có 3 nhánh, [PaymentKafkaConsumer.java:53-87](../../BE/order-service/src/main/java/com/ecommerce/orderservice/event/consumer/PaymentKafkaConsumer.java#L53-L87)); các consumer khác xem file 04 |

Chiều ngược lại payment **nghe** `order-events`: `OrderCancelledEvent` (hoàn tiền) và `OrderDeliveredEvent` (COD thành `SUCCESS`) ([OrderKafkaConsumer.java:27-87](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/event/consumer/OrderKafkaConsumer.java#L27-L87)). Ack thủ công ([application.yml:27](../../BE/payment-service/src/main/resources/application.yml#L27)).

### 3.12 Các scheduler của payment và khóa Redis

Ba job ở [PaymentScheduler.java](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/scheduler/PaymentScheduler.java), mỗi job giành khóa Redis `SETNX` kèm TTL trước khi chạy; không giành được thì bỏ qua lượt đó:

| Job | Cron | Khóa (TTL) | Việc |
|---|---|---|---|
| `cleanupExpiredPayments` | mỗi 5 phút ([:25](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/scheduler/PaymentScheduler.java#L25)) | `scheduler:lock:cleanupExpiredPayments` (4 phút, [:27-28](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/scheduler/PaymentScheduler.java#L27-L28)) | Quét Payment `PENDING` quá hạn |
| `processPendingRefunds` | mỗi phút ([:44](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/scheduler/PaymentScheduler.java#L44)) | `scheduler:lock:processPendingRefunds` (45 giây, [:46-47](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/scheduler/PaymentScheduler.java#L46-L47)) | Gửi lệnh hoàn (mục 3.10) |
| `cleanupOutboxEvents` | 02:00 hằng ngày ([:63](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/scheduler/PaymentScheduler.java#L63)) | `scheduler:lock:cleanupOutboxEvents` (10 phút, [:66-67](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/scheduler/PaymentScheduler.java#L66-L67)) | Xóa dòng outbox cũ hơn 2 ngày ([:75-76](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/scheduler/PaymentScheduler.java#L75-L76)) |

Khóa không được giải phóng thủ công mà để TTL hết; TTL ngắn hơn chu kỳ cron nên lượt kế tiếp lấy được khóa. Mục đích: chạy nhiều bản payment-service thì mỗi lượt chỉ một bản làm việc.

**Job hết hạn lượt** (`cancelExpiredPayments`, [PSI:1004-1088](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1004-L1088)):
- Lấy Payment `PENDING` có `coalesce(attemptAt, createdAt)` cũ hơn 15 phút ([PSI:1006-1008](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1006-L1008), [PaymentRepository.java:38-40](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/repository/PaymentRepository.java#L38-L40)).
- Với VNPay: hỏi `querydr` **ngoài transaction**, rồi trong transaction ngắn khóa lại bản ghi và **kiểm tra lại còn `PENDING`** ([PSI:1013-1036](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1013-L1036)).
- `00` → `SUCCESS` + `PaymentSuccessEvent` (không đánh `EXPIRED` oan); `01`, `02`, `NOT_FOUND` → `EXPIRED` + `PaymentFailedEvent(ATTEMPT_EXPIRED)`; kết quả không rõ (`null`) → **bỏ qua**, để lượt sau xử lý, tránh đánh hỏng nhầm ([PSI:1044-1069](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1044-L1069)).
- Lượt hết hạn **không hủy đơn** ([PSI:1075-1079](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1075-L1079)).

---

## 4. Câu hỏi hội đồng hay hỏi và trả lời

**1. "Làm sao biết callback đến từ VNPay chứ không phải khách tự gõ?"**
Mỗi callback có `vnp_SecureHash` = HMAC-SHA512 của các tham số `vnp_*` đã sắp xếp, ký bằng hash secret chỉ merchant và VNPay biết. Server tính lại và so; lệch thì trả `97`, ghi `webhook_logs` với `signature_valid = false`, không chạm Payment ([PSI:477-508](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L477-L508)).

**2. "Khách sửa `vnp_Amount` trên thanh địa chỉ thì sao?"**
Hai tầng. Trên link đi: chữ ký tính trên cả `vnp_Amount` nên VNPay từ chối ([PSI:1186-1210](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1186-L1210)). Trên callback về: ngoài chữ ký còn so `vnp_Amount` với `amount × 100` trong DB, lệch thì `04` ([PSI:526-545](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L526-L545)). Số tiền gốc lấy từ order-service, không từ client ([PSI:169-181](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L169-L181)).

**3. "VNPay gọi IPN hai lần thì có xác nhận đơn hai lần không?"**
Không. Lần hai gặp Payment không còn `PENDING`, trả `02`, không phát sự kiện ([PSI:551-578](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L551-L578)). Nếu hai request đến đồng thời, khóa ghi ở `findByTxnRefWithLock` ([PSI:511](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L511)) buộc một bên chờ bên kia commit.

**4. "IPN không bao giờ đến thì đơn có kẹt không?"**
Có hai lớp cứu. Một là return URL chạy cùng `verifyVnPayCallback` nên trình duyệt quay về cũng cập nhật Payment ([WebhookController.java:41](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/controller/WebhookController.java#L41)). Hai là job 5 phút quét lượt `PENDING` quá 15 phút và hỏi `querydr`: đã trả thì ghi `SUCCESS`, chưa thì `EXPIRED` ([PSI:1004-1088](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1004-L1088)). Hạn chế: nếu cả IPN lẫn trình duyệt đều không đến, Payment chỉ được sửa khi job chạy, tức tới 15-20 phút sau.

**5. "Khách thanh toán thất bại thì đơn có bị hủy không? Kho thì sao?"**
Không hủy. Payment thành `FAILED`, order-service bỏ qua sự kiện `GATEWAY_DECLINED`/`ATTEMPT_EXPIRED`, đơn vẫn giữ hàng 30 phút để khách thanh toán lại hoặc đổi COD ([PaymentKafkaConsumer.java:53-60](../../BE/order-service/src/main/java/com/ecommerce/orderservice/event/consumer/PaymentKafkaConsumer.java#L53-L60)). Hết 30 phút `OrderExpiryScheduler` mới hủy (chi tiết file 01/03).

**6. "Khách đổi sang COD khi vừa trả xong ở tab VNPay cũ thì sao?"**
Trước khi tạo lượt mới, code gọi `querydr` cho lượt đang dở; nếu đã `00` thì ghi `SUCCESS` và từ chối đổi ([PSI:396-407](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L396-L407)). Nếu `querydr` lỗi mạng, vẫn cho đổi nhưng `txnRef` cũ được giữ trong `previousTxnRefs`, nên IPN muộn của tab cũ được nhận làm thanh toán thành công (nếu đơn còn chờ) hoặc tạo Refund thủ công (nếu đơn đã trả bằng lượt khác) ([PSI:307-361](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L307-L361)).

**7. "Khách đã trả mà đơn bị hủy thì tiền đi đâu?"**
`OrderCancelledEvent` → `initiateAutoRefund`: Payment `SUCCESS` → `REFUND_PENDING` + tạo Refund `PENDING` cho phần còn lại ([PSI:1241-1267](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1241-L1267)). Mỗi phút scheduler gửi lệnh hoàn cho VNPay; thành công thì `REFUNDED` + `RefundCompletedEvent` ([PSI:734-761](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L734-L761)).

**8. "VNPay lỗi hoặc sập lúc hoàn tiền thì sao?"**
Lỗi mạng, timeout, mã `91`/`99` được xem là lỗi tạm: Refund giữ `PENDING`, phút sau thử lại, tiền không bị coi là đã hoàn ([PSI:743-747, 828-837](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L743-L747)). Bị từ chối rõ ràng thì `PENDING_MANUAL` để người xử lý, không lặp vô hạn ([PSI:748-752](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L748-L752)).

**9. "Hoàn tiền bị gọi hai lần thì có trả hai lần không?"**
Có nhiều chặn: `initiateAutoRefund` giữ khóa ghi và tính phần còn lại bằng cách trừ cả Refund `PENDING` ([PSI:1243-1255](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1243-L1255)); scheduler khóa Refund và kiểm tra lại `PENDING` trước khi ghi kết quả ([PSI:1314-1325](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1314-L1325)); khóa Redis để chỉ một instance chạy mỗi lượt. Với VNPay thì giới hạn còn do cổng; xem Phụ lục A.9 về thứ tự gọi cổng trước khóa.

**10. "Vì sao thanh toán nhận đơn `PENDING` mà không đợi kho xác nhận?"**
Thiết kế chọn: khách trả tiền song song với việc kho trừ hàng, không chờ nhau. Payment chỉ nhận `PENDING` hoặc `AWAITING_PAYMENT` ([PSI:158-161](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L158-L161)). Nếu kho thất bại sau khi khách đã trả thì phải hoàn tiền qua vòng bù trừ (file 03).

**11. "Tại sao dùng Redis lock khi đã có khóa pessimistic trong DB?"**
Khóa pessimistic (`findByOrderIdWithLock`) chỉ khóa **dòng đã tồn tại**. Lần khởi tạo đầu tiên của đơn chưa có dòng nào để khóa, nên cần khóa Redis theo `orderId` để hai request đầu không cùng tạo dòng ([PSI:122-136, 214](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L122-L136)). Cột `order_id` không có ràng buộc `unique` ở entity ([Payment.java:24](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/entity/Payment.java#L24)); xem Phụ lục A.8.

**12. "Có gọi API cổng thanh toán trong transaction DB không?"**
Không. Gọi order-service, `querydr` và lệnh hoàn tiền đều nằm ngoài transaction; sau đó mở transaction ngắn để ghi và kiểm tra lại dưới khóa ([PSI:139-143, 202-206, 631-639, 1294-1312](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L139-L143)). Mục đích: không giữ kết nối DB và khóa trong lúc chờ mạng. Ngoại lệ có chủ đích: `verifyVnPayCallback` là `@Transactional` toàn hàm nhưng không gọi mạng bên trong.

---

## Phụ lục A. Hạn chế đã biết (không nói chủ động)

Chỉ ghi dữ kiện. Dùng khi hội đồng hỏi trúng.

1. **Thiếu thông điệp cho mã `04` ở phản hồi IPN.** `WebhookController` chỉ có các case `00`, `97`, `01`, `02`; mã `04` rơi vào `default` và trả `"Message": "Unknown error"` (`RspCode` vẫn là `04`) ([WebhookController.java:46-62](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/controller/WebhookController.java#L46-L62)).
2. **payment-service không dùng circuit breaker hay Feign.** Gọi order-service và VNPay qua `RestTemplate`; chỉ có timeout kết nối 3s, đọc 5s ([RestTemplateConfig.java:25-47](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/config/RestTemplateConfig.java#L25-L47)); không tìm thấy `resilience4j`/`feign` trong `payment-service/src/main` và `pom.xml`. Circuit breaker `payment-service-cb` chỉ có ở API Gateway, bọc các request tới payment-service ([application.yml gateway:77-85](../../BE/api-gateway/src/main/resources/application.yml#L77-L85), timeout 30s ở [:226-227](../../BE/api-gateway/src/main/resources/application.yml#L226-L227)).
3. **IPN không lọc IP VNPay.** Endpoint công khai ([SecurityConfig.java:28-29](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/config/SecurityConfig.java#L28-L29)); IP chỉ được ghi log, không dùng để chặn ([WebhookController.java:35-40](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/controller/WebhookController.java#L35-L40)). Bảo vệ duy nhất là chữ ký.
4. **Chạy `localhost` thì VNPay không gọi được IPN.** `vnp_ReturnUrl` mặc định `http://localhost:8080/...` ([application.yml:54](../../BE/payment-service/src/main/resources/application.yml#L54)). Return URL vẫn chạy được vì do trình duyệt khách gọi; IPN thì máy chủ VNPay phải tới được địa chỉ công khai (cấu hình IPN trên portal VNPay: chưa kiểm chứng).
5. **Hash tính lại bị ghi vào log khi lệch chữ ký.** `log.warn("VNPAY signature mismatch. SecureHash={}, Computed={}", ...)` in cả hash tính lại ([PSI:505](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L505)). So sánh hash dùng `equalsIgnoreCase`, không phải so sánh hằng thời gian ([PSI:502](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L502)).
6. **Tiền về muộn không phát sự kiện và không xét trạng thái đơn.** Nhánh [PSI:556-575](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L556-L575) luôn chuyển `REFUND_PENDING`, kể cả khi đơn tương ứng vẫn còn chờ thanh toán (không hỏi order-service). Chỉ `EXPIRED` và `FAILED` vào nhánh này.
7. **Vòng hỏi lại của FE dừng sớm khi `canRetry = true`.** Vòng chỉ lặp khi `result === "PENDING" && !info.canRetry` ([OrderDetailPage.jsx:40](../../FE/src/features/profile/pages/OrderDetailPage.jsx#L40)). Payment VNPay đang `PENDING` mà đơn còn `PENDING/AWAITING_PAYMENT` thì `canRetry = true` ([PSI:957-959](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L957-L959)), nên vòng dừng ở lần đầu và giao diện hiện nút thanh toán lại ([OrderDetailPage.jsx:171](../../FE/src/features/profile/pages/OrderDetailPage.jsx#L171)). Chưa chạy thực tế tình huống này.
8. **Không có ràng buộc duy nhất theo `order_id`.** Entity chỉ khai `unique` cho `txn_ref` ([Payment.java:24, 33](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/entity/Payment.java#L33)); schema do `ddl-auto: update` sinh ([application.yml:18](../../BE/payment-service/src/main/resources/application.yml#L18)). Một Payment mỗi đơn được bảo đảm bằng khóa Redis TTL 15s ([PSI:60, 128-131](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L128-L131)) và khóa dòng.
9. **Lệnh hoàn gửi VNPay trước khi khóa Refund.** Trong `processPendingRefunds`, `callVnPayRefundApi` chạy ở [PSI:1306-1309](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1306-L1309), còn khóa và kiểm tra lại `PENDING` ở [PSI:1314-1325](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1314-L1325). Khóa Redis scheduler TTL 45s ([PaymentScheduler.java:47](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/scheduler/PaymentScheduler.java#L47)), duyệt tuần tự nhiều Refund với timeout 5s mỗi lời gọi. Hành vi VNPay khi nhận hai lệnh hoàn cho cùng giao dịch: chưa kiểm chứng (code xem mã `94` là bị từ chối, [PSI:828-830](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L828-L830)).
10. **Refund `PENDING_MANUAL` không có đường tiếp tục trong code.** Scheduler chỉ lấy `PENDING` ([PSI:1284](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1284)); endpoint admin chỉ nhận Payment `SUCCESS` hoặc `PARTIALLY_REFUNDED` ([PSI:613-616](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L613-L616)) trong khi Payment của Refund đó đang `REFUND_PENDING`. Tìm `PENDING_MANUAL` trong BE/FE chỉ thấy trong payment-service (service, controller, DTO, test); FE không có. Chú thích trường `status` ở [Refund.java:35](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/entity/Refund.java#L35) vẫn ghi `PENDING, SUCCESS, FAILED`, không có `PENDING_MANUAL`.
11. **Dữ liệu cho lệnh hoàn/`querydr` có thể không khớp bản ghi gốc của VNPay** (chưa kiểm chứng với sandbox):
    - Payment được xác nhận qua `querydr` không lưu `gatewayTxnId` ([PSI:399-404, 1049-1051](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L399-L404)); lệnh hoàn khi đó gửi `vnp_TransactionNo` rỗng ([PSI:778](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L778)).
    - `vnp_TransactionDate` của lệnh hoàn lấy từ `paidAt`, là thời điểm server xử lý callback ([PSI:581-583, 781-782](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L781-L782)), không phải `vnp_CreateDate` đã gửi trong link.
    - `querydr` dùng `attemptAt` làm `vnp_TransDate` ([PSI:1100](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1100)); `attemptAt` và `vnp_CreateDate` được lấy bằng hai lần gọi `now()` riêng ([PSI:230, 240, 1176](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1176)).
12. **Hoàn COD tự hoàn tất không có lệnh gửi đi đâu.** Với Payment COD, Refund `PENDING` được scheduler chuyển `SUCCESS` và phát `RefundCompletedEvent` mà không có thao tác tiền nào được xác nhận ([PSI:736-738, 1306-1309](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L736-L738)).
13. **`gatewayTxnId` và `gatewayResponse` bị ghi đè trước khi kiểm tra trạng thái.** Hai dòng [PSI:548-549](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L548-L549) chạy trước nhánh `02`, nên một callback lặp (đã qua kiểm chữ ký và số tiền) ghi đè hai trường này trên bản ghi đã `SUCCESS` khi transaction commit.
14. **Trường cấu hình/biến không dùng.** `kafkaTemplate`, `paymentTopic`, `vnpayExpiryHours` được khai báo nhưng không được dùng trong `PaymentServiceImpl` ([PSI:53, 74-75, 86-87](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L74-L75)); hạn link VNPay thật sự dùng `payment-expiry-minutes` (15 phút) ([PSI:1179](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/service/impl/PaymentServiceImpl.java#L1179)), không phải `vnpay.expiry-hours`.
15. **COD `SUCCESS` khi giao không phát sự kiện.** [OrderKafkaConsumer.java:68-73](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/event/consumer/OrderKafkaConsumer.java#L68-L73) đổi trạng thái và ghi thẳng bằng repository, không qua outbox.
16. **Payment-service bỏ gói tin không đọc được.** JSON hỏng hoặc thiếu `eventType`/`orderId` thì consumer `ack` và bỏ ([OrderKafkaConsumer.java:37-50](../../BE/payment-service/src/main/java/com/ecommerce/paymentservice/event/consumer/OrderKafkaConsumer.java#L37-L50)). Order-service ở chiều ngược lại ném lỗi ([PaymentKafkaConsumer.java:33-44](../../BE/order-service/src/main/java/com/ecommerce/orderservice/event/consumer/PaymentKafkaConsumer.java#L33-L44)).
17. **Đơn đã `SHIPPED` thì sự kiện thất bại từ kho bị bỏ qua**: thuộc phạm vi file 03; chưa được kiểm chứng trong lần viết này.
