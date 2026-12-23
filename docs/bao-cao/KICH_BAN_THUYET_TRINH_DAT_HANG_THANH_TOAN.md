# Kịch bản thuyết trình, bản 2: module đặt hàng + thanh toán khác gì TMĐT thông thường

> **Thời lượng:** khoảng 6 phút nói · **Người nghe:** hội đồng bảo vệ, thiên về hệ thống/backend
>
> **Luận điểm một câu:** TMĐT thông thường được một transaction của một cơ sở dữ liệu bảo vệ (tạo đơn, trừ kho, ghi
> thanh toán, lỗi thì rollback hết). Module này không có thứ đó: đơn, kho, thanh toán nằm ở **3 service với 3 schema
> riêng**, cộng một cổng thanh toán bên ngoài. Vì vậy mỗi bảo đảm (**đúng tiền, đúng kho, không mất sự kiện, tự sửa khi
> lỗi**) đều phải có một cơ chế được thiết kế riêng.

Cách dùng file này:
- **Mục 1**: bảng so sánh, dùng làm slide.
- **Mục 2**: 5 đặc trưng, tính năng kéo theo, thời lượng, bước demo tương ứng.
- **Mục 3**: lời thoại.
- **Phụ lục A**: file:dòng để mở khi bị hỏi.
- **Phụ lục B**: hạn chế đã biết. **Không nói chủ động.**

Bản toàn hệ thống: [KICH_BAN_THUYET_TRINH_TOAN_HE_THONG.md](KICH_BAN_THUYET_TRINH_TOAN_HE_THONG.md).

Tài liệu giải thích sâu (để ôn và trả lời phản biện):
[01 Đặt hàng](DAT_HANG_THANH_TOAN_01_ORDER.md) ·
[02 Thanh toán](DAT_HANG_THANH_TOAN_02_THANH_TOAN.md) ·
[03 Rollback phân tán + Saga](DAT_HANG_THANH_TOAN_03_ROLLBACK_SAGA.md) ·
[04 Hệ thống sự kiện](DAT_HANG_THANH_TOAN_04_HE_THONG_SU_KIEN.md).
Các bước demo D1-D8: [KE_HOACH_DEMO_DAT_HANG_THANH_TOAN.md](KE_HOACH_DEMO_DAT_HANG_THANH_TOAN.md) mục 3.

---

## 1. TMĐT thông thường ↔ module này

| Vấn đề | TMĐT thông thường | Module đặt hàng + thanh toán của ArecoX |
|---|---|---|
| Tạo đơn + trừ kho + thanh toán | 1 transaction, lỗi thì rollback | Saga qua Kafka giữa order, inventory, payment; mỗi bước có bước bù |
| Gửi sự kiện | Gọi trực tiếp, hoặc không cần | Outbox + Debezium: sự kiện ghi cùng dữ liệu, không mất khi Kafka lỗi; khóa = mã đơn nên đúng thứ tự |
| Nhận trùng sự kiện | Không xảy ra | Máy trạng thái chỉ đi tới + sổ giao dịch kho; sự kiện trùng hoặc trễ bị bỏ qua |
| Nhiều người tranh món cuối | Khóa dòng DB cho từng request | Redis Lua kiểm tra-và-trừ nguyên tử, chặn ngay trong request; DB vẫn là nguồn sự thật |
| Giá, phí ship | Thường nhận từ form | Server tự tính; client chỉ gửi mã sản phẩm, biến thể, số lượng |
| Bấm đặt hàng 2 lần | Ra 2 đơn | Idempotency-Key: cùng khóa thì trả lại đúng đơn cũ |
| Cổng thanh toán | Tin kết quả trả về | Kiểm chữ ký, số tiền, trạng thái; callback lặp không ghi thêm; tiền về muộn tự hoàn |
| Lỗi giữa chừng | Rollback | 1 luồng hủy dùng chung cho 6 nguồn; tác vụ bù thất bại được thử lại tự động |

---

## 2. Năm đặc trưng và tính năng kéo theo

