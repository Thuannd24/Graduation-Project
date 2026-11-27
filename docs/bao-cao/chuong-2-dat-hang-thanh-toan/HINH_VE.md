# Bộ sơ đồ theo UC đã chốt

[UC tổng](UC_TONG_QUAT.md) · [Mục lục ảnh](diagrams/index.html) · [Đối chiếu code](diagrams/DOI_CHIEU_2026-11-24.md).

Bộ hình gồm **6 sơ đồ liên thông** trong `diagrams/quy-trinh`, **16 sơ đồ chi tiết** trong hai thư mục Đặt hàng/Thanh toán và **3 hình bổ trợ**. Các sơ đồ chi tiết được gắn với từng giai đoạn của cùng quy trình. Hai actor nghiệp vụ giữ nguyên Khách hàng và Nhân viên. Thành phần nội bộ, VNPay, Kafka và tác vụ nền xuất hiện ở mức kỹ thuật khi cần giải thích code; không phải thêm UC mới. Các hình ADMIN refund mở rộng nằm riêng ở phần bổ trợ.

## Quy trình liên thông

Các hình này nối các giai đoạn nghiệp vụ; activity/sequence bên dưới giải thích chi tiết controller, service, dữ liệu và nhánh lỗi. Luồng liên thông không tạo thêm quan hệ include giữa Đặt hàng và Thanh toán trên UC.

### Activity toàn quy trình

Từ giỏ và thông tin nhận hàng đến tạo đơn, COD/VNPay, xem kết quả; rẽ nhánh thử lại hoặc hủy.

![Activity toàn quy trình](diagrams/quy-trinh/01-activity-checkout-lien-thong.svg)

[SVG](diagrams/quy-trinh/01-activity-checkout-lien-thong.svg) · [PNG](diagrams/quy-trinh/01-activity-checkout-lien-thong.png) · [PUML](diagrams/quy-trinh/01-activity-checkout-lien-thong.puml)

### Sequence checkout liên thông

FE gọi hai API nối tiếp; DB của Order/Payment độc lập, callback và consumer xử lý bất đồng bộ.

![Sequence checkout liên thông](diagrams/quy-trinh/02-sequence-checkout-lien-thong.svg)

[SVG](diagrams/quy-trinh/02-sequence-checkout-lien-thong.svg) · [PNG](diagrams/quy-trinh/02-sequence-checkout-lien-thong.png) · [PUML](diagrams/quy-trinh/02-sequence-checkout-lien-thong.puml)

### Trạng thái Order trong quy trình

Các event thanh toán đi vào Order; giao vận và hoàn hàng là ngữ cảnh. Không trộn với Payment.status.

![Trạng thái Order trong quy trình](diagrams/quy-trinh/03-state-order.svg)

[SVG](diagrams/quy-trinh/03-state-order.svg) · [PNG](diagrams/quy-trinh/03-state-order.png) · [PUML](diagrams/quy-trinh/03-state-order.puml)

### Trạng thái Payment trong quy trình

Vòng đời thanh toán và hoàn tự động theo UC; Refund.status riêng, bản đầy đủ nằm ở bổ trợ.

![Trạng thái Payment trong quy trình](diagrams/quy-trinh/04-state-payment.svg)

[SVG](diagrams/quy-trinh/04-state-payment.svg) · [PNG](diagrams/quy-trinh/04-state-payment.png) · [PUML](diagrams/quy-trinh/04-state-payment.puml)

### Sequence hủy đơn - xử lý tiền

Hai actor khởi xướng độc lập; HTTP hủy không chờ worker. SHIPPED chờ hàng về trước khi phát sự kiện hủy.

![Sequence hủy đơn - xử lý tiền](diagrams/quy-trinh/05-sequence-huy-hoan-lien-thong.svg)

[SVG](diagrams/quy-trinh/05-sequence-huy-hoan-lien-thong.svg) · [PNG](diagrams/quy-trinh/05-sequence-huy-hoan-lien-thong.png) · [PUML](diagrams/quy-trinh/05-sequence-huy-hoan-lien-thong.puml)

### Sequence thử lại / đổi phương thức

Dùng cùng Order; guard chủ đơn, trạng thái, hạn, QueryDR lượt cũ, khóa và transaction trước khi mở lượt mới.

![Sequence thử lại / đổi phương thức](diagrams/quy-trinh/06-sequence-thanh-toan-lai.svg)

[SVG](diagrams/quy-trinh/06-sequence-thanh-toan-lai.svg) · [PNG](diagrams/quy-trinh/06-sequence-thanh-toan-lai.png) · [PUML](diagrams/quy-trinh/06-sequence-thanh-toan-lai.puml)

## Đặt hàng

### UC Order

7 UC, Khách hàng và Nhân viên; giỏ hàng một UC, Đặt hàng ba extend, Hủy đơn độc lập.

![UC Order](diagrams/dat-hang/01-use-case.svg)

