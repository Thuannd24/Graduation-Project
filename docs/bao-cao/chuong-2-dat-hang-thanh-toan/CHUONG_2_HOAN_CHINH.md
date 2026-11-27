# CHƯƠNG 2: PHÂN TÍCH VÀ THIẾT KẾ HỆ THỐNG
## HỆ THỐNG THƯƠNG MẠI ĐIỆN TỬ PHÂN TÁN AURATECH

Chương 2 trình bày toàn diện giai đoạn phân tích và thiết kế hệ thống cho nền tảng Thương mại Điện tử Phân tán AuraTech theo phương pháp hướng đối tượng, dựa trên các nguyên lý chuẩn tắc được đề cập trong giáo trình *System Analysis and Design: An Object-Oriented Approach with UML* (Alan Dennis, Barbara Haley Wixom, David Tegarden). 

Nhằm đáp ứng yêu cầu phân công độc lập nhưng tích hợp thống nhất giữa các thành viên thực hiện đồ án, nội dung phân tích và thiết kế trong chương này tập trung chuyên sâu vào **ba phân hệ hạt nhân** do 3 thành viên phụ trách:
1. **Phân hệ Quản lý Sản phẩm & Danh mục (`product-service`)** — Do Thành viên 1 phụ trách: Đảm nhận quản lý danh mục đa tầng, thương hiệu, hệ thống thuộc tính động (Dynamic Attributes), quản lý biến thể SKU, hình ảnh lưu trữ MinIO và đồng bộ dữ liệu tìm kiếm.
2. **Phân hệ Giỏ hàng, Đặt hàng & Thanh toán (`order-service` & `payment-service`)** — Do Thành viên 2 phụ trách: Đảm nhận quản lý giỏ hàng, xem trước chi phí, giữ tồn kho nguyên tử qua Redis Lua script, tạo đơn hàng với giao dịch cục bộ và Outbox Pattern, tích hợp cổng thanh toán trực tuyến VNPay Sandbox (Two-Step Chained Invocation, HMAC-SHA512, IPN Webhook) và hỗ trợ thanh toán lại, hủy đơn và hoàn tiền tự động.
3. **Phân hệ Chiến dịch Khuyến mãi Tự động (`promotion-service` & Camunda 7 Engine)** — Do Thành viên 3 phụ trách: Đảm nhận công cụ thiết kế luồng chiến dịch kéo-thả (Low-code Campaign Builder), kiểm tra tính hợp lệ đồ thị workflow, biên dịch sang BPMN 2.0 XML nhúng vào Camunda 7 Engine, kích hoạt tự động theo sự kiện Kafka hoặc lịch trình Cron, và điều phối các `JavaDelegate` phát voucher, nâng hạng thành viên, tặng điểm thưởng và gửi email thông báo.

Toàn bộ các phân hệ được trình bày **song song theo từng loại biểu đồ và mục kỹ thuật** (Yêu cầu chức năng $\rightarrow$ Use Case & Kịch bản đặc tả $\rightarrow$ Biểu đồ Hoạt động $\rightarrow$ Biểu đồ Lớp $\rightarrow$ Biểu đồ Tuần tự $\rightarrow$ Biểu đồ Trạng thái $\rightarrow$ Kiến trúc & Cơ sở dữ liệu), bảo đảm tính mạch lạc, khoa học và đồng bộ cao nhất theo chuẩn báo cáo Đồ án Tốt nghiệp CNTT.

---

## 2.1. Định nghĩa yêu cầu

### 2.1.1. Tổng quan hệ thống và 3 phân hệ cốt lõi
Hệ thống thương mại điện tử phân tán AuraTech được xây dựng theo kiến trúc Microservices hiện đại nhằm đáp ứng khối lượng giao dịch lớn, tính sẵn sàng cao và khả năng mở rộng linh hoạt. Ba phân hệ cốt lõi tạo thành một chu trình khép kín xuyên suốt trải nghiệm khách hàng và quy trình vận hành của doanh nghiệp:
* **Chu trình hàng hóa:** Phân hệ Sản phẩm cung cấp toàn bộ thông tin về mặt hàng, giá cả, thuộc tính kỹ thuật và tồn kho cho khách hàng duyệt và tìm kiếm.
* **Chu trình giao dịch:** Khi khách hàng lựa chọn sản phẩm, Phân hệ Đặt hàng & Thanh toán xử lý chuyển hóa giỏ hàng thành đơn hàng chính thức, bảo đảm tính toàn vẹn dữ liệu tài chính và tồn kho phân tán.
* **Chu trình kích cầu & giữ chân:** Phân hệ Chiến dịch khuyến mãi tự động liên tục lắng nghe các hành vi và sự kiện phát sinh từ hệ thống (đăng ký mới, hoàn tất đơn hàng, đánh giá sản phẩm hoặc dự đoán khách hàng có nguy cơ rời bỏ) để tự động kích hoạt các luồng BPMN, cấp phát voucher ưu đãi và tri ân điểm thưởng kịp thời.

Hệ thống xác định 4 nhóm tác nhân (Actors) chính tương tác:
* **Khách vãng lai (Guest):** Người dùng chưa đăng nhập, có quyền duyệt cây danh mục, xem chi tiết sản phẩm, tìm kiếm và xem các chiến dịch ưu đãi đang diễn ra.
* **Khách hàng (Customer):** Người dùng đã xác thực qua Keycloak OIDC, quản lý giỏ hàng, đặt hàng, thanh toán qua cổng VNPay/COD, nhận voucher cá nhân và tham gia tích điểm thưởng.
* **Nhân viên (Staff):** Tác nhân nội bộ (`ROLE_STAFF`) thực hiện quản lý danh mục, thêm/sửa sản phẩm, cấu hình chiến dịch khuyến mãi trên Campaign Builder và vận hành trạng thái đơn hàng.
* **Quản trị viên (Admin):** Tác nhân quản trị cao cấp (`ROLE_ADMIN`), kế thừa toàn bộ quyền của Staff và có thêm thẩm quyền xóa sản phẩm/chiến dịch, duyệt hoàn tiền thủ công và cấu hình chính sách hệ thống.
* **Tác nhân bên ngoài & Nền tảng:** Cổng thanh toán trực tuyến `VNPay Gateway`, máy chủ lưu trữ tệp tin `MinIO Storage`, hạ tầng thông điệp bất đồng bộ `Kafka Event Broker` và công cụ điều phối quy trình `Camunda 7 Engine`.

---

### 2.1.2. Yêu cầu chức năng

Yêu cầu chức năng của hệ thống được chuẩn hóa thành các bảng danh mục theo từng phân hệ nghiệp vụ.

#### 2.1.2.1. Yêu cầu chức năng Phân hệ Quản lý Sản phẩm (Thành viên 1)
Bảng 2.1 mô tả chi tiết các yêu cầu chức năng cho phân hệ Sản phẩm và Danh mục.

**Bảng 2.1: Yêu cầu chức năng Phân hệ Quản lý Sản phẩm (`product-service`)**

| Mã YC | Nhóm chức năng | Tên yêu cầu chức năng | Mô tả chi tiết |
| :--- | :--- | :--- | :--- |
| **FR-PRD-01** | Danh mục & Brand | Xem cây danh mục đa tầng | Người dùng có thể xem cấu trúc phân cấp danh mục (cha - con) và thương hiệu tương ứng. |
| **FR-PRD-02** | Khám phá sản phẩm | Xem danh sách & Bộ lọc | Hiển thị danh sách sản phẩm theo danh mục, hỗ trợ phân trang và lọc theo khoảng giá, thương hiệu, tình trạng tồn kho. |
| **FR-PRD-03** | Khám phá sản phẩm | Xem chi tiết sản phẩm | Hiển thị đầy đủ thông tin sản phẩm: tên, mô tả, hình ảnh gallery, thông số kỹ thuật động và bảng chọn biến thể SKU (màu sắc, cấu hình). |
| **FR-PRD-04** | Đánh giá nhận xét | Đánh giá kèm hình ảnh | Khách hàng đã mua hàng có thể gửi đánh giá từ 1 đến 5 sao kèm nội dung nhận xét và tải lên hình ảnh chụp thực tế. |
| **FR-PRD-05** | Quản trị sản phẩm | Thêm mới sản phẩm | Nhân viên có thể tạo mới sản phẩm, nhập thông tin cơ bản, cấu hình thông số kỹ thuật động và thiết lập các biến thể SKU. |
| **FR-PRD-06** | Quản trị sản phẩm | Cập nhật thông tin sản phẩm | Nhân viên có quyền chỉnh sửa giá bán niêm yết, giá khuyến mãi, mô tả, thông số và biến thể của sản phẩm hiện có. |
| **FR-PRD-07** | Quản trị sản phẩm | Tải lên hình ảnh MinIO | Hệ thống hỗ trợ upload trực tiếp tệp hình ảnh sản phẩm lên MinIO Storage và nhận về URL truy cập công khai. |
| **FR-PRD-08** | Quản trị danh mục | Quản lý danh mục & hãng | Thêm mới, chỉnh sửa thông tin danh mục, gán thuộc tính đặc thù theo danh mục và quản lý thương hiệu liên kết. |
| **FR-PRD-09** | Quản trị thuộc tính | Quản lý thuộc tính động | Định nghĩa các thuộc tính kỹ thuật dùng chung (CPU, RAM, Dung lượng, Màu sắc...) để gán linh hoạt vào từng danh mục sản phẩm. |
| **FR-PRD-10** | Đồng bộ dữ liệu | Đồng bộ tìm kiếm | Phát sự kiện `ProductUpdatedEvent` lên Kafka để cập nhật chỉ mục tìm kiếm trên Elasticsearch ngay khi có thay đổi dữ liệu sản phẩm. |

---

#### 2.1.2.2. Yêu cầu chức năng Phân hệ Giỏ hàng, Đặt hàng & Thanh toán (Thành viên 2)
Bảng 2.2 mô tả chi tiết các yêu cầu chức năng cho phân hệ Giỏ hàng, Đặt hàng và Thanh toán.