| # | Đặc trưng | Tính năng kéo theo | Giây | Demo |
|---|---|---|---|---|
| Đ1 | 3 service, 3 schema, không transaction chung | Saga; Outbox + Debezium; máy trạng thái chỉ đi tới; consumer thử lại rồi đưa vào DLT | 70 | D4 (outbox + Kafka UI), D5 (giao trùng) |
| Đ2 | Tranh chấp kho lúc đông | Redis Lua trừ nguyên tử từng món, thiếu thì hoàn các món đã trừ; DB khóa dòng theo thứ tự cố định; đồng bộ Redis hằng đêm | 60 | D3 (hai người tranh món cuối) |
| Đ3 | Không tin client | Server tính giá (gRPC) và phí ship; mã người dùng lấy từ token; Idempotency-Key + cache kết quả 15 phút | 50 | D1 (bấm trùng), D2 (sửa phí ship) |
| Đ4 | Cổng thanh toán là bên ngoài | Ký HMAC-SHA512; callback kiểm chữ ký → đơn → số tiền → trạng thái; frontend hỏi lại server; link không sống quá hạn giữ hàng; thất bại không hủy đơn; tiền về muộn tự hoàn | 70 | D6 (sửa chữ ký, gửi lại callback) |
| Đ5 | Lỗi giữa chừng phải tự sửa | 1 luồng hủy cho 6 nguồn → trả kho, voucher, điểm, tự hoàn VNPay; `compensation_tasks` thử lại 5 phút/lần, tối đa 10 lần | 50 | D7 (hết hạn tự hủy), D8 (service sập) |

Cộng mở đầu 40s và kết 20s: khoảng 360 giây, tức 6 phút. Lời thoại mục 3 dài khoảng 870 âm tiết (đếm bằng
`wc -w`); nói 150-170 âm tiết/phút thì mất khoảng 5-6 phút. Nên bấm giờ khi tập.

---

## 3. Lời thoại

### Mở đầu (40 giây)

"Phần em phụ trách là module đặt hàng và thanh toán. Ở một trang thương mại điện tử thông thường, đặt hàng là một
transaction: tạo đơn, trừ kho, ghi thanh toán, lỗi ở đâu thì rollback hết.

Trong ArecoX, ba việc đó thuộc ba service với ba schema dữ liệu riêng: order, inventory, payment, cộng thêm cổng thanh
toán bên ngoài là VNPay. Không còn rollback chung. Câu hỏi của module là: làm sao vẫn đúng tiền, đúng kho, không mất sự
kiện, và khi lỗi giữa chừng thì hệ thống tự sửa. Em trả lời bằng năm đặc trưng."

### Đ1. Không có transaction chung (70 giây)

"Đặc trưng thứ nhất: không có transaction chung, nên các service phối hợp theo kiểu saga bằng sự kiện.

Khi khách đặt hàng, order-service lưu đơn ở trạng thái chờ xử lý và ghi một dòng vào bảng outbox. Em không gửi thẳng
lên Kafka, vì nếu lưu đơn xong mà gửi lỗi, đơn sẽ tồn tại mà không service nào biết. Debezium đọc binlog của bảng outbox
và đẩy lên topic order-events, khóa là mã đơn, nên mọi sự kiện của một đơn vào cùng một partition và giữ đúng thứ tự.

Inventory-service nhận sự kiện, khóa các dòng tồn kho, trừ kho, ghi sổ giao dịch rồi báo kết quả. Payment-service xử lý
thanh toán. Trạng thái đơn đi theo một máy trạng thái chỉ cho phép bước hợp lệ: sự kiện đến trễ hoặc đến hai lần bị bỏ
qua, không làm đơn lùi trạng thái. Consumer lỗi thì thử lại, quá số lần thì sự kiện vào dead-letter topic để xử lý tay."

### Đ2. Tranh chấp kho lúc đông (60 giây)

"Đặc trưng thứ hai: tranh chấp kho lúc đông. Nếu nhiều người cùng bấm mua món cuối mà chỉ kiểm tra trong cơ sở dữ liệu,
hệ thống sẽ tạo hàng loạt đơn rồi hủy dần.

Em đặt một lớp chặn trước bằng Redis. Với mỗi món, một script Lua kiểm tra và trừ số lượng trong một thao tác nguyên tử,
nên hai request không thể cùng thấy 'còn một'. Món nào thiếu thì các món đã trừ trước đó được cộng trả lại, và khách nhận
thông báo hết hàng ngay trong request, trước khi có đơn.

