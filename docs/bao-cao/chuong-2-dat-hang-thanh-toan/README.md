# Chương 2 — Đặt hàng và thanh toán

UC tổng đã chốt: **2 actor / 11 UC / 13 quan hệ** (9 association, 3 extend, 1 include). Bộ hình gồm **6 sơ đồ liên thông** trong `diagrams/quy-trinh`, **16 sơ đồ chi tiết** trong hai thư mục Đặt hàng/Thanh toán và **3 hình bổ trợ**. Các sơ đồ chi tiết được gắn với từng giai đoạn của cùng quy trình. Ba hình mở rộng về ADMIN refund và trạng thái đầy đủ nằm riêng trong `diagrams/bo-tro/thanh-toan`.

- [Mục lục xem toàn bộ hình](diagrams/index.html).
- [UC tổng và ranh giới đã chốt](UC_TONG_QUAT.md).
- [Hình và thuyết minh](HINH_VE.md).
- [Đối chiếu code, phạm vi và cách dựng lại](diagrams/DOI_CHIEU_2026-11-24.md).

## Quy trình liên thông - điểm bắt đầu đọc

Đọc activity toàn quy trình, sau đó sequence checkout. Hai state giữ riêng Order và Payment; hủy/hoàn và thanh toán lại có sequence nối tiếp riêng. Từ mỗi hình có thể đi xuống activity/sequence kỹ thuật tương ứng trong hai thư mục cũ.

| Hình | Nội dung | Tệp |
| --- | --- | --- |
| Activity toàn quy trình | Từ giỏ và thông tin nhận hàng đến tạo đơn, COD/VNPay, xem kết quả; rẽ nhánh thử lại hoặc hủy. | [SVG](diagrams/quy-trinh/01-activity-checkout-lien-thong.svg) · [PNG](diagrams/quy-trinh/01-activity-checkout-lien-thong.png) · [PUML](diagrams/quy-trinh/01-activity-checkout-lien-thong.puml) |
| Sequence checkout liên thông | FE gọi hai API nối tiếp; DB của Order/Payment độc lập, callback và consumer xử lý bất đồng bộ. | [SVG](diagrams/quy-trinh/02-sequence-checkout-lien-thong.svg) · [PNG](diagrams/quy-trinh/02-sequence-checkout-lien-thong.png) · [PUML](diagrams/quy-trinh/02-sequence-checkout-lien-thong.puml) |
| Trạng thái Order trong quy trình | Các event thanh toán đi vào Order; giao vận và hoàn hàng là ngữ cảnh. Không trộn với Payment.status. | [SVG](diagrams/quy-trinh/03-state-order.svg) · [PNG](diagrams/quy-trinh/03-state-order.png) · [PUML](diagrams/quy-trinh/03-state-order.puml) |
| Trạng thái Payment trong quy trình | Vòng đời thanh toán và hoàn tự động theo UC; Refund.status riêng, bản đầy đủ nằm ở bổ trợ. | [SVG](diagrams/quy-trinh/04-state-payment.svg) · [PNG](diagrams/quy-trinh/04-state-payment.png) · [PUML](diagrams/quy-trinh/04-state-payment.puml) |
| Sequence hủy đơn - xử lý tiền | Hai actor khởi xướng độc lập; HTTP hủy không chờ worker. SHIPPED chờ hàng về trước khi phát sự kiện hủy. | [SVG](diagrams/quy-trinh/05-sequence-huy-hoan-lien-thong.svg) · [PNG](diagrams/quy-trinh/05-sequence-huy-hoan-lien-thong.png) · [PUML](diagrams/quy-trinh/05-sequence-huy-hoan-lien-thong.puml) |
| Sequence thử lại / đổi phương thức | Dùng cùng Order; guard chủ đơn, trạng thái, hạn, QueryDR lượt cũ, khóa và transaction trước khi mở lượt mới. | [SVG](diagrams/quy-trinh/06-sequence-thanh-toan-lai.svg) · [PNG](diagrams/quy-trinh/06-sequence-thanh-toan-lai.png) · [PUML](diagrams/quy-trinh/06-sequence-thanh-toan-lai.puml) |

