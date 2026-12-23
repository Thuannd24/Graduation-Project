# Đặt hàng + Thanh toán: 4 slide core (bản chữ)

Deck: https://claude.ai/artifact/2XQi327hHfXnpEM29jdyty (4 slide chiếu; slide 5 đã ẩn, ghi vị trí code, chỉ mở khi hội đồng hỏi).
Kế hoạch và nhật ký: `KE_HOACH_SLIDE_CORE_DAT_HANG_THANH_TOAN.md`.

Slide **không có số đo**. Mỗi ý trên slide là một cơ chế có trong code; vị trí code ghi ở cuối mỗi slide dưới đây.

Viết tắt đường dẫn (trong `BE/`):
`OSI` = `order-service/.../service/impl/OrderServiceImpl.java`,
`PSI` = `payment-service/.../service/impl/PaymentServiceImpl.java`,
`IDS` = `inventory-service/.../service/InventoryDeductService.java`,
`compose` = `docker-compose.yml`.

---

## Slide 1 · Bài toán

**Một đơn hàng đi qua 4 service: 3 cam kết phải giữ**

Luồng (trái → phải):
Khách đặt hàng *(qua API Gateway, có khóa chống bấm trùng)* → **order-service** *(giữ hàng nhanh ở Redis, lưu đơn)*
→ **inventory-service** *(trừ kho thật, ghi sổ kho)* → **payment-service** *(tạo link, nhận kết quả thanh toán)*
→ **VNPay** *(hệ thống bên ngoài, không tin mặc định)*.

> **Khó ở đâu:** mỗi service một database, nối với nhau qua Kafka, nên không có một transaction chung để rollback cả chuỗi.

| Cam kết 1 · Saga | Cam kết 2 · Outbox + CDC | Cam kết 3 · Callback VNPay |
|---|---|---|
| **Hỏng giữa chừng thì tự hoàn tác** | **Đã ghi đơn thì sự kiện không mất** | **Tiền ghi nhận đúng một lần, đúng số** |
| Bước nào lỗi, các bước trước được bù lại: trả kho, trả voucher, hoàn tiền. | Kể cả khi Kafka sập lúc khách đang đặt hàng. | Callback giả, bị sửa hay gửi lặp đều không ghi nhận sai. |

*Chân trang: Phân hệ Đặt hàng + Thanh toán · ArecoX · MariaDB, Redis, Kafka, Debezium*

**Lời thoại:**
Phần em phụ trách là đặt hàng và thanh toán. Một đơn hàng đi qua bốn service: order-service nhận đơn và giữ hàng nhanh ở Redis, inventory-service trừ kho thật, payment-service tạo link và nhận kết quả, cuối cùng là VNPay, một hệ thống bên ngoài nên em không tin mặc định. Cái khó là mỗi service có database riêng và nói chuyện với nhau qua Kafka, nên không có một transaction chung để rollback cả chuỗi như trong một database. Vì vậy em đặt ra ba cam kết. Một: hỏng ở bước nào thì các bước trước được bù lại, đó là Saga. Hai: đơn đã ghi thì sự kiện không được mất, kể cả khi Kafka sập, đó là Outbox kết hợp Debezium. Ba: tiền chỉ được ghi nhận một lần và đúng số, dù callback bị giả, bị sửa hay bị gửi lặp. Ba slide tiếp theo, mỗi slide một cam kết và cơ chế trong code bảo đảm nó.

---

## Slide 2 · Saga bù trừ

**Saga: hỏng ở bước nào, kho cũng được trả lại**

Đường đi đúng:
1. Giữ hàng ở Redis: script Lua đọc, so, trừ trong một bước
2. Lưu đơn: `PENDING`, ghi sự kiện tạo đơn
3. Kho trừ thật: sổ kho ghi `DEDUCT`, tồn 10 → 8
4. Chờ thanh toán: `AWAITING_PAYMENT`, giữ hàng 30 phút
5. **Đã thanh toán: `CONFIRMED`**

