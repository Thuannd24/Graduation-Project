# Kịch bản thuyết trình, bản 1: ArecoX khác gì một hệ thống TMĐT thông thường

> **Thời lượng:** khoảng 6-7 phút nói · **Người nghe:** hội đồng bảo vệ, thiên về hệ thống/backend
>
> **Luận điểm một câu:** TMĐT thông thường dừng ở "bán hàng rồi xem báo cáo"; ArecoX **khép kín một vòng tự động**:
> hành vi khách → AI dự đoán ai sắp rời bỏ → quy trình khuyến mãi do admin kéo-thả tự chạy, có trần ngân sách →
> khách quay lại. Để vòng đó chạy đúng trên nhiều service, hệ thống phải tự lo nhất quán, chống trùng và chịu lỗi.

Cách dùng file này:
- **Mục 1**: bảng so sánh, dùng làm slide hoặc để nhớ ý.
- **Mục 2**: 6 đặc trưng, tính năng kéo theo, thời lượng, chỗ chuyển sang demo.
- **Mục 3**: lời thoại nói liền mạch.
- **Phụ lục A**: hội đồng hỏi "ở đâu trong code" thì mở đúng file:dòng.
- **Phụ lục B**: hạn chế đã biết. **Không nói chủ động**, chỉ dùng khi bị hỏi.

Bản đi sâu module đặt hàng + thanh toán: [KICH_BAN_THUYET_TRINH_DAT_HANG_THANH_TOAN.md](KICH_BAN_THUYET_TRINH_DAT_HANG_THANH_TOAN.md).

---

## 1. TMĐT thông thường ↔ ArecoX

| Khía cạnh | TMĐT thông thường | ArecoX |
|---|---|---|
| Kiến trúc | 1 ứng dụng, 1 DB, mọi bước trong 1 transaction | 8 service Spring Boot + 4 service AI (FastAPI), mỗi service 1 schema riêng, phối hợp qua Kafka |
| Dữ liệu hành vi | Log truy cập hoặc công cụ analytics bên ngoài | 14 loại vi hành vi từ frontend + sự kiện backend → Kafka → bảng `user_events` và lịch sử trong Redis, dùng ngay cho gợi ý và AI |
| Vai trò của AI | Dashboard, người đọc rồi tự quyết | Mô hình churn phát sự kiện `user-risk-events` (xác suất, tổn thất kỳ vọng, thứ hạng) → kích hoạt chiến dịch |
| Khuyến mãi | Mã giảm giá tĩnh dùng chung; đổi luật phải sửa code | Admin kéo-thả quy trình; server kiểm tra rồi tự biên dịch BPMN cho Camunda chạy; voucher riêng từng khách; ngân sách giữ trước dưới khóa |
| Tìm kiếm, hỗ trợ | Tìm theo từ khóa, trang FAQ tĩnh | Lai từ khóa + ngữ nghĩa; chatbot RAG có ngưỡng tin cậy và trích nguồn, tra đơn/điểm/voucher, chuyển sang nhân viên |
| Bảo mật, chịu lỗi | Session đăng nhập trong ứng dụng | Keycloak OIDC; gateway là cửa vào duy nhất, chống giả danh header, giới hạn tốc độ, circuit breaker từng route |

---

## 2. Sáu đặc trưng và tính năng kéo theo

