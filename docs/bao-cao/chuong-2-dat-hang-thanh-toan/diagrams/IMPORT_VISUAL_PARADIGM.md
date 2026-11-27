# Nhập mã biểu đồ vào Visual Paradigm

Cập nhật 24/11/2026 theo UC tổng đã duyệt: **2 actor, 11 UC, 13 quan hệ** (9 association, 3 extend, 1 include).

## UC tổng qua AI Tool

Dùng `uc_dat_hang_thanh_toan-ai-tool.puml`: bản tối giản, một khung E-Commerce Order and Payment, không skinparam / HTML / legend. Chỉ dẫn đi kèm:

> Tạo UML Use Case chỉnh sửa được từ mã bên dưới. Giữ nguyên 2 tác nhân Khách hàng/Nhân viên, 11 use case và 13 quan hệ, không thêm hoặc bỏ. Voucher, điểm và thay đổi địa chỉ extend về Đặt hàng. Thanh toán đơn hàng include đến Chọn phương thức thanh toán. Hủy đơn nối cả Khách hàng và Nhân viên. Đặt hàng có ba extension point: Áp dụng voucher, Sử dụng điểm thưởng, Thay đổi địa chỉ. Không thêm actor ADMIN, UC hoàn tiền, generalization hoặc UC Khởi tạo thanh toán. Một khung nền xanh #7DCFF0; đường nối Rectilinear, ngang/dọc, bẻ góc 90 độ.

`uc_dat_hang_thanh_toan.puml` là nguồn render chính. `uc_dat_hang_thanh_toan-vp-import.puml` có cùng cấu trúc và gợi ý kiểu đường/nền cho plugin. Bản `.visual-paradigm.xml` là thử nghiệm cũ, chưa đồng bộ với bản chốt 2 actor và UC Hủy đơn và chưa xác nhận import hoàn chỉnh; không dùng làm nguồn hiện hành.

## Activity, sequence và state

Bắt đầu từ 6 hình liên thông trong `quy-trinh`: activity toàn quy trình, sequence checkout, state Order, state Payment, sequence hủy–xử lý tiền và sequence thử lại/đổi phương thức. Hai thư mục `dat-hang` và `thanh-toan` có 16 hình chi tiết; ba hình ADMIN refund / state mở rộng nằm riêng trong `bo-tro/thanh-toan`. Mỗi `.puml` là một hình riêng; nhập từng hình theo loại tương ứng. `ref` / note đánh dấu phần rút gọn có chủ đích, cần giữ khi chuyển đổi. Mục lục `index.html` mở các bản SVG/PNG để so sánh với hình sau import.

PUML đã được kiểm tra/render; AI Tool hoặc plugin vẫn có thể bố trí lại hay đổi quan hệ. Chưa xác nhận tự động nhập cả bộ vào project VP. Sau nhập, kiểm tra chiều include/extend, nhánh điều kiện, lifeline và nhãn trước khi dùng cho báo cáo.

Nếu cần đổi đường trong VP: nhấp phải vùng trống → Connectors → Rectilinear; chọn khung → Styles and Formatting → Formats → Background để đặt nền xanh.