Đường bù trừ:
**4 nguồn** (Khách hủy đơn · Quá hạn 30 phút chưa trả · Kho thật thiếu hàng · Lỗi sau khi lưu đơn)
→ **`OrderCancelledEvent`** (một sự kiện bù trừ chung cho cả 4 nguồn)
→ **Kho trả lại: `RELEASE` 8 → 10** (voucher, điểm lỗi thì tự thử lại mỗi 5 phút).

> **Thiết kế có chủ đích:** khách bấm Hủy ở VNPay thì đơn **chưa** bị hủy. Hàng được giữ đủ 30 phút để khách trả lại hoặc đổi sang COD; hết hạn thì hệ thống tự bù.

| **30 phút** | **1 lần** |
|---|---|
| giữ hàng chờ trả tiền; quá hạn thì job mỗi 5 phút tự hủy | kho trả lại cho mỗi đơn; sự kiện lặp không cộng thêm |

*Chân trang: order-service, inventory-service, payment-service · Saga kiểu choreography qua Kafka*

**Lời thoại:**
Đây là đường đi đúng của một đơn: giữ hàng nhanh ở Redis bằng script Lua để hai người không tranh được cùng một món, lưu đơn ở trạng thái chờ, inventory-service trừ kho thật và ghi sổ, rồi đơn chờ thanh toán, trả xong thì xác nhận. Khi hỏng, em không rollback như một database mà phát một sự kiện bù trừ chung là OrderCancelledEvent. Có bốn nguồn phát ra nó: khách tự hủy, quá 30 phút chưa trả tiền, kho thật không đủ hàng, hoặc lỗi xảy ra sau khi đã lưu đơn như áp voucher thất bại. Nhận sự kiện này, kho cộng lại số đã trừ và ghi dòng RELEASE; voucher và điểm được trả lại, nếu service khuyến mãi đang sập thì việc đó vào hàng đợi và thử lại mỗi 5 phút. Một điểm em thiết kế có chủ đích: khách bấm Hủy ở trang VNPay thì đơn chưa bị hủy, vì khách thường đổi ý hoặc muốn đổi sang COD; hàng được giữ đủ 30 phút, hết hạn thì hệ thống tự bù. Kho chỉ trả lại một lần cho mỗi đơn: trước khi cộng, nó kiểm tra sổ kho đã có dòng RELEASE của đơn đó chưa, nên Kafka giao lặp cũng không cộng hai lần. Không có bộ điều phối trung tâm: các service phối hợp với nhau qua sự kiện Kafka.

**Nằm ở đâu trong code:**

| Ý trên slide | Vị trí |
|---|---|
| Lua giữ hàng một bước | `OSI:207-232` (key `product:stock:{productId}:{variantId}`) |
| Kho trừ thật, ghi `DEDUCT` | `IDS:41-53` kiểm trùng, rồi trừ và ghi sổ; báo lại → đơn `AWAITING_PAYMENT` (`InventoryKafkaConsumer.java:48` bên order) |
| Nguồn 1: khách hủy | `OrderController.java:79-90` |
| Nguồn 2: quá hạn 30 phút | `OrderExpiryScheduler.java:23` (30 phút), `:30` (chạy mỗi 5 phút), `:42-44` → `OSI:875-903`, lý do `PAYMENT_TIMEOUT` (`OSI:888`) |
| Nguồn 3: kho thật thiếu hàng | `DAT_HANG_THANH_TOAN_03_ROLLBACK_SAGA.md` §5c |
| Nguồn 4: lỗi sau khi lưu đơn | `OSI:390-451` |
| Kho trả lại đúng 1 lần | `IDS:134-145`: đã có `RELEASE` của đơn thì không cộng nữa |
| Voucher, điểm thử lại mỗi 5 phút | bảng `compensation_tasks`, `CompensationRetryScheduler.java:31-32` |
| Hủy ở VNPay không hủy đơn | `PSI:589-601` ghi `FAILED`, phát `PaymentFailedEvent` với `failureType = GATEWAY_DECLINED` → `PaymentKafkaConsumer.java:54-60` giữ đơn |
| Trạng thái đơn | `OrderStatusMachine.java:11-17, 38-39` |

