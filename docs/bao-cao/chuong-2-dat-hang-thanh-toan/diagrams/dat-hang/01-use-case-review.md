# UC Order — theo ảnh chốt cuối 24/11/2026

**7 UC, 2 actor, 8 quan hệ** (5 association, 3 extend). Quản lý giỏ hàng giữ một UC; các thao tác xem / thêm / sửa số lượng / xóa là các luồng trong đặc tả/activity/sequence.

Khách hàng nối Quản lý giỏ hàng, Xem trước chi phí, Đặt hàng và Hủy đơn hàng. Nhân viên nối Hủy đơn hàng. Voucher, điểm và thay đổi địa chỉ extend về Đặt hàng; ba extension point cùng tên được đặt trong Đặt hàng.

Thay đổi địa chỉ diễn ra trước tạo đơn: tự điền mặc định/địa chỉ đầu tiên; khách có thể chọn địa chỉ khác hoặc nhập mới thông tin nhận hàng. Không có UC Verify địa chỉ hay chức năng sửa người nhận trên đơn đã tạo.

Hủy đơn không cần ADMIN duyệt: khách tự hủy đơn của mình trước giao; STAFF hủy thay khách hoặc hủy giao hàng đang SHIPPED sang RETURNING. Lý do hủy bắt buộc. Đơn DELIVERED không hủy được bằng API này. Backend còn cho ADMIN quyền tương tự, nhưng ADMIN không phải actor trên bản chốt.

Giỏ có sản phẩm là tiền điều kiện đặt hàng. Hủy đơn độc lập, không include/extend Đặt hàng hoặc Hoàn tiền. Hủy/nhận lại hàng hoàn có thể kích hoạt hoàn tự động theo điều kiện; mô tả trong luồng xử lý.

Nguồn: OrderController.cancelOrder; OrderServiceImpl.cancelOrderInternal, cancelBeforeShipping, startReturn; OrderStatusMachine.CUSTOMER_CANCELLABLE; CheckoutPage và CartController.

[Mô hình tổng](../../UC_TONG_QUAT.md) · [Đối chiếu](../DOI_CHIEU_2026-11-24.md).