**Bảng 2.2: Yêu cầu chức năng Phân hệ Giỏ hàng, Đặt hàng & Thanh toán (`order-service` & `payment-service`)**

| Mã YC | Nhóm chức năng | Tên yêu cầu chức năng | Mô tả chi tiết |
| :--- | :--- | :--- | :--- |
| **FR-ORD-01** | Quản lý giỏ hàng | Xem và cập nhật giỏ hàng | Khách hàng xem danh sách mặt hàng, thay đổi số lượng mua hoặc xóa sản phẩm khỏi giỏ hàng lưu trữ tạm trên Redis. |
| **FR-ORD-02** | Đặt hàng | Xem trước chi phí (Preview) | Hệ thống tính toán trước chi phí tạm tính, giảm giá từ voucher, tiền quy đổi từ điểm thưởng, phí vận chuyển và tổng tiền thanh toán dự kiến. |
| **FR-ORD-03** | Đặt hàng | Giữ tồn kho nguyên tử | Kiểm tra và giữ số lượng tồn kho khả dụng tức thời thông qua Redis Lua script để ngăn chặn hiện tượng bán vượt (Overselling). |
| **FR-ORD-04** | Đặt hàng | Khởi tạo đơn hàng (TX1/TX2) | Tạo bản ghi đơn hàng ở trạng thái `PENDING`, lưu chi tiết `OrderItem` (TX1) và ghi nhận sự kiện `OrderCreatedEvent` vào bảng Outbox (TX2). |
| **FR-PAY-01** | Thanh toán | Khởi tạo phiên thanh toán | Hỗ trợ 2 hình thức: Cổng thanh toán VNPay Sandbox hoặc Trả tiền mặt khi nhận hàng (COD với hạn mức dưới 20 triệu đồng). |
| **FR-PAY-02** | Thanh toán | Chữ ký số HMAC-SHA512 | Sinh liên kết chuyển hướng thanh toán VNPay được mã hóa chữ ký bảo mật SHA512 chống giả mạo tham số giao dịch. |
| **FR-PAY-03** | Thanh toán | Tiếp nhận Webhook IPN | Nhận kết quả đối soát bất đồng bộ từ VNPay qua endpoint IPN, kiểm tra checksum SHA512 và cập nhật trạng thái thanh toán sang `SUCCESS`. |
| **FR-PAY-04** | Thanh toán | Thanh toán lại & Đổi phương thức | Khách hàng có thể tạo lại liên kết VNPay mới hoặc đổi sang COD khi phiên trước bị hủy/lỗi, trong thời hạn 30 phút giữ đơn. |
| **FR-ORD-05** | Xử lý sau bán | Khách hàng tự hủy đơn | Cho phép khách hàng chủ động hủy đơn khi đơn chưa chuyển sang trạng thái giao vận, hoàn trả tồn kho và voucher tự động. |
| **FR-PAY-05** | Xử lý sau bán | Hoàn tiền tự động & thủ công | Worker quét sự kiện hủy đơn để tự động gọi API hoàn tiền sang cổng VNPay, hoặc cho phép Admin kích hoạt hoàn tiền có đối soát. |

---

#### 2.1.2.3. Yêu cầu chức năng Phân hệ Chiến dịch Khuyến mãi Tự động (Thành viên 3)
Bảng 2.3 mô tả chi tiết các yêu cầu chức năng cho phân hệ Chiến dịch khuyến mãi tự động nhúng Camunda 7.

**Bảng 2.3: Yêu cầu chức năng Phân hệ Chiến dịch Khuyến mãi Tự động (`promotion-service`)**

| Mã YC | Nhóm chức năng | Tên yêu cầu chức năng | Mô tả chi tiết |
| :--- | :--- | :--- | :--- |
| **FR-PRO-01** | Campaign Builder | Thiết kế đồ thị workflow | Admin/Staff kéo-thả các khối Trigger, Điều kiện (Condition), Hành động (Action) và Kết thúc trên Canvas trực quan. |
| **FR-PRO-02** | Campaign Builder | Kiểm tra hợp lệ đồ thị | Xác thực cấu trúc đồ thị: kiểm tra node cô lập, phát hiện chu trình kín vô hạn và ràng buộc ngân sách chiến dịch trước khi lưu. |
| **FR-PRO-03** | Camunda Engine | Biên dịch sang BPMN 2.0 | Tự động chuyển đổi cấu trúc đồ thị JSON sang định dạng chuẩn BPMN 2.0 XML tương thích 100% với Camunda 7 Engine. |
| **FR-PRO-04** | Camunda Engine | Triển khai Process Definition | Tự động deploy file BPMN XML vào Camunda `RepositoryService` và lưu bản ghi chiến dịch vào CSDL ở trạng thái `ACTIVE`. |
| **FR-PRO-05** | Tự động hóa | Kích hoạt theo sự kiện Kafka | Lắng nghe các sự kiện nghiệp vụ (`user-created-events`, `payment-events`, `product-reviewed-events`, `user-risk-events`) để kích hoạt phiên chạy Camunda. |
| **FR-PRO-06** | Tự động hóa | Kích hoạt theo bộ lập lịch | Hỗ trợ kích hoạt định kỳ theo biểu thức Cron hoặc sự kiện Timer tích hợp sẵn trong cấu hình BPMN. |
| **FR-PRO-07** | Camunda Delegates | Service Task phát voucher | `IssueVoucherDelegate` kiểm tra ngân sách bằng pessimistic lock, trừ ngân sách và cấp phát mã voucher độc bản vào ví khách hàng. |
| **FR-PRO-08** | Camunda Delegates | Service Task nâng hạng & điểm | Thực thi các Delegate gọi sang `user-service` để cập nhật hạng thành viên (Silver, Gold, Diamond) hoặc cộng điểm thưởng tích lũy. |
| **FR-PRO-09** | Camunda Delegates | Service Task gửi thông báo | `SendEmailDelegate` gửi thông báo trúng thưởng/voucher cá nhân hóa tới khách hàng thông qua `notification-service`. |
| **FR-PRO-10** | Quản lý voucher | Vòng đời mã giảm giá | Quản lý việc áp dụng voucher khi checkout, khóa giữ chỗ (`RESERVED`), xác nhận sử dụng (`USED`) và tự động thu hồi khi hết hạn. |

---

### 2.1.3. Yêu cầu phi chức năng

Bảng 2.4 tổng hợp các yêu cầu phi chức năng đặt ra cho toàn bộ hệ thống AuraTech.

**Bảng 2.4: Yêu cầu phi chức năng của hệ thống (Non-Functional Requirements)**

| Nhóm yêu cầu | Chỉ số mục tiêu | Giải pháp kiến trúc & kỹ thuật đáp ứng |
| :--- | :--- | :--- |
| **Hiệu năng (Performance)** | Thời gian phản hồi API giữ kho < 50ms; API xem trước chi phí < 150ms. | Sử dụng Redis Atomic Lua script để thực thi kiểm tra và trừ tồn kho trực tiếp trên bộ nhớ đệm (In-memory). |
| **Nhất quán dữ liệu (Consistency)** | Đảm bảo nhất quán cuối cùng (Eventual Consistency) giữa các dịch vụ. | Triển khai mẫu thiết kế Transactional Outbox Pattern kết hợp Debezium CDC và Kafka Broker, loại bỏ phân tán 2PC chậm trễ. |
| **Chống trùng lặp (Idempotency)** | 100% các thao tác đặt hàng, thanh toán và kích hoạt campaign không bị nhân bản khi mạng lag. | Áp dụng cơ chế khóa phân tán Redis Distributed Lock (`SETNX`) kết hợp `Idempotency-Key` (UUIDv4) có thời hạn hiệu lực. |
| **Bảo mật (Security)** | Tuân thủ chuẩn bảo mật tài chính và xác thực phân tán. | Xác thực tập trung Keycloak OpenID Connect / JWT; mã hóa chữ ký số giao dịch VNPay bằng giải thuật HMAC-SHA512. |
| **Độ sẵn sàng (Availability)** | Hệ thống đạt mức độ khả dụng tối thiểu 99.9% (High Availability). | Triển khai Docker Containers, thiết lập cơ chế Circuit Breaker (Resilience4j) và các Worker chạy ngầm độc lập chịu lỗi. |

---

## 2.2. Mô hình chức năng

### 2.2.1. Biểu đồ Use Case & Bảng đặc tả Use Case

#### 2.2.1.1. Sơ đồ Use Case tổng quan hệ thống (Level 0)
Sơ đồ Use Case tổng quan thể hiện cấu trúc phân cấp tác nhân và mối quan hệ chức năng mức tổng thể của toàn hệ thống AuraTech.

