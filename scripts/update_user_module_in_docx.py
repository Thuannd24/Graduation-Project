import os
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

def format_run(run, font_name="Times New Roman", size_pt=13, bold=False, italic=False, color_rgb=(0,0,0)):
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    run.font.color.rgb = RGBColor(*color_rgb)

def add_p(container, text="", style=None, font_name="Times New Roman", size_pt=13, bold=False, italic=False, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=6, space_before=0, line_spacing=1.3):
    p = container.add_paragraph(style=style) if style else container.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.line_spacing = line_spacing
    if text:
        run = p.add_run(text)
        format_run(run, font_name, size_pt, bold, italic)
    return p

def add_img(container, img_path, caption_text, width_inches=5.8):
    abs_path = os.path.abspath(img_path)
    if not os.path.isfile(abs_path):
        print(f"ERROR: Image not found: {abs_path}")
        return
    
    p_img = container.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(4)
    run_img = p_img.add_run()
    run_img.add_picture(abs_path, width=Inches(width_inches))
    
    p_cap = container.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(2)
    p_cap.paragraph_format.space_after = Pt(8)
    run_cap = p_cap.add_run(caption_text)
    format_run(run_cap, "Times New Roman", 11, bold=True, italic=True, color_rgb=(50, 50, 50))

def build_static_design(temp_doc):
    # 1. Tầng Giao diện & Tác nhân
    add_p(temp_doc, "1. Tầng Giao diện & Tác nhân", style='Heading 4', bold=True, space_before=6, space_after=4)
    add_p(temp_doc, "Tác nhân tham gia (Actors):", style='Heading 5', bold=True, space_after=3)
    add_p(temp_doc, "• Customer (Khách hàng): Tác nhân người dùng cuối đã đăng nhập, thực hiện chọn giỏ hàng, xem trước chi phí, chọn địa chỉ, áp dụng voucher, điểm thưởng và xác nhận đặt hàng hoặc thanh toán.", space_after=4)
    add_p(temp_doc, "• Staff (Nhân viên vận hành): Tác nhân nội bộ thực hiện tra cứu danh sách đơn hàng, bàn giao vận chuyển (SHIPPED) và xác nhận nhận hàng hoàn (RETURNED).", space_after=4)
    add_p(temp_doc, "• Admin (Quản trị viên): Kế thừa toàn bộ quyền của Staff, có thêm quyền duyệt hoàn tiền thủ công cho các giao dịch sự cố.", space_after=4)
    
    add_p(temp_doc, "Các màn hình giao diện (Views):", style='Heading 5', bold=True, space_before=4, space_after=3)
    add_p(temp_doc, "• CartView: Quản lý danh sách sản phẩm trong giỏ hàng, cập nhật số lượng, xóa sản phẩm và tích chọn các mặt hàng cần mua để tiến hành checkout.", space_after=4)
    add_p(temp_doc, "• CheckoutView: Màn hình xem trước và xác nhận đơn hàng, hiển thị form chọn địa chỉ nhận hàng, bảng chi tiết các mặt hàng, ô nhập voucher, tùy chọn dùng điểm thưởng tích lũy, bảng tổng hợp chi phí chi tiết và hộp chọn phương thức thanh toán (VNPay / COD).", space_after=4)
    add_p(temp_doc, "• OrderDetailView: Màn hình theo dõi chi tiết trạng thái đơn hàng, hiển thị dòng thời gian giao vận, nút Hủy đơn hàng (khi đơn chưa xuất kho) và nút Thanh toán lại / Đổi sang COD khi phiên trước bị hủy hoặc lỗi.", space_after=4)
    add_p(temp_doc, "• PaymentResultView: Màn hình tiếp nhận kết quả chuyển hướng từ cổng VNPay sau phiên thanh toán, hiển thị trạng thái giao dịch thành công hoặc thất bại.", space_after=6)

    # 2. Tầng Điều khiển & Dịch vụ
    add_p(temp_doc, "2. Tầng Điều khiển & Dịch vụ", style='Heading 4', bold=True, space_before=6, space_after=4)
    add_p(temp_doc, "Tầng Điều khiển (REST Controller):", style='Heading 5', bold=True, space_after=3)
    add_p(temp_doc, "• OrderController: Tiếp nhận các yêu cầu HTTP từ CheckoutView và OrderDetailView:", space_after=3)
    add_p(temp_doc, "  - checkout(dto : CheckoutRequestDto, idempotencyKey : String) : ApiResponse<OrderResponse>: Tiếp nhận yêu cầu tạo đơn hàng có khóa chống trùng lặp.", space_after=3)
    add_p(temp_doc, "  - cancelOrder(id : UUID, reason : CancelReasonDto) : ApiResponse<Void>: Tiếp nhận yêu cầu hủy đơn hàng từ khách hàng hoặc nhân viên.", space_after=3)
    add_p(temp_doc, "  - previewOrder(dto : CheckoutRequestDto) : ApiResponse<OrderPreviewResponse>: Tính toán trước chi phí và chiết khấu.", space_after=4)
    add_p(temp_doc, "• PaymentController: Tiếp nhận các yêu cầu thanh toán và webhook:", space_after=3)
    add_p(temp_doc, "  - initiatePayment(dto : PaymentInitiateDto) : ApiResponse<PaymentInitiateResponse>: Khởi tạo phiên thanh toán VNPay hoặc COD.", space_after=3)
    add_p(temp_doc, "  - retryPayment(orderId : UUID, dto : PaymentRetryDto) : ApiResponse<PaymentInitiateResponse>: Xử lý thanh toán lại hoặc chuyển đổi sang COD.", space_after=3)
    add_p(temp_doc, "  - handleVnPayIpn(params : Map<String, String>) : VnPayIpnResponse: Tiếp nhận và xác thực chữ ký bảo mật Webhook IPN từ cổng VNPay.", space_after=4)

    add_p(temp_doc, "Tầng Dịch vụ Nghiệp vụ (Business Service):", style='Heading 5', bold=True, space_before=4, space_after=3)
    add_p(temp_doc, "• OrderServiceImpl: Hiện thực hóa toàn bộ logic nghiệp vụ đặt hàng:", space_after=3)
    add_p(temp_doc, "  - Thiết lập khóa phân tán Redis Distributed Lock chống gửi lặp request.", space_after=3)
    add_p(temp_doc, "  - Thực thi Redis Lua script nguyên tử để kiểm tra và trừ tồn kho khả dụng tức thời.", space_after=3)
    add_p(temp_doc, "  - Quản lý giao dịch cục bộ Local Transactions: TX1 lưu Order PENDING và chi tiết OrderItems; TX2 ghi nhận sự kiện OrderCreatedEvent vào bảng Outbox.", space_after=3)
    add_p(temp_doc, "  - Xóa giỏ hàng trên Redis và trả về kết quả tạo đơn hàng thành công.", space_after=4)
    add_p(temp_doc, "• PaymentServiceImpl: Hiện thực hóa nghiệp vụ thanh toán trực tuyến và đối soát:", space_after=3)
    add_p(temp_doc, "  - Sinh liên kết chuyển hướng VNPay có chữ ký số bảo mật HMAC-SHA512.", space_after=3)
    add_p(temp_doc, "  - Xác thực chữ ký đối soát Webhook IPN, cập nhật trạng thái Payment sang SUCCESS.", space_after=3)
    add_p(temp_doc, "  - Quản lý thời hạn thanh toán 30 phút, điều phối thanh toán lại và xử lý hoàn tiền qua Kafka Outbox.", space_after=6)

    # 3. Tầng Truy xuất Dữ liệu
    add_p(temp_doc, "3. Tầng Truy xuất Dữ liệu", style='Heading 4', bold=True, space_before=6, space_after=4)
    add_p(temp_doc, "Gồm các Interface Repository kế thừa JpaRepository tương tác với CSDL order_db và payment_db:", space_after=3)
    add_p(temp_doc, "• OrderRepository: Lưu trữ và truy vấn đơn hàng theo userId, mã đơn hàng orderCode và trạng thái status.", space_after=3)
    add_p(temp_doc, "• OrderItemRepository: Lưu trữ các dòng hàng chi tiết thuộc đơn hàng cha.", space_after=3)
    add_p(temp_doc, "• PaymentRepository: Quản lý bản ghi giao dịch thanh toán, mã tham chiếu cổng transactionRef và trạng thái thanh toán.", space_after=3)
    add_p(temp_doc, "• RefundRepository: Quản lý các yêu cầu hoàn tiền tự động và thủ công.", space_after=3)
    add_p(temp_doc, "• OutboxEventRepository: Lưu trữ các sự kiện giao dịch phục vụ Debezium CDC phát tán lên Kafka broker.", space_after=6)

    # 4. Tầng Thực thể Dữ liệu
    add_p(temp_doc, "4. Tầng Thực thể Dữ liệu", style='Heading 4', bold=True, space_before=6, space_after=4)
    add_p(temp_doc, "Gồm các thực thể JPA ánh xạ trực tiếp vào các bảng cơ sở dữ liệu quan hệ:", space_after=3)
    add_p(temp_doc, "• Order: Thực thể đơn hàng cốt lõi (id UUID, orderCode, userId, subtotal, discountAmount, finalAmount, status, paymentMethod, createdAt).", space_after=3)
    add_p(temp_doc, "• OrderItem: Chi tiết dòng hàng gắn liền với Order qua quan hệ Hợp thành (*-- Composition).", space_after=3)
    add_p(temp_doc, "• Payment: Thực thể giao dịch thanh toán (id UUID, orderId, amount, paymentMethod, status, transactionRef, paidAt).", space_after=3)
    add_p(temp_doc, "• Refund: Thực thể yêu cầu hoàn tiền gắn liền với Payment qua quan hệ Hợp thành (*-- Composition).", space_after=3)
    add_p(temp_doc, "• OutboxEvent: Thực thể sự kiện Outbox hỗ trợ Transactional Outbox Pattern.", space_after=6)