Redis không phải nguồn sự thật. Con số cuối cùng do inventory-service quyết định dưới khóa dòng trong cơ sở dữ liệu,
khóa theo thứ tự cố định để tránh deadlock, và Redis được đồng bộ lại từ cơ sở dữ liệu mỗi đêm. Redis chỉ làm việc chặn
sớm những yêu cầu chắc chắn thất bại."

### Đ3. Không tin client (50 giây)

"Đặc trưng thứ ba: không tin dữ liệu từ client. Yêu cầu đặt hàng chỉ mang mã sản phẩm, mã biến thể và số lượng. Giá lấy
từ product-service qua gRPC, phí vận chuyển do server tính. Nếu ai đó sửa request để gửi phí ship bằng không, đơn vẫn
tính đúng phí. Mã người dùng lấy từ token, không lấy từ body.

Mỗi lần bấm đặt hàng còn mang một Idempotency-Key. Server giữ khóa bằng SETNX trong Redis và lưu kết quả mười lăm phút.
Mạng chập chờn, khách bấm hai lần hay trình duyệt gửi lại, đều chỉ ra một đơn."

### Đ4. Cổng thanh toán là bên ngoài (70 giây)

"Đặc trưng thứ tư: cổng thanh toán nằm ngoài hệ thống, nên không tin hoàn toàn. Link VNPay được ký HMAC-SHA512, và thời
hạn của link không bao giờ dài hơn hạn giữ hàng của đơn.

Khi VNPay gọi lại, server kiểm tra theo thứ tự: chữ ký, đơn có tồn tại không, số tiền có khớp không, rồi mới tới trạng
thái. Callback lặp lại nhận mã 'đã xử lý' và không ghi gì thêm. Trang kết quả ở frontend không tin tham số trên URL mà
hỏi lại trạng thái từ server.

Hai tình huống biên được xử lý riêng. Thanh toán thất bại không hủy đơn: khách được thanh toán lại hoặc đổi sang COD.
Còn tiền về muộn, khi lượt thanh toán đã hết hạn, thì hệ thống tự tạo yêu cầu hoàn tiền chứ không giữ tiền của khách."

### Đ5. Lỗi giữa chừng phải tự sửa (50 giây)

"Đặc trưng cuối: lỗi giữa chừng phải tự sửa. Có sáu đường dẫn tới hủy đơn: khách hủy, quá ba mươi phút không thanh toán,
kho báo thiếu, hàng hoàn về, webhook vận chuyển và admin. Tất cả đi chung một luồng: phát sự kiện hủy qua outbox, kho
hoàn số lượng, voucher và điểm được trả lại. Nếu khách đã trả qua VNPay, payment-service tự tạo yêu cầu hoàn tiền, một
scheduler gửi đi mỗi phút.

Nếu một bước bù cần gọi service khác mà thất bại, ví dụ promotion-service đang sập, bước đó được ghi vào bảng
compensation_tasks và thử lại mỗi năm phút, tối đa mười lần."

### Kết (20 giây)

"Tóm lại, hệ thống thông thường được transaction của cơ sở dữ liệu bảo vệ. Module của em không có thứ đó, nên mỗi bảo
đảm (đúng tiền, đúng kho, không mất sự kiện, tự sửa khi lỗi) đều phải thiết kế bằng một cơ chế cụ thể. Sau đây em demo
bốn cơ chế: bấm trùng, tranh món cuối, outbox, và VNPay."

---

## Phụ lục A. Bằng chứng code

Viết tắt: `OS` = `BE/order-service/src/main/java/com/ecommerce/orderservice`,
`IS` = `BE/inventory-service/src/main/java/com/ecommerce/inventoryservice`,
`PAY` = `BE/payment-service/src/main/java/com/ecommerce/paymentservice`.