---

## Slide 3 · Outbox + CDC

**Kafka sập: đơn vẫn tạo được, sự kiện không mất**

Luồng:
**order-service** *(lưu đơn và dòng `outbox_events`; không gọi Kafka)* → **Binlog MariaDB** *(ghi lại mọi dòng vừa thêm)*
→ **Debezium** *(đọc binlog, biến dòng outbox thành message)* → **Kafka** *(topic `order-events`, key = mã đơn: đúng thứ tự)*
→ **inventory-service** *(trừ kho, ghi sổ; sự kiện lặp không trừ thêm)*.

Dải dưới luồng: **Trong request của khách** (chỉ khối order-service) | **Sau khi commit, chạy nền**: Kafka sập thì chờ, lên lại thì đọc tiếp từ vị trí đã lưu.

| **Không gọi Kafka** | **Không bỏ sót** | **Đúng thứ tự** | **Không trừ hai lần** |
|---|---|---|---|
| để ghi đơn: Kafka sập, đơn vẫn lưu, khách vẫn đặt được | vị trí đọc binlog lưu trong Kafka; lên lại thì đọc tiếp | key = mã đơn: sự kiện của một đơn vào cùng partition | kho xem sổ của đơn trước khi trừ; sự kiện lặp không trừ thêm |

*Chú thích: Debezium chỉ theo dõi bảng `outbox_events` và chỉ bắt dòng thêm mới; dọn bảng không sinh sự kiện.*
*Chân trang: Debezium 2.5 · EventRouter · topic order-events, payment-events*

**Lời thoại:**
Cam kết thứ hai: đơn đã ghi thì sự kiện không được mất. Nếu order-service lưu đơn xong rồi mới gửi Kafka, mà Kafka sập đúng lúc đó, thì đơn có mà kho không bao giờ biết. Em dùng Transactional Outbox: trong request của khách, order-service chỉ ghi vào database của chính nó, gồm đơn và một dòng trong bảng outbox_events; không gọi Kafka. Debezium đọc binlog của MariaDB, thấy dòng outbox mới thì biến nó thành message trên topic order-events, key là mã đơn nên các sự kiện của cùng một đơn luôn đúng thứ tự. Inventory-service nhận và trừ kho; nếu Kafka giao lặp, sổ kho đã có dòng của đơn đó nên không trừ thêm. Nếu Kafka sập: khách vẫn đặt được vì request không chạm tới Kafka, các dòng outbox nằm chờ trong database; Kafka lên lại thì Debezium đọc tiếp binlog từ vị trí đã lưu, nên không sự kiện nào bị bỏ sót.

*Chỉ nói khi bị hỏi:* lúc tạo đơn có hai transaction liền nhau, lưu đơn rồi mới ghi sự kiện, vì bước áp voucher và điểm gọi sang service khác phải nằm ngoài transaction. Nếu service chết đúng giữa hai bước, job hết hạn 30 phút sẽ hủy đơn và trả kho. Các thao tác đổi trạng thái khác thì đơn và dòng outbox nằm trong cùng một transaction.

**Nằm ở đâu trong code:**

| Ý trên slide | Vị trí |
|---|---|
| Ghi dòng outbox | `OSI:1636-1643` (`saveOutboxEvent`) |
| Tạo đơn = 2 transaction | Có voucher: lưu đơn `OSI:288-295` → voucher, điểm `:299-329` → ghi sự kiện `:332-334`. Không voucher: `:338-345` → `:349-361` → `:363-365` |
| Debezium Connect | `compose:72-98` |
| Đăng ký 2 connector, EventRouter, chỉ bắt INSERT, key = `aggregate_id` | `compose:100-196` (`skipped.operations: u,d,t`) |
| Kho không trừ hai lần | `IDS:41-53` |
| Payment cũng đi qua outbox | `PSI:1349-1381` (`publishPaymentEvent`) |