| # | Đặc trưng | Tính năng kéo theo | Giây | Chuyển sang demo |
|---|---|---|---|---|
| Đ1 | Phân tán theo nghiệp vụ, giao tiếp bằng sự kiện | Outbox + Debezium; saga đơn-kho-thanh toán; consumer chống trùng; gRPC lấy giá và tồn kho | 50 | KICH_BAN_DEMO.md bước 3.6; D4 trong KE_HOACH_DEMO_DAT_HANG_THANH_TOAN.md |
| Đ2 | Hành vi khách là dòng dữ liệu của hệ thống | behaviorTracker → Kafka → `user_events` + Redis; gợi ý 3 tab có thang dự phòng; gợi ý mua kèm theo giỏ | 50 | KICH_BAN_DEMO.md mục 7 |
| Đ3 | AI kích hoạt hành động, không chỉ báo cáo | Chấm điểm churn → phễu lọc → sự kiện `user-risk-events` mang xác suất, tổn thất kỳ vọng, thứ hạng | 60 | KE_HOACH_DEMO_CHURN.md phần B |
| Đ4 | Khuyến mãi là quy trình, không phải mã tĩnh | Canvas 17 loại nút → server kiểm tra → server tự biên dịch BPMN → Camunda; ngân sách giữ dưới khóa dòng; chống trùng 2 lớp | 80 | KE_HOACH_DEMO_CHURN.md phần C; KICH_BAN_DEMO.md mục 5 |
| Đ5 | Tìm kiếm và hỗ trợ hiểu ngữ nghĩa, luôn có đường lui | Trộn BM25 + vector bằng RRF; ES lỗi thì dùng SQL; AI chậm quá 4s thì frontend bỏ qua; RAG có ngưỡng + trích nguồn; chuyển nhân viên ít việc nhất | 60 | KICH_BAN_DEMO.md mục 3 và 9 |
| Đ6 | Một cửa vào duy nhất | Keycloak + gateway xác thực JWT; xóa header danh tính do client gửi; phân quyền 2 lớp; giới hạn tốc độ; circuit breaker | 40 | KICH_BAN_DEMO.md mục 2 |

Cộng mở đầu 40s và kết 20s: khoảng 400 giây, tức 6-7 phút. Lời thoại mục 3 dài khoảng 1.100 âm tiết (đếm bằng
`wc -w`); nói 160-170 âm tiết/phút thì mất khoảng 6,5-7 phút. Nên bấm giờ khi tập. Đ1 trùng ý với bản 2, nên đó là
đoạn có thể nói ngắn lại nếu thiếu thời gian.

**Cố ý không đưa vào phần đặc trưng** (xem phụ lục B nếu bị hỏi): mô hình SASRec, tìm bằng ảnh, trigger hẹn giờ,
Camunda Cockpit, dự báo doanh thu/bất thường/định giá.

---

## 3. Lời thoại

### Mở đầu (40 giây)

"Kính thưa hội đồng. Một trang thương mại điện tử thông thường có bốn khối: danh mục, giỏ hàng, đơn hàng, thanh toán,
chạy trong một ứng dụng với một cơ sở dữ liệu. Khuyến mãi là vài mã giảm giá dùng chung. Dữ liệu khách hàng chủ yếu để
vẽ báo cáo, người quản lý đọc rồi tự quyết.

ArecoX khác ở một điểm: hệ thống khép kín một vòng tự động. Khách để lại hành vi, AI dự đoán ai sắp rời bỏ, một quy
trình khuyến mãi do admin kéo-thả tự chạy để giữ chân họ, trong giới hạn ngân sách. Em xin trình bày sáu đặc trưng làm
nên vòng đó, và mỗi đặc trưng kéo theo những tính năng gì."

### Đ1. Phân tán theo nghiệp vụ, giao tiếp bằng sự kiện (50 giây)

"Đặc trưng thứ nhất: hệ thống chia theo nghiệp vụ. Có tám service Spring Boot và bốn service AI viết bằng FastAPI, mỗi
service giữ schema dữ liệu riêng. Hệ quả là không còn một transaction chung: đơn hàng, kho và thanh toán nằm ở ba nơi.

Vì vậy sự kiện quan trọng được ghi vào bảng outbox cùng lúc với dữ liệu nghiệp vụ, Debezium đọc binlog rồi đẩy lên
Kafka, khóa là mã đơn để giữ đúng thứ tự. Phía nhận chống xử lý trùng bằng máy trạng thái và sổ giao dịch. Việc cần câu
trả lời ngay, như giá và tồn kho lúc đặt hàng, thì gọi gRPC. Phần này em đi sâu trong bài về module đặt hàng và thanh
toán."

### Đ2. Hành vi khách là dòng dữ liệu của hệ thống (50 giây)

