# UC Payment — theo ảnh chốt cuối 24/11/2026

**4 UC, 2 actor, 5 quan hệ** (4 association, 1 include).

- Khách hàng: Thanh toán đơn hàng; Xem kết quả thanh toán.
- Nhân viên: Xem kết quả thanh toán; Tra cứu danh sách giao dịch.
- Thanh toán đơn hàng include → Chọn phương thức thanh toán.

COD/VNPay là các luồng thay thế, không vẽ generalization. Khởi tạo và retry là các bước/luồng, không thêm thành UC riêng. Không thêm actor ADMIN hoặc UC Thực hiện hoàn tiền vào hình này.

PaymentController cho chủ đơn hoặc ADMIN/STAFF xem trạng thái; AdminPaymentController.listPayments cho ADMIN/STAFF xem danh sách. Bản UC tập trung actor Nhân viên theo ảnh, không thể hiện hết mọi role có quyền trong backend.

Luồng hoàn tự động sau hủy vẫn là xử lý hệ thống. API ADMIN refund riêng vẫn có trong code nhưng ngoài phạm vi UC đã chốt; hai biểu đồ hoàn tiền là tài liệu bổ trợ mở rộng, không phải UC của STAFF. API hỗ trợ hoàn một phần/COD, trong khi FE hiện chỉ có nút refund giao dịch VNPay thành công và gửi tổng tiền hiển thị.

[Mô hình tổng](../../UC_TONG_QUAT.md) · [Đối chiếu](../DOI_CHIEU_2026-11-24.md).