---

## Slide 4 · Callback VNPay

**Callback VNPay: 3 cửa kiểm, ghi nhận đúng một lần**

Luồng:
**Nhận callback** *(IPN hay trình duyệt đều vào một endpoint)* → **Cửa 1 · Chữ ký** *(HMAC-SHA512, khóa bí mật. Sai: 97)*
→ **Cửa 2 · Số tiền** *(khớp số tiền của lượt. Sai: 04)* → **Cửa 3 · Trạng thái** *(lượt còn chờ. Đã xử lý: 02)*
→ **Ghi nhận · 00** *(SUCCESS + sự kiện outbox, cùng 1 transaction)*.

| Tình huống | Hệ thống xử lý | Sự kiện phát thêm |
|---|---|---|
| Thanh toán thành công | Qua đủ 3 cửa → 00, đơn chuyển `CONFIRMED` | 1 |
| VNPay gọi lại y hệt | Cửa 3 chặn → 02, không ghi lại lần hai | 0 |
| Nhiều callback đến cùng lúc | Khóa dòng thanh toán: một cái ghi nhận, còn lại 02 | 1 |
| Sửa số tiền trên URL | Cửa 1 chặn → 97, dữ liệu không đổi | 0 |
| Mất redirect (khách đóng tab) | Job 5 phút hỏi lại VNPay cho lượt treo quá 15 phút | 1, khi VNPay xác nhận đã trả |

*Chú thích: IPN từ máy chủ VNPay và lượt trình duyệt quay về dùng chung endpoint, nên cả hai đều phải qua đủ 3 cửa.*
*Chân trang: payment-service · /api/v1/public/payments/vnpay-callback*

**Lời thoại:**
Cam kết thứ ba là về tiền. VNPay báo kết quả qua callback, và em coi mọi callback là không đáng tin cho tới khi qua đủ ba cửa. Cửa một là chữ ký: em tính lại HMAC-SHA512 trên toàn bộ tham số bằng khóa bí mật chỉ server biết; ai sửa dù một chữ số, kể cả số tiền, đều trả mã 97. Cửa hai là số tiền: phải khớp đúng số tiền của lượt thanh toán đó, sai thì 04. Cửa ba là trạng thái: lượt phải còn đang chờ; nếu đã xử lý rồi thì trả 02 và không phát thêm sự kiện nào, nên VNPay gọi lại bao nhiêu lần cũng chỉ ghi nhận một lần. Qua đủ ba cửa, em ghi SUCCESS và dòng sự kiện vào outbox trong cùng một transaction. Bản ghi thanh toán được khóa dòng trong lúc xử lý, nên nhiều callback đến cùng lúc thì chỉ một cái được ghi nhận, các cái sau thấy lượt đã xử lý và nhận 02. Callback từ máy chủ VNPay và lượt trình duyệt quay về dùng chung một endpoint, nên cả hai đều phải qua ba cửa. Nếu khách đóng tab và callback không về, cứ 5 phút một job hỏi lại VNPay cho các lượt treo quá 15 phút.

**Nằm ở đâu trong code** (thứ tự kiểm thật trong `verifyVnPayCallback`):

| Bước | Trả | Vị trí |
|---|---|---|
| Cả hàm là một transaction | | `PSI:459-461` (`@Transactional`) |
| Cửa 1 · chữ ký | 97 "Invalid Signature" | `PSI:471-508`; thông điệp `WebhookController.java:50-51` |
| Tìm lượt theo `vnp_TxnRef`, **khóa dòng** | 01 | `PSI:510-524` (`findByTxnRefWithLock` ở `:511`) |
| Cửa 2 · số tiền (`vnp_Amount` = số tiền × 100) | 04 | `PSI:526-545` |
| Cửa 3 · lượt còn `PENDING` | 02 "Order already paid" | `PSI:551-579`, trả về trước khi ghi outbox |
| Ghi nhận | 00, `SUCCESS` + `PaymentSuccessEvent` | `PSI:581-588` |
| VNPay báo thất bại hoặc khách hủy | 00 (đã nhận), `FAILED`, đơn giữ nguyên | `PSI:589-601` |
| Endpoint chung, trả redirect hay JSON theo header `Accept` | | `WebhookController.java:30-41, 64-110`; return-url trỏ vào chính endpoint backend: `payment-service/.../application.yml:54` |
| Mất redirect: hỏi lại VNPay (QueryDR) | | `PaymentScheduler.java:25-26` (mỗi 5 phút) → `PSI:1004-1069` |