| Đặc trưng | Điều nói trong lời thoại | File:dòng |
|---|---|---|
| Đ1 | Lưu đơn rồi ghi outbox | `OS/service/impl/OrderServiceImpl.java:338-365` |
| Đ1 | Debezium EventRouter, khóa = aggregate_id (mã đơn) | `BE/docker-compose.yml:121-157` |
| Đ1 | Bảng chuyển trạng thái hợp lệ | `OS/support/OrderStatusMachine.java:37-45` |
| Đ1 | Chuyển trạng thái sai thì bỏ qua (cảnh báo log) | `OS/service/impl/OrderServiceImpl.java:905-925` |
| Đ1 | Thử lại 2 lần cách 2s, rồi đưa vào `<topic>.DLT` | `OS/config/KafkaConfig.java:61-68` |
| Đ1 | Kho: chống trùng, khóa dòng, ghi sổ, publish sau commit | `IS/service/InventoryDeductService.java:40-128` |
| Đ2 | Script Lua kiểm tra-và-trừ (-1 thiếu cache, -2 thiếu hàng) | `OS/config/RedisLuaScripts.java:24-43` |
| Đ2 | Gọi Lua cho từng món, -2 → "đã hết hàng (Redis check)" | `OS/service/impl/OrderServiceImpl.java:207-231` |
| Đ2 | Thiếu cache: khóa rồi nạp tồn kho qua gRPC | `OS/service/impl/OrderServiceImpl.java:138-205` |
| Đ2 | Lỗi thì cộng trả các món đã trừ | `OS/service/impl/OrderServiceImpl.java:452-470` |
| Đ2 | Khóa dòng theo thứ tự đã sắp, "không ghi đè Redis" | `IS/service/InventoryDeductService.java:63-69, 92-128` |
| Đ2 | Đồng bộ Redis lúc 2 giờ sáng | `IS/scheduler/InventorySyncScheduler.java:36` |
| Đ3 | Request chỉ có productId, variantId, quantity | `OS/dto/request/CartItemRequest.java:17-23` |
| Đ3 | Idempotency-Key: SETNX, đang xử lý thì 409 | `OS/service/impl/OrderServiceImpl.java:97-114` |
| Đ3 | Phí ship do server tính | `OS/service/impl/OrderServiceImpl.java:301` |
| Đ3 | Cache kết quả theo khóa 15 phút | `OS/service/impl/OrderServiceImpl.java:378-388` |
| Đ4 | Dựng URL VNPay, link không quá hạn giữ hàng | `PAY/service/impl/PaymentServiceImpl.java:1152-1211` (hạn: 1179-1184) |
| Đ4 | HMAC-SHA512 | `PAY/service/impl/PaymentServiceImpl.java:1215-1216` |
| Đ4 | Callback: 97 chữ ký, 01 không thấy đơn, 04 sai tiền, 02 đã xử lý | `PAY/service/impl/PaymentServiceImpl.java:474-578` |
| Đ4 | Tiền về muộn → REFUND_PENDING + Refund | `PAY/service/impl/PaymentServiceImpl.java:551-575` |
| Đ4 | Thất bại ở cổng không hủy đơn | `OS/event/consumer/PaymentKafkaConsumer.java:53-60` |
| Đ4 | Điều kiện thanh toán lại / đổi COD | `PAY/service/impl/PaymentServiceImpl.java:957-960` |
| Đ4 | Frontend hỏi lại trạng thái từ server (lặp tối đa 5 lần, cách 2s, chỉ khi `PENDING` và `!canRetry`) | `FE/src/features/profile/pages/OrderDetailPage.jsx:32-48` |
| Đ4 | IPN và return URL dùng chung endpoint, return URL cũng kiểm chữ ký | `PAY/controller/WebhookController.java:30, 64-66` |
| Đ5 | 6 nơi gọi luồng hủy chung | `OS/service/impl/OrderServiceImpl.java:730, 799, 897, 946, 1088, 1176` (định nghĩa: 817) |
| Đ5 | Tự hoàn tiền khi đơn bị hủy | `PAY/service/impl/PaymentServiceImpl.java:1234-1280` |
| Đ5 | Scheduler gửi hoàn tiền mỗi phút | `PAY/scheduler/PaymentScheduler.java:44` |
| Đ5 | Ghi tác vụ bù khi lỗi | `OS/service/impl/OrderServiceImpl.java:1386-1407` |
| Đ5 | Thử lại 5 phút/lần, tối đa 10 lần | `OS/scheduler/CompensationRetryScheduler.java:31`; `OS/service/impl/OrderServiceImpl.java:1307, 1450` |