[SVG](diagrams/dat-hang/01-use-case.svg) · [PNG](diagrams/dat-hang/01-use-case.png) · [PUML](diagrams/dat-hang/01-use-case.puml)

### Activity đặt hàng

Địa chỉ mặc định/đổi địa chỉ, voucher/điểm, preview, tạo đơn và chuyển sang thanh toán.

![Activity đặt hàng](diagrams/dat-hang/02-activity.svg)

[SVG](diagrams/dat-hang/02-activity.svg) · [PNG](diagrams/dat-hang/02-activity.png) · [PUML](diagrams/dat-hang/02-activity.puml)

### Sequence đặt hàng

Giữ chi tiết controller/service, Redis, gRPC/Feign, JPA, TX1/TX2 và bù trừ.

![Sequence đặt hàng](diagrams/dat-hang/03-sequence.svg)

[SVG](diagrams/dat-hang/03-sequence.svg) · [PNG](diagrams/dat-hang/03-sequence.png) · [PUML](diagrams/dat-hang/03-sequence.puml)

### Trạng thái Order

Tạo đơn/hủy đơn; cạnh và ô giao vận là ngữ cảnh dữ liệu, không thêm UC vào bản chốt.

![Trạng thái Order](diagrams/dat-hang/04-state.svg)

[SVG](diagrams/dat-hang/04-state.svg) · [PNG](diagrams/dat-hang/04-state.png) · [PUML](diagrams/dat-hang/04-state.puml)

### Activity giỏ hàng

Xem, thêm, sửa số lượng, xóa mục/xóa toàn bộ là các luồng của một UC.

![Activity giỏ hàng](diagrams/dat-hang/05-activity-gio-hang.svg)

[SVG](diagrams/dat-hang/05-activity-gio-hang.svg) · [PNG](diagrams/dat-hang/05-activity-gio-hang.png) · [PUML](diagrams/dat-hang/05-activity-gio-hang.puml)

### Sequence giỏ hàng

Các request độc lập, kiểm tra tồn, Redis và sự kiện hành vi; chưa giữ tồn.

![Sequence giỏ hàng](diagrams/dat-hang/06-sequence-gio-hang.svg)

[SVG](diagrams/dat-hang/06-sequence-gio-hang.svg) · [PNG](diagrams/dat-hang/06-sequence-gio-hang.png) · [PUML](diagrams/dat-hang/06-sequence-gio-hang.puml)

### Activity hủy đơn

Khách tự hủy hoặc Nhân viên hủy thay; SHIPPED sang RETURNING, không có bước duyệt.

![Activity hủy đơn](diagrams/dat-hang/07-activity-huy-don.svg)

[SVG](diagrams/dat-hang/07-activity-huy-don.svg) · [PNG](diagrams/dat-hang/07-activity-huy-don.png) · [PUML](diagrams/dat-hang/07-activity-huy-don.puml)

### Sequence hủy đơn

Kiểm tra lý do/quyền/trạng thái, khóa Order, Outbox, trả voucher/điểm và HTTP response.

![Sequence hủy đơn](diagrams/dat-hang/08-sequence-huy-don.svg)

[SVG](diagrams/dat-hang/08-sequence-huy-don.svg) · [PNG](diagrams/dat-hang/08-sequence-huy-don.png) · [PUML](diagrams/dat-hang/08-sequence-huy-don.puml)

## Thanh toán

### UC Payment

4 UC: thanh toán, chọn phương thức, xem kết quả, tra cứu giao dịch; hai actor đã chốt.

![UC Payment](diagrams/thanh-toan/01-use-case.svg)

[SVG](diagrams/thanh-toan/01-use-case.svg) · [PNG](diagrams/thanh-toan/01-use-case.png) · [PUML](diagrams/thanh-toan/01-use-case.puml)

### Activity thanh toán

Chọn/giữ phương thức, FE tự khởi tạo, COD/VNPay, callback và xem kết quả từ server.

![Activity thanh toán](diagrams/thanh-toan/02-activity.svg)

[SVG](diagrams/thanh-toan/02-activity.svg) · [PNG](diagrams/thanh-toan/02-activity.png) · [PUML](diagrams/thanh-toan/02-activity.puml)

### Sequence thanh toán

Khởi tạo/retry, QueryDR, callback trùng/cũ/muộn, kết quả chính thức và các event.

![Sequence thanh toán](diagrams/thanh-toan/03-sequence.svg)

[SVG](diagrams/thanh-toan/03-sequence.svg) · [PNG](diagrams/thanh-toan/03-sequence.png) · [PUML](diagrams/thanh-toan/03-sequence.puml)

### Trạng thái Payment

Phần vòng đời theo UC hiện hành: thanh toán, hủy lượt, hoàn tự động; state đầy đủ ở bổ trợ.

![Trạng thái Payment](diagrams/thanh-toan/04-state.svg)