---

## Phụ lục A. Câu hỏi hay gặp (trả lời ngắn)

**1. Sao không dùng orchestrator hay Camunda cho Saga?**
Chuỗi chỉ có ba service và mỗi bước là một phản ứng rõ ràng với một sự kiện: kho nghe `OrderCreatedEvent`, đơn nghe kết quả kho và kết quả thanh toán. Choreography qua Kafka đủ dùng và không thêm một điểm chết tập trung. Camunda trong hệ thống chỉ dùng ở promotion-service, không nằm trong luồng đặt hàng.

**2. Khách bấm Hủy ở VNPay, sao đơn không bị hủy?**
Lượt thanh toán ghi `FAILED`, sự kiện mang `failureType = GATEWAY_DECLINED, retryable = true` (`PSI:589-601`). order-service thấy loại lỗi này thì giữ đơn (`PaymentKafkaConsumer.java:54-60`). Khách thường đổi ý, nhập sai OTP hoặc muốn đổi sang COD; hủy ngay thì mất hàng đang giữ. Hết 30 phút mà chưa trả thì job tự hủy và trả kho.

**3. Hạn 15 phút và hạn 30 phút khác nhau thế nào?**
- 15 phút là hạn của **một lượt thanh toán** (`PSI:83-84`, `application.yml:61`). Hết hạn thì chỉ lượt đó thành `EXPIRED` (`PSI:1072-1079`), đơn vẫn còn, khách được tạo lượt mới.
- 30 phút là hạn **giữ hàng của đơn** (`OrderExpiryScheduler.java:23`). Hết hạn mà chưa trả thì đơn bị hủy, kho được trả lại.

**4. Tạo đơn có nằm trong một transaction không?**
Không: là hai transaction liền nhau (xem Slide 3, "Nằm ở đâu"). Lý do: áp voucher và điểm gọi sang service khác qua mạng; giữ transaction database trong lúc chờ mạng sẽ khóa kết nối. Lưới an toàn cho khe giữa hai bước là job hết hạn 30 phút. Các lần đổi trạng thái khác (hủy, hết hạn, xác nhận, giao) thì đơn và sự kiện cùng một transaction.

**5. Sao dùng Debezium mà không viết job quét bảng outbox?**
Debezium đọc binlog nên không phải quét bảng định kỳ, sự kiện đi gần như ngay khi commit. Vị trí đọc được Kafka Connect lưu lại, nên sập rồi lên lại thì đọc tiếp đúng chỗ. Connector chỉ bắt dòng thêm mới (`skipped.operations: u,d,t`), nên job dọn bảng outbox lúc 2 giờ sáng (`OutboxCleanupScheduler.java:22`) không sinh sự kiện giả.

**6. Sửa số tiền trên URL sao ra 97 chứ không ra 04?**
`vnp_Amount` nằm trong chuỗi được ký, nên sửa nó thì chữ ký sai trước, bị chặn ngay ở cửa 1. Muốn chạm cửa 2 phải ký lại bằng khóa bí mật, mà khóa chỉ server biết.

**7. Slide ghi 3 cửa, code có thêm bước nào?**
Giữa cửa 1 và cửa 2 còn bước tìm lượt theo `vnp_TxnRef` (không thấy thì trả 01) và khóa dòng thanh toán (`PSI:510-524`). Slide gộp vào để dễ nhìn.