"Đặc trưng thứ hai: hành vi khách là một dòng dữ liệu của chính hệ thống, không phải log để bên ngoài. Frontend ghi
mười bốn loại vi hành vi: xem giỏ, bắt đầu thanh toán, áp mã thất bại, cuộn trang, sản phẩm hiển thị ở vị trí nào.
Cùng với sự kiện xem sản phẩm, cập nhật giỏ và đơn hàng từ backend, tất cả
đi qua Kafka vào bảng user_events và lịch sử trong Redis.

Dòng dữ liệu này kéo theo hai tính năng. Một là khối gợi ý ba tab ở trang chủ: dành cho bạn, xem gần đây, xu hướng,
có thang dự phòng khi khách chưa đủ dữ liệu. Hai là gợi ý mua kèm dựa trên chính các món trong giỏ: giỏ có điện thoại
thì gợi ý ốp lưng, sạc, và không gợi ý thêm một điện thoại khác."

### Đ3. AI kích hoạt hành động (60 giây)

"Đặc trưng thứ ba, cũng là điểm em cho là khác biệt nhất: AI không dừng ở dashboard mà kích hoạt hành động.

Đơn hàng và hành vi được biến thành đặc trưng cho mô hình dự đoán rời bỏ. Mỗi lần quét, khách đi qua một phễu: phải
đủ lịch sử mua; phải bị AI đánh giá rủi ro cao; phải đúng thời điểm, ví dụ vừa quay lại giỏ hàng; cuối cùng được xếp
hạng theo tổn thất kỳ vọng, tức xác suất rời bỏ nhân giá trị của khách, trong giới hạn số khách mỗi lần quét. AI chọn
ai, luật chọn lúc nào.

Ai qua phễu sẽ có một sự kiện user-risk-events trên Kafka, mang theo xác suất, tổn thất kỳ vọng và thứ hạng. AI không
tự gửi email hay tạo voucher. Nó chỉ phát sự kiện; làm gì là quyền của quy trình nghiệp vụ mà admin kiểm soát."

### Đ4. Khuyến mãi là quy trình (80 giây)

"Đặc trưng thứ tư: khuyến mãi là một quy trình, không phải một mã tĩnh. Admin dựng chiến dịch trên canvas kéo-thả. Nút
kích hoạt có thể là khách mới đăng ký, đơn thành công, đánh giá sản phẩm, hoặc nguy cơ rời bỏ từ AI. Sau đó là các nhánh
điều kiện như hạng thành viên, tổng chi tiêu, mức rủi ro, và các hành động: phát voucher, cộng điểm, gửi email.

Có ba tính năng mà một module mã giảm giá thông thường không có.

Một: server không tin sơ đồ client gửi lên. Nó kiểm tra có đúng một nút kích hoạt, mỗi điều kiện có đúng một nhánh
'còn lại', không có vòng lặp, ngân sách đủ cho tổng mức tối đa. Sau đó server tự biên dịch ra BPMN và triển khai lên
Camunda; bản XML do client gửi bị bỏ qua.

Hai: ngân sách là trần cứng. Mỗi voucher giữ trước mức giảm tối đa có thể, dưới khóa dòng trong cơ sở dữ liệu, nên hai
sự kiện đến cùng lúc không thể tiêu lố.

Ba: chống trùng hai lớp. Một sự kiện Kafka bị giao lại chỉ khởi động một quy trình, nhờ khóa Redis và tra lịch sử
Camunda theo business key. Mỗi hành động lại có khóa idempotency riêng, nên Camunda có thử lại cũng không phát voucher
thứ hai. Voucher gắn với từng khách, chỉ khách đó dùng được."

### Đ5. Tìm kiếm và hỗ trợ hiểu ngữ nghĩa, luôn có đường lui (60 giây)

"Đặc trưng thứ năm: tìm kiếm và hỗ trợ khách hiểu ngữ nghĩa, nhưng luôn có đường lui. Tìm kiếm chạy hai nhánh: BM25
trên Elasticsearch cho từ khóa và vector e5 trên FAISS cho ngữ nghĩa, trộn bằng Reciprocal Rank Fusion. Elasticsearch
lỗi thì tìm bằng SQL. AI chậm quá bốn giây thì frontend vẫn hiện kết quả từ khóa.

