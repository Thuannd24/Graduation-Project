# Use case tổng — Order và Payment

Chốt theo ảnh cuối người dùng duyệt ngày 24/11/2026: **2 actor, 11 UC, 13 quan hệ** (9 association, 3 extend, 1 include). Hai actor là **Khách hàng** và **Nhân viên**. Một khung hệ thống E-Commerce Order and Payment.

![Use case tổng](diagrams/uc_dat_hang_thanh_toan.svg)

[SVG](diagrams/uc_dat_hang_thanh_toan.svg) · [PNG](diagrams/uc_dat_hang_thanh_toan.png) · [PlantUML](diagrams/uc_dat_hang_thanh_toan.puml)

## Tác nhân và liên kết

| Actor | UC trực tiếp tham gia |
| --- | --- |
| Khách hàng | Quản lý giỏ hàng; Xem trước chi phí đơn hàng; Đặt hàng; Thanh toán đơn hàng; Xem kết quả thanh toán; Hủy đơn hàng |
| Nhân viên | Xem kết quả thanh toán; Tra cứu danh sách giao dịch; Hủy đơn hàng |

Nhân viên giữ đúng tên trong ảnh, tương ứng STAFF. Không tự đổi thành actor ADMIN/STAFF hoặc thêm quan hệ kế thừa. ADMIN cũng có một số quyền tương tự trong code, nhưng không được vẽ thành actor riêng trên bản phạm vi này.

## Quan hệ UC

- Áp dụng voucher **extend → Đặt hàng**.
- Sử dụng điểm thưởng **extend → Đặt hàng**.
- Thay đổi địa chỉ **extend → Đặt hàng**.
- Thanh toán đơn hàng **include → Chọn phương thức thanh toán**.

Đặt hàng hiển thị ba extension point cùng tên với ba UC mở rộng. “Thay đổi địa chỉ” gồm chọn địa chỉ lưu khác hoặc nhập tên người nhận / SĐT / địa chỉ mới trước khi tạo đơn; không phải sửa đơn đã tạo.

Quản lý giỏ hàng giữ một UC ở cả hình tổng và hình Order; các thao tác xem, thêm, cập nhật số lượng, xóa mục, xóa toàn bộ được mô tả thành luồng. Giỏ có sản phẩm là tiền điều kiện Đặt hàng, không phải include.

Hủy đơn hàng là UC độc lập: không include/extend Đặt hàng hoặc Hoàn tiền trên hình này. Khởi tạo, retry và COD/VNPay là các bước/luồng thanh toán, không thêm lại thành UC con.

## Hủy đơn hàng theo code

| Actor / trạng thái | Xử lý |
| --- | --- |
| Khách là chủ đơn; PENDING / AWAITING_PAYMENT / CONFIRMED | Cung cấp lý do, hủy trực tiếp sang CANCELLED, không chờ nhân viên duyệt |
| Nhân viên; PENDING / AWAITING_PAYMENT / CONFIRMED | Cung cấp lý do, hủy đơn của khách sang CANCELLED |
| Nhân viên; SHIPPED | Hủy giao hàng, chuyển RETURNING; chờ nhận lại hàng hoàn |

OrderServiceImpl.cancelOrderInternal kiểm tra chủ đơn hoặc ADMIN/STAFF và trạng thái. Hủy trước giao phát OrderCancelledEvent; Payment xử lý hoàn nếu đã thu tiền và còn khoản cần hoàn. Nhánh đang giao chỉ kích hoạt đường hoàn sau khi xác nhận nhận lại hàng. Đây là luồng xử lý, không thêm UC Hoàn tiền hoặc Duyệt hủy vào bản chốt.

## Hai hình thành phần

- [Order](diagrams/dat-hang/01-use-case.svg): 7 UC, 2 actor, 5 association, 3 extend.
- [Payment](diagrams/thanh-toan/01-use-case.svg): 4 UC, 2 actor, 4 association, 1 include.

Hợp hai hình thành phần tạo đúng mô hình UC tổng; không thêm chức năng ngoài ảnh đã duyệt.

## Phạm vi rút gọn

ADMIN, UC hoàn tiền do ADMIN thao tác, quản lý giao vận và xác nhận nhận hàng hoàn không có trên ba hình UC hiện hành. Các chức năng đó vẫn tồn tại trong code. Activity/sequence Hủy đơn nằm trong dat-hang/07 và 08. Hai hình thanh-toan/05 và 06 mô tả xử lý tiền tự động sau hủy, là luồng nội bộ chứ không thêm UC Hoàn tiền. Các bản ADMIN refund và Payment state đầy đủ được giữ riêng trong bo-tro/thanh-toan. State Order có phần giao vận màu xám để giải thích ngữ cảnh, không thêm UC vào bản chốt.

[Mục lục hình](diagrams/index.html) · [Đối chiếu code](diagrams/DOI_CHIEU_2026-11-24.md).