**8. Tiền về sau khi lượt đã hết hạn thì sao?**
VNPay báo thành công cho lượt đã `EXPIRED` hoặc `FAILED` → ghi `REFUND_PENDING` và tạo lệnh hoàn tiền tự động (`PSI:551-575`). Tiền của khách không bị giữ mà không có đơn.

**9. Chạy localhost thì VNPay gọi IPN về được không?**
Không, vì VNPay không gọi được vào máy local. Kết quả vẫn về qua lượt trình duyệt quay về: return-url trỏ thẳng vào endpoint callback của backend, đi qua đủ 3 cửa. Nếu cả lượt đó cũng mất, job QueryDR hỏi lại VNPay.

**10. Hai người cùng mua món cuối cùng?**
Script Lua trên Redis đọc, so và trừ trong một bước nguyên tử (`OSI:207-232`), nên chỉ một người giữ được. Nếu Redis lệch với kho thật, inventory-service kiểm lại trong MariaDB; thiếu hàng thì đơn bị hủy qua `OrderCancelledEvent`, đã trả tiền thì được hoàn.

**11. Đơn bị hủy trước khi kho kịp trừ thì sao?**
Kho thấy đơn chưa có dòng `DEDUCT`: ghi một dòng đánh dấu `CANCEL_RECEIVED`, trả lại số đã giữ trên Redis sau khi commit (`IDS:151-185`). Nếu sự kiện tạo đơn đến muộn sau đó thì kho thấy dòng đánh dấu và không trừ nữa (`IDS:56-62`).

**12. QueryDR trả kết quả không rõ thì sao?**
Job **không** hủy lượt thanh toán, chờ lần chạy sau (`PSI:1063-1067`), để tránh đánh dấu hỏng một giao dịch có thể đã trả tiền.

---

## Phụ lục B. Giới hạn đã biết (không tự nêu; chỉ trả lời khi bị hỏi)

1. **Khe giữa hai transaction lúc tạo đơn.** Service chết sau khi lưu đơn mà chưa ghi sự kiện → đơn đứng ở `PENDING`, kho MariaDB chưa trừ, Redis đã giữ hàng. Job 30 phút sẽ hủy đơn; kho ghi `CANCEL_RECEIVED` và trả Redis (`IDS:151-185`). Hàng bị giữ oan tối đa khoảng 35 phút.
2. **Đơn nhiều món bị Kafka giao lặp.** Bước kiểm trùng dùng truy vấn trả về một dòng (`findByOrderIdAndTransactionType`), trong khi đơn nhiều món có nhiều dòng `DEDUCT`. Truy vấn báo lỗi nên message vào DLT. Tồn kho **không** bị trừ thêm vì transaction rollback, nhưng message trong DLT phải xử lý tay. Đơn một món không bị.
3. **Checkout từ giỏ có một lần gửi thẳng Kafka.** Sau khi đơn đã lưu, bước xóa giỏ gửi `CartUpdatedEvent`. Đây là dữ liệu hành vi, không phải sự kiện nghiệp vụ (`OSI:372-374` → `CartServiceImpl.java:403` → `CartEventProducer.java:56`). Khi Kafka sập, lần gửi này có thể chờ tới 60 giây theo mặc định `max.block.ms` của thư viện (chưa đo). Đơn vẫn lưu, chỉ phản hồi chậm. "Mua ngay" không đi qua bước này.
4. **QueryDR chưa chạy thử với sandbox VNPay.** Cơ chế có trong code (`PSI:1004-1069`), nhưng chưa có lần chạy thật nào để làm bằng chứng.
5. **Chưa có số đo hiệu năng.** Slide chỉ nêu cơ chế. Độ trễ CDC và thời gian bắt kịp sau khi Kafka lên lại chưa đo. Nếu bị hỏi, trả lời thẳng là chưa đo; cách đo đã viết sẵn ở `KE_HOACH_SLIDE_CORE_DAT_HANG_THANH_TOAN.md` §4–§5.