Chatbot phân loại ý định rồi trả lời chính sách bằng RAG có ngưỡng tin cậy: điểm khớp thấp thì không cho mô hình ngôn
ngữ trả lời mà đưa hotline, điểm vừa đủ thì kèm lời lưu ý, và luôn ghi nguồn. Khách đăng nhập hỏi được trạng thái đơn,
điểm, voucher. Khi khách phàn nàn hoặc hỏi lặp lại, cuộc trò chuyện chuyển sang nhân viên đang trực có ít phòng nhất.
Không ai trực thì phòng chờ và hệ thống gửi email."

### Đ6. Một cửa vào duy nhất (40 giây)

"Đặc trưng cuối: một cửa vào duy nhất. Đăng nhập qua Keycloak theo chuẩn OpenID Connect. API Gateway xác thực JWT, xóa
mọi header danh tính do client tự gửi rồi gắn lại từ token, nên không ai giả được mã người dùng. Phân quyền hai lớp:
gateway chặn theo đường dẫn, service kiểm tra lại bằng PreAuthorize. Gateway giới hạn tốc độ theo người dùng hoặc IP,
và mỗi route có circuit breaker: một service sập thì trả lỗi 503 gọn gàng, không kéo cả hệ thống treo theo."

### Kết (20 giây)

"Tóm lại, cái khác của ArecoX không nằm ở từng chức năng riêng lẻ, mà ở vòng khép kín từ hành vi, qua AI, tới hành động
có kiểm soát ngân sách, cùng các cơ chế nhất quán, chống trùng và chịu lỗi để vòng đó chạy đúng trên một hệ thống phân
tán. Sau đây em xin demo."

---

## Phụ lục A. Bằng chứng code

Đường dẫn tính từ gốc repo. Viết tắt: `PS` = `BE/promotion-service/src/main/java/com/ecommerce/promotionservice`,
`GW` = `BE/api-gateway/src/main/java/com/ecommerce/apigateway`, `OS` = `BE/order-service/src/main/java/com/ecommerce/orderservice`.

