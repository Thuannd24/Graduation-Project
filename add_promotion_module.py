import os
import sys
import docx
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH

def main():
    backup_path = 'docs/bao-cao/baocao/AURATECH_backup_20261124.docx'
    output_path = 'docs/bao-cao/baocao/AURATECH.docx'

    if not os.path.exists(backup_path):
        print(f"Error: {backup_path} not found!")
        sys.exit(1)

    print("Loading pristine backup document...")
    doc = docx.Document(backup_path)

    # Locate paragraph 533: 3.3.2. Thiết kế động
    idx_332 = None
    for i, p in enumerate(doc.paragraphs):
        if p.text.strip() == '3.3.2. Thiết kế động':
            idx_332 = i
            break

    if idx_332 is None:
        print("Error: Could not find '3.3.2. Thiết kế động'!")
        sys.exit(1)

    print(f"Found '3.3.2. Thiết kế động' at index {idx_332}")

    p_332 = doc.paragraphs[idx_332]
    p_prod_dyn = doc.paragraphs[idx_332 + 1] # a) Thiết kế động module Quản lý sản phẩm
    p_img23 = doc.paragraphs[idx_332 + 2]    # image 23 drawing (mistaken state diagram)
    p_cap23 = doc.paragraphs[idx_332 + 3]    # caption 23
    p_seq_title = doc.paragraphs[idx_332 + 4] # MÔ TẢ CHI TIẾT CÁC BƯỚC TRONG BIỂU ĐỒ TUẦN TỰ TẠO MỚI SẢN PHẨM

    # Find Hình ảnh 24
    idx_img24 = None
    for i in range(idx_332 + 5, len(doc.paragraphs)):
        if 'Hình ảnh 24' in doc.paragraphs[i].text:
            idx_img24 = i
            break

    p_img24 = doc.paragraphs[idx_img24 - 1]
    p_cap24 = doc.paragraphs[idx_img24]

    # Find 3.4. Thiết kế triển khai
    idx_34 = None
    for i in range(idx_img24 + 1, len(doc.paragraphs)):
        if '3.4. Thiết kế triển khai' in doc.paragraphs[i].text:
            idx_34 = i
            break

    p_34 = doc.paragraphs[idx_34]
    print(f"Found 'Hình ảnh 24' at {idx_img24}, '3.4. Thiết kế triển khai' at {idx_34}")

    # Helper function to add a styled paragraph to doc and place it before a target element
    def add_p(text, before_el, bold_prefix='', font_name='Times New Roman', font_size=12, bold=False, italic=False, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=4, space_before=2):
        p = doc.add_paragraph()
        p.alignment = align
        p.paragraph_format.space_after = Pt(space_after)
        p.paragraph_format.space_before = Pt(space_before)
        p.paragraph_format.line_spacing = 1.2
        if bold_prefix:
            r_pre = p.add_run(bold_prefix)
            r_pre.font.name = font_name
            r_pre.font.size = Pt(font_size)
            r_pre.font.bold = True
        if text:
            r_txt = p.add_run(text)
            r_txt.font.name = font_name
            r_txt.font.size = Pt(font_size)
            r_txt.font.bold = bold
            r_txt.font.italic = italic
        before_el.addprevious(p._element)
        return p

    def add_heading_p(text, before_el, font_size=13, space_before=14, space_after=6):
        return add_p(text, before_el, font_size=font_size, bold=True, align=WD_ALIGN_PARAGRAPH.LEFT, space_before=space_before, space_after=space_after)

    def add_img_p(img_path, caption_text, before_el, width_inch=6.0):
        if not os.path.exists(img_path):
            print(f"ERROR: Image not found: {img_path}")
            return None
        p_img = doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.space_before = Pt(8)
        p_img.paragraph_format.space_after = Pt(4)
        run_img = p_img.add_run()
        run_img.add_picture(img_path, width=Inches(width_inch))
        before_el.addprevious(p_img._element)

        p_cap = doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.space_before = Pt(2)
        p_cap.paragraph_format.space_after = Pt(8)
        run_cap = p_cap.add_run(caption_text)
        run_cap.font.name = 'Times New Roman'
        run_cap.font.size = Pt(10)
        run_cap.font.bold = True
        run_cap.font.italic = True
        before_el.addprevious(p_cap._element)
        return p_img, p_cap

    # All diagram paths
    img_class_order = 'docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/quy-trinh/07-class-dat-hang-thanh-toan.png'
    img_class_promo = 'docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/khuyen-mai/05-class-khuyen-mai.png'

    img_act_prod = 'docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/san-pham/02-activity-san-pham.png'
    img_act_checkout = 'docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/quy-trinh/01-activity-checkout-lien-thong.png'
    img_act_promo = 'docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/khuyen-mai/02-activity-khuyen-mai.png'

    img_seq_checkout = 'docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/quy-trinh/02-sequence-checkout-lien-thong.png'
    img_seq_promo = 'docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/khuyen-mai/03-sequence-khuyen-mai.png'

    img_state_prod = 'docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/san-pham/original_image9_state_product.png'
    img_state_order_vp = 'docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/quy-trinh/03-state-order-vp.png'
    img_state_promo = 'docs/bao-cao/chuong-2-dat-hang-thanh-toan/diagrams/khuyen-mai/04-state-khuyen-mai.png'

    all_imgs = [img_class_order, img_class_promo, img_act_prod, img_act_checkout, img_act_promo, img_seq_checkout, img_seq_promo, img_state_prod, img_state_order_vp, img_state_promo]
    for pth in all_imgs:
        if not os.path.exists(pth):
            print(f"ERROR: Missing file {pth}")
            sys.exit(1)
        print(f"Verified image: {pth} ({os.path.getsize(pth)} bytes)")

    # 1. Clean up old placeholders between p_cap24 and p_34
    old_paras_to_remove = []
    for i in range(idx_img24 + 1, idx_34):
        old_paras_to_remove.append(doc.paragraphs[i])

    for p in old_paras_to_remove:
        p._element.getparent().remove(p._element)

    # 2. Remove p_prod_dyn ("a) Thiết kế động module Quản lý sản phẩm")
    p_prod_dyn._element.getparent().remove(p_prod_dyn._element)

    # 3. Remove p_img23 and p_cap23 from the Activity section because it was a STATE diagram!
    p_img23._element.getparent().remove(p_img23._element)
    p_cap23._element.getparent().remove(p_cap23._element)

    # =========================================================================
    # 3B. SECTION 3.3.1 d): THIẾT KẾ TĨNH MODULE ĐẶT HÀNG & THANH TOÁN TRỰC TUYẾN
    # Insert right before "f) Thiết kế tĩnh modul Thiết lập chiến dịch khuyến mãi tự động"
    # =========================================================================
    p_promo_static_el = None
    for p in doc.paragraphs:
        if 'f) Thiết kế tĩnh modul Thiết lập chiến dịch khuyến mãi tự động' in p.text:
            p_promo_static_el = p._element
            break

    if p_promo_static_el is None:
        print("Error: Could not find 'f) Thiết kế tĩnh modul...'")
        sys.exit(1)

    add_heading_p("1. Tầng Giao diện & Tác nhân", p_promo_static_el, font_size=12, space_before=8, space_after=4)
    add_p("Tác nhân tham gia (Actors):", p_promo_static_el, bold=True, space_after=2)
    add_p("Lớp cơ sở chứa thông tin tài khoản thành viên chung (id, username, fullName, email, phoneNumber, active) và phương thức đăng nhập.", p_promo_static_el, bold_prefix="Member: ", space_after=2)
    add_p("Kế thừa từ Member (Customer -down-|> Member), bổ sung thuộc tính hạng thành viên (memberRank), điểm tích lũy (loyaltyPoints) cùng các thao tác đặt hàng và thanh toán lại.", p_promo_static_el, bold_prefix="Customer: ", space_after=4)
    add_p("Các màn hình giao diện (Views):", p_promo_static_el, bold=True, space_after=2)
    add_p("Trang quản lý giỏ hàng hiển thị danh sách sản phẩm đã chọn, tính toán tạm tính và điều hướng sang quy trình thanh toán.", p_promo_static_el, bold_prefix="CartPage: ", space_after=2)
    add_p("Biểu mẫu xác nhận đơn hàng chi tiết, quản lý Form State nhập liệu giao nhận (txtRecipientName, txtPhoneNumber, txtShippingAddress), mã voucher/điểm thưởng, phương thức thanh toán (selPaymentMethod) và sinh mã chống lặp idempotencyKey (UUID).", p_promo_static_el, bold_prefix="CheckoutPage: ", space_after=2)
    add_p("Trang chi tiết đơn hàng tiếp nhận điều hướng quay về từ VNPay, tự động đối soát trạng thái thanh toán thật từ máy chủ (loadPaymentStatus) và hỗ trợ thanh toán lại khi cần.", p_promo_static_el, bold_prefix="OrderDetailPage: ", space_after=6)

    add_heading_p("2. Tầng Điều khiển & Dịch vụ", p_promo_static_el, font_size=12, space_before=8, space_after=4)
    add_p("Tầng Điều khiển (REST Controllers):", p_promo_static_el, bold=True, space_after=2)
    add_p("Tiếp nhận yêu cầu từ CheckoutPage, xác thực định danh JWT qua AuthenticatedUserResolver và cung cấp các endpoint previewCheckout(), checkout() (kèm Idempotency-Key), getOrder().", p_promo_static_el, bold_prefix="OrderController: ", space_after=2)
    add_p("Tiếp nhận yêu cầu khởi tạo và truy vấn trạng thái giao dịch qua các endpoint initiatePayment(), retryPayment(), getPaymentStatus().", p_promo_static_el, bold_prefix="PaymentController: ", space_after=2)
    add_p("Tiếp nhận callback/Webhook IPN từ cổng thanh toán VNPay qua endpoint vnpayCallback(queryParams).", p_promo_static_el, bold_prefix="WebhookController: ", space_after=4)
    add_p("Tầng Dịch vụ Nghiệp vụ (Business Services):", p_promo_static_el, bold=True, space_after=2)
    add_p("Hiện thực hóa logic đặt hàng trong order-service: tiêm OrderRepository, OrderItemRepository, OutboxEventRepository, RedisTemplate và Feign Client (PromotionClient, UserClient); thực thi createOrder(), validateCheckoutRules(), applyCouponToOrder(), applyPointsToOrder(), saveOrderCreatedOutboxEvent() và updateOrderStatus().", p_promo_static_el, bold_prefix="OrderServiceImpl: ", space_after=2)
    add_p("Hiện thực hóa logic thanh toán trong payment-service: tiêm PaymentRepository, WebhookLogRepository, OutboxEventRepository và StringRedisTemplate; thực thi initiatePayment(), guardInFlightVnPayAttempt(), buildVnPayUrl(), hmacSha512(), verifyVnPayCallback() và saveWebhookLog().", p_promo_static_el, bold_prefix="PaymentServiceImpl: ", space_after=6)

    add_heading_p("3. Tầng Truy xuất Dữ liệu", p_promo_static_el, font_size=12, space_before=8, space_after=4)
    add_p("Gồm 5 Interface Repository cốt lõi kế thừa JpaRepository tương tác với CSDL MariaDB:", p_promo_static_el, space_after=2)
    add_p("Lưu trữ, truy vấn khóa bi quan (findByIdForUpdate) và đếm số đơn chờ thanh toán (countByUserIdAndStatusIn).", p_promo_static_el, bold_prefix="OrderRepository: ", space_after=2)
    add_p("Lưu danh sách các dòng hàng chi tiết (saveAll) và truy vấn dòng hàng theo đơn (findByOrderId).", p_promo_static_el, bold_prefix="OrderItemRepository: ", space_after=2)
    add_p("Lưu các bản ghi sự kiện Outbox phục vụ cơ chế đồng bộ phân tán qua Debezium CDC và Kafka.", p_promo_static_el, bold_prefix="OutboxEventRepository: ", space_after=2)
    add_p("Lưu trữ giao dịch thanh toán và khóa dòng theo mã giao dịch hoặc mã đơn (findByTxnRefWithLock, findByOrderIdWithLock).", p_promo_static_el, bold_prefix="PaymentRepository: ", space_after=2)
    add_p("Lưu vết toàn bộ payload và kết quả xác thực chữ ký từ Webhook VNPay.", p_promo_static_el, bold_prefix="WebhookLogRepository: ", space_after=6)

    add_heading_p("4. Tầng Thực thể Dữ liệu", p_promo_static_el, font_size=12, space_before=8, space_after=4)
    add_p("Gồm 5 thực thể ánh xạ trực tiếp vào các bảng cơ sở dữ liệu phân tán của hai phân hệ, được tổ chức theo 3 nhóm ngữ nghĩa:", p_promo_static_el, space_after=4)
    add_p("Order (thông tin đơn hàng, tổng tiền, giảm giá, phí vận chuyển, VAT, địa chỉ giao nhận) và OrderItem (hợp thành từ Order, lưu bản chụp sản phẩm tại thời điểm mua).", p_promo_static_el, bold_prefix="1. Nhóm đơn hàng & chi tiết: ", space_after=2)
    add_p("Payment (thu nạp theo đơn hàng, lưu mã giao dịch txnRef, gatewayTxnId, số tiền, trạng thái thanh toán) và WebhookLog (ghi nhận log đối soát callback VNPay).", p_promo_static_el, bold_prefix="2. Nhóm thanh toán & đối soát cổng: ", space_after=2)
    add_p("OutboxEvent (lưu sự kiện OrderCreatedEvent / PaymentSuccessEvent phục vụ truyền thông điệp tin cậy).", p_promo_static_el, bold_prefix="3. Nhóm đồng bộ sự kiện phân tán: ", space_after=6)

    add_img_p(img_class_order, "HÌNH ẢNH 11: BIỂU ĐỒ LỚP THIẾT KẾ MODULE ĐẶT HÀNG VÀ THANH TOÁN TRỰC TUYẾN", p_promo_static_el, width_inch=6.5)

    # =========================================================================
    # 3C. SECTION 3.3.1 f): THIẾT KẾ TĨNH MODULE THIẾT LẬP CHIẾN DỊCH KHUYẾN MÃI TỰ ĐỘNG
    # Insert right before "3.3.2. Thiết kế động" (p_332._element)
    # =========================================================================
    p_332_el = p_332._element

    add_heading_p("1. Tầng Giao diện & Tác nhân", p_332_el, font_size=12, space_before=8, space_after=4)
    add_p("Tác nhân tham gia (Actors):", p_332_el, bold=True, space_after=2)
    add_p("Lớp cơ sở chứa thông tin tài khoản thành viên chung (id, username, fullName, email, phoneNumber, active).", p_332_el, bold_prefix="Member: ", space_after=2)
    add_p("Kế thừa từ Member (Staff -down-|> Member), đại diện cho nhân sự vận hành/quản trị chiến dịch với thuộc tính phân quyền role, department và các thao tác quản lý, triển khai chiến dịch.", p_332_el, bold_prefix="Staff: ", space_after=4)
    add_p("Các màn hình giao diện (Views):", p_332_el, bold=True, space_after=2)
    add_p("Màn hình danh sách các chiến dịch khuyến mãi hiện có, cho phép bật/tắt trạng thái kích hoạt (onToggleActive) hoặc khởi tạo chiến dịch mới.", p_332_el, bold_prefix="CampaignsList: ", space_after=2)
    add_p("Không gian thiết kế quy trình trực quan (Campaign Builder) quản lý tập nút wfNodes, cạnh wfEdges, kết quả kiểm tra validationResult và kích hoạt validateWorkflow(), openDeployModal(), submitDeploy().", p_332_el, bold_prefix="CampaignsTab: ", space_after=2)
    add_p("Hộp thoại nhập thông tin triển khai chiến dịch (txtName, dtpStartDate, dtpEndDate), kiểm tra hợp lệ khoảng thời gian dateRangeInvalid trước khi gửi yêu cầu lên Camunda Engine.", p_332_el, bold_prefix="DeployModal: ", space_after=6)

    add_heading_p("2. Tầng Điều khiển & Dịch vụ", p_332_el, font_size=12, space_before=8, space_after=4)
    add_p("Tầng Điều khiển (REST Controller):", p_332_el, bold=True, space_after=2)
    add_p("Tiếp nhận yêu cầu từ CampaignsTab và DeployModal với bảo mật @PreAuthorize('ROLE_ADMIN' | 'ROLE_STAFF'), điều phối các endpoint validateWorkflow(), createCampaign(), getAllCampaigns(), toggleCampaignActive().", p_332_el, bold_prefix="CampaignController: ", space_after=4)
    add_p("Tầng Dịch vụ Nghiệp vụ (Business Services):", p_332_el, bold=True, space_after=2)
    add_p("Hiện thực hóa thiết lập & triển khai chiến dịch: tiêm CampaignRepository, IssuedVoucherRepository, WorkflowValidatorService, BpmnCompilerService, Camunda RepositoryService/RuntimeService để kiểm tra đồ thị, biên dịch BPMN 2.0 XML và đồng bộ tạm ngưng/kích hoạt trên Camunda.", p_332_el, bold_prefix="CampaignServiceImpl: ", space_after=2)
    add_p("Xử lý cấp phát voucher cá nhân hóa (issuePercent, issueFixed, issueFreeship) gắn với khấu trừ ngân sách an toàn qua CampaignBudgetService và sinh mã độc bản generateUniqueCode().", p_332_el, bold_prefix="VoucherIssuanceServiceImpl: ", space_after=2)
    add_p("Bảo vệ chống thực thi trùng lặp các tác vụ phụ (email, điểm thưởng) khi Camunda Job tự động thử lại qua alreadyExecuted() và markExecuted().", p_332_el, bold_prefix="IdempotencyGuardService: ", space_after=6)

    add_heading_p("3. Tầng Truy xuất Dữ liệu", p_332_el, font_size=12, space_before=8, space_after=4)
    add_p("Gồm 3 Interface Repository cốt lõi kế thừa JpaRepository tương tác với CSDL promotion_db:", p_332_el, space_after=2)
    add_p("Lưu trữ chiến dịch, khóa bi quan khi trừ ngân sách (findByIdForUpdate), kiểm tra trùng khóa BPMN (existsByBpmnProcessDefinitionKey) và truy vấn chiến dịch đang chạy theo trigger.", p_332_el, bold_prefix="CampaignRepository: ", space_after=2)
    add_p("Lưu trữ mã ưu đãi đã cấp phát, truy vấn chống cấp trùng (findByIdempotencyKey) và thống kê số lượng theo trạng thái.", p_332_el, bold_prefix="IssuedVoucherRepository: ", space_after=2)
    add_p("Kiểm tra tồn tại và ghi nhận dấu vết các hành động phụ đã thực thi theo khóa tiến trình Camunda (existsByIdempotencyKey).", p_332_el, bold_prefix="ExecutedActionRepository: ", space_after=6)

    add_heading_p("4. Tầng Thực thể Dữ liệu", p_332_el, font_size=12, space_before=8, space_after=4)
    add_p("Gồm 3 thực thể ánh xạ trực tiếp vào các bảng cơ sở dữ liệu của promotion-service:", p_332_el, space_after=4)
    add_p("Lưu định nghĩa chiến dịch tự động (name, totalBudget, remainingBudget, startDate, endDate, bpmnProcessDefinitionKey, workflowJson, bpmnXml, triggerType, active).", p_332_el, bold_prefix="Campaign: ", space_after=2)
    add_p("Thu nạp từ Campaign, lưu thông tin voucher cá nhân hóa cấp cho khách hàng (code, userId, campaignId, voucherType, status, discountPercent, maxDiscountAmount, discountAmount, minOrderValue, restrictedCategoryIds, restrictedProductIds, expiresAt, idempotencyKey).", p_332_el, bold_prefix="IssuedVoucher: ", space_after=2)
    add_p("Lưu vết idempotencyKey và actionType của các tác vụ Camunda Delegate nhằm đảm bảo tính lũy đẳng khi retry.", p_332_el, bold_prefix="ExecutedAction: ", space_after=6)

    add_img_p(img_class_promo, "HÌNH ẢNH 12: BIỂU ĐỒ LỚP THIẾT KẾ MODULE THIẾT LẬP CHIẾN DỊCH KHUYẾN MÃI TỰ ĐỘNG", p_332_el, width_inch=6.5)

    # =========================================================================
    # 4. SECTION 3.3.2.1: BIỂU ĐỒ HOẠT ĐỘNG (ACTIVITY DIAGRAMS)
    # =========================================================================
    add_heading_p("3.3.2.1. Biểu đồ hoạt động (Activity Diagrams)", p_seq_title._element, font_size=13, space_before=14, space_after=6)

    # a) Activity Product
    add_heading_p("a) Phân hệ Quản lý sản phẩm", p_seq_title._element, font_size=12, space_before=8, space_after=4)
    add_p("Biểu đồ hoạt động mô tả quy trình nghiệp vụ thêm mới và cập nhật sản phẩm trong hệ thống AuraTech. Quy trình được phân định rõ ràng qua 3 làn bơi (Swimlanes): Nhân viên quản trị (thao tác biểu mẫu, nhập thông tin, chọn cấu hình thuộc tính động và biến thể SKU), Hệ thống Backend AuraTech (kiểm tra tính hợp lệ, kiểm tra trùng lặp slug, điều phối giao dịch lưu trữ cơ sở dữ liệu và đồng bộ tìm kiếm), và Dịch vụ lưu trữ MinIO (tiếp nhận tải lên và lưu trữ các tệp hình ảnh sản phẩm):", p_seq_title._element, space_after=6)
    add_img_p(img_act_prod, "Hình ảnh 23. Biểu đồ hoạt động quy trình Thêm mới & Cập nhật sản phẩm", p_seq_title._element, width_inch=5.8)

    # b) Activity Order & Payment
    add_heading_p("b) Phân hệ Đặt hàng và thanh toán trực tuyến", p_seq_title._element, font_size=12, space_before=12, space_after=4)
    add_p("Biểu đồ hoạt động mô tả quy trình liên thông từ lúc khách hàng duyệt giỏ hàng, xác nhận thông tin giao nhận, hệ thống kiểm tra tồn kho, chuyển hướng cổng thanh toán VNPay và tiếp nhận kết quả giao dịch. Nhằm tuân thủ chuẩn mực thiết kế mô hình hóa quy trình nghiệp vụ (Business Workflow), biểu đồ được tổ chức rõ ràng theo ba làn bơi (Swimlanes) thể hiện ranh giới trách nhiệm giữa Người dùng, Hệ thống nội bộ và Cổng thanh toán bên thứ ba:", p_seq_title._element, space_after=6)
    add_img_p(img_act_checkout, "Hình ảnh 24. Biểu đồ hoạt động quy trình Đặt hàng và Thanh toán liên thông", p_seq_title._element, width_inch=6.2)
    add_p("Quy trình hoạt động liên thông gồm 3 làn bơi phân định trách nhiệm cụ thể như sau:", p_seq_title._element, bold=True, space_after=4)
    add_p("Khách hàng truy cập trang thanh toán (CheckoutPage), lựa chọn địa chỉ nhận hàng, áp dụng mã giảm giá voucher/điểm thưởng và chọn phương thức thanh toán (COD hoặc VNPay). Khách hàng xác nhận đặt hàng, chuyển sang giao diện cổng thanh toán (đối với VNPay) để quét mã QR hoặc nhập OTP ngân hàng, sau đó theo dõi trang kết quả xử lý đơn hàng. Trường hợp thanh toán thất bại hoặc quá hạn, khách hàng có thể chọn thanh toán lại hoặc chuyển đổi sang phương thức COD ngay trên giao diện.", p_seq_title._element, bold_prefix="• Làn bơi Khách hàng (Client): ", space_after=4)
    add_p("Tiếp nhận yêu cầu đặt hàng, xác thực tính hợp lệ dữ liệu và thực hiện kiểm tra - giữ tồn kho nguyên tử trên bộ nhớ đệm Redis. Hệ thống tính toán tổng tiền, chiết khấu và tạo bản ghi Đơn hàng (Order) ở trạng thái chờ (PENDING). Đối với đơn COD, hệ thống xác nhận đơn ngay; đối với đơn VNPay, hệ thống sinh URL thanh toán có gắn chữ ký số an toàn HMAC-SHA512. Đồng thời, hệ thống lắng nghe Webhook IPN từ VNPay, kiểm tra đối soát chữ ký, cập nhật trạng thái đơn hàng sang CONFIRMED và kích hoạt phát tán sự kiện sang hạ tầng Kafka.", p_seq_title._element, bold_prefix="• Làn bơi Hệ thống AuraTech: ", space_after=4)
    add_p("Tiếp nhận yêu cầu tạo phiên thanh toán từ AuraTech, hiển thị màn hình thanh toán an toàn chuẩn VNPAY-QR/Thẻ ngân hàng, xác thực thông tin tài khoản và mã OTP của khách hàng. Sau khi trừ tiền thành công, cổng thanh toán điều hướng khách hàng trở lại trang kết quả của AuraTech và đồng thời phát Webhook IPN máy chủ đến máy chủ (Server-to-Server) để xác nhận trạng thái thanh toán cuối cùng.", p_seq_title._element, bold_prefix="• Làn bơi Cổng thanh toán VNPay: ", space_after=6)

    # c) Activity Promotion
    add_heading_p("c) Phân hệ Thiết lập chiến dịch khuyến mãi tự động", p_seq_title._element, font_size=12, space_before=12, space_after=4)
    add_p("Biểu đồ hoạt động phân hệ Khuyến mãi tự động mô tả quy trình 2 giai đoạn: Giai đoạn Quản trị viên thiết kế quy trình tiếp thị động trên màn hình kéo-thả Campaign Builder, hệ thống tự động kiểm tra cú pháp và biên dịch sang chuẩn BPMN 2.0 XML để deploy vào Camunda Engine; và Giai đoạn hệ thống tự động lắng nghe sự kiện nghiệp vụ (đơn hàng mới, cảnh báo AI về khách hàng có nguy cơ rời bỏ) để đánh giá điều kiện rẽ nhánh và tự động cấp phát voucher cá nhân hóa vào ví người dùng:", p_seq_title._element, space_after=6)
    add_img_p(img_act_promo, "Hình ảnh 25. Biểu đồ hoạt động quy trình Thiết lập & Kích hoạt chiến dịch khuyến mãi tự động", p_seq_title._element, width_inch=5.8)
    add_p("Quy trình hoạt động phân hệ Khuyến mãi được tổ chức qua các làn bơi phân định trách nhiệm:", p_seq_title._element, bold=True, space_after=4)
    add_p("Quản trị viên truy cập giao diện Campaign Builder, kéo-thả các khối sự kiện kích hoạt (Trigger), cổng rẽ nhánh logic và hành động thưởng (Voucher Action). Quản trị viên thiết lập hạn mức ngân sách giải ngân, trần giảm giá và thời gian chạy chiến dịch, sau đó nhấn nút Triển khai chiến dịch.", p_seq_title._element, bold_prefix="• Làn bơi Quản trị viên / Staff: ", space_after=4)
    add_p("Hệ thống kiểm tra tính hợp lệ của đồ thị workflow (không có nút mồ côi, không lặp vô tận). Sau khi hợp lệ, hệ thống chuyển đổi JSON sang định dạng BPMN 2.0 XML và deploy vào Camunda 7 Engine ở trạng thái ACTIVE. Khi có sự kiện Kafka phát sinh, Camunda tự động sinh Process Instance, kiểm tra khóa Redis chống lặp, đánh giá điều kiện hạng thành viên/giá trị đơn hàng. Nếu đủ điều kiện, hệ thống dùng Pessimistic Lock trừ ngân sách, sinh mã voucher độc bản, lưu vào ví khách hàng và gọi Feign Client gửi thông báo.", p_seq_title._element, bold_prefix="• Làn bơi Hệ thống AuraTech & Camunda Engine: ", space_after=4)
    add_p("Khách hàng thỏa mãn điều kiện nhận thông báo ưu đãi qua Email hoặc Push Notification, voucher tự động xuất hiện trong ví giảm giá và khách hàng có thể áp dụng ngay trong lần mua sắm tiếp theo.", p_seq_title._element, bold_prefix="• Làn bơi Khách hàng mục tiêu: ", space_after=6)

    # =========================================================================
    # 5. SECTION 3.3.2.2: BIỂU ĐỒ TUẦN TỰ (SEQUENCE DIAGRAMS)
    # =========================================================================
    add_heading_p("3.3.2.2. Biểu đồ tuần tự (Sequence Diagrams)", p_seq_title._element, font_size=13, space_before=16, space_after=6)
    add_heading_p("a) Phân hệ Quản lý sản phẩm", p_seq_title._element, font_size=12, space_before=8, space_after=4)

    # p_seq_title ("MÔ TẢ CHI TIẾT CÁC BƯỚC..."), 64 steps, p_img24, and p_cap24 remain here!
    p_cap24.text = "Hình ảnh 26. Biểu đồ tuần tự module sửa sản phẩm (Spring Boot Architecture)"
    for r in p_cap24.runs:
        r.font.name = 'Times New Roman'
        r.font.size = Pt(10)
        r.font.bold = True
        r.font.italic = True

    # 6. Insert Order & Payment Sequence right before p_34._element
    ref_el = p_34._element

    add_heading_p("b) Phân hệ Đặt hàng và thanh toán trực tuyến", ref_el, font_size=12, space_before=14, space_after=4)
    add_p("Phân hệ Đặt hàng và Thanh toán trực tuyến đặc tả luồng xử lý chính (Happy Path) của quy trình đặt hàng và thanh toán trực tuyến qua cổng VNPay theo chuẩn đối tượng BCE (Actor – Boundary – Control – Entity) đồng bộ với kiến trúc Spring Boot phân tầng của hệ thống:", ref_el, space_after=6)

    add_img_p(img_seq_checkout, "Hình ảnh 27. Biểu đồ tuần tự thiết kế chi tiết quy trình Đặt hàng và Thanh toán trực tuyến (VNPay)", ref_el, width_inch=6.5)

    add_heading_p("MÔ TẢ CHI TIẾT CÁC BƯỚC TRONG BIỂU ĐỒ TUẦN TỰ ĐẶT HÀNG VÀ THANH TOÁN VNPAY", ref_el, font_size=11, space_before=10, space_after=6)

    order_steps = [
        ("Bước 1: ", "Khách hàng (Customer) thao tác trên giao diện CheckoutPageView chọn sản phẩm, địa chỉ nhận hàng và chọn phương thức thanh toán trực tuyến VNPay (selectItemsAndVnPay())."),
        ("Bước 2: ", "Giao diện CheckoutPageView thực hiện phương thức nội bộ validateFormAndGenIdempotencyKey() để kiểm tra dữ liệu đầu vào và sinh mã khóa chống gửi trùng lặp Idempotency-Key (UUIDv4)."),
        ("Bước 3: ", "CheckoutPageView gửi yêu cầu đặt hàng checkout(dto, idempotencyKey) đến bộ điều khiển OrderController."),
        ("Bước 4: ", "OrderController chuyển tiếp lời gọi createOrder(userId, dto, key) sang tầng dịch vụ nghiệp vụ OrderServiceImpl."),
        ("Bước 5: ", "OrderServiceImpl gọi RedisLuaScripts.acquireCheckoutLock(userId, key) để thiết lập khóa phân tán phiên checkout trên Redis."),
        ("Bước 6: ", "RedisLuaScripts phản hồi lockAcquired xác nhận cấp khóa thành công cho OrderServiceImpl."),
        ("Bước 7: ", "OrderServiceImpl tự thực thi phương thức validateCheckoutRules(dto) để kiểm tra định dạng số điện thoại, số lượng mua mỗi sản phẩm và giới hạn đơn hàng chờ thanh toán."),
        ("Bước 8: ", "OrderServiceImpl gọi RedisLuaScripts.eval(stockDecrementScript, sku, qty) để kiểm tra và trừ giữ tồn kho nguyên tử trong Redis."),
        ("Bước 9: ", "RedisLuaScripts trả về số lượng tồn kho còn lại hợp lệ (remainingStock) cho OrderServiceImpl."),
        ("Bước 10: ", "OrderServiceImpl gọi hàm khởi tạo Order(dto, PENDING) để ánh xạ dữ liệu đơn hàng với trạng thái khởi tạo PENDING."),
        ("Bước 11: ", "Thực thể Order hoàn tất khởi tạo và trả về đối tượng cho OrderServiceImpl."),
        ("Bước 12: ", "OrderServiceImpl gọi hàm khởi tạo OrderItem(cartItem) để tạo danh sách các chi tiết dòng hàng kèm bản chụp giá bán."),
        ("Bước 13: ", "Thực thể OrderItem khởi tạo thành công và trả về cho OrderServiceImpl."),
        ("Bước 14: ", "OrderServiceImpl gọi OrderRepository.save(order) để lưu bản ghi đơn hàng và các dòng hàng vào cơ sở dữ liệu."),
        ("Bước 15: ", "OrderRepository hoàn tất lưu và trả về thực thể savedOrder cho OrderServiceImpl."),
        ("Bước 16: ", "OrderServiceImpl thực thi phương thức nội bộ applyCouponAndPoints(order) để áp dụng mã giảm giá và khấu trừ điểm thưởng tích lũy."),
        ("Bước 17: ", "OrderServiceImpl gọi hàm khởi tạo OutboxEvent(OrderCreatedEvent) để tạo sự kiện thông báo đơn hàng mới phục vụ đồng bộ bất đồng bộ."),
        ("Bước 18: ", "Thực thể OutboxEvent hoàn tất khởi tạo và trả về cho OrderServiceImpl."),
        ("Bước 19: ", "OrderServiceImpl gọi OrderRepository.saveOutboxEvent(outboxEvent) để lưu sự kiện vào bảng outbox trong cùng cơ sở dữ liệu."),
        ("Bước 20: ", "OrderRepository xác nhận lưu outboxEvent thành công và trả về cho OrderServiceImpl."),
        ("Bước 21: ", "OrderServiceImpl trả về đối tượng OrderResponse(orderId) cho OrderController."),
        ("Bước 22: ", "OrderController phản hồi HTTP 200 OK(orderId) về cho giao diện CheckoutPageView."),
        ("Bước 23: ", "Ngay khi nhận được orderId, CheckoutPageView tự động gửi yêu cầu khởi tạo thanh toán initiatePayment(orderId, VNPAY) sang PaymentController."),
        ("Bước 24: ", "PaymentController chuyển tiếp lời gọi initiatePayment(orderId, VNPAY) sang tầng xử lý PaymentServiceImpl."),
        ("Bước 25: ", "PaymentServiceImpl gọi sang OrderServiceImpl.fetchOrderSummary(orderId) để lấy thông tin chủ sở hữu và tổng số tiền thanh toán chính thức."),
        ("Bước 26: ", "OrderServiceImpl trả về OrderSummaryDto cho PaymentServiceImpl."),
        ("Bước 27: ", "PaymentServiceImpl thực thi phương thức guardInFlightVnPayAttempt(orderId) để thiết lập khóa chống tạo trùng phiên thanh toán đồng thời."),
        ("Bước 28: ", "PaymentServiceImpl gọi hàm khởi tạo Payment(orderId, PENDING) để tạo bản ghi giao dịch thanh toán chờ xử lý."),
        ("Bước 29: ", "Thực thể Payment khởi tạo xong và trả về cho PaymentServiceImpl."),
        ("Bước 30: ", "PaymentServiceImpl gọi PaymentRepository.save(payment) để lưu thông tin giao dịch xuống cơ sở dữ liệu."),
        ("Bước 31: ", "PaymentRepository xác nhận lưu thành công và trả về savedPayment cho PaymentServiceImpl."),
        ("Bước 32: ", "PaymentServiceImpl tự thực thi buildVnPayUrl(payment) để tổng hợp tham số và ký chữ ký bảo mật HMAC-SHA512."),
        ("Bước 33: ", "PaymentServiceImpl trả về đường dẫn paymentUrl cho PaymentController."),
        ("Bước 34: ", "PaymentController phản hồi HTTP 200 OK(paymentUrl) về cho giao diện CheckoutPageView."),
        ("Bước 35: ", "CheckoutPageView chuyển hướng trình duyệt của khách hàng sang giao diện cổng thanh toán VNPayGateway qua redirect(paymentUrl)."),
        ("Bước 36: ", "VNPayGateway hiển thị màn hình cổng thanh toán bảo mật (displayPaymentScreen()) cho Khách hàng."),
        ("Bước 37: ", "Khách hàng thực hiện nhập thông tin thẻ/quét mã QR và xác thực OTP trên VNPayGateway (submitCardAndOtp())."),
        ("Bước 38: ", "Sau khi trừ tiền thành công, VNPayGateway gọi Webhook IPN vnpayCallback(params, secureHash) về WebhookController của hệ thống."),
        ("Bước 39: ", "WebhookController chuyển tiếp thông số sang PaymentServiceImpl.verifyVnPayCallback(params)."),
        ("Bước 40: ", "PaymentServiceImpl tự thực thi validateChecksumAndAmount(params) để đối soát chữ ký HMAC-SHA512 và số tiền giao dịch."),
        ("Bước 41: ", "PaymentServiceImpl gọi PaymentRepository.findByTxnRefWithLock(txnRef) để khóa dòng bản ghi giao dịch hiện tại."),
        ("Bước 42: ", "PaymentRepository trả về thực thể payment đã khóa cho PaymentServiceImpl."),
        ("Bước 43: ", "PaymentServiceImpl gọi Payment.setStatus(SUCCESS) để cập nhật trạng thái giao dịch thành công."),
        ("Bước 44: ", "Thực thể Payment xác nhận cập nhật trạng thái và trả về cho PaymentServiceImpl."),
        ("Bước 45: ", "PaymentServiceImpl gọi PaymentRepository.save(payment) để lưu trạng thái mới vào cơ sở dữ liệu."),
        ("Bước 46: ", "PaymentRepository xác nhận lưu thành công và trả về cho PaymentServiceImpl."),
        ("Bước 47: ", "PaymentServiceImpl khởi tạo OutboxEvent(PaymentSuccessEvent) để ghi nhận sự kiện thanh toán thành công."),
        ("Bước 48: ", "Thực thể OutboxEvent hoàn tất khởi tạo và trả về cho PaymentServiceImpl."),
        ("Bước 49: ", "Sự kiện PaymentSuccessEvent được phát qua Kafka tới thành phần PaymentKafkaConsumer thông qua consumePaymentSuccess(event)."),
        ("Bước 50: ", "PaymentKafkaConsumer gọi OrderServiceImpl.updateOrderStatus(orderId, CONFIRMED) để xác nhận đơn hàng."),
        ("Bước 51: ", "OrderServiceImpl gọi OrderRepository.findById(orderId) để truy vấn bản ghi đơn hàng."),
        ("Bước 52: ", "OrderRepository trả về thực thể order cho OrderServiceImpl."),
        ("Bước 53: ", "OrderServiceImpl gọi Order.setStatus(CONFIRMED) để chuyển trạng thái đơn hàng sang đã xác nhận."),
        ("Bước 54: ", "Thực thể Order xác nhận cập nhật và trả về cho OrderServiceImpl."),
        ("Bước 55: ", "OrderServiceImpl gọi OrderRepository.save(order) để lưu trạng thái đơn hàng mới xuống cơ sở dữ liệu."),
        ("Bước 56: ", "OrderRepository hoàn tất lưu và trả về cho OrderServiceImpl."),
        ("Bước 57: ", "OrderServiceImpl phản hồi hoàn tất xử lý về cho PaymentKafkaConsumer."),
        ("Bước 58: ", "PaymentServiceImpl trả về chuỗi JSON chuẩn {RspCode: \"00\"} cho WebhookController."),
        ("Bước 59: ", "WebhookController phản hồi HTTP 200 OK xác nhận tiếp nhận IPN thành công cho VNPayGateway."),
        ("Bước 60: ", "VNPayGateway điều hướng trình duyệt khách hàng quay trở lại trang CheckoutPageView qua redirect(vnp_ReturnUrl)."),
        ("Bước 61: ", "Giao diện CheckoutPageView hiển thị màn hình thông báo đặt hàng và thanh toán thành công (displayOrderSuccess()) cho Khách hàng.")
    ]

    for prefix, desc in order_steps:
        add_p(desc, ref_el, bold_prefix=prefix, space_after=4, space_before=2)

    # c) Sequence Promotion
    add_heading_p("c) Phân hệ Thiết lập chiến dịch khuyến mãi tự động", ref_el, font_size=12, space_before=14, space_after=4)
    add_p("Phân hệ Khuyến mãi tự động đặc tả luồng xử lý chính (Happy Path) từ lúc tiếp nhận sự kiện nghiệp vụ qua Kafka, làm giàu dữ liệu ngữ cảnh, kích hoạt quy trình trên Camunda Engine cho tới khi Delegate trừ ngân sách và cấp phát voucher thành công theo đúng chuẩn đối tượng BCE đồng bộ với kiến trúc Spring Boot:", ref_el, space_after=6)

    add_img_p(img_seq_promo, "Hình ảnh 28. Biểu đồ tuần tự thiết kế chi tiết quy trình Kích hoạt chiến dịch và Cấp phát voucher tự động", ref_el, width_inch=6.5)

    add_heading_p("MÔ TẢ CHI TIẾT CÁC BƯỚC TRONG BIỂU ĐỒ TUẦN TỰ KHUYẾN MÃI TỰ ĐỘNG", ref_el, font_size=11, space_before=10, space_after=6)

    promo_steps = [
        ("Bước 1: ", "Tác nhân nguồn sự kiện Order / AI Event phát thông điệp sự kiện nghiệp vụ (publishEvent(orderSuccess / churnRisk)) đến thành phần PromotionKafkaConsumer."),
        ("Bước 2: ", "PromotionKafkaConsumer tiếp nhận sự kiện và gọi CampaignTriggerService.triggerByEventType(triggerType, vars) để xử lý kích hoạt."),
        ("Bước 3: ", "CampaignTriggerService gọi CampaignRepository.findActiveByTriggerType(triggerType, now) để truy vấn danh sách các chiến dịch đang hoạt động phù hợp."),
        ("Bước 4: ", "CampaignRepository đọc dữ liệu các thực thể Campaign thông qua readCampaigns()."),
        ("Bước 5: ", "Thực thể Campaign hoàn tất ánh xạ dữ liệu và trả về cho CampaignRepository."),
        ("Bước 6: ", "CampaignRepository trả về danh sách campaigns hợp lệ cho CampaignTriggerService."),
        ("Bước 7: ", "CampaignTriggerService gọi CampaignVariableEnricher.enrich(eventVariables) để bổ sung thông tin ngữ cảnh người dùng."),
        ("Bước 8: ", "CampaignVariableEnricher tự thực thi fetchMemberRankAndSpending() để lấy hạng thành viên và tổng chi tiêu lũy kế."),
        ("Bước 9: ", "CampaignVariableEnricher trả về tập biến số đã làm giàu (enrichedVariables) cho CampaignTriggerService."),
        ("Bước 10: ", "CampaignTriggerService tự thực thi passesTriggerFilter(campaign, vars) để kiểm tra điều kiện lọc đầu vào của chiến dịch."),
        ("Bước 11: ", "CampaignTriggerService gọi RedisLockTemplate.setIfAbsent(lockKey, lockVal, 30s) nhằm đặt khóa phân tán chống kích hoạt trùng lặp."),
        ("Bước 12: ", "RedisLockTemplate trả về giá trị true xác nhận cấp khóa thành công cho CampaignTriggerService."),
        ("Bước 13: ", "CampaignTriggerService gọi CamundaRuntimeService.startProcessInstanceById(processKey, businessKey, vars) để khởi tạo phiên quy trình trên Camunda Engine."),
        ("Bước 14: ", "CamundaRuntimeService trả về đối tượng processInstance cho CampaignTriggerService."),
        ("Bước 15: ", "CamundaRuntimeService tự thực thi evaluateExclusiveGateway(vars) để đánh giá các điều kiện rẽ nhánh trên đồ thị BPMN."),
        ("Bước 16: ", "Khi điều kiện thỏa mãn, CamundaRuntimeService kích hoạt IssueVoucherPercentDelegate.execute(DelegateExecution)."),
        ("Bước 17: ", "IssueVoucherPercentDelegate gọi VoucherIssuanceServiceImpl.issuePercent(userId, campaignId, percent, maxAmt, key) để cấp phát voucher."),
        ("Bước 18: ", "VoucherIssuanceServiceImpl gọi CampaignBudgetServiceImpl.reserveBudget(campaignId, maxAmt) để giữ và trừ ngân sách chiến dịch."),
        ("Bước 19: ", "CampaignBudgetServiceImpl gọi CampaignRepository.findByIdForUpdate(campaignId) để khóa bi quan (Pessimistic Lock) bản ghi chiến dịch."),
        ("Bước 20: ", "CampaignRepository trả về thực thể campaign cho CampaignBudgetServiceImpl."),
        ("Bước 21: ", "CampaignBudgetServiceImpl gọi Campaign.deductBudget(maxAmt) để cập nhật khấu trừ số dư ngân sách khả dụng."),
        ("Bước 22: ", "Thực thể Campaign xác nhận trừ ngân sách và trả về cho CampaignBudgetServiceImpl."),
        ("Bước 23: ", "CampaignBudgetServiceImpl gọi CampaignRepository.save(campaign) để lưu số dư ngân sách mới xuống cơ sở dữ liệu."),
        ("Bước 24: ", "CampaignRepository xác nhận lưu thành công và trả về cho CampaignBudgetServiceImpl."),
        ("Bước 25: ", "CampaignBudgetServiceImpl hoàn tất khấu trừ ngân sách và trả về cho VoucherIssuanceServiceImpl."),
        ("Bước 26: ", "VoucherIssuanceServiceImpl gọi hàm khởi tạo IssuedVoucher(code, userId, AVAILABLE) để sinh mã voucher cá nhân hóa."),
        ("Bước 27: ", "Thực thể IssuedVoucher khởi tạo thành công và trả về đối tượng voucher cho VoucherIssuanceServiceImpl."),
        ("Bước 28: ", "VoucherIssuanceServiceImpl gọi IssuedVoucherRepository.save(voucher) để lưu mã ưu đãi vào ví khách hàng."),
        ("Bước 29: ", "IssuedVoucherRepository hoàn tất lưu và trả về savedVoucher cho VoucherIssuanceServiceImpl."),
        ("Bước 30: ", "VoucherIssuanceServiceImpl trả về IssueVoucherResult cho IssueVoucherPercentDelegate."),
        ("Bước 31: ", "IssueVoucherPercentDelegate gọi NotificationClient.sendNotification(userId, voucherCode) để gửi thông báo ưu đãi cho khách hàng."),
        ("Bước 32: ", "NotificationClient tiếp nhận yêu cầu gửi thông báo và phản hồi HTTP 200 OK về cho IssueVoucherPercentDelegate."),
        ("Bước 33: ", "IssueVoucherPercentDelegate báo cáo hoàn tất tác vụ (return completed) về cho CamundaRuntimeService kết thúc quy trình.")
    ]

    for prefix, desc in promo_steps:
        add_p(desc, ref_el, bold_prefix=prefix, space_after=4, space_before=2)

    # =========================================================================
    # 7. SECTION 3.3.2.3: BIỂU ĐỒ TRẠNG THÁI (STATE DIAGRAMS)
    # =========================================================================
    add_heading_p("3.3.2.3. Biểu đồ trạng thái (State Diagrams)", ref_el, font_size=13, space_before=16, space_after=6)

    # a) State Product
    add_heading_p("a) Phân hệ Quản lý sản phẩm", ref_el, font_size=12, space_before=8, space_after=4)
    add_p("Biểu đồ trạng thái mô tả vòng đời của quá trình tạo mới sản phẩm từ lúc nhân viên khởi tạo biểu mẫu nhập liệu cho đến khi hoàn tất lưu trữ thực thể vào cơ sở dữ liệu:", ref_el, space_after=6)
    add_img_p(img_state_prod, "Hình ảnh 29. Biểu đồ trạng thái quy trình Tạo mới và Quản lý sản phẩm", ref_el, width_inch=6.2)
    add_p("Các trạng thái chính trong vòng đời tạo mới sản phẩm bao gồm: Khởi tạo Form (tải cấu hình danh mục và thuộc tính), Điền thông tin (nhập các trường dữ liệu bắt buộc), Cấu hình Biến thể (tạo ma trận SKU theo thuộc tính), Kiểm tra tính hợp lệ dữ liệu (xác thực dữ liệu và kiểm tra trùng lặp slug), và Lưu trữ hoàn tất thực thể vào hệ cơ sở dữ liệu quan hệ.", ref_el, space_after=6)

    # b) State Order
    add_heading_p("b) Phân hệ Đặt hàng và thanh toán trực tuyến", ref_el, font_size=12, space_before=12, space_after=4)
    add_p("Phân hệ Đặt hàng và Thanh toán trực tuyến lựa chọn biểu đồ máy trạng thái Vòng đời đơn hàng (Order State Machine) làm sơ đồ trạng thái điển hình. Sơ đồ mô tả đầy đủ các trạng thái nghiệp vụ và các sự kiện gây ra sự chuyển dịch trạng thái từ khi khách hàng bắt đầu đặt hàng cho đến khi đơn hàng kết thúc thành công hoặc bị hủy bỏ:", ref_el, space_after=6)
    add_img_p(img_state_order_vp, "Hình ảnh 30. Biểu đồ trạng thái Vòng đời đơn hàng (Order State Machine)", ref_el, width_inch=5.0)

    add_p("Mô tả chi tiết các trạng thái và điều kiện chuyển đổi trong vòng đời đơn hàng:", ref_el, bold=True, space_after=4)
    add_p("Trạng thái khởi tạo khi khách hàng xác nhận đặt hàng thành công. Hàng hóa được giữ tạm thời trên hệ thống. Nếu khách hàng chọn thanh toán trực tuyến (VNPay), đơn hàng lưu ở trạng thái chờ này tối đa 30 phút. Khi khách hàng hủy đơn hoặc quá thời hạn thanh toán mà chưa thực hiện giao dịch, đơn hàng chuyển sang trạng thái Đã hủy (Cancelled). Khi thanh toán thành công qua VNPay hoặc khách hàng chọn phương thức thanh toán khi nhận hàng (COD), đơn hàng chuyển sang Đã xác nhận (Confirmed).", ref_el, bold_prefix="• Chờ thanh toán (Pending): ", space_after=4)
    add_p("Đơn hàng đã được xác nhận thanh toán hợp lệ (hoặc COD đã được duyệt). Hệ thống chuyển đổi tồn kho từ trạng thái giữ tạm sang trừ tồn kho thực tế. Trong giai đoạn này, nếu khách hàng gửi yêu cầu hủy trước khi bưu tá tiếp nhận giao hàng, đơn hàng chuyển sang Đã hủy (Cancelled). Khi nhân viên hoàn tất đóng gói và bàn giao cho bưu tá, đơn hàng chuyển sang Đang giao hàng (Shipped).", ref_el, bold_prefix="• Đã xác nhận (Confirmed): ", space_after=4)
    add_p("Đơn hàng đang được đơn vị bưu chính/vận chuyển chuyển phát đến tay người nhận. Trường hợp bưu tá phát hàng thành công, đơn hàng chuyển sang Giao thành công (Delivered). Trường hợp giao hàng thất bại (khách từ chối nhận hoặc không liên lạc được nhiều lần), đơn hàng hoàn trả về kho và chuyển sang trạng thái Đã hủy (Cancelled).", ref_el, bold_prefix="• Đang giao hàng (Shipped): ", space_after=4)
    add_p("Bưu tá giao kiện hàng thành công và khách hàng đã ký nhận. Đơn hàng hoàn tất và chu trình xử lý đơn hàng kết thúc thành công.", ref_el, bold_prefix="• Giao thành công (Delivered): ", space_after=4)
    add_p("Trạng thái kết thúc khi đơn hàng bị hủy do khách hàng chủ động hủy, do quá hạn thanh toán, hoặc do giao hàng không thành công. Hệ thống tự động giải phóng tồn kho hàng hóa và hoàn tất đóng vòng đời đơn hàng.", ref_el, bold_prefix="• Đã hủy (Cancelled): ", space_after=6)

    # c) State Promotion
    add_heading_p("c) Phân hệ Thiết lập chiến dịch khuyến mãi tự động", ref_el, font_size=12, space_before=12, space_after=4)
    add_p("Phân hệ Khuyến mãi tự động mô hình hóa vòng đời nghiệp vụ thông qua biểu đồ máy trạng thái kép, thể hiện sự tương tác chặt chẽ giữa Vòng đời chiến dịch (Campaign Lifecycle) và Vòng đời mã giảm giá (Voucher Lifecycle):", ref_el, space_after=6)
    add_img_p(img_state_promo, "Hình ảnh 31. Biểu đồ trạng thái Vòng đời chiến dịch khuyến mãi và Mã giảm giá (Campaign & Voucher Lifecycle)", ref_el, width_inch=5.8)

    add_p("Mô tả các trạng thái trong vòng đời chiến dịch và voucher ưu đãi:", ref_el, bold=True, space_after=4)
    add_p("Bản nháp (Draft) khi quản trị viên khởi tạo chiến dịch trên Canvas; chuyển sang Đang chạy (Active) sau khi đồ thị được kiểm tra hợp lệ và deploy thành công vào Camunda Engine. Trong quá trình vận hành, quản trị viên có thể tạm dừng (Paused) hoặc kích hoạt lại sang Active. Chiến dịch chuyển sang trạng thái Hết hạn / Hết ngân sách (Expired / Exhausted) khi chạm trần ngân sách giải ngân hoặc vượt quá thời hạn kết thúc; hoặc chuyển sang Đã hủy bỏ (Terminated) khi quản trị viên chủ động chấm dứt trước thời hạn.", ref_el, bold_prefix="• Vòng đời Chiến dịch (Campaign): ", space_after=4)
    add_p("Khả dụng trong ví (Available) ngay sau khi Camunda Delegate phát hành mã ưu đãi thành công cho khách hàng. Khi khách hàng áp dụng voucher trong quá trình đặt hàng, voucher chuyển sang trạng thái Đang giữ chỗ (Reserved). Nếu đơn hàng thanh toán thành công, voucher chuyển sang Đã sử dụng (Used) và kết thúc vòng đời; trường hợp đơn hàng bị hủy hoặc hết hạn thanh toán, voucher tự động hoàn trả lại trạng thái Khả dụng (Available). Khi vượt quá thời hạn hiệu lực mà chưa được tiêu dùng, voucher chuyển sang trạng thái Hết hạn (Expired).", ref_el, bold_prefix="• Vòng đời Mã giảm giá (Voucher): ", space_after=6)

    # Save
    print(f"Saving fully completed document to {output_path}...")
    doc.save(output_path)
    print("ALL MODULES COMPLETED SUCCESSFULLY!")

if __name__ == '__main__':
    main()