[SVG](diagrams/thanh-toan/04-state.svg) · [PNG](diagrams/thanh-toan/04-state.png) · [PUML](diagrams/thanh-toan/04-state.puml)

### Activity xử lý tiền sau hủy

Luồng nội bộ sau OrderCancelledEvent; không tạo UC hoàn tiền hoặc yêu cầu STAFF duyệt.

![Activity xử lý tiền sau hủy](diagrams/thanh-toan/05-activity-hoan-tien.svg)

[SVG](diagrams/thanh-toan/05-activity-hoan-tien.svg) · [PNG](diagrams/thanh-toan/05-activity-hoan-tien.png) · [PUML](diagrams/thanh-toan/05-activity-hoan-tien.puml)

### Sequence xử lý tiền sau hủy

Consumer tạo khoản chờ; worker gọi VNPay ngoài transaction, khóa/ghi kết quả và Outbox.

![Sequence xử lý tiền sau hủy](diagrams/thanh-toan/06-sequence-hoan-tien.svg)

[SVG](diagrams/thanh-toan/06-sequence-hoan-tien.svg) · [PNG](diagrams/thanh-toan/06-sequence-hoan-tien.png) · [PUML](diagrams/thanh-toan/06-sequence-hoan-tien.puml)

### Sequence xem kết quả / tra cứu

Khách đọc status; Nhân viên tải danh sách, lọc tại FE và mở modal từ dữ liệu đã có.

![Sequence xem kết quả / tra cứu](diagrams/thanh-toan/07-sequence-tra-cuu.svg)

[SVG](diagrams/thanh-toan/07-sequence-tra-cuu.svg) · [PNG](diagrams/thanh-toan/07-sequence-tra-cuu.png) · [PUML](diagrams/thanh-toan/07-sequence-tra-cuu.puml)

### Activity xem kết quả / tra cứu

Hai actor truy cập theo quyền; không bắt buộc hủy hoặc hoàn sau khi xem kết quả.

![Activity xem kết quả / tra cứu](diagrams/thanh-toan/08-activity-tra-cuu.svg)

[SVG](diagrams/thanh-toan/08-activity-tra-cuu.svg) · [PNG](diagrams/thanh-toan/08-activity-tra-cuu.png) · [PUML](diagrams/thanh-toan/08-activity-tra-cuu.puml)

## Bổ trợ ngoài phạm vi UC hiện hành

### Toàn bộ Payment.status

Bản mở rộng giữ PARTIALLY_REFUNDED và các nhánh API refund riêng.

![Toàn bộ Payment.status](diagrams/bo-tro/thanh-toan/04-state-toan-bo.svg)

[SVG](diagrams/bo-tro/thanh-toan/04-state-toan-bo.svg) · [PNG](diagrams/bo-tro/thanh-toan/04-state-toan-bo.png) · [PUML](diagrams/bo-tro/thanh-toan/04-state-toan-bo.puml)

### Activity hoàn tiền ADMIN — bổ trợ

Giữ chức năng ADMIN hoàn trực tiếp và các tình huống ngoài UC đã chốt.

![Activity hoàn tiền ADMIN — bổ trợ](diagrams/bo-tro/thanh-toan/05-activity-hoan-tien-admin.svg)

[SVG](diagrams/bo-tro/thanh-toan/05-activity-hoan-tien-admin.svg) · [PNG](diagrams/bo-tro/thanh-toan/05-activity-hoan-tien-admin.png) · [PUML](diagrams/bo-tro/thanh-toan/05-activity-hoan-tien-admin.puml)

### Sequence hoàn tiền ADMIN — bổ trợ

Nhánh API ADMIN, recheck sau khi gọi cổng, khoản đối soát và worker.

![Sequence hoàn tiền ADMIN — bổ trợ](diagrams/bo-tro/thanh-toan/06-sequence-hoan-tien-admin.svg)

[SVG](diagrams/bo-tro/thanh-toan/06-sequence-hoan-tien-admin.svg) · [PNG](diagrams/bo-tro/thanh-toan/06-sequence-hoan-tien-admin.png) · [PUML](diagrams/bo-tro/thanh-toan/06-sequence-hoan-tien-admin.puml)

## Giới hạn cần giữ

Activity nhóm theo trách nhiệm để dễ đọc; sequence giữ lớp/hàm, transaction và các ref rút gọn. Một lần hủy do một actor khởi xướng, không phải Khách hàng → Nhân viên duyệt. State là dữ liệu của Order/Payment, không phải thứ tự bắt buộc giữa các UC.

Chưa thanh toán thì hủy không tạo khoản hoàn; đang giao thì chờ nhận hàng hoàn. Refund.status khác Payment.status. COD chỉ ghi nhận hoàn ngoài hệ thống; không chuyển tiền qua cổng. API ADMIN refund riêng không tự hủy Order; FE hiện chỉ có nút refund cho VNPay thành công và gửi tổng tiền hiển thị.