| Đặc trưng | Điều nói trong lời thoại | File:dòng |
|---|---|---|
| Đ1 | Outbox → Debezium EventRouter, khóa = mã đơn | `BE/docker-compose.yml:121-157` |
| Đ1 | Máy trạng thái đơn | `OS/support/OrderStatusMachine.java:37-45` (xem thêm bản 2) |
| Đ1 | gRPC giá và tồn kho | `BE/grpc-common/src/main/proto/product.proto`, `inventory.proto` |
| Đ2 | 14 loại vi hành vi, gửi mỗi 10s hoặc 200 sự kiện | `FE/src/services/behaviorTracker.ts:24-42` |
| Đ2 | Endpoint nhận hành vi → Kafka | `AI/forecast-service/app/api/endpoints/forecast.py:260` |
| Đ2 | Ghi `user_events` + lịch sử Redis | `AI/forecast-service/app/kafka/behavior_consumer.py:46-54, 217-226` |
| Đ2 | Thang chiến lược gợi ý cho 3 tab | `AI/recs-service/app/api/endpoints/recommend.py:69-106` |
| Đ2 | Gợi ý mua kèm theo giỏ, luật phụ kiện | `AI/recs-service/app/services/cross_sell.py:25, 87-133` |
| Đ3 | Giới hạn số khách mỗi lần quét (mặc định 50) | `AI/forecast-service/app/core/config.py:41` |
| Đ3 | Phát `user-risk-events`, key = user_id | `AI/forecast-service/app/kafka/risk_producer.py:4, 59` |
| Đ3 | Promotion nhận churnProbability, expectedLoss, riskRank làm biến quy trình | `PS/event/consumer/PromotionKafkaConsumer.java:153-200` |
| Đ4 | 17 loại nút (5 kích hoạt, 6 điều kiện, 6 hành động) | `FE/src/features/admin/components/campaigns/constants.js:6-23` |
| Đ4 | Đúng 1 trigger; ngân sách ≥ mức tối thiểu | `PS/service/WorkflowValidatorService.java:122-131, 143-158` |
| Đ4 | Đúng 1 nhánh Else; không vòng lặp | `PS/service/WorkflowValidatorService.java:241-247, 499-533` |
| Đ4 | Bỏ qua bpmnXml của client, validate → compile → deploy Camunda | `PS/service/impl/CampaignServiceImpl.java:104-143` |
| Đ4 | Mỗi hành động là một job riêng (`asyncBefore`) | `PS/service/BpmnCompilerService.java:150-152` |
| Đ4 | Giữ ngân sách dưới khóa dòng | `PS/service/impl/CampaignBudgetServiceImpl.java:28-45` |
| Đ4 | Chống trùng theo businessKey (Redis SETNX + tra Camunda) | `PS/service/CampaignTriggerService.java:111-145` |
| Đ4 | Khóa idempotency duy nhất cho voucher | `PS/entity/IssuedVoucher.java:16, 93-94` |
| Đ5 | RRF k=60 trộn dense + BM25 | `AI/search-service/app/services/hybrid_search.py:17-64` |
| Đ5 | ES lỗi → bỏ qua 30s, dùng LIKE trên MariaDB | `AI/search-service/app/services/catalog.py:6, 150-166` |
| Đ5 | Frontend cắt nhánh AI sau 4s | `FE/src/features/catalog/pages/SearchPage.jsx:100` |
| Đ5 | Ngưỡng RAG 0,82 / 0,80 | `AI/chatbot-service/app/core/config.py:37-38` |
| Đ5 | Ghi nguồn "Theo: ..." | `AI/chatbot-service/app/api/endpoints/chatbot.py:271` |
| Đ5 | Chuyển nhân viên khi phàn nàn / hỏi lặp lại | `AI/chatbot-service/app/api/endpoints/chatbot.py:29, 113-125` |
| Đ5 | Chọn nhân viên trực có ít phòng ACTIVE nhất, không ai thì WAITING | `BE/chat-service/src/main/java/com/ecommerce/chatservice/service/impl/ChatRoomServiceImpl.java:50-74` |
| Đ6 | Gateway xác thực JWT theo issuer Keycloak | `BE/api-gateway/src/main/resources/application.yml:11-15` |
| Đ6 | Xóa `X-User-*` của client, gắn lại từ JWT | `GW/filter/UserHeaderFilter.java:61-63, 85-92` |
| Đ6 | Chặn theo đường dẫn: admin cần ADMIN/STAFF, internal bị chặn | `GW/config/SecurityConfig.java:45, 47` |
| Đ6 | Lớp 2 ở service | ví dụ `BE/user-service/src/main/java/com/ecommerce/userservice/controller/AdminUserController.java:41` |
| Đ6 | Giới hạn tốc độ 20/s, burst 50, theo user hoặc IP | `BE/api-gateway/src/main/resources/application.yml:23-29`; `GW/config/RateLimiterConfig.java:19-36` |
| Đ6 | Circuit breaker mỗi route, fallback 503 | `BE/api-gateway/src/main/resources/application.yml:41-45`; `GW/controller/FallbackController.java:20-25` |

---

## Phụ lục B. Hạn chế đã biết và câu trả lời trung thực

Chỉ dùng khi bị hỏi. Mỗi dòng: câu hỏi có thể gặp → sự thật trong code → cách trả lời.

**Về AI và gợi ý**