## Bộ hình chi tiết theo phân hệ

| Nhóm | Biểu đồ | Tệp |
| --- | --- | --- |
| Đặt hàng | UC Order | [SVG](diagrams/dat-hang/01-use-case.svg) · [PNG](diagrams/dat-hang/01-use-case.png) · [PUML](diagrams/dat-hang/01-use-case.puml) |
| Đặt hàng | Activity đặt hàng | [SVG](diagrams/dat-hang/02-activity.svg) · [PNG](diagrams/dat-hang/02-activity.png) · [PUML](diagrams/dat-hang/02-activity.puml) |
| Đặt hàng | Sequence đặt hàng | [SVG](diagrams/dat-hang/03-sequence.svg) · [PNG](diagrams/dat-hang/03-sequence.png) · [PUML](diagrams/dat-hang/03-sequence.puml) |
| Đặt hàng | Trạng thái Order | [SVG](diagrams/dat-hang/04-state.svg) · [PNG](diagrams/dat-hang/04-state.png) · [PUML](diagrams/dat-hang/04-state.puml) |
| Đặt hàng | Activity giỏ hàng | [SVG](diagrams/dat-hang/05-activity-gio-hang.svg) · [PNG](diagrams/dat-hang/05-activity-gio-hang.png) · [PUML](diagrams/dat-hang/05-activity-gio-hang.puml) |
| Đặt hàng | Sequence giỏ hàng | [SVG](diagrams/dat-hang/06-sequence-gio-hang.svg) · [PNG](diagrams/dat-hang/06-sequence-gio-hang.png) · [PUML](diagrams/dat-hang/06-sequence-gio-hang.puml) |
| Đặt hàng | Activity hủy đơn | [SVG](diagrams/dat-hang/07-activity-huy-don.svg) · [PNG](diagrams/dat-hang/07-activity-huy-don.png) · [PUML](diagrams/dat-hang/07-activity-huy-don.puml) |
| Đặt hàng | Sequence hủy đơn | [SVG](diagrams/dat-hang/08-sequence-huy-don.svg) · [PNG](diagrams/dat-hang/08-sequence-huy-don.png) · [PUML](diagrams/dat-hang/08-sequence-huy-don.puml) |
| Thanh toán | UC Payment | [SVG](diagrams/thanh-toan/01-use-case.svg) · [PNG](diagrams/thanh-toan/01-use-case.png) · [PUML](diagrams/thanh-toan/01-use-case.puml) |
| Thanh toán | Activity thanh toán | [SVG](diagrams/thanh-toan/02-activity.svg) · [PNG](diagrams/thanh-toan/02-activity.png) · [PUML](diagrams/thanh-toan/02-activity.puml) |
| Thanh toán | Sequence thanh toán | [SVG](diagrams/thanh-toan/03-sequence.svg) · [PNG](diagrams/thanh-toan/03-sequence.png) · [PUML](diagrams/thanh-toan/03-sequence.puml) |
| Thanh toán | Trạng thái Payment | [SVG](diagrams/thanh-toan/04-state.svg) · [PNG](diagrams/thanh-toan/04-state.png) · [PUML](diagrams/thanh-toan/04-state.puml) |
| Thanh toán | Activity xử lý tiền sau hủy | [SVG](diagrams/thanh-toan/05-activity-hoan-tien.svg) · [PNG](diagrams/thanh-toan/05-activity-hoan-tien.png) · [PUML](diagrams/thanh-toan/05-activity-hoan-tien.puml) |
| Thanh toán | Sequence xử lý tiền sau hủy | [SVG](diagrams/thanh-toan/06-sequence-hoan-tien.svg) · [PNG](diagrams/thanh-toan/06-sequence-hoan-tien.png) · [PUML](diagrams/thanh-toan/06-sequence-hoan-tien.puml) |
| Thanh toán | Sequence xem kết quả / tra cứu | [SVG](diagrams/thanh-toan/07-sequence-tra-cuu.svg) · [PNG](diagrams/thanh-toan/07-sequence-tra-cuu.png) · [PUML](diagrams/thanh-toan/07-sequence-tra-cuu.puml) |
| Thanh toán | Activity xem kết quả / tra cứu | [SVG](diagrams/thanh-toan/08-activity-tra-cuu.svg) · [PNG](diagrams/thanh-toan/08-activity-tra-cuu.png) · [PUML](diagrams/thanh-toan/08-activity-tra-cuu.puml) |

