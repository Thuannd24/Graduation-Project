# Log: kịch bản thuyết trình "ArecoX khác gì TMĐT thông thường"

## 2026-12-19 — Bản 1 (toàn hệ thống) + bản 2 (đặt hàng + thanh toán)

- Yêu cầu user: kịch bản thuyết trình hệ thống khác gì TMĐT thông thường, nêu đặc trưng và tính năng kéo theo,
  nghiên cứu code kỹ. Chốt qua AskUserQuestion: 5-7 phút; 2 bản (toàn hệ thống + module đặt hàng/thanh toán của user);
  file md; hạn chế để phụ lục riêng.
- Cách làm: 3 agent đọc code song song (promotion/Camunda; AI search/recs/chatbot + chat-service; gateway/bảo mật/
  hạ tầng). Mọi khẳng định đưa vào lời thoại được mở lại code để xác nhận trước khi viết.
- Kết quả:
  - `docs/bao-cao/KICH_BAN_THUYET_TRINH_TOAN_HE_THONG.md`: 6 đặc trưng (phân tán theo sự kiện; hành vi là dòng dữ liệu;
    AI kích hoạt hành động; khuyến mãi là quy trình; tìm kiếm/hỗ trợ có đường lui; một cửa vào). Lời thoại khoảng
    1.130 âm tiết (khoảng 6,5-7 phút).
  - `docs/bao-cao/KICH_BAN_THUYET_TRINH_DAT_HANG_THANH_TOAN.md` (xem log dat-hang-thanh-toan-log.md).
- Cố ý loại khỏi phần đặc trưng, vì code hiện tại không chứng minh được:
  - SASRec: không có checkpoint `.pt`; "Dành cho bạn" đang là popularity loại item đã xem (recommend.py:96-99).
  - Tìm bằng ảnh: đã gỡ ở commit 6b1e1c4.
  - Trigger hẹn giờ: instance do timer tạo không có userId; UI khóa lựa chọn này (PropertyPanel.jsx:86-93).
  - Camunda Cockpit: pom chỉ có starter + rest, không có webapp.
  - forecast/anomaly/pricing: dữ liệu demo.

### Điểm lệch tài liệu (dữ kiện, chưa sửa)

- MUC_LUC_BAO_CAO.md (ghi ngày 2026-10-11) đã cũ ở nhiều chỗ:
  - §4.2 dòng 362: còn ghi tìm bằng ảnh chạy được, nhưng tính năng đã gỡ.
  - Dòng 273: liệt kê trigger hẹn giờ là được hỗ trợ.
  - §4.1 dòng 337, 347, 348, 354, 355: các lỗ hổng ghi ở đây nay đã được sửa (FE dùng hybrid search, có listener
    notification-events, RefundCompleted, cross-sell theo giỏ, lọc giá chatbot).
  - Dòng 319: ghi Cloudflare như sự thật, trong khi DEPLOY.md để "khuyến nghị".
  - Dòng 318: liệt kê AI service trong deploy, trong khi DEPLOY.md không gồm.
  - Dòng 284-285: ghi gateway chặn internal và internal API có key; xem mục bảo mật bên dưới.
- `docs/AI/text-search.md:17` còn ghi "Chưa tích hợp vào FE"; SearchPage.jsx:100 đã gọi hybrid search.
- BE/CLAUDE.md §V ghi "Gateway làm hết", nhưng các service tự verify JWT lại; §9.3 ghi Dockerfile multi-stage, nhưng
  Dockerfile chỉ copy jar có sẵn.
- `DEPLOY.md:251` bảo copy access_token từ Local Storage, trong khi FE chỉ giữ token trong bộ nhớ.

### Điểm bất thường trong code (dữ kiện, chưa sửa — user chốt 2026-12-17 không sửa code)

- Bảo mật:
  - Gateway bật discovery locator (api-gateway application.yml:18-21), còn denyAll chỉ khớp `/api/internal/**`
    (SecurityConfig.java:47). Vì vậy đường `/{service-id}/api/internal/...` có thể tới service và chỉ còn
    InternalApiKeyFilter chặn. **Chưa thử bằng request thật.**
  - notification-service không có Spring Security trong pom: `/api/internal/notifications/send` không cần key, và
    `/api/v1/notifications` tin header X-User-Id.
  - 5/6 InternalApiKeyFilter cho request qua khi key rỗng (chỉ user-service chặn). Hiện mọi service đều có key mặc định.
  - Khóa tài khoản chỉ tắt user trong Keycloak, không thu hồi phiên; token cũ sống tối đa 900 giây.
  - Không ghi giá trị mật khẩu MinIO; chỉ ghi nhận là nó được hardcode trong compose.
- Promotion:
  - Consumer ack cả khi lỗi, không có retry/DLQ.
  - SendEmailDelegate nuốt mọi lỗi.
  - Voucher USED không hoàn phần ngân sách chênh giữa mức tối đa đã giữ và mức giảm thực.
  - Chặn hạ hạng chỉ ở phía promotion; user-service nhận mọi hạng.
  - "Xem BPMN" hiện XML do trình duyệt sinh, không phải bản server đã deploy.
  - File BPMN `personalized_promotion_workflow.bpmn` thừa, tham chiếu bean `sendNotificationDelegate` không tồn tại.
- AI/chat:
  - Nút ảnh trong chatbot vẫn gửi `image`, nhưng ChatRequest không có trường này nên ảnh bị bỏ qua.
  - Tin nhắn AI không lưu sang chat-service.
  - Một lần ngắt kết nối là xóa nhân viên khỏi `chat:online_staff`, dù họ còn mở tab khác.
- Hạ tầng:
  - Gateway trỏ tới `/fallback/chat-service` nhưng không có handler.
  - gRPC không đặt deadline.
  - Không có monitoring, tracing hay Swagger.
  - FCM chỉ ghi log.