| Câu hỏi | Sự thật | Trả lời |
|---|---|---|
| "Tab 'Dành cho bạn' dùng mô hình gì?" | Hiện không có checkpoint SASRec; recs-service rơi về sản phẩm phổ biến đã loại món khách từng xem (`recommend.py:96-99`); `/health` của recs-service báo không tìm thấy checkpoint | "Hệ thống thiết kế thang chiến lược; SASRec chỉ được nạp khi qua cổng đánh giá. Bản demo đang chạy tầng phổ biến." |
| "Tìm bằng hình ảnh đâu?" | Đã gỡ ở commit `6b1e1c4`; nút ảnh trong chatbot vẫn còn nhưng backend bỏ qua ảnh | "Tính năng đã gỡ khỏi phạm vi; nút còn sót trên giao diện." |
| "Chatbot dùng mô hình nào, dữ liệu có ra ngoài không?" | NLU và câu trả lời gọi DeepSeek (API bên ngoài); không có key thì dùng luật từ khóa | Nói thật là API bên ngoài; tra đơn/điểm/voucher không qua LLM |
| "Nhân viên có thấy đoạn khách nói với bot không?" | Tin AI chỉ nằm trong Redis của chatbot, không lưu sang chat-service | "Chưa, đây là hạn chế đã biết." |
| "Index tìm kiếm có sẵn không?" | Phải chạy `scripts/build_index.py` trước; thiếu index thì chỉ còn BM25 | Nói rõ bước chuẩn bị |

**Về khuyến mãi**

| Câu hỏi | Sự thật | Trả lời |
|---|---|---|
| "Chiến dịch hẹn giờ chạy được không?" | Không: instance do timer khởi động không có userId; giao diện khóa lựa chọn này ("Không hỗ trợ") | "Chỉ hỗ trợ 4 trigger theo sự kiện." |
| "Xem quy trình đang chạy trong Camunda Cockpit?" | Không cài webapp Camunda; nút "Xem BPMN" hiện XML do trình duyệt sinh, không phải bản server đã deploy | Dùng trang thống kê chiến dịch + bảng `ACT_HI_PROCINST` |
| "Voucher đã dùng có trả lại phần ngân sách chênh?" | Không: giữ mức tối đa lúc phát, khi dùng không hoàn phần chênh; chỉ trả lại khi voucher hết hạn | "Thiết kế bảo thủ: không bao giờ tiêu lố, chấp nhận giữ dư." |
| "Consumer promotion lỗi thì sao?" | Ack cả khi lỗi, không có retry/DLQ; gửi email nuốt lỗi | "Hạn chế đã biết; order và inventory mới có retry + DLT." |
| "Chặn hạ hạng thành viên ở đâu?" | Chỉ ở promotion (so với hạng lúc kích hoạt); user-service nhận mọi hạng | Nói rõ phạm vi |

**Về hạ tầng và bảo mật**

| Câu hỏi | Sự thật | Trả lời |
|---|---|---|
| "Mỗi service một DB thật không?" | Một server MariaDB, mỗi service một schema, cùng một tài khoản DB | "Tách ở mức logic; production nên tách tài khoản và server." |
| "API nội bộ được bảo vệ thế nào?" | Gateway chặn `/api/internal/**` (`SecurityConfig.java:47`) nhưng discovery locator đang bật (`application.yml:18-21`), nên đường `/{service-id}/api/internal/...` có thể tới service và chỉ còn InternalApiKeyFilter (**chưa thử thật**); 5/6 filter cho qua khi key rỗng; notification-service không có lớp bảo mật nào | Trả lời thật, nói rõ chưa kiểm chứng bằng request thật |
| "Khóa tài khoản có hiệu lực ngay?" | Chỉ tắt user trong Keycloak, không thu hồi phiên; token cũ còn tới 900 giây | Nói rõ độ trễ tối đa |
| "Giám sát, tracing, Swagger?" | Không có micrometer/prometheus/zipkin/springdoc | "Chưa làm, ngoài phạm vi." |
| "gRPC có timeout không?" | Không đặt deadline | Hạn chế đã biết |
| "Production có chạy AI không?" | Hướng dẫn deploy không gồm 4 service AI | Nói rõ phạm vi deploy |
| "Push notification?" | FCM chỉ ghi log; email là kênh thật | Nói rõ |
| Cấu hình | Dockerfile không multi-stage; mật khẩu MinIO viết thẳng trong compose | Hạn chế cấu hình đã biết |