## Tài liệu bổ trợ ngoài UC đã chốt

- Toàn bộ Payment.status: [SVG](diagrams/bo-tro/thanh-toan/04-state-toan-bo.svg) · [PNG](diagrams/bo-tro/thanh-toan/04-state-toan-bo.png) · [PUML](diagrams/bo-tro/thanh-toan/04-state-toan-bo.puml).
- Activity hoàn tiền ADMIN — bổ trợ: [SVG](diagrams/bo-tro/thanh-toan/05-activity-hoan-tien-admin.svg) · [PNG](diagrams/bo-tro/thanh-toan/05-activity-hoan-tien-admin.png) · [PUML](diagrams/bo-tro/thanh-toan/05-activity-hoan-tien-admin.puml).
- Sequence hoàn tiền ADMIN — bổ trợ: [SVG](diagrams/bo-tro/thanh-toan/06-sequence-hoan-tien-admin.svg) · [PNG](diagrams/bo-tro/thanh-toan/06-sequence-hoan-tien-admin.png) · [PUML](diagrams/bo-tro/thanh-toan/06-sequence-hoan-tien-admin.puml).

## Những điểm cần giữ khi thuyết minh

Khách hàng và Nhân viên là hai actor nghiệp vụ trên hình chính. Lớp AdminPaymentController, helper isAdminOrStaff hoặc điều kiện quyền ADMIN/STAFF vẫn giữ tên đúng code; tên kỹ thuật không tự thêm actor ADMIN vào UC.

Quản lý giỏ hàng là một UC có các luồng xem/thêm/sửa/xóa. Giỏ có sản phẩm là tiền điều kiện đặt hàng. Checkout tự điền địa chỉ mặc định/đầu tiên; đổi địa chỉ, voucher và điểm là ba phần mở rộng. Chọn phương thức thanh toán nằm trong Thanh toán đơn hàng, nhưng FE chọn/giữ phương thức trước khi tạo đơn rồi tự gọi initiatePayment sau khi tạo đơn thành công.

Hủy đơn là UC độc lập, có activity/sequence riêng: khách hủy đơn mình trước giao; nhân viên hủy thay khách hoặc chuyển SHIPPED sang RETURNING. Không có bước duyệt hủy. OrderCancelledEvent kích hoạt xử lý Payment khi có khoản cần hoàn; RETURNING chưa kích hoạt đường này. Worker hoàn tiền không cần người duyệt và không chờ người dùng mở trang kết quả. RefundCompletedEvent không tự hủy Order theo chiều ngược lại.

Hai hình 05/06 trong thư mục Thanh toán hiện mô tả xử lý tiền tự động sau hủy. Các bản ADMIN refund trước đó được giữ trong bo-tro, không bị xóa. State Order giữ ngữ cảnh giao/hoàn hàng bằng ô xám; state Payment là góc nhìn theo UC, bản trạng thái đầy đủ nằm trong bổ trợ.

## Kiểm chứng

Đối chiếu code local và các ca test đã rà trong phiên. Cú pháp PlantUML, SVG/PNG từ cùng nguồn, mô hình UC, liên kết tài liệu và bố cục ảnh được kiểm tra lại sau cập nhật. Chưa chạy giao dịch VNPay thực. Các script agent-check tại repository root không tự phát hiện test module; không coi kết quả script đó là đã chạy unit test ứng dụng.