---

## Phụ lục B. Hạn chế đã biết và câu trả lời trung thực

Chỉ dùng khi bị hỏi.

| Câu hỏi có thể gặp | Sự thật trong code | Trả lời |
|---|---|---|
| "Lưu đơn và outbox có cùng transaction không?" | Không: 2 transaction liên tiếp (`OrderServiceImpl.java:338-365`), trong khi quy ước dự án yêu cầu cùng transaction | Thừa nhận. Nếu bước 2 lỗi, đơn bị đánh CANCELLED; nếu cả bước bù lỗi thì job hết hạn 30 phút dọn |
| "Kafka giao lại sự kiện của đơn nhiều món thì sao?" | Kiểm tra trùng dùng `Optional<…> findByOrderIdAndTransactionType` (`InventoryTransactionRepository.java:19`), đơn nhiều món có nhiều dòng nên truy vấn ném lỗi → sự kiện vào DLT | Thừa nhận lỗi đã biết; demo D5 chỉ dùng đơn 1 món |
| "Thanh toán có chờ kho xác nhận không?" | Không: payment nhận đơn ở PENDING hoặc AWAITING_PAYMENT; đơn COD có thể đi thẳng PENDING → CONFIRMED | "Thiết kế lạc quan; kho báo thiếu sau đó thì đơn bị hủy và tự hoàn tiền (Đ5)" |
| "Đơn đã giao vận chuyển mà kho mới báo thiếu?" | SHIPPED → CANCELLED không hợp lệ, sự kiện FAILED bị bỏ qua (`OrderStatusMachine.java:41`) | Thừa nhận khoảng trống, rất hiếm vì kho xử lý trong vài giây |
| "Gọi VNPay có circuit breaker không?" | Không. payment-service gọi VNPay và order-service bằng RestTemplate, chỉ có timeout kết nối 3s / đọc 5s (`RestTemplateConfig.java:28-29, 45-46`); circuit breaker chỉ có ở gateway (`payment-service-cb`). Riêng order-service có Feign fallbackFactory cho promotion/user nhưng không file yml nào bật `spring.cloud.openfeign.circuitbreaker`, nên fallback không chạy | Thừa nhận |
| "Quay về từ VNPay, FE hỏi lại mấy lần?" | Vòng lặp chỉ chạy khi `PENDING && !canRetry` (`OrderDetailPage.jsx:40`); payment VNPay còn PENDING thì `canRetry = true` (`PaymentServiceImpl.java:957-959`), nên thường dừng sau lần hỏi đầu và hiện nút thanh toán lại | Nói rõ; trạng thái đúng vẫn được cập nhật khi IPN hoặc return URL tới |
| "Refund bị VNPay từ chối thì sao?" | Chuyển `PENDING_MANUAL`; scheduler chỉ lấy `PENDING` (`PaymentServiceImpl.java:1284`), endpoint admin chỉ nhận payment SUCCESS/PARTIALLY_REFUNDED (`:613-616`), nên chưa có đường xử lý tiếp trong hệ thống | Thừa nhận: cần xử lý tay ngoài hệ thống |
| "IPN có lọc IP VNPay không?" | Không, chỉ dựa vào chữ ký | "Chữ ký là lớp bảo vệ chính; lọc IP là lớp bổ sung chưa làm" |
| "Chạy localhost có nhận IPN không?" | Không, VNPay không gọi được localhost. Return URL dùng chung endpoint `vnpay-callback`, cũng kiểm chữ ký và cập nhật trạng thái, phân biệt bằng header `Accept` (`WebhookController.java:30, 64-66`) | Giải thích cách demo |
| "Webhook vận chuyển có chống gửi lại?" | Có HMAC-SHA256 nhưng không có timestamp/nonce chống replay | Thừa nhận |
| Mã "04" trả về cho trình duyệt | `WebhookController` không có thông điệp riêng cho mã 04 | Lỗi hiển thị nhỏ |
| Nhãn trạng thái | Backend gọi PENDING là "Chờ xử lý", frontend hiện "Chờ xác nhận"; chuông admin không đếm AWAITING_PAYMENT | Lệch hiển thị, không ảnh hưởng dữ liệu |