def build_dynamic_design(temp_doc):
    # 1. Biểu đồ hoạt động
    add_p(temp_doc, "1. Biểu đồ hoạt động quy trình Đặt hàng & Thanh toán liên thông", style='Heading 5', bold=True, space_before=6, space_after=4)
    add_p(temp_doc, "Biểu đồ hoạt động mô tả quy trình nghiệp vụ liên thông từ thời điểm khách hàng mở giỏ hàng, xác nhận thông tin giao nhận, hệ thống kiểm tra tồn kho và chuyển hướng cổng thanh toán VNPay hoặc xác nhận COD:", space_after=4)
    add_img(temp_doc, "docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/quy-trinh/01-activity-checkout-lien-thong.png", "Hình ảnh: Biểu đồ hoạt động quy trình Đặt hàng và Thanh toán trực tuyến liên thông")
    add_p(temp_doc, "Quy trình được phân định qua 3 làn bơi (Swimlanes) trách nhiệm rõ ràng:", space_after=3)
    add_p(temp_doc, "• Làn Khách hàng: Mở trang thanh toán, nhập thông tin giao hàng, áp dụng voucher/điểm thưởng, chọn phương thức thanh toán (COD hoặc VNPay) và nhấn 'Đặt hàng'. Nếu chọn VNPay, khách quét mã QR hoặc nhập thông tin thẻ để hoàn tất.", space_after=3)
    add_p(temp_doc, "• Làn Hệ thống: Hiển thị form thanh toán, kiểm tra tính hợp lệ dữ liệu và tồn kho khả dụng; tạo đơn hàng mới; nếu là COD thì xác nhận đơn hàng thành công; nếu là VNPay thì sinh liên kết chuyển hướng sang cổng và chờ phản hồi kết quả.", space_after=3)
    add_p(temp_doc, "• Làn Cổng thanh toán VNPay: Hiển thị giao diện cổng thanh toán, xử lý giao dịch tài chính từ ngân hàng và gửi thông báo kết quả giao dịch về cho hệ thống đối soát.", space_after=6)

    # 2. Biểu đồ tuần tự
    add_p(temp_doc, "2. Biểu đồ tuần tự thiết kế chi tiết (Design Sequence Diagrams)", style='Heading 5', bold=True, space_before=8, space_after=4)
    
    # Sequence 1: Checkout
    add_p(temp_doc, "a) Biểu đồ tuần tự Quy trình Checkout & Thanh toán liên thông (Two-Step Chained Invocation)", style='Heading 5', bold=True, italic=True, space_before=4, space_after=3)
    add_p(temp_doc, "Sơ đồ đặc tả chi tiết luồng xử lý qua 5 tầng công nghệ của hệ thống theo đúng mã nguồn triển khai:", space_after=4)
    add_img(temp_doc, "docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/quy-trinh/02-sequence-checkout-lien-thong.png", "Hình ảnh: Biểu đồ tuần tự thiết kế chi tiết quy trình Checkout và Thanh toán liên thông")
    add_p(temp_doc, "Mô tả chi tiết các giai đoạn thực thi trong biểu đồ tuần tự Checkout liên thông:", space_after=3)
    add_p(temp_doc, "• Giai đoạn 1: Xác nhận giỏ hàng & Tạo đơn hàng:", space_after=2)
    add_p(temp_doc, "  - Bước 1-2: Khách hàng chọn sản phẩm, áp voucher/điểm trên CheckoutPage; giao diện validate form và sinh Idempotency-Key (UUIDv4).", space_after=2)
    add_p(temp_doc, "  - Bước 3-6: View gửi request POST /api/v1/orders/checkout; OrderServiceImpl thiết lập khóa phân tán Redis Lock (15 phút) chống trùng lặp.", space_after=2)
    add_p(temp_doc, "  - Bước 7-8: OrderServiceImpl thực thi Redis Lua script nguyên tử để kiểm tra và trừ tồn kho khả dụng tức thời.", space_after=2)
    add_p(temp_doc, "  - Bước 9-14: OrderServiceImpl lưu Order trạng thái PENDING và OrderItems trong Local Transaction TX1; sau đó ghi nhận sự kiện OrderCreatedEvent vào bảng Outbox trong Local Transaction TX2; xóa giỏ hàng Redis và trả về orderId cho View.", space_after=3)
    add_p(temp_doc, "• Giai đoạn 2: Khởi tạo thanh toán & Đối soát cổng VNPay:", space_after=2)
    add_p(temp_doc, "  - Bước 15-20: View tự động gửi POST /api/v1/payments/initiate sang PaymentController; PaymentServiceImpl lấy tóm tắt đơn hàng qua Feign Client và lưu bản ghi Payment ở trạng thái PENDING.", space_after=2)
    add_p(temp_doc, "  - Bước 21-25 (Nhánh COD): PaymentServiceImpl lưu sự kiện PaymentCODConfirmedEvent vào Outbox; Debezium CDC phát tán lên Kafka, OrderKafkaConsumer nhận event và cập nhật Order sang CONFIRMED; hiển thị thông báo đặt hàng COD thành công.", space_after=2)
    add_p(temp_doc, "  - Bước 26-38 (Nhánh VNPay): PaymentServiceImpl sinh URL chuyển hướng có mã hóa chữ ký HMAC-SHA512; khách quét mã QR trên cổng VNPay; Cổng gửi Webhook IPN về endpoint /public/payments/vnpay-ipn; PaymentServiceImpl kiểm tra chữ ký SHA512, cập nhật Payment sang SUCCESS, lưu OutboxEvent và Debezium CDC đẩy event sang Kafka để cập nhật Order sang CONFIRMED.", space_after=6)

    # Sequence 2: Huy don & Hoan tien
    add_p(temp_doc, "b) Biểu đồ tuần tự Quy trình Hủy đơn hàng & Hoàn tiền liên thông", style='Heading 5', bold=True, italic=True, space_before=6, space_after=3)
    add_p(temp_doc, "Sơ đồ phân định rõ ràng giữa hai trường hợp: Khách hàng tự hủy đơn trước giao vận và Nhân viên hủy khi đơn đang giao:", space_after=4)
    add_img(temp_doc, "docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/quy-trinh/05-sequence-huy-hoan-lien-thong.png", "Hình ảnh: Biểu đồ tuần tự thiết kế chi tiết quy trình Hủy đơn hàng và Hoàn tiền liên thông")
    add_p(temp_doc, "Mô tả chi tiết luồng xử lý hủy đơn và hoàn tiền:", space_after=3)
    add_p(temp_doc, "• Nhánh Khách hàng tự hủy trước giao vận (PENDING / CONFIRMED): Khách nhấn Hủy đơn trên OrderDetailPage, OrderServiceImpl cập nhật trạng thái đơn sang CANCELLED, lưu OrderCancelledEvent vào Outbox, hoàn lại tồn kho khả dụng trên Redis (INCRBY) và giải phóng voucher/điểm thưởng.", space_after=3)
    add_p(temp_doc, "• Nhánh Nhân viên hủy khi đơn SHIPPED: Khi khách từ chối nhận hàng, Staff cập nhật đơn sang RETURNING (chờ hoàn hàng); khi hàng về kho thực tế, Staff xác nhận 'Nhận hàng hoàn', hệ thống chuyển trạng thái sang RETURNED, hoàn kho vật lý và phát sự kiện OrderCancelledEvent.", space_after=3)
    add_p(temp_doc, "• Tiến trình hoàn tiền tự động: Debezium CDC phát OrderCancelledEvent lên Kafka topic order-events; OrderKafkaConsumer phía payment-service tiếp nhận; nếu đơn đã thanh toán VNPay thành công (Payment.status = SUCCESS), hệ thống tạo bản ghi Refund trạng thái PENDING; PaymentScheduler quét định kỳ và gọi API hoàn tiền vnpQueryUrl sang cổng VNPay để hoàn tiền về tài khoản ngân hàng của khách hàng.", space_after=6)

    # Sequence 3: Thanh toan lai & Doi COD
    add_p(temp_doc, "c) Biểu đồ tuần tự Quy trình Thanh toán lại & Đổi sang phương thức COD", style='Heading 5', bold=True, italic=True, space_before=6, space_after=3)
    add_p(temp_doc, "Sơ đồ đặc tả cơ chế phục hồi giao dịch khi khách hàng thanh toán lỗi hoặc hủy tại cổng VNPay trong thời hạn 30 phút:", space_after=4)
    add_img(temp_doc, "docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/quy-trinh/06-sequence-thanh-toan-lai.png", "Hình ảnh: Biểu đồ tuần tự thiết kế chi tiết quy trình Thanh toán lại và Đổi phương thức COD")
    add_p(temp_doc, "Mô tả chi tiết luồng xử lý thanh toán lại và chuyển đổi phương thức:", space_after=3)
    add_p(temp_doc, "• Khách hàng mở lại OrderDetailPage, giao diện gọi GET /api/v1/payments/order/{id}/status để lấy thông tin trạng thái và các cờ canRetry / canSwitchToCod.", space_after=3)
    add_p(temp_doc, "• Nếu chọn Thanh toán lại qua VNPay: Hệ thống thiết lập khóa phân tán Redis Lock, cập nhật bản ghi Payment với mã tham chiếu txnRef mới, sinh URL HMAC-SHA512 mới và chuyển hướng khách sang VNPay để hoàn tất thanh toán.", space_after=3)
    add_p(temp_doc, "• Nếu chọn Đổi sang thanh toán COD: Hệ thống kiểm tra hạn mức COD (dưới 20 triệu đồng), cập nhật paymentMethod sang COD, lưu sự kiện PaymentCODConfirmedEvent vào Outbox và đồng bộ sang order-service để chuyển đơn sang CONFIRMED.", space_after=6)

    # 3. Biểu đồ máy trạng thái
    add_p(temp_doc, "3. Biểu đồ máy trạng thái (State Machine Diagrams)", style='Heading 5', bold=True, space_before=8, space_after=4)
    
    add_p(temp_doc, "a) Biểu đồ trạng thái Vòng đời Đơn hàng (Order.status)", style='Heading 5', bold=True, italic=True, space_before=4, space_after=3)
    add_p(temp_doc, "Mô tả vòng đời các trạng thái nghiệp vụ thực tế của thực thể Đơn hàng:", space_after=4)
    add_img(temp_doc, "docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/quy-trinh/03-state-order.png", "Hình ảnh: Biểu đồ máy trạng thái vòng đời Đơn hàng")
    add_p(temp_doc, "• Pending (Chờ thanh toán): Đơn hàng vừa được khởi tạo, tồn kho khả dụng được giữ chỗ trên Redis trong thời hạn 30 phút.", space_after=3)
    add_p(temp_doc, "• Confirmed (Đã xác nhận): Thanh toán VNPay thành công hoặc khách hàng chọn phương thức COD.", space_after=3)
    add_p(temp_doc, "• Shipped (Đang giao hàng): Nhân viên xuất kho đóng gói và bàn giao kiện hàng cho đơn vị vận chuyển.", space_after=3)
    add_p(temp_doc, "• Delivered (Giao thành công): Bưu tá phát hàng thành công tới khách hàng, hoàn tất đơn hàng.", space_after=3)
    add_p(temp_doc, "• Cancelled (Đã hủy): Khách hàng chủ động hủy trước khi giao vận, quá hạn thanh toán 30 phút hoặc giao hàng thất bại trả về kho.", space_after=6)

    add_p(temp_doc, "b) Biểu đồ trạng thái Vòng đời Giao dịch Thanh toán (Payment.status)", style='Heading 5', bold=True, italic=True, space_before=6, space_after=3)
    add_p(temp_doc, "Mô tả vòng đời các trạng thái nghiệp vụ của thực thể Giao dịch thanh toán:", space_after=4)
    add_img(temp_doc, "docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/quy-trinh/04-state-payment.png", "Hình ảnh: Biểu đồ máy trạng thái vòng đời Giao dịch Thanh toán")
    add_p(temp_doc, "• Pending (Chờ thanh toán): Phiên thanh toán được khởi tạo, liên kết VNPay được tạo hoặc đơn hàng COD được ghi nhận.", space_after=3)
    add_p(temp_doc, "• Success (Thành công): Cổng VNPay xác nhận giao dịch thành công qua IPN hoặc bưu tá thu tiền COD.", space_after=3)
    add_p(temp_doc, "• Failed (Thất bại): Giao dịch bị ngân hàng từ chối hoặc khách hàng chủ động hủy tại cổng thanh toán. Khách hàng có thể thử lại để quay về Pending.", space_after=3)
    add_p(temp_doc, "• Refunded (Đã hoàn tiền): Giao dịch thanh toán thành công trước đó được hoàn trả tiền lại tài khoản nguồn của khách khi đơn hàng bị hủy.", space_after=6)