![Sơ đồ Use Case tổng quan hệ thống](file:///g:/PTIT/Course/Đồ_Án/Graduation-Project/docs/bao-cao/tong-quat/00-use-case-tong-quan.png)
*Hình 2.1: Sơ đồ Use Case tổng quan toàn hệ thống AuraTech (Level 0)*

---

#### 2.2.1.2. Phân hệ Quản lý Sản phẩm (Thành viên 1)
Sơ đồ phân rã Use Case của phân hệ Sản phẩm thể hiện các chức năng duyệt tìm của khách hàng và quy trình quản trị chuyên sâu của nhân viên/quản trị viên.

![Sơ đồ Use Case phân hệ Quản lý sản phẩm](file:///g:/PTIT/Course/Đồ_Án/Graduation-Project/docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/san-pham/01-use-case-san-pham.png)
*Hình 2.2: Sơ đồ Use Case phân hệ Quản lý Sản phẩm & Danh mục*

Dưới đây là 2 bảng đặc tả Use Case trọng tâm của phân hệ Quản lý Sản phẩm theo chuẩn 6 phần của PTIT:

**Bảng 2.5: Bảng đặc tả Use Case "Thêm mới sản phẩm (Add Product)"**

| Mục | Nội dung chi tiết |
| :--- | :--- |
| **Tên Use Case** | Thêm mới sản phẩm (Add Product) |
| **Tác nhân (Actor)** | Nhân viên (`ROLE_STAFF`) / Quản trị viên (`ROLE_ADMIN`) |
| **Tiền điều kiện** | Nhân viên đã đăng nhập tài khoản quản trị thành công, hệ thống đã có sẵn danh mục và thương hiệu hợp lệ. |
| **Hậu điều kiện** | Bản ghi sản phẩm mới, các thuộc tính động và danh sách biến thể SKU được tạo thành công trong cơ sở dữ liệu `product_db`, hình ảnh lưu trữ trên MinIO và sự kiện đồng bộ được bắn sang Elasticsearch. |
| **Kịch bản chính** | **1.** Nhân viên truy cập trang Quản lý sản phẩm và nhấn nút **"Thêm mới sản phẩm"**.<br>**2.** Hệ thống hiển thị form nhập liệu sản phẩm (`AddProductModal`) với các trường thông tin cơ bản, danh sách danh mục và thương hiệu nạp từ API.<br>**3.** Nhân viên nhập tên sản phẩm, đường dẫn định danh (Slug), mô tả chi tiết, giá niêm yết và chọn danh mục/thương hiệu.<br>**4.** Nhân viên chọn và tải lên các tệp hình ảnh sản phẩm từ máy tính; hệ thống upload lên MinIO Storage và gắn URL hiển thị xem trước.<br>**5.** Nhân viên điền các giá trị thông số kỹ thuật động theo danh mục (vd: CPU, RAM, Ổ cứng...) và thiết lập các biến thể SKU (Màu sắc, Dung lượng, Giá bán lẻ, Số lượng kho ban đầu).<br>**6.** Nhân viên nhấn nút **"Lưu sản phẩm"**.<br>**7.** Giao diện gửi request `POST /api/v1/admin/products` kèm dữ liệu `ProductDto` và mã token JWT.<br>**8.** Hệ thống kiểm tra quyền hạn, xác thực tính duy nhất của Slug trong CSDL.<br>**9.** Hệ thống lưu bản ghi `Product`, lưu các thông số động `ProductAttributeValue`, lưu danh sách biến thể `ProductVariant` và hình ảnh `ProductImage`.<br>**10.** Hệ thống commit Transaction, phát sự kiện `ProductCreatedEvent` lên Kafka và trả về mã thành công `201 Created`.<br>**11.** Giao diện đóng modal và hiển thị Toast thông báo: *"Thêm mới sản phẩm thành công!"*. |
| **Ngoại lệ** | **3.1.** Nhân viên bỏ trống các trường bắt buộc (Tên, Giá, Danh mục) $\rightarrow$ Giao diện validate báo lỗi đỏ tại ô nhập liệu và chặn gửi request.<br>**8.1.** Slug sản phẩm bị trùng lặp với sản phẩm đã có $\rightarrow$ Hệ thống trả lỗi `400 Bad Request`, giao diện hiển thị cảnh báo: *"Slug này đã tồn tại, vui lòng đổi tên hoặc sửa slug"*. |

---

**Bảng 2.6: Bảng đặc tả Use Case "Cập nhật thông tin sản phẩm (Update Product)"**

| Mục | Nội dung chi tiết |
| :--- | :--- |
| **Tên Use Case** | Cập nhật thông tin sản phẩm (Update Product) |
| **Tác nhân (Actor)** | Nhân viên (`ROLE_STAFF`) / Quản trị viên (`ROLE_ADMIN`) |
| **Tiền điều kiện** | Sản phẩm cần sửa đã tồn tại trong hệ thống, nhân viên có quyền quản trị hợp lệ. |
| **Hậu điều kiện** | Thông tin sản phẩm, biến thể SKU và thông số kỹ thuật được cập nhật chính xác trong `product_db` và đồng bộ tức thời lên bộ chỉ mục Elasticsearch. |
| **Kịch bản chính** | **1.** Nhân viên tìm kiếm và nhấn nút **[Sửa]** tại dòng sản phẩm cần chỉnh sửa trong bảng danh sách sản phẩm.<br>**2.** Hệ thống gửi request `GET /api/v1/public/products/{id}` và mở hộp thoại chỉnh sửa (`EditProductModal`) chứa đầy đủ dữ liệu hiện tại của sản phẩm.<br>**3.** Nhân viên thực hiện chỉnh sửa các thông tin cần thiết: cập nhật giá khuyến mãi, bổ sung ảnh mới từ MinIO, thay đổi mô tả và cập nhật số lượng tồn kho biến thể SKU.<br>**4.** Nhân viên nhấn nút **"Lưu thay đổi"**.<br>**5.** Giao diện validate dữ liệu form và gửi request `PUT /api/v1/admin/products/{id}` kèm JWT.<br>**6.** Backend kiểm tra quyền hạn, xác thực tính duy nhất của Slug (nếu có thay đổi) so với các sản phẩm khác.<br>**7.** `ProductServiceImpl` cập nhật thực thể `Product`, xóa và ghi lại danh sách thuộc tính động và biến thể SKU.<br>**8.** Hệ thống commit Transaction, bắn sự kiện `ProductUpdatedEvent` sang Elasticsearch và trả về `200 OK`.<br>**9.** Giao diện đóng modal và hiển thị Toast: *"Cập nhật thông tin sản phẩm thành công!"*. |
| **Ngoại lệ** | **6.1.** Slug mới bị trùng lặp với sản phẩm khác $\rightarrow$ Hệ thống ném ngoại lệ `IllegalArgumentException("Slug sản phẩm đã tồn tại")`, giao diện giữ nguyên form và thông báo lỗi tương ứng. |

---

#### 2.2.1.3. Phân hệ Giỏ hàng, Đặt hàng & Thanh toán (Thành viên 2)
Sơ đồ phân rã Use Case phân hệ Đặt hàng & Thanh toán thể hiện các luồng nghiệp vụ mua sắm trực tuyến, áp mã giảm giá, trả tiền VNPay/COD và xử lý hoàn tiền.

![Sơ đồ Use Case phân hệ Đặt hàng & Thanh toán](file:///g:/PTIT/Course/Đồ_Án/Graduation-Project/docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/dat-hang/01-use-case.png)
*Hình 2.3: Sơ đồ Use Case phân hệ Đặt hàng & Thanh toán trực tuyến*

Dưới đây là 3 bảng đặc tả Use Case trọng tâm của phân hệ Đặt hàng & Thanh toán:

**Bảng 2.7: Bảng đặc tả Use Case "Đặt hàng trực tuyến & Xem trước chi phí (Place Order & Checkout)"**

| Mục | Nội dung chi tiết |
| :--- | :--- |
| **Tên Use Case** | Đặt hàng trực tuyến & Xem trước chi phí (Place Order & Checkout) |
| **Tác nhân (Actor)** | Khách hàng (Customer) |
| **Tiền điều kiện** | Khách hàng đã đăng nhập tài khoản hợp lệ, giỏ hàng có ít nhất 1 sản phẩm còn tồn kho. |
| **Hậu điều kiện** | Đơn hàng được tạo ở trạng thái `PENDING`, tồn kho khả dụng bị trừ giữ chỗ trên Redis, voucher được đánh dấu giữ chỗ (`RESERVED`) và sự kiện `OrderCreatedEvent` được lưu vào bảng Outbox. |
| **Kịch bản chính** | **1.** Tại trang Giỏ hàng, khách hàng tích chọn các sản phẩm cần mua và nhấn nút **"Tiến hành Đặt hàng"**.<br>**2.** Hệ thống chuyển sang màn hình Thanh toán (`CheckoutPage`), gọi API xem trước chi phí (`Preview`) và hiển thị bảng tóm tắt đơn hàng (tạm tính, giảm giá voucher, trừ điểm, thuế VAT, phí vận chuyển và tổng tiền cuối cùng).<br>**3.** Khách hàng chọn Sổ địa chỉ nhận hàng, nhập số điện thoại người nhận hợp lệ và chọn Phương thức thanh toán (VNPay hoặc COD).<br>**4.** Khách hàng nhấn nút **"Xác nhận Đặt hàng"**.<br>**5.** Giao diện gửi request `POST /api/v1/orders/checkout` kèm `Idempotency-Key` (UUIDv4) và token JWT.<br>**6.** `order-service` thiết lập khóa phân tán Redis chống gửi lặp và thực thi Redis Lua script để kiểm tra và trừ tồn kho khả dụng tức thời.<br>**7.** Hệ thống lưu bản ghi `Order` ở trạng thái `PENDING` và chi tiết `OrderItem` vào CSDL trong Local Transaction TX1.<br>**8.** Hệ thống ghi sự kiện `OrderCreatedEvent` vào bảng Outbox trong Local Transaction TX2 và xóa giỏ hàng trên Redis.<br>**9.** Hệ thống trả về `OrderResponse(orderId)` với mã HTTP `200 OK`.<br>**10.** Giao diện tự động chuyển tiếp sang bước khởi tạo thanh toán. |
| **Ngoại lệ** | **6.1.** Tồn kho khả dụng của sản phẩm không đủ $\rightarrow$ Hệ thống rollback, trả lỗi: *"Sản phẩm đã hết hàng trong kho, vui lòng cập nhật lại giỏ hàng"*, không tạo đơn hàng. |

---

**Bảng 2.8: Bảng đặc tả Use Case "Thanh toán trực tuyến qua cổng VNPay (Online Payment)"**

| Mục | Nội dung chi tiết |
| :--- | :--- |
| **Tên Use Case** | Thanh toán trực tuyến qua cổng VNPay (Online Payment) |
| **Tác nhân (Actor)** | Khách hàng (Customer), Cổng thanh toán VNPay Sandbox |
| **Tiền điều kiện** | Đơn hàng đã được khởi tạo ở trạng thái `PENDING` và còn trong thời hạn thanh toán 30 phút. |
| **Hậu điều kiện** | Giao dịch thanh toán được ghi nhận `SUCCESS`, đơn hàng chuyển sang `CONFIRMED`, voucher chuyển sang `USED`. |
| **Kịch bản chính** | **1.** Sau khi tạo đơn, giao diện tự động gửi request `POST /api/v1/payments/initiate` với phương thức `VNPAY`.<br>**2.** `payment-service` kiểm tra đơn hàng, lưu bản ghi `Payment` ở trạng thái `PENDING` và sinh URL thanh toán VNPay có gắn chữ ký bảo mật HMAC-SHA512.<br>**3.** Giao diện chuyển hướng trình duyệt của khách hàng sang cổng VNPay Sandbox.<br>**4.** Khách hàng quét mã VNPAY-QR hoặc nhập thông tin thẻ ngân hàng và xác thực mã OTP giao dịch.<br>**5.** Cổng VNPay xử lý giao dịch thành công và gửi kết quả về Webhook IPN (`GET /api/public/payments/vnpay-ipn`).<br>**6.** `payment-service` tiếp nhận IPN, kiểm tra checksum SHA512, cập nhật `Payment` thành `SUCCESS` và lưu sự kiện `PaymentSuccessEvent` vào Outbox.<br>**7.** Debezium CDC phát sự kiện lên Kafka, `order-service` tiêu thụ sự kiện và cập nhật đơn hàng thành `CONFIRMED`.<br>**8.** Cổng VNPay chuyển hướng trình duyệt khách hàng về trang kết quả đơn hàng (`OrderDetailPage`) hiển thị thông báo: *"Thanh toán thành công!"*. |
| **Ngoại lệ** | **4.1.** Khách hàng hủy giao dịch tại cổng hoặc giao dịch bị từ chối $\rightarrow$ VNPay trả kết quả lỗi, hệ thống cập nhật `Payment` sang `FAILED`, đơn hàng giữ nguyên ở trạng thái chờ để khách hàng có thể bấm "Thanh toán lại" hoặc đổi sang COD. |

---

**Bảng 2.9: Bảng đặc tả Use Case "Hủy đơn hàng & Hoàn tiền tự động (Cancel Order & Refund)"**

| Mục | Nội dung chi tiết |
| :--- | :--- |
| **Tên Use Case** | Hủy đơn hàng & Hoàn tiền tự động (Cancel Order & Refund) |
| **Tác nhân (Actor)** | Khách hàng (Customer), Nhân viên (Staff), Cổng VNPay Sandbox |
| **Tiền điều kiện** | Đơn hàng ở trạng thái cho phép hủy (chưa xuất kho giao vận đối với Khách hàng; hoặc đơn giao thất bại đối với Nhân viên). |
| **Hậu điều kiện** | Đơn hàng chuyển sang `CANCELLED`, số lượng tồn kho khả dụng được hoàn trả trên Redis, voucher được nhả lại ví khách hàng và giao dịch hoàn tiền tự động được gửi sang VNPay. |
| **Kịch bản chính** | **1.** Khách hàng mở trang Chi tiết đơn hàng và nhấn nút **"Hủy đơn hàng"**, chọn lý do hủy.<br>**2.** Hệ thống kiểm tra trạng thái đơn hàng (phải thuộc nhóm `PENDING` hoặc `CONFIRMED` chưa giao hàng).<br>**3.** `order-service` cập nhật trạng thái đơn thành `CANCELLED` và lưu sự kiện `OrderCancelledEvent` vào bảng Outbox.<br>**4.** Hệ thống gọi Redis `INCRBY` để hoàn lại số lượng tồn kho và giải phóng voucher/điểm thưởng đã dùng.<br>**5.** Debezium CDC phát sự kiện `OrderCancelledEvent` lên Kafka topic.<br>**6.** `payment-service` lắng nghe sự kiện; nếu đơn hàng đã thanh toán VNPay (`Payment.status = SUCCESS`), hệ thống tạo bản ghi `Refund` ở trạng thái `PENDING`.<br>**7.** Worker hoàn tiền quét bản ghi và gọi API `vnpQueryUrl` sang VNPay để hoàn tiền về tài khoản nguồn của khách hàng.<br>**8.** Nhận kết quả thành công từ VNPay, hệ thống cập nhật `Refund` thành `SUCCESS` và `Payment` thành `REFUNDED`. |
| **Ngoại lệ** | **2.1.** Đơn hàng đã chuyển sang trạng thái `SHIPPED` (đã bàn giao vận chuyển) $\rightarrow$ Hệ thống từ chối yêu cầu hủy của khách, thông báo khách liên hệ bưu tá khi phát hàng. |

---

#### 2.2.1.4. Phân hệ Chiến dịch Khuyến mãi Tự động (Thành viên 3)
Sơ đồ phân rã Use Case phân hệ Chiến dịch khuyến mãi tự động thể hiện các chức năng thiết kế workflow trực quan và cơ chế tự động hóa quy trình qua Camunda 7 Engine.

![Sơ đồ Use Case phân hệ Khuyến mãi](file:///g:/PTIT/Course/Đồ_Án/Graduation-Project/docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/khuyen-mai/01-use-case-khuyen-mai.png)
*Hình 2.4: Sơ đồ Use Case phân hệ Chiến dịch Khuyến mãi Tự động & Camunda*

Dưới đây là 2 bảng đặc tả Use Case trọng tâm của phân hệ Chiến dịch Khuyến mãi Tự động:

**Bảng 2.10: Bảng đặc tả Use Case "Thiết kế & Triển khai Chiến dịch Khuyến mãi (Design & Deploy Campaign)"**

| Mục | Nội dung chi tiết |
| :--- | :--- |
| **Tên Use Case** | Thiết kế & Triển khai Chiến dịch Khuyến mãi (Design & Deploy Campaign) |
| **Tác nhân (Actor)** | Quản trị viên (`ROLE_ADMIN`) / Nhân viên (`ROLE_STAFF`) |
| **Tiền điều kiện** | Nhân viên đã đăng nhập tài khoản có quyền quản trị phân hệ khuyến mãi. |
| **Hậu điều kiện** | Workflow chiến dịch được kiểm tra hợp lệ, biên dịch sang BPMN 2.0 XML, deploy thành công vào Camunda Engine và lưu bản ghi chiến dịch ở trạng thái `ACTIVE` trong `promotion_db`. |
| **Kịch bản chính** | **1.** Nhân viên mở phân hệ Quản lý chiến dịch (`CampaignBuilderTab`) trên giao diện quản trị.<br>**2.** Nhân viên kéo-thả các khối từ thanh công cụ lên Canvas: chọn Trigger (vd: `OrderSuccess` hoặc `ChurnRiskDetected`), nối các khối Điều kiện (vd: `MemberRank == GOLD`, `TotalSpending >= 5.000.000đ`) và các khối Hành động (vd: `IssueVoucherPercent 20%`, `SendEmail`).<br>**3.** Nhân viên cấu hình ngân sách tối đa của chiến dịch (vd: `100.000.000đ`) và thời hạn hiệu lực (từ ngày... đến ngày...).<br>**4.** Nhân viên nhấn nút **"Kiểm tra hợp lệ" (Validate)**; hệ thống gọi `WorkflowValidatorService` để kiểm tra tính liên tục, chu trình kín và cô lập node.<br>**5.** Nhân viên nhấn nút **"Triển khai chiến dịch" (Deploy)**.<br>**6.** Giao diện gửi request `POST /api/v1/admin/campaigns` kèm dữ liệu cấu trúc đồ thị JSON.<br>**7.** Backend gọi `BpmnCompilerService` để biên dịch đồ thị JSON sang định dạng BPMN 2.0 XML chuẩn quốc tế.<br>**8.** Hệ thống gọi Camunda `RepositoryService.createDeployment()` để nạp Process Definition vào bộ nhớ Camunda Engine.<br>**9.** Bản ghi chiến dịch được lưu vào bảng `campaigns` với trạng thái `ACTIVE` và ngân sách khởi tạo.<br>**10.** Giao diện hiển thị thông báo thành công: *"Chiến dịch đã được triển khai và sẵn sàng kích hoạt!"*. |
| **Ngoại lệ** | **4.1.** Đồ thị workflow có node cô lập không có đường nối kết thúc hoặc tạo thành chu trình vô hạn $\rightarrow$ Hệ thống từ chối deploy, bôi đỏ các node lỗi trên Canvas kèm thông báo hướng dẫn sửa chữa. |

---

**Bảng 2.11: Bảng đặc tả Use Case "Kích hoạt chiến dịch tự động & Phát voucher qua Camunda (Trigger Automated Campaign)"**

| Mục | Nội dung chi tiết |
| :--- | :--- |
| **Tên Use Case** | Kích hoạt chiến dịch tự động & Phát voucher qua Camunda (Trigger Automated Campaign) |
| **Tác nhân (Actor)** | Sự kiện Kafka Broker (`payment-events` / `user-risk-events`), Camunda 7 Runtime Engine, Khách hàng |
| **Tiền điều kiện** | Chiến dịch đang ở trạng thái `ACTIVE`, còn ngân sách khả dụng và sự kiện nghiệp vụ tương ứng phát sinh. |
| **Hậu điều kiện** | Phiên chạy Camunda (Process Instance) hoàn tất, ngân sách chiến dịch bị khấu trừ, mã voucher độc bản được lưu vào ví khách hàng và email chúc mừng được gửi đi. |
| **Kịch bản chính** | **1.** Dịch vụ thanh toán phát sự kiện đơn hàng thanh toán thành công, hoặc dịch vụ AI phát hiện khách hàng có nguy cơ rời bỏ (`ChurnRiskDetectedEvent`) lên Kafka.<br>**2.** `PromotionKafkaConsumer` tiếp nhận sự kiện và chuyển tiếp sang `CampaignTriggerService`.<br>**3.** Hệ thống lọc danh sách chiến dịch đang chạy khớp với `triggerType` và thời hạn hiệu lực.<br>**4.** Hệ thống kiểm tra và xác lập khóa phân tán Redis chống kích hoạt trùng lặp (`SETNX` theo `campaignId` và `businessKey`).<br>**5.** Hệ thống nạp bổ sung biến ngữ cảnh (`CampaignVariableEnricher`): truy vấn hạng thành viên, tổng chi tiêu từ `user-service`.<br>**6.** Camunda `RuntimeService.startProcessInstanceById()` khởi tạo phiên thực thi BPMN.<br>**7.** Camunda Engine đánh giá điều kiện rẽ nhánh Exclusive Gateway.<br>**8.** Nếu thỏa mãn, Camunda chuyển quyền điều khiển cho `IssueVoucherDelegate`.<br>**9.** `IssueVoucherDelegate` thực hiện Pessimistic Lock trên bảng `campaigns`, kiểm tra và trừ ngân sách khả dụng (`remainingBudget`).<br>**10.** Hệ thống tạo bản ghi `IssuedVoucher` mới ở trạng thái `AVAILABLE` gán cho khách hàng.<br>**11.** `SendEmailDelegate` gửi email thông báo mã voucher mới qua `notification-service`.<br>**12.** Khách hàng nhận được email và nhìn thấy voucher xuất hiện trong ví cá nhân trên ứng dụng. |
| **Ngoại lệ** | **9.1.** Ngân sách chiến dịch không còn đủ để cấp voucher $\rightarrow$ Hệ thống không phát sinh voucher, chuyển trạng thái chiến dịch sang `EXHAUSTED` (Hết ngân sách) và kết thúc phiên chạy Camunda an toàn. |

---

### 2.2.2. Biểu đồ Hoạt động (Activity Diagrams — Mức quy trình nghiệp vụ)

Tuân thủ nghiêm ngặt chuẩn mực thiết kế tại Mục 6 của tài liệu quy chuẩn, toàn bộ các biểu đồ hoạt động trong hệ thống AuraTech được mô hình hóa ở **mức quy trình nghiệp vụ thuần túy**, phân định rõ ranh giới trách nhiệm bằng các làn bơi (**Swimlanes**) giữa Người dùng và Hệ thống, tuyệt đối không đưa các chi tiết mã nguồn nội bộ (JWT, Lua script, Local TX, binlog) vào biểu đồ.

#### 2.2.2.1. Phân hệ Quản lý Sản phẩm (Thành viên 1)
Biểu đồ hoạt động mô tả quy trình nhân viên thực hiện thêm mới hoặc cập nhật một sản phẩm, bao gồm khâu tải ảnh lên MinIO và kiểm tra tính hợp lệ dữ liệu.

![Biểu đồ hoạt động phân hệ Quản lý sản phẩm](file:///g:/PTIT/Course/Đồ_Án/Graduation-Project/docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/san-pham/02-activity-san-pham.png)
*Hình 2.5: Biểu đồ hoạt động Quy trình Thêm mới & Cập nhật Sản phẩm*

---

#### 2.2.2.2. Phân hệ Đặt hàng & Thanh toán (Thành viên 2)
Biểu đồ hoạt động mô tả quy trình liên thông từ lúc khách hàng duyệt giỏ hàng, xác nhận thông tin giao nhận, hệ thống kiểm tra tồn kho, chuyển hướng cổng thanh toán VNPay và tiếp nhận kết quả giao dịch.

![Biểu đồ hoạt động phân hệ Đặt hàng & Thanh toán](file:///g:/PTIT/Course/Đồ_Án/Graduation-Project/docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/quy-trinh/01-activity-checkout-lien-thong.png)
*Hình 2.6: Biểu đồ hoạt động Quy trình Đặt hàng & Thanh toán trực tuyến liên thông*

---

#### 2.2.2.3. Phân hệ Chiến dịch Khuyến mãi Tự động (Thành viên 3)
Biểu đồ hoạt động mô tả 2 giai đoạn: Giai đoạn nhân viên thiết kế/triển khai workflow lên Camunda, và giai đoạn hệ thống tự động lắng nghe sự kiện Kafka để phát voucher vào ví khách hàng.

![Biểu đồ hoạt động phân hệ Khuyến mãi](file:///g:/PTIT/Course/Đồ_Án/Graduation-Project/docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/khuyen-mai/02-activity-khuyen-mai.png)
*Hình 2.7: Biểu đồ hoạt động Quy trình Thiết kế & Kích hoạt Chiến dịch Khuyến mãi tự động*

---

## 2.3. Mô hình hóa cấu trúc

### 2.3.1. Xác định Lớp, Thuộc tính và Hoạt động Thực thể

Bảng 2.12, 2.13 và 2.14 mô tả chi tiết các thuộc tính chuẩn Java JPA của các thực thể dữ liệu cốt lõi trong 3 phân hệ.

**Bảng 2.12: Thuộc tính các thực thể Phân hệ Quản lý Sản phẩm (`product-service`)**

| Thực thể | Tên thuộc tính | Kiểu dữ liệu | Ràng buộc | Ý nghĩa nghiệp vụ |
| :--- | :--- | :--- | :--- | :--- |
| **Product** | `id` | `Long` | PK, Auto | Khóa chính định danh sản phẩm. |
| | `name` | `String` | Not Null | Tên sản phẩm hiển thị. |
| | `slug` | `String` | Unique | Đường dẫn thân thiện SEO (duy nhất toàn hệ thống). |
| | `price` | `BigDecimal` | Not Null | Giá bán niêm yết chuẩn. |
| | `salePrice` | `BigDecimal` | Nullable | Giá khuyến mãi giảm trực tiếp (nếu có). |
| | `active` | `Boolean` | Default true | Trạng thái đang kinh doanh hay tạm ngừng. |
| **ProductVariant** | `id` | `Long` | PK, Auto | Khóa chính định danh biến thể SKU. |
| | `sku` | `String` | Unique | Mã quản lý tồn kho SKU duy nhất. |
| | `price` | `BigDecimal` | Not Null | Giá bán riêng theo biến thể cấu hình. |
| | `stockQuantity` | `Integer` | >= 0 | Số lượng tồn kho vật lý của biến thể. |
| **Attribute** | `id` | `Long` | PK, Auto | Khóa chính định danh loại thuộc tính. |
| | `code` | `String` | Unique | Mã thuộc tính kỹ thuật (vd: `RAM`, `CPU`, `COLOR`). |
| | `name` | `String` | Not Null | Tên hiển thị của thuộc tính (vd: Bộ nhớ RAM). |
| **ProductAttributeValue** | `id` | `Long` | PK, Auto | Khóa chính giá trị thuộc tính. |
| | `value` | `String` | Not Null | Giá trị thuộc tính của sản phẩm (vd: `16GB DDR5`). |

---

**Bảng 2.13: Thuộc tính các thực thể Phân hệ Đặt hàng & Thanh toán (`order-service` & `payment-service`)**

| Thực thể | Tên thuộc tính | Kiểu dữ liệu | Ràng buộc | Ý nghĩa nghiệp vụ |
| :--- | :--- | :--- | :--- | :--- |
| **Order** | `id` | `UUID` | PK, Not Null | Mã định danh đơn hàng phân tán chuẩn UUIDv4. |
| | `orderCode` | `String` | Unique | Mã đơn hàng hiển thị cho người dùng (vd: `ORD-20261124-ABCD`). |
| | `userId` | `UUID` | Logical FK | Tham chiếu logic sang tài khoản khách hàng (`user-service`). |
| | `subtotal` | `BigDecimal` | >= 0 | Tổng tiền hàng tạm tính trước khi áp dụng ưu đãi. |
| | `discountAmount`| `BigDecimal` | >= 0 | Tổng số tiền được giảm trừ từ voucher và điểm thưởng. |
| | `finalAmount` | `BigDecimal` | >= 0 | Tổng số tiền thanh toán thực tế cuối cùng. |
| | `status` | `OrderStatus` | Enum | Trạng thái: `PENDING`, `CONFIRMED`, `SHIPPED`, `DELIVERED`, `CANCELLED`. |
| **OrderItem** | `id` | `Long` | PK, Auto | Khóa chính chi tiết dòng hàng. |
| | `order` | `Order` | FK, ManyToOne| Khóa ngoại tham chiếu đơn hàng cha (Composition). |
| | `productId` | `Long` | Logical FK | Mã sản phẩm được đặt mua. |
| | `variantId` | `Long` | Logical FK | Mã biến thể SKU cụ thể được đặt mua. |
| | `quantity` | `Integer` | 1 <= q <= 5 | Số lượng sản phẩm mua trên dòng. |
| | `unitPrice` | `BigDecimal` | >= 0 | Đơn giá tại thời điểm chốt đơn hàng. |
| **Payment** | `id` | `UUID` | PK, Not Null | Mã định danh giao dịch thanh toán. |
| | `orderId` | `UUID` | Logical FK | Tham chiếu đơn hàng cần thanh toán. |
| | `amount` | `BigDecimal` | >= 0 | Số tiền cần thanh toán cho giao dịch. |
| | `paymentMethod`| `String` | Not Null | Phương thức thanh toán: `VNPAY` hoặc `COD`. |
| | `status` | `PaymentStatus`| Enum | Trạng thái giao dịch: `PENDING`, `SUCCESS`, `FAILED`, `REFUNDED`. |
| | `transactionRef`| `String` | Nullable | Mã giao dịch phía cổng thanh toán VNPay trả về. |

---

**Bảng 2.14: Thuộc tính các thực thể Phân hệ Chiến dịch Khuyến mãi (`promotion-service`)**

| Thực thể | Tên thuộc tính | Kiểu dữ liệu | Ràng buộc | Ý nghĩa nghiệp vụ |
| :--- | :--- | :--- | :--- | :--- |
| **Campaign** | `id` | `Long` | PK, Auto | Khóa chính định danh chiến dịch. |
| | `name` | `String` | Not Null | Tên chiến dịch khuyến mãi (vd: Tri ân khách hàng thân thiết). |
| | `triggerType` | `String` | Not Null | Sự kiện kích hoạt (vd: `ORDER_SUCCESS`, `CHURN_RISK`, `TIMER`). |
| | `totalBudget` | `BigDecimal` | >= 0 | Tổng ngân sách được duyệt cho toàn bộ chiến dịch. |
| | `remainingBudget`| `BigDecimal`| >= 0 | Ngân sách khả dụng còn lại (trừ dần khi cấp voucher). |
| | `status` | `CampaignStatus`| Enum | Trạng thái: `DRAFT`, `ACTIVE`, `PAUSED`, `EXHAUSTED`, `TERMINATED`. |
| | `workflowJson` | `Text` | Not Null | Dữ liệu cấu trúc đồ thị node & edge trên giao diện React. |
| | `bpmnXml` | `MediumText` | Not Null | Mã nguồn BPMN 2.0 XML nạp vào Camunda Engine. |
| **Voucher** | `id` | `Long` | PK, Auto | Khóa chính định nghĩa chính sách voucher. |
| | `code` | `String` | Unique | Mã ký tự voucher (vd: `WELCOME20`, `FREESHIP50K`). |
| | `discountType` | `String` | PERCENT/FIXED| Loại chiết khấu theo phần trăm hay số tiền cố định. |
| | `discountValue`| `BigDecimal` | > 0 | Giá trị giảm (% hoặc số tiền VNĐ). |
| | `minOrderValue`| `BigDecimal` | >= 0 | Giá trị đơn hàng tối thiểu để được áp dụng voucher. |
| **UserVoucher** | `id` | `Long` | PK, Auto | Khóa chính bản ghi cấp phát voucher cho người dùng. |
| | `voucherCode` | `String` | Not Null | Mã voucher được gán. |
| | `userId` | `UUID` | Logical FK | Mã khách hàng sở hữu voucher. |
| | `status` | `VoucherStatus` | Enum | Trạng thái voucher: `AVAILABLE`, `RESERVED`, `USED`, `EXPIRED`. |
| | `usedOrderId` | `UUID` | Nullable | Mã đơn hàng đã sử dụng voucher này. |

---

### 2.3.2. Sơ đồ Lớp Tổng quan (Domain Class Diagram — Phần chung hệ thống)

Sơ đồ lớp thực thể thống nhất mô hình hóa toàn bộ cấu trúc dữ liệu miền của cả 3 phân hệ, thể hiện các mối quan hệ Hợp thành (`*--`), Thu nạp (`o--`), Liên kết (`--`) và Kế thừa (`<|--`).

![Sơ đồ Lớp Thực thể Thống nhất](file:///g:/PTIT/Course/Đồ_Án/Graduation-Project/docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/chung/00-domain-class.png)
*Hình 2.8: Sơ đồ Lớp Thực thể Thống nhất Toàn hệ thống (Domain Entity Class Diagram)*

---

## 2.4. Mô hình hóa hành vi

### 2.4.1. Biểu đồ Tuần tự Chi tiết (Design Sequence Diagrams — Mức thiết kế chi tiết 5 tầng)

Khác biệt với sơ đồ hoạt động, Biểu đồ tuần tự thiết kế chi tiết (Design Sequence Diagram) là **ngoại lệ duy nhất** được thiết kế ở mức kỹ thuật chuyên sâu theo chuẩn Mục 7 & 9.4 trong tài liệu quy chuẩn, đặc tả chính xác tương tác qua 5 tầng kiến trúc (`React View` $\rightarrow$ `REST Controller` $\rightarrow$ `Business Service` $\rightarrow$ `Data Access / DB` $\rightarrow$ `External Gateway / Kafka Broker`), in đậm toàn bộ font chữ, đánh số thông điệp tuần tự và có footer Visual Paradigm.

#### 2.4.1.1. Phân hệ Quản lý Sản phẩm (Thành viên 1)
Sơ đồ tuần tự thiết kế chi tiết quy trình Cập nhật thông tin sản phẩm (Update Product v3.0) với việc nạp dữ liệu ban đầu, tải ảnh lên MinIO và cập nhật dữ liệu đa thực thể vào CSDL.

![Sơ đồ tuần tự phân hệ Sản phẩm](file:///g:/PTIT/Course/Đồ_Án/Graduation-Project/docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/san-pham/03-sequence-san-pham.png)
*Hình 2.9: Biểu đồ tuần tự thiết kế chi tiết — Cập nhật thông tin sản phẩm (Update Product v3.0)*

---

#### 2.4.1.2. Phân hệ Đặt hàng & Thanh toán (Thành viên 2)
Phân hệ Đặt hàng & Thanh toán có 3 sơ đồ tuần tự thiết kế chi tiết tương ứng với 3 tình huống nghiệp vụ quan trọng nhất:

**1. Sơ đồ tuần tự Checkout liên thông:** Thể hiện quy trình Two-Step Chained Invocation, kiểm tra trừ kho nguyên tử bằng Redis Lua Script, Local Transactions TX1/TX2, Transactional Outbox, Debezium CDC, Kafka và webhook IPN VNPay.

![Sơ đồ tuần tự Checkout liên thông](file:///g:/PTIT/Course/Đồ_Án/Graduation-Project/docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/quy-trinh/02-sequence-checkout-lien-thong.png)
*Hình 2.10: Biểu đồ tuần tự thiết kế chi tiết — Quy trình Checkout & Thanh toán liên thông*

**2. Sơ đồ tuần tự Hủy đơn & Hoàn tiền liên thông:** Thể hiện phân biệt giữa khách hàng tự hủy đơn trước giao vận và nhân viên hủy khi đơn đang giao vận (`RETURNING` $\rightarrow$ `RETURNED`), sau đó kích hoạt Worker quét hoàn tiền tự động qua API VNPay.

![Sơ đồ tuần tự Hủy đơn & Hoàn tiền](file:///g:/PTIT/Course/Đồ_Án/Graduation-Project/docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/quy-trinh/05-sequence-huy-hoan-lien-thong.png)
*Hình 2.11: Biểu đồ tuần tự thiết kế chi tiết — Hủy đơn hàng & Hoàn tiền liên thông*

**3. Sơ đồ tuần tự Thanh toán lại & Đổi phương thức sang COD:** Thể hiện luồng người dùng mở lại đơn hàng sau khi thanh toán thất bại tại cổng VNPay, hệ thống kiểm tra các cờ `canRetry` và `canSwitchToCod`, thiết lập khóa phân tán Redis Lock và sinh URL HMAC-SHA512 mới hoặc chuyển sang COD.

![Sơ đồ tuần tự Thanh toán lại & Đổi COD](file:///g:/PTIT/Course/Đồ_Án/Graduation-Project/docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/quy-trinh/06-sequence-thanh-toan-lai.png)
*Hình 2.12: Biểu đồ tuần tự thiết kế chi tiết — Thanh toán lại & Đổi phương thức sang COD*

---

#### 2.4.1.3. Phân hệ Chiến dịch Khuyến mãi Tự động (Thành viên 3)
Sơ đồ tuần tự thiết kế chi tiết quy trình tiếp nhận sự kiện từ Kafka (`payment-events` hoặc `user-risk-events`), kiểm tra khóa chống trùng trên Redis, nạp biến ngữ cảnh và khởi chạy phiên thực thi Camunda 7 điều phối `IssueVoucherDelegate` trừ ngân sách bằng pessimistic lock và cấp voucher.

![Sơ đồ tuần tự phân hệ Khuyến mãi](file:///g:/PTIT/Course/Đồ_Án/Graduation-Project/docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/khuyen-mai/03-sequence-khuyen-mai.png)
*Hình 2.13: Biểu đồ tuần tự thiết kế chi tiết — Kích hoạt Chiến dịch Tự động & Thực thi Camunda Delegates*

---

### 2.4.2. Biểu đồ Máy trạng thái (State Machine Diagrams — Mức vòng đời nghiệp vụ)

Tuân thủ chuẩn Mục 8 & 9.5 trong tài liệu quy chuẩn, toàn bộ các biểu đồ máy trạng thái phản ánh chính xác các trạng thái nghiệp vụ mà người dùng và nhân viên nhìn thấy trên giao diện, loại bỏ hoàn toàn các trạng thái kỹ thuật nội bộ.

#### 2.4.2.1. Phân hệ Quản lý Sản phẩm (Thành viên 1)
Biểu đồ trạng thái mô tả vòng đời của một sản phẩm và biến thể SKU từ khi tạo bản nháp, duyệt mở bán, tạm hết hàng, tạm ẩn cho tới khi ngừng kinh doanh và lưu trữ vĩnh viễn.

![Biểu đồ trạng thái Sản phẩm](file:///g:/PTIT/Course/Đồ_Án/Graduation-Project/docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/san-pham/04-state-san-pham.png)
*Hình 2.14: Biểu đồ máy trạng thái — Vòng đời Sản phẩm & Biến thể SKU*

---

#### 2.4.2.2. Phân hệ Đặt hàng & Thanh toán (Thành viên 2)
Phân hệ Đặt hàng & Thanh toán có 2 biểu đồ trạng thái độc lập phản ánh vòng đời thực thể Đơn hàng (`Order`) và Giao dịch thanh toán (`Payment`).

**1. Vòng đời Đơn hàng (`Order.status`):**

![Biểu đồ trạng thái Đơn hàng](file:///g:/PTIT/Course/Đồ_Án/Graduation-Project/docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/quy-trinh/03-state-order.png)
*Hình 2.15: Biểu đồ máy trạng thái — Vòng đời Đơn hàng (Order Lifecycle)*

**2. Vòng đời Giao dịch Thanh toán (`Payment.status`):**

![Biểu đồ trạng thái Thanh toán](file:///g:/PTIT/Course/Đồ_Án/Graduation-Project/docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/quy-trinh/04-state-payment.png)
*Hình 2.16: Biểu đồ máy trạng thái — Vòng đời Giao dịch Thanh toán (Payment Lifecycle)*

---

#### 2.4.2.3. Phân hệ Chiến dịch Khuyến mãi Tự động (Thành viên 3)
Biểu đồ trạng thái thể hiện song song vòng đời của một Chiến dịch khuyến mãi (`Campaign`) và vòng đời của một Mã giảm giá (`Voucher`) cấp cho khách hàng.

![Biểu đồ trạng thái Khuyến mãi & Voucher](file:///g:/PTIT/Course/Đồ_Án/Graduation-Project/docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/khuyen-mai/04-state-khuyen-mai.png)
*Hình 2.17: Biểu đồ máy trạng thái — Vòng đời Chiến dịch Khuyến mãi & Mã giảm giá Voucher*

---

## 2.5. Kiến trúc tổng thể & Phân tầng hệ thống

### 2.5.1. Lựa chọn kiến trúc Microservices phân tán
Hệ thống AuraTech áp dụng kiến trúc phân tán hướng dịch vụ (Microservices Architecture) kết hợp nền tảng container Docker:
* Mỗi phân hệ nghiệp vụ (`product-service`, `order-service`, `payment-service`, `promotion-service`...) được đóng gói thành một microservice độc lập, chạy trên một cổng mạng riêng và sở hữu cơ sở dữ liệu riêng biệt (Database-per-Service).
* Tầng API Gateway (Spring Cloud Gateway) đóng vai trò cổng ngõ duy nhất tiếp nhận request từ Frontend ReactJS, thực hiện định tuyến, giải mã token JWT và phân quyền.
* Tầng thông điệp bất đồng bộ Apache Kafka đảm bảo truyền thông tin cậy, không làm nghẽn tiến trình xử lý chính của người dùng khi phát sinh các sự kiện hậu mãi.

### 2.5.2. Mô hình phân tầng 5 tầng chuẩn Clean Architecture
Mỗi microservice phía Backend Spring Boot 3.x được tổ chức nghiêm ngặt theo mô hình 5 tầng:
1. **Presentation Tier (ReactJS Frontend & API Client):** Quản lý trạng thái form, tương tác người dùng và đóng gói request Axios.
2. **Controller Tier (`@RestController`):** Tiếp nhận HTTP Request, xác thực bảo mật `@PreAuthorize`, kiểm tra tính hợp lệ dữ liệu `@Valid` DTO và ủy quyền xử lý cho Service.
3. **Service Tier (`@Service` & Interface):** Chứa toàn bộ nghiệp vụ cốt lõi, điều phối transaction, kiểm tra quy tắc nghiệp vụ và giao tiếp với các dịch vụ khác qua Feign Client hoặc Kafka.
4. **Repository Tier (Spring Data JPA):** Kế thừa `JpaRepository`, thực thi các câu lệnh truy vấn CSDL và tối ưu hóa hiệu suất đọc ghi.
5. **Domain Entity Tier (`@Entity`):** Đại diện cho các bảng CSDL vật lý, ánh xạ các trường thuộc tính và quan hệ thực thể.

---

## 2.6. Thiết kế lớp và phương thức (Design by Contract)

Nhằm đảm bảo tính đúng đắn của phần mềm theo phương pháp Thiết kế theo Hợp đồng (Design by Contract - Bertrand Meyer), các phương thức trọng tâm của 3 phân hệ đều được xác định rõ ràng ba điều kiện:
* **Tiền điều kiện (Pre-conditions):** Các ràng buộc bắt buộc dữ liệu đầu vào phải thỏa mãn trước khi phương thức được thực thi.
* **Hậu điều kiện (Post-conditions):** Trạng thái dữ liệu và kết quả đầu ra được bảo đảm sau khi phương thức thực thi thành công.
* **Bất biến (Invariants):** Các quy tắc nghiệp vụ luôn luôn đúng trong suốt vòng đời của đối tượng.

### 2.6.1. Hợp đồng phương thức `updateProduct` (`ProductServiceImpl`)
* **Tiền điều kiện:** `id != null`, `productDto != null`, `productDto.price > 0`, tài khoản người gọi có quyền `ROLE_ADMIN` hoặc `ROLE_STAFF`.
* **Hậu điều kiện:** Bản ghi `Product` được cập nhật trong CSDL; nếu Slug thay đổi thì phải là duy nhất; danh sách biến thể SKU cũ được đồng bộ lại chính xác; sự kiện `ProductUpdatedEvent` được publish thành công lên Kafka.
* **Bất biến:** Giá khuyến mãi `salePrice` (nếu có) luôn luôn nhỏ hơn hoặc bằng giá niêm yết `price`.

### 2.6.2. Hợp đồng phương thức `createOrder` (`OrderServiceImpl`)
* **Tiền điều kiện:** `userId != null`, giỏ hàng có ít nhất 1 sản phẩm, số điện thoại người nhận hợp lệ theo định dạng Việt Nam, `idempotencyKey` không rỗng và chưa từng được xử lý thành công.
* **Hậu điều kiện:** Đơn hàng được tạo ở trạng thái `PENDING`; số lượng tồn kho khả dụng trên Redis bị trừ đúng bằng số lượng đặt; bản ghi `OrderCreatedEvent` được ghi vào bảng Outbox; giỏ hàng của người dùng trên Redis bị xóa sạch.
* **Bất biến:** Tổng giá trị thanh toán cuối cùng `finalAmount` = `subtotal` - `discountAmount` + `shippingFee`, không bao giờ được âm.

### 2.6.3. Hợp đồng phương thức `triggerByEventType` & `IssueVoucherDelegate` (`promotion-service`)
* **Tiền điều kiện:** Sự kiện Kafka gửi sang chứa `triggerType` và `eventVariables` hợp lệ; chiến dịch đang ở trạng thái `ACTIVE` và trong thời hạn hiệu lực.
* **Hậu điều kiện:** Khóa phân tán Redis ngăn chặn kích hoạt trùng lặp; Camunda Process Instance được khởi tạo thành công; ngân sách chiến dịch `remainingBudget` bị trừ chính xác bằng mệnh giá voucher; bản ghi `IssuedVoucher` mới được lưu với trạng thái `AVAILABLE`.
* **Bất biến:** Ngân sách còn lại của chiến dịch `remainingBudget` luôn luôn $\ge 0$.

---

## 2.7. Thiết kế cơ sở dữ liệu (Physical ERD & Chuẩn hóa dữ liệu)

### 2.7.1. Lược đồ CSDL vật lý độc lập (Database-per-Service)
Toàn bộ hệ thống không gộp chung vào một cơ sở dữ liệu duy nhất mà phân tách thành các schema độc lập nhằm đảm bảo tính tự chủ và khả năng mở rộng của từng dịch vụ:
* `product_db` (MariaDB): Lưu trữ các bảng `tbl_category`, `tbl_brand`, `tbl_product`, `tbl_product_variant`, `tbl_attribute`, `tbl_product_attribute_value`, `tbl_product_image`, `tbl_review`.
* `order_db` (PostgreSQL / MariaDB): Lưu trữ các bảng `tbl_order`, `tbl_order_item`, `tbl_outbox_event`.
* `payment_db` (MariaDB): Lưu trữ các bảng `tbl_payment`, `tbl_refund`, `tbl_webhook_log`, `tbl_outbox_event`.
* `promotion_db` (MariaDB): Lưu trữ các bảng `campaigns`, `vouchers`, `issued_vouchers`, `loyalty_transactions` và các bảng nội bộ của Camunda Engine (`act_re_*`, `act_ru_*`, `act_hi_*`).

> **Lưu ý quy chuẩn học thuật:** Giữa các bảng thuộc 2 Microservices khác nhau (ví dụ giữa `tbl_order` và `tbl_user`, hoặc giữa `tbl_order_item` và `tbl_product_variant`) **tuyệt đối không thiết lập ràng buộc khóa ngoại vật lý (Physical Foreign Key Constraint)** mà chỉ lưu trữ khóa logic (`user_id`, `product_id`, `variant_id`) nhằm bảo đảm tính độc lập tuyệt đối giữa các dịch vụ.

### 2.7.2. Phân tích chuẩn hóa dữ liệu (1NF, 2NF, 3NF)
* **Dạng chuẩn hóa 1 (1NF):** Toàn bộ các thuộc tính trong các bảng đều có giá trị nguyên tố (Atomic Values), không chứa mảng lặp lại hoặc nhóm dữ liệu phức tạp lồng nhau trong 1 cột.
* **Dạng chuẩn hóa 2 (2NF):** Tất cả các bảng đều có khóa chính xác định (`id`), mọi thuộc tính không khóa đều phụ thuộc hàm đầy đủ vào toàn bộ khóa chính, triệt tiêu phụ thuộc từng phần.
* **Dạng chuẩn hóa 3 (3NF):** Loại bỏ hoàn toàn các phụ thuộc bắc cầu; các trường thông tin gián tiếp (như thông tin người dùng trong bảng đơn hàng) chỉ lưu mã khóa logic `userId` để truy xuất, không nhân bản tên hay email người dùng vào bảng đơn hàng.

### 2.7.3. Chiến lược đánh chỉ mục B-Tree Indexing
Hệ thống thiết lập chỉ mục B-Tree Index trên các cột có tần suất tìm kiếm và đối soát cao:
* `product_db`: Đánh chỉ mục duy nhất trên cột `slug` của bảng `tbl_product` và `sku` của `tbl_product_variant`; đánh chỉ mục kép trên `(category_id, active, price)` để tối ưu hóa truy vấn lọc danh mục.
* `order_db`: Đánh chỉ mục trên `user_id` và `order_code`; đánh chỉ mục trên `(status, created_at)` phục vụ dashboard vận hành.
* `payment_db`: Đánh chỉ mục trên `order_id` và `transaction_ref` phục vụ tra cứu webhook IPN dưới 5ms.
* `promotion_db`: Đánh chỉ mục trên `(trigger_type, status, start_date, end_date)` phục vụ quét chiến dịch tự động khi có sự kiện Kafka.

---

## 2.8. Thiết kế giao diện (UI Mockups)

Hệ thống giao diện người dùng được xây dựng trên nền tảng Single Page Application (SPA) ReactJS kết hợp TailwindCSS hiện đại, đáp ứng tiêu chuẩn trải nghiệm mượt mà và trực quan.

### 2.8.1. Giao diện Quản lý & Chỉnh sửa sản phẩm (`EditProductModal`)
Giao diện quản trị cho phép nhân viên tìm kiếm sản phẩm, xem bảng danh sách trực quan và mở hộp thoại chỉnh sửa đa năng:
* Khu vực thông tin cơ bản: Tên sản phẩm, đường dẫn định danh (Slug), danh mục, thương hiệu, giá bán niêm yết và giá khuyến mãi.
* Khu vực thông số kỹ thuật động: Tự động kết xuất các ô nhập liệu tương ứng với danh mục đã chọn (CPU, RAM, Ổ cứng...).
* Khu vực biến thể SKU: Bảng quản lý danh sách biến thể kèm mã SKU, giá bán riêng và số lượng tồn kho.
* Khu vực hình ảnh: Trình tải ảnh kéo-thả kết nối MinIO Storage, hiển thị ảnh đại diện và danh sách ảnh gallery xem trước.

### 2.8.2. Giao diện Giỏ hàng & Xem trước chi phí (`CheckoutPage`)
Giao diện thanh toán được thiết kế theo luồng một trang trực quan:
* Bảng tóm tắt đơn hàng hiển thị danh sách sản phẩm, số lượng, đơn giá và thành tiền.
* Ô nhập mã giảm giá Voucher kèm nút "Áp dụng" và thanh trượt quy đổi điểm thưởng tích lũy Loyalty Points.
* Bảng chiết tính chi phí minh bạch: Tạm tính, Giảm giá voucher, Giảm giá điểm thưởng, Thuế VAT (10% tách từ giá), Phí giao hàng và Tổng thanh toán cuối cùng.
* Hộp chọn phương thức thanh toán: "Cổng thanh toán điện tử VNPay" hoặc "Thanh toán tiền mặt khi nhận hàng (COD)".

### 2.8.3. Giao diện Thiết kế chiến dịch khuyến mãi (`CampaignBuilderTab`)
Giao diện Low-code Campaign Builder cho phép nhân viên vận hành tiếp thị xây dựng kịch bản khuyến mãi trực quan:
* Thanh công cụ bên trái chứa danh mục các khối: Triggers (`NewUser`, `OrderSuccess`, `ProductReview`, `ChurnRisk`), Điều kiện (`MemberRank`, `TotalSpending`, `ContainsProduct`) và Hành động (`IssueVoucher`, `UpgradeRank`, `SendEmail`).
* Không gian Canvas trung tâm: Kéo-thả các node, nối các đường liên kết có hướng (Edges) thể hiện luồng rẽ nhánh điều kiện.
* Bảng cấu hình thuộc tính bên phải: Thiết lập ngân sách chiến dịch, thời hạn hiệu lực, tỷ lệ phần trăm giảm giá và nội dung mẫu email thông báo.

---

## 2.9. Kiến trúc vật lý & Triển khai

### 2.9.1. Sơ đồ triển khai hệ thống (Deployment Diagram)
Hệ thống được đóng gói và vận hành hoàn chỉnh trên môi trường Docker Containers và mạng ảo Docker Compose / Kubernetes.

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                           CLIENT BROWSER / MOBILE                               │
│       - ReactJS SPA Web Application (Nginx Alpine Container :80 / :443)         │
└────────────────────────────────────────┬────────────────────────────────────────┘
                                         │ HTTPS / REST JSON
                                         ▼
┌─────────────────────────────────────────────────────────────────────────────────┐
│                    API GATEWAY & SECURITY LAYER (PORT 8080)                     │
│  - Spring Cloud Gateway (Load Balancing, Rate Limiting, Route Definitions)      │
│  - Keycloak Identity Server (:8080/auth - OpenID Connect & OAuth2 JWT Provider) │
└────────────┬───────────────────────────┬───────────────────────────┬────────────┘
             │                           │                           │
             ▼                           ▼                           ▼
┌──────────────────────────┐┌──────────────────────────┐┌──────────────────────────┐
│ PRODUCT SERVICE (:8089)  ││   ORDER SERVICE (:8082)  ││  PAYMENT SERVICE (:8084) │
│ - Spring Boot 3.x App    ││ - Spring Boot 3.x App    ││ - Spring Boot 3.x App    │
│ - MinIO Storage Client   ││ - Redis Lua Script Client││ - VNPay HMAC-SHA512 Calc │
│ - DB: product_db (Maria) ││ - DB: order_db (Postgre) ││ - DB: payment_db (Maria) │
└────────────┬─────────────┘└────────────┬─────────────┘└────────────┬─────────────┘
             │                           │                           │
             │                           ▼                           ▼
             │              ┌──────────────────────────────────────────────────────┐
             │              │             PROMOTION SERVICE (:8087)                │
             │              │ - Spring Boot 3.x + Camunda 7 Engine (Embedded)      │
             │              │ - Low-code BPMN Compiler & JavaDelegates Execution   │
             │              │ - DB: promotion_db (MariaDB :3308)                   │
             └──────────────┼───────────────────────────┬──────────────────────────┘
                            │                           │
                            ▼                           ▼
┌─────────────────────────────────────────────────────────────────────────────────┐
│                        SHARED INFRASTRUCTURE SERVICES                           │
│  - Apache Kafka Cluster (:9092) & Zookeeper / KRaft (Transactional Event Broker)│
│  - Redis Cluster (:6379) (Distributed Lock, Cart Cache, Atomic Stock Lua)      │
│  - Debezium CDC Connector (:8083) (Outbox Table Binlog Streaming to Kafka)      │
│  - MinIO Object Storage (:9000 - Product Images Bucket)                         │
│  - Elasticsearch Cluster (:9200 - Hybrid Vector & Full-text Search Engine)      │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### 2.9.2. Luồng giao tiếp và giao thức mạng giữa các thành phần
1. **Giao tiếp Đồng bộ (Synchronous Communication):** 
   * Trình duyệt Client giao tiếp với API Gateway qua giao thức an toàn `HTTPS/REST` sử dụng mã hóa TLS 1.3.
   * API Gateway xác thực tính hợp lệ của chữ ký điện tử JWT từ Keycloak Authorization Server trước khi chuyển tiếp request vào mạng nội bộ.
   * Giữa các Microservices nội bộ, các lời gọi truy vấn tức thời (như lấy tóm tắt đơn hàng `GET /api/internal/orders/{id}/summary` hoặc nạp thuộc tính khách hàng `UserClient`) được thực hiện qua giao thức HTTP REST sử dụng OpenFeign Client với thời gian chờ kết nối (timeout) tối đa 3 giây.
2. **Giao tiếp Bất đồng bộ (Asynchronous Event-Driven Communication):**
   * Toàn bộ các thao tác phát sinh sự kiện liên dịch vụ (như `OrderCreatedEvent`, `PaymentSuccessEvent`, `OrderCancelledEvent`, `ChurnRiskDetectedEvent`) được ghi nhận bền vững vào bảng Outbox trong cùng Local Transaction với dữ liệu nghiệp vụ.
   * Debezium CDC quét binlog CSDL và đẩy sự kiện lên các topic Kafka (`order-events`, `payment-events`, `user-risk-events`).
   * Các Consumer phía `payment-service`, `inventory-service` và `promotion-service` tiếp nhận sự kiện độc lập để kích hoạt các tác vụ nền, bảo đảm tính nhất quán cuối cùng mà không làm ảnh hưởng tới thời gian phản hồi của người dùng cuối.

---

## 2.10. Kết luận chương 2

Chương 2 đã hoàn thành toàn bộ công tác phân tích và thiết kế hệ thống cho nền tảng Thương mại Điện tử Phân tán AuraTech theo phương pháp hướng đối tượng chuẩn mực. 

Thông qua sự phối hợp nhịp nhàng giữa ba phân hệ trọng tâm: **Quản lý Sản phẩm**, **Đặt hàng & Thanh toán** và **Chiến dịch Khuyến mãi Tự động**, đề tài đã đạt được các kết quả thiết kế then chốt:
1. **Mô hình chức năng hoàn chỉnh:** Xây dựng đầy đủ sơ đồ Use Case tổng quan và phân rã chi tiết, kèm theo hệ thống các bảng đặc tả kịch bản chuẩn 6 phần của PTIT và các biểu đồ hoạt động thể hiện rõ ràng ranh giới nghiệp vụ qua Swimlanes.
2. **Mô hình cấu trúc vững chắc:** Thiết kế sơ đồ lớp thực thể thống nhất toàn hệ thống, xác định đầy đủ thuộc tính chuẩn Java JPA và các mối quan hệ ngữ nghĩa hướng đối tượng chặt chẽ.
3. **Mô hình hành vi sâu sát mã nguồn:** Xây dựng các biểu đồ tuần tự thiết kế chi tiết 5 tầng công nghệ, mô hình hóa chính xác các cơ chế kỹ thuật phức tạp (khóa phân tán Redis Lock, trừ kho nguyên tử Lua script, giao dịch cục bộ TX1/TX2, Transactional Outbox, Debezium CDC, chữ ký số HMAC-SHA512 VNPay và quy trình BPMN Camunda 7).
4. **Kiến trúc phân tán hiện đại:** Phân tầng hệ thống theo chuẩn Clean Architecture, áp dụng mô hình cơ sở dữ liệu độc lập Database-per-Service, chuẩn hóa dữ liệu 3NF và thiết lập sơ đồ triển khai container hóa Docker sẵn sàng cho môi trường thực tế.

Toàn bộ các kết quả phân tích và thiết kế trong Chương 2 là cơ sở lý luận và nền tảng kỹ thuật vững chắc để bước vào **Chương 3: Thiết kế và Triển khai các Giải pháp Kỹ thuật Cốt lõi**, nơi các thuật toán thông minh, kiến trúc xử lý sự kiện bất đồng bộ và quy trình tự động hóa sẽ được hiện thực hóa chi tiết.