def main():
    docx_path = "docs/bao-cao/baocao/AURATECH.docx"
    print(f"Loading {docx_path}...")
    doc = docx.Document(docx_path)

    # 1. Update paragraph 346: Use case diagram placeholder
    print("1. Updating Use Case Diagram placeholder at paragraph 346...")
    p346 = doc.paragraphs[346]
    p346.text = ""  # clear placeholder text
    # add picture into p346
    run_img = p346.add_run()
    img_uc_path = os.path.abspath("docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/dat-hang/01-use-case.png")
    run_img.add_picture(img_uc_path, width=Inches(5.8))
    p346.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p346.paragraph_format.space_before = Pt(6)
    p346.paragraph_format.space_after = Pt(2)

    # Add caption paragraph right after p346
    p346_cap_elem = parse_xml(
        f'<w:p {nsdecls("w")}>\n'
        f'  <w:pPr>\n'
        f'    <w:jc w:val="center"/>\n'
        f'    <w:spacing w:before="40" w:after="160"/>\n'
        f'  </w:pPr>\n'
        f'  <w:r>\n'
        f'    <w:rPr>\n'
        f'      <w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/>\n'
        f'      <w:b/>\n'
        f'      <w:i/>\n'
        f'      <w:sz w:val="22"/>\n'
        f'      <w:color w:val="333333"/>\n'
        f'    </w:rPr>\n'
        f'    <w:t>Hình ảnh 5: Biểu đồ Use Case phân hệ Đặt hàng và Thanh toán trực tuyến</w:t>\n'
        f'  </w:r>\n'
        f'</w:p>'
    )
    p346._element.addnext(p346_cap_elem)
    print("Use Case diagram and caption successfully updated!")

    # 2. Insert static design at paragraph 531: 'd) Thiết kế tĩnh modul Đặt hàng và thanh toán trực tuyến'
    # Find paragraph 531 again by text
    p_static = None
    for p in doc.paragraphs:
        if "d) Thiết kế tĩnh modul Đặt hàng và thanh toán trực tuyến" in p.text:
            p_static = p
            break
    
    if p_static:
        print(f"2. Found static design section: '{p_static.text}'. Building content...")
        temp_doc_static = docx.Document()
        build_static_design(temp_doc_static)
        
        # Insert elements right after p_static
        curr_elem = p_static._element
        for el in temp_doc_static._element.body:
            if el.tag.endswith('sectPr'):
                continue
            curr_elem.addnext(el)
            curr_elem = el
        print("Static design section successfully populated!")
    else:
        print("WARNING: Could not find static design paragraph!")

    # 3. Insert dynamic design at paragraph 604: 'd) Thiết kế động modul Đặt hàng và thanh toán trực tuyến'
    p_dynamic = None
    for p in doc.paragraphs:
        if "d) Thiết kế động modul Đặt hàng và thanh toán trực tuyến" in p.text:
            p_dynamic = p
            break

    if p_dynamic:
        print(f"3. Found dynamic design section: '{p_dynamic.text}'. Building content...")
        temp_doc_dyn = docx.Document()
        build_dynamic_design(temp_doc_dyn)

        curr_elem = p_dynamic._element
        for el in temp_doc_dyn._element.body:
            if el.tag.endswith('sectPr'):
                continue
            curr_elem.addnext(el)
            curr_elem = el
        print("Dynamic design section successfully populated!")
    else:
        print("WARNING: Could not find dynamic design paragraph!")

    # Save document
    print(f"Saving updated {docx_path}...")
    doc.save(docx_path)
    print("SUCCESS: AURATECH.docx has been updated with the user's module content and diagrams!")

if __name__ == '__main__':
    main()
