# Kế hoạch demo: AI phát hiện khách sắp rời bỏ → tự động tặng voucher giữ chân

Bản 17/12/2026, **không sửa code hệ thống**: chỉ dùng chức năng đã có, chuẩn bị dữ liệu bằng chính hệ thống, và
thêm 1 mục chỉ đọc vào notebook demo (mục 2.3).
Mọi con số "model chấm" là kết quả chạy chính model đang dùng (`20261005T152145239424`, ngưỡng 0,38)
trên các trạng thái dưới đây (script ở `scratchpad/demo/time_travel.py` và `scratchpad/demo/multi_case.py`).
Phải chạy thử trọn vòng ở buổi tập.

---

## 0. Chiến lược: chứng minh 3 lớp

| Lớp | Câu hỏi hội đồng | Thứ cho xem (đã có sẵn) |
|---|---|---|
| 1. AI học gì | "11 đặc trưng là gì, model tốt cỡ nào?" | Notebook [churn_train_walkthrough.ipynb](../../AI/forecast-service/notebooks/churn_train_walkthrough.ipynb) (chạy sẵn trên dữ liệu thật) + `GET /models/card` của hệ thống đang chạy |
| 2. AI đổi kết luận khi dữ liệu đổi | "AI có thật sự nhìn nhiều đặc trưng không?" | **Cùng một khách** (K1) đi qua 3 trạng thái; mỗi lần quét đều xem lại hàng 11 đặc trưng của khách trong bảng `user_feature_vectors` (feature store). **3 khách đối chứng** (K2-K4) chạy kèm, mỗi người rớt hoặc qua ở một tầng khác nhau (mục 1.1) |
| 3. Hệ thống tự hành động | "Từ AI tới voucher chạy thế nào, có phát trùng không?" | `POST /risk/trigger-scan` → Kafka UI → Camunda → ví voucher → quét lại không phát trùng |

---

## 1. Nhân vật chính: khách K1 `khach_nguoi`, đi qua 3 trạng thái

Khách được tạo **bằng chính hệ thống**: đăng ký, mua 3 đơn, admin giao hàng, thêm 1 món vào giỏ.
Sau đó **dời toàn bộ lịch sử của khách này lùi 60 ngày** bằng 2 câu SQL, để mô phỏng 60 ngày khách
không quay lại. Không đụng code, không đụng model.

| Trạng thái | Đặc trưng thay đổi | AI (model chấm) | Kết quả quét | Ý nghĩa |
|---|---|---|---|---|
| **1. Vừa mua xong** (3 đơn, vừa xem hàng, có 1 món bỏ giỏ) | recency 0; recent_view_count khoảng 5; category_diversity_viewed 2-3; cart_abandon_count 1 | **VIP Champions, P 0,46-0,48** | Rớt **tầng 1**, dù **đã đủ luật tầng 2** (vừa bỏ giỏ) | Chỉ dùng luật thì đã phát voucher. AI thấy khách đang tích cực nên không phát, đỡ tốn ngân sách |
| **2. Sau 60 ngày** (đã dời dữ liệu) | recency 60; lượt xem 0; số danh mục 0; bỏ giỏ 0 | **At Risk, P 0,90** | Rớt **tầng 2** | AI thấy khách đã nguội, nhưng chưa đúng lúc để tặng |
| **3. Khách quay lại giỏ, bấm "+"** | cart_abandon_count 1; days_since_last_activity 0 | **At Risk, P 0,90** | **Qua cả 4 tầng → phát voucher** | AI chọn "ai", luật chọn "lúc nào" |

Hội đồng sẽ thấy **6/11 đặc trưng đổi giá trị** trong bảng feature store qua 3 lần quét, và kết luận
của AI đổi theo. Đã chấm thử các biến thể (2 hoặc 3 đơn, dời 45 hoặc 60 ngày, đã hay chưa đăng nhập lại):
trạng thái 2 và 3 luôn At Risk với P từ 0,86 trở lên. Trạng thái 1 luôn rớt, vì chỉ cần 1 lượt xem
sản phẩm trong 7 ngày là khách ra khỏi cụm At Risk.

### 1.1 Thêm 3 khách đối chứng, chạy kèm trong cùng các lần quét

Mỗi lần quét chấm **mọi khách cùng lúc**, nên thêm khách **không tốn thêm thời gian trên sân khấu**,
chỉ tốn thời gian chuẩn bị. Tới lần quét cuối, **cả 4 khách đều có hành vi giỏ trong 24h**, nhưng
kết quả khác nhau theo đúng từng tầng:

| Khách | Hồ sơ | Model chấm | Lần quét cuối | Chứng minh tầng |
|---|---|---|---|---|
| **K1** `khach_nguoi` | 3 đơn món rẻ, đơn cuối cách 60 ngày, bấm "+" | At Risk, P 0,900, expected_loss 1,35 triệu | **Được voucher, `riskRank` 2** | 1 và 2: đi trọn 3 trạng thái ở mục 1 |
| **K2** `khach_vip_nguoi` | 3 đơn khoảng 10 triệu/đơn, đơn cuối cách 60 ngày, bấm "+" | At Risk, P 0,895, expected_loss 26,85 triệu | **Được voucher, `riskRank` 1** | **3: xếp hạng theo tổn thất kỳ vọng** = P × tổng chi tiêu ([risk_scoring.py:155](../../AI/forecast-service/app/services/risk_scoring.py#L155), [risk_scheduler.py:119](../../AI/forecast-service/app/services/risk_scheduler.py#L119)) |
| **K3** `khach_mot_don` | 1 đơn, cách 60 ngày, có hành vi giỏ | At Risk, P 0,900 | Không được | **0: ngoài dân số model đã học** (≥ 2 đơn, [risk_scheduler.py:90-93](../../AI/forecast-service/app/services/risk_scheduler.py#L90-L93)), dù AI chấm cao |
| **K4** `khach_vua_mua` | 3 đơn hôm nay, có xem 4 sản phẩm, có món trong giỏ | **VIP Champions**, P 0,497 | Không được | **1a: K-Means chặn**, dù P trên ngưỡng |

Câu chốt ở lần quét cuối: "4 khách cùng có hành vi giỏ hàng trong 24h, chỉ 2 người được tặng, và người giá
trị cao hơn được xếp trước." Cộng thêm lần quét kiểm tra chống trùng (C3), mỗi tầng của phễu đều có một
trường hợp chứng minh.

---

## 2. Chuẩn bị

### 2.1 Hôm trước: buổi tập
- Chạy **trọn mục 2.2 và mục 3** với 4 tài khoản tập riêng (`tap_1` đến `tap_4`) và một chiến dịch tập riêng.
  - Lý do: promotion-service chống trùng theo {chiến dịch}:{khách}:{ngày UTC}, đổi ngày lúc 7h sáng giờ VN
    (`CampaignTriggerService.java:111-142`, [risk_producer.py:46](../../AI/forecast-service/app/kafka/risk_producer.py#L46)).
  - Không tập bằng 4 tài khoản demo thật.
- **Kiểm múi giờ** (lý do ở mục 2.2 bước 7): ngay sau khi tạo đơn tập, chạy
  `SELECT created_at, NOW(), UTC_TIMESTAMP() FROM ecommerce_order_db.orders ORDER BY id DESC LIMIT 1;`.
  Nếu `created_at` gần `NOW()` hơn và cách `UTC_TIMESTAMP()` khoảng 7 tiếng, nghĩa là đơn lưu theo giờ VN: giữ Q0.
  Nếu `created_at` gần `UTC_TIMESTAMP()` thì bỏ Q0.
- **Kiểm ở lần quét cuối:** Kafka UI phải có đúng 2 sự kiện, `riskRank` của K2 là 1. Notebook 14.5 phải cho K3 rớt
  tầng 0 và K4 rớt tầng 1a. Nếu lệch, ghi lại số thật để sửa lời thoại.
- **Đo thời gian mỗi lần quét.** Mỗi lần quét đọc lại toàn bộ đơn hàng và 7,4 triệu sự kiện. Dữ liệu REES46
  dừng ở 01/10 nên hầu hết khách cũ đều At Risk, và tầng 2 chạy 1 câu SQL cho mỗi người. Ghi lại số người
  sau từng tầng để biết trước màn hình sẽ hiện gì.
- **Sao lưu `AI/models/`** (chép cả thư mục). Phòng trường hợp ai đó bấm `POST /models/train` trên Swagger.
- Chạy notebook một lần cho có sẵn output (khoảng 2-3 phút, cần `infra-mariadb` đang bật). Lưu lại.

### 2.2 Sáng ngày demo (khoảng 2 giờ trước, vì có 4 khách)
1. Khởi động hệ thống theo [KICH_BAN_DEMO.md mục 0.1-0.2](KICH_BAN_DEMO.md). Từ đây **không khởi động lại Keycloak**:
   Keycloak nạp lại realm mỗi lần khởi động và xóa tài khoản tự đăng ký (`BE/docker-compose.yml:246`).
2. **Đăng ký 4 tài khoản**, mỗi tài khoản một cửa sổ ẩn danh hoặc một trình duyệt riêng: `khach_nguoi` (K1),
   `khach_vip_nguoi` (K2), `khach_mot_don` (K3), `khach_vua_mua` (K4). Không dùng `customer`, vì tài khoản đó
   dùng cho phần demo mua hàng.
3. Mua bằng nút **"Mua ngay"**, thanh toán COD: K1 3 đơn món rẻ; K2 3 đơn khoảng 10 triệu/đơn (dưới 20 triệu
   để còn chọn được COD); K3 1 đơn; K4 3 đơn.
   - "Mua ngay" không xóa giỏ; thanh toán từ giỏ thì xóa cả giỏ ([OrderServiceImpl.java:370-373](../../BE/order-service/src/main/java/com/ecommerce/orderservice/service/impl/OrderServiceImpl.java#L370-L373)).
4. Admin: với **mọi đơn** bấm **Bàn giao vận chuyển → Đã giao thành công**. Tầng 0 đếm đơn DELIVERED.
5. Mỗi khách **thêm 1 món vào giỏ, không thanh toán**, rồi đưa trình duyệt sang `/profile?tab=orders`.
   Không để trình duyệt nằm ở trang chi tiết sản phẩm, vì trang đó có thể ghi thêm lượt xem sau khi dữ liệu đã dời.
6. Lấy `sub` của 4 khách (Q1 ở mục 4).
7. **Chạy Q0: đổi giờ các đơn demo từ giờ VN sang UTC (lùi 7 tiếng).**
   - Lý do: đơn lưu theo giờ VN ([Order.java:114](../../BE/order-service/src/main/java/com/ecommerce/orderservice/entity/Order.java#L114)),
     còn AI chỉ lấy đơn có `created_at <= giờ hiện tại` của container. Container chạy giờ UTC vì dựng từ `python:3.10-slim`
     và không đặt `TZ` ([feature_store.py:59](../../AI/shared-common/shared_common/features/feature_store.py#L59),
     [fast_compute.py:69](../../AI/shared-common/shared_common/features/fast_compute.py#L69)).
   - Không chạy Q0 thì đơn vừa tạo **vô hình với AI khoảng 7 giờ**: K1 ở trạng thái 1 và K4 bị tính 0 đơn, rớt tầng 0
     chứ không phải tầng K-Means. Luật tầng 2 cũng thấy đơn nằm "sau" lần thêm giỏ nên coi như khách đã mua.
   - **Suy ra từ code, buổi tập phải kiểm:** so `created_at` của đơn vừa tạo với `SELECT UTC_TIMESTAMP()`.
8. **Chạy Q3 cho K2 và K3** (dời 60 ngày ngay lúc chuẩn bị). K1 để dời trên sân khấu. K4 không dời.
9. K3: vào `/cart`, bấm "+" một lần (sau khi đã dời) để có hành vi giỏ trong 24h. **K2 chưa bấm**, để dành bấm trên sân khấu.
10. Admin tạo chiến dịch (Khuyến mãi & Voucher → Tạo chiến dịch mới):
   - Trigger **"Nguy cơ rời bỏ (AI)"**.
   - Hành động **Tặng voucher %**: 15%, tối đa 100.000đ, hạn 7 ngày.
   - **Quỹ ngân sách** khoảng 1.000.000đ. Có hành động phát voucher thì bắt buộc có ngân sách.
   - Không thêm điều kiện. Nếu thêm "Mức độ rủi ro" thì đặt ≥ 38%, vì giá trị mặc định là 50%.
   - Ngày kết thúc vài ngày sau. FE lưu ngày bị lệch khoảng 7h.
   - **Chỉ 1 chiến dịch churn đang bật.** Không dùng khối Gửi Email.
11. Mở sẵn các tab:
   - Notebook (đã có output)
   - Swagger `localhost:8004/docs`, có header `X-User-Id=admin`, `X-User-Roles=ROLE_ADMIN`
   - Kafka UI `localhost:8090`, topic `user-risk-events`
   - Công cụ SQL đã dán sẵn các câu ở mục 4
   - Admin → Thống kê khuyến mãi
   - Trình duyệt K1 và K2 (2 cửa sổ riêng, cùng ở `/profile?tab=orders`)

### 2.3 Công cụ chiếu "AI chấm khách này thế nào": notebook mục 14
- **Vì sao cần:** FE không còn tab "Phân tích AI" (sidebar admin ở `FE/src/features/admin/components/AdminSidebar.jsx:9-28`).
  `trigger-scan` chỉ trả số đếm sau mỗi tầng. Trong hệ thống không có chỗ nào hiện **nhãn cụm và P của riêng một khách**.
- **Cái đã thêm:** mục 14 ở cuối [churn_train_walkthrough.ipynb](../../AI/forecast-service/notebooks/churn_train_walkthrough.ipynb).
  Chỉ đọc DB và `AI/models`, chạy độc lập với các mục trên.

| Ô | Hiện gì |
|---|---|
| 14.1 | Nạp model theo `latest.json` và ngưỡng đang dùng (0,38) |
| 14.2 | 11 đặc trưng của khách trong `user_feature_vectors`, kèm lúc tính (dán `sub` vào `USER_ID`) |
| 14.3 | **K-Means:** khoảng cách tới 4 tâm cụm, cụm gần nhất là nhãn của khách |
| 14.4 | **Logistic Regression:** đóng góp của từng đặc trưng vào logit, P thô, P đã hiệu chỉnh |
| 14.5 | Bảng đạt/rớt: tầng 0, tầng 1a (K-Means), tầng 1b (P), tầng 2 |

- Đã chạy thử 14.1, 14.3, 14.4 với hàng đặc trưng dựng tay (lúc đó Docker tắt nên chưa chạy 14.2 và 14.5):

| | Trạng thái 1 (vừa mua, vừa xem) | Trạng thái 2 (sau khi dời 60 ngày) |
|---|---|---|
| Cụm gần nhất | **VIP Champions** 7,29 (At Risk xa nhất: 15,17) | **At Risk** 7,63 |
| P đã hiệu chỉnh | 0,460, vẫn ≥ 0,38 | 0,900 |
| Đóng góp lớn nhất | category_diversity −0,18 | recency +1,55 |

- **Buổi tập phải chạy cả 14.2 và 14.5 với DB thật.**

---

## 3. Kịch bản trên sân khấu (khoảng 10 phút)

Trong lúc chờ mỗi lần quét, nói phần giải thích của bước đó.

### Phần A: AI học gì (khoảng 3 phút)
| # | Làm gì | Thấy gì | Nói gì |
|---|---|---|---|
| A1 | Notebook: bảng 11 đặc trưng của 1 khách thật, nhãn churn | 11 cột: 6 cột từ đơn hàng, 5 cột từ hành vi | "Mỗi khách được đo 11 chỉ số tại nhiều mốc thời gian. Nhãn là có mua lại trong 60 ngày sau đó hay không." |
| A2 | Notebook: K-Means 4 cụm | Tỉ lệ churn: At Risk 84%, VIP 37% | "Cụm rủi ro không đặt tên theo cảm tính; tên gán theo tỉ lệ churn đo được." |
| A3 | Notebook: AUC từng fold, đồ thị chọn ngưỡng, ma trận nhầm lẫn | AUC 0,7354 ± 0,0138; ngưỡng 0,38 | "Đánh giá chia theo khách (grouped CV), không để cùng một khách vừa học vừa thi. Xác suất được hiệu chỉnh isotonic." |
| A4 | Swagger `GET /models/card`, mở phần `segmentation` | `n_clusters: 4`, `churn_rate_by_segment`, `segment_profiles` (hồ sơ trung bình từng cụm) | "Notebook tái hiện đúng model đang chạy: xác suất lệch dưới 1 phần 10 triệu. Cụm At Risk là nhóm im lặng, gần như không xem gì trong 7 ngày, có tỉ lệ churn 84%." |
| A5 | Swagger `GET /admin/analytics/segmentation` | Số khách hiện tại trong từng cụm, kèm `computed_at` | "K-Means đang chạy trên toàn bộ khách thật của hệ thống." Endpoint này chỉ đọc feature store đã tính ở lần quét gần nhất ([risk_scoring.py:121](../../AI/forecast-service/app/services/risk_scoring.py#L121)), nên **chưa ghi số ở đây** |

### Phần B: cùng một khách, AI đổi kết luận (khoảng 6 phút)
| # | Làm gì | Thấy gì | Nói gì |
|---|---|---|---|
| B1 | Cho xem `khach_nguoi`: 3 đơn đã giao, 1 món trong giỏ | Trang hồ sơ, đơn hàng | "Khách này vừa mua xong và đang có món bỏ giỏ." |
| B2 | **Quét lần 1** → notebook **14.2 → 14.5** → `GET /admin/analytics/segmentation` (**ghi lại số At Risk và VIP**) | `eligible: 0`. 14.2: recency 0, recent_view 5, số danh mục 3, bỏ giỏ 1. 14.3: gần cụm **VIP** nhất. 14.4: P 0,46. 14.5: tầng 1b và tầng 2 đạt, **tầng 1a rớt** | "Khách vừa bỏ giỏ, chỉ dùng luật thì đã phát voucher. **Người chặn là K-Means**: khách vừa xem hàng nên nằm gần tâm cụm VIP. Logistic Regression cho P 0,46, vẫn trên ngưỡng, nên một mình nó sẽ cho qua. Tầng 1 cần cả hai model đồng ý." |
| B3 | Chạy **SQL dời 60 ngày** (Q3) | 2 câu UPDATE | "Không thể chờ 60 ngày, nên dời đồng hồ dữ liệu của khách này. Không sửa code, không sửa model." |
| B4 | **Quét lần 2** → notebook **14.2 → 14.5** → `GET /admin/analytics/segmentation` | `eligible: 0`. 14.3: gần cụm **At Risk** nhất. 14.4: P 0,90, recency đóng góp +1,55. 14.5: tầng 1a và 1b đạt, **tầng 2 rớt**. Endpoint phân khúc: **At Risk tăng 1, VIP giảm 1** so với số ghi ở B2 | "K-Means vừa chuyển khách từ VIP sang At Risk, và toàn hệ thống cũng thấy đúng 1 khách đổi cụm. Nhưng tặng voucher lúc khách không có mặt thì phí, nên luật tầng 2 chờ đúng lúc." |
| B5 | Trình duyệt K1 rồi K2: vào `/cart`, **chỉ bấm nút "+"**, rồi rời trang. SQL Q4 | Mỗi khách có 1 dòng `UPDATE_CART_QTY` mới | "Hành vi đi từ order-service qua Kafka vào forecast-service." |
| B6 | **Quét lần 3** → Kafka UI | `eligible: 2`, `published: 2`. **K2 `riskRank` 1** (`expectedLoss` khoảng 26,9 triệu), **K1 `riskRank` 2** (khoảng 1,35 triệu) | "Đủ cả hai chìa khóa: AI nói đúng người, luật nói đúng lúc. Khi nhiều khách cùng đủ điều kiện, ai có tổn thất kỳ vọng cao hơn được xếp trước, để ngân sách có hạn đến đúng người đáng giữ nhất. Thực tế không cần bấm quét tay; lịch quét mỗi giờ sẽ bắt được." |
| B7 | Notebook 14 cho **K3** rồi **K4** (đổi `USER_ID`, chạy 14.2 → 14.5) | K3: P 0,90 nhưng **rớt tầng 0** (1 đơn). K4: gần cụm **VIP**, P 0,50, **rớt tầng 1a** | "Hai khách này cũng có hành vi giỏ trong 24h. K3 bị AI chấm rủi ro cao, nhưng chỉ có 1 đơn, nằm ngoài nhóm khách model đã học, nên hệ thống không tin con số đó. K4 vừa mua vừa xem hàng, nên K-Means xếp vào nhóm VIP." |

### Phần C: hệ thống tự hành động (khoảng 1-2 phút)
| # | Làm gì | Thấy gì | Nói gì |
|---|---|---|---|
| C1 | Admin → Thống kê khuyến mãi; mở chiến dịch churn để xem sơ đồ | Chiến dịch phát 2 voucher; sơ đồ: trigger → voucher | "Admin tự vẽ quy trình, hệ thống biên dịch sang BPMN và chạy trên Camunda." |
| C2 | K1 và K2 **tải lại** `/profile?tab=vouchers` | Mỗi người có 1 voucher 15% mới | "Không ai bấm tay; sự kiện AI tự kích hoạt quy trình." |
| C3 | *(Nếu còn giờ)* **Quét lần 4** | forecast vẫn báo `published: 2`, nhưng ví mỗi người vẫn **chỉ 1** voucher | "Kafka giao ít nhất một lần, nên phía nhận chống trùng: mỗi khách tối đa 1 voucher mỗi ngày cho mỗi chiến dịch." |

**Nếu mỗi lần quét quá lâu** (đo ở buổi tập): làm B1-B2 ngay trong lúc chuẩn bị và chụp màn hình,
rồi lên sân khấu bắt đầu từ B3.

---

## 4. Các câu SQL dán sẵn (MariaDB, cổng 3308)

Tên DB lấy theo tài liệu test; kiểm lại ở buổi tập.

```sql
-- Q1. Lấy sub (UUID Keycloak) của 4 khách demo
SELECT username, keycloak_user_id FROM ecommerce_user_db.users
 WHERE username IN ('khach_nguoi', 'khach_vip_nguoi', 'khach_mot_don', 'khach_vua_mua');
SET @k1 = '<sub K1>', @k2 = '<sub K2>', @k3 = '<sub K3>', @k4 = '<sub K4>';

-- Q0. (Chuẩn bị, bước 7, chạy MỘT lần) Đổi giờ đơn demo từ giờ VN sang UTC cho khớp với AI
UPDATE ecommerce_order_db.orders
   SET created_at = created_at - INTERVAL 7 HOUR, updated_at = updated_at - INTERVAL 7 HOUR
 WHERE user_id IN (@k1, @k2, @k3, @k4);

-- Q2. 11 đặc trưng hệ thống vừa tính (feature store, mỗi lần quét đều làm mới)
SELECT * FROM ecommerce_order_db.user_feature_vectors WHERE user_id IN (@k1, @k2, @k3, @k4);

-- Q3. Dời lịch sử lùi 60 ngày. Chuẩn bị: chạy với (@k2, @k3). Sân khấu, bước B3: chạy với (@k1).
--     Mỗi khách chỉ dời MỘT lần.
UPDATE ecommerce_order_db.orders
   SET created_at = created_at - INTERVAL 60 DAY, updated_at = updated_at - INTERVAL 60 DAY
 WHERE user_id IN (@k1);
UPDATE ecommerce_order_db.user_events
   SET created_at = created_at - INTERVAL 60 DAY
 WHERE user_id IN (@k1);

-- Q4. Hành vi mới nhất của các khách
SELECT user_id, action_type, item_id, created_at FROM ecommerce_order_db.user_events
 WHERE user_id IN (@k1, @k2, @k3, @k4) ORDER BY created_at DESC LIMIT 10;
```

---

## 5. Không được làm trên sân khấu

- Ở giỏ hàng: **không bấm ảnh, tên sản phẩm, hay khối "Gợi ý mua kèm"**. Đó là link sang trang chi tiết
  ([CartPage.jsx:51](../../FE/src/features/cart/pages/CartPage.jsx#L51), [:71](../../FE/src/features/cart/pages/CartPage.jsx#L71)).
  Chỉ 1 lượt xem là khách rời cụm At Risk.
- Không đặt đơn bằng bất kỳ khách demo nào sau khi đã chạy Q0. Không mở trang chi tiết sản phẩm bằng K2, K3.
- Không bấm `POST /models/train`.
- Nhớ **tải lại** trang ví voucher. Trang này chỉ tải dữ liệu 1 lần khi mở ([VouchersTab.jsx:12-18](../../FE/src/features/profile/components/VouchersTab.jsx#L12-L18)).
- Làm bước B5 và B6 liền nhau. Lịch quét tự động mỗi giờ có thể chạy xen vào giữa.

---

## 6. Câu hỏi khó và cách trả lời trung thực

| Câu hỏi | Trả lời |
|---|---|
| Đặc trưng nào quan trọng nhất? | **recency**: một mình giải thích khoảng 78% biến thiên của logit trên dữ liệu học. Tiếp theo là số danh mục đã xem, số đơn, số lần bỏ giỏ. Hệ số lớn nhất trên model card là `frequency`, nhưng vì thang đo nên đóng góp thật lớn nhất là recency. |
| Sao `cancel_rate` và `discount_dependency` có hệ số 0? | Dữ liệu REES46 không có đơn hủy và không có mã giảm giá, nên 2 cột này luôn bằng 0 khi học. Pipeline vẫn tính 2 cột này cho đơn thật phát sinh trên hệ thống; khi có dữ liệu thật thì train lại. |
| Sao `monetary` gần như không ảnh hưởng? | MinMaxScaler bị giá trị cực lớn kéo giãn (max 10,7 tỷ, trong khi 95% khách dưới 144 triệu). Hướng phát triển: cắt giá trị ngoại lai trước khi chuẩn hóa. Thí nghiệm cho thấy đổi tiền xử lý chỉ đổi AUC tối đa 0,002. |
| Khách xem hàng rồi mới thêm giỏ thì sao? | Hai model nhìn hai nhóm tín hiệu: K-Means nhạy với hành vi gần đây, nên khách đang xem hàng bị coi là đang tích cực và không được tặng. Đây là đánh đổi của thiết kế, đã ghi trong phần hạn chế. |
| Chỉ 1 click "+" là phát voucher ngay à? | Không. Voucher đến từ **lần quét**, không phải từ cú click: mỗi giờ quét 1 lần ([config.py:19](../../AI/forecast-service/app/core/config.py#L19)); trên sân khấu bấm quét tay để khỏi chờ. Cú click chỉ thỏa điều kiện thời điểm. Hai điều kiện còn lại đã có từ trước: ≥ 2 đơn đã giao, và AI chấm At Risk với P 0,90 nhờ 60 ngày không mua. Cùng cú click ở trạng thái 1 thì không được tặng. |
| Khách chỉ đang chọn hàng, chưa hẳn bỏ giỏ, sao đã tặng? | Luật tầng 2 không chờ: có thêm hoặc sửa giỏ trong 24h gần nhất **và chưa đặt đơn nào sau đó tại lúc quét** là đủ ([behavior.py:175-188](../../AI/shared-common/shared_common/features/behavior.py#L175-L188)). Con số 24h là khoảng nhìn lại, không phải thời gian chờ. Nếu khách đặt đơn trước lần quét thì không được tặng. Đánh đổi có chủ đích: AI đã chấm 90% khách này sẽ không quay lại, nên tặng sớm lúc khách đang có ý định mua thì ít lãng phí. Mỗi khách tối đa 1 voucher mỗi ngày, mỗi lần quét tối đa 50 voucher. |
| Đã có Logistic Regression, K-Means để làm gì? | Hai model nhìn hai nhóm tín hiệu khác nhau. LR dựa vào lịch sử mua (chủ yếu recency). K-Means chuẩn hóa bằng QuantileTransformer nên nhạy với hành vi gần đây, và gom khách thành 4 nhóm có hồ sơ đọc được (`segment_profiles` trên model card). Trạng thái 1 là ví dụ: LR cho qua (P 0,46), K-Means chặn vì khách đang xem hàng. Trung thực: thí nghiệm 03/12 cho thấy về độ chính xác tổng thể, cổng K-Means không hơn việc chỉ nâng ngưỡng P (precision 85,5% so với 86,6%). Giá trị chính của nó là diễn giải nhóm khách và chặn khách đang tích cực. |
| K3 bị AI chấm 0,90, sao không tặng? | Model chỉ học trên khách có ≥ 2 đơn đã giao. Chấm khách 1 đơn là ngoại suy, nên tầng 0 loại trước ([risk_scheduler.py:90-93](../../AI/forecast-service/app/services/risk_scheduler.py#L90-L93)). Khách 1 đơn thuộc bài toán khác (kích hoạt khách mới). |
| Xếp theo tổn thất kỳ vọng thì khách chi nhiều luôn được ưu tiên? | Đúng, có chủ đích: tầng 3 chỉ có tác dụng khi số người đủ điều kiện vượt ngân sách mỗi lần quét (mặc định 50, [config.py:41](../../AI/forecast-service/app/core/config.py#L41)). Khi đó mất một khách 30 triệu thiệt hơn mất một khách 1,5 triệu. |
| Bấm giỏ sao không làm P tăng? | P do lịch sử mua quyết định; hành vi tức thời dùng để chọn thời điểm ([risk_scheduler.py:9-11](../../AI/forecast-service/app/services/risk_scheduler.py#L9-L11)). |
| Dời dữ liệu bằng SQL có phải gian lận? | Không đụng code và model; chỉ mô phỏng thời gian trôi qua. Model được học trên 102.004 đơn thật của REES46. |
| Đơn vừa đặt có được AI tính ngay không? | Hạn chế đã biết: đơn lưu theo giờ VN, AI so với giờ UTC, nên đơn mới chỉ được tính sau khoảng 7 giờ. Có hướng sửa. |
| Hai lần quét chạy chồng nhau? | `max_instances=1` ([risk_scheduler.py:40-46](../../AI/forecast-service/app/services/risk_scheduler.py#L40-L46)). |
| promotion-service sập đúng lúc quét? | Sự kiện nằm chờ trên Kafka (ack thủ công, đọc từ `earliest`); service lên lại thì xử lý. |

---

## 7. Sự cố và cách xử lý

| Sự cố | Dấu hiệu | Xử lý |
|---|---|---|
| Lỡ mở trang chi tiết sản phẩm sau khi dời (K1 hoặc K2) | Quét lần 3 thiếu khách đó; Q2 có recent_view > 0 | Chạy lại Q3 cho đúng khách đó (dời tiếp 60 ngày) rồi bấm "+" lần nữa |
| Chỉ 1 sự kiện ở quét lần 3 | Kafka UI thiếu K1 hoặc K2 | Q4 xem khách thiếu có `UPDATE_CART_QTY` chưa; Q2 xem đặc trưng. Vẫn nói được câu xếp hạng bằng số đã chấm ở mục 1.1 |
| Bấm "+" không ghi sự kiện | Q4 không có `UPDATE_CART_QTY` | Bấm "+" thêm lần nữa (tối đa 5). **Đừng bấm "−"**: số lượng đang là 1, bấm "−" sẽ xóa món (`REMOVE_ITEM`, không được tính). Kiểm Kafka/forecast-service |
| `published: 1` nhưng ví trống | | Kiểm theo thứ tự: chiến dịch còn bật và còn hạn; ngân sách; log `CampaignTriggerService` ("Found N active campaign(s)" / "already triggered") |
| Keycloak bị khởi động lại | Khách demo không đăng nhập được | Làm lại mục 2.2 bước 2-9 (khoảng 40 phút). Không kịp thì chỉ làm lại K1 |
| Quét quá lâu | Swagger quay lâu | Nói phần giải thích; dùng ảnh chụp từ buổi tập |

## 8. Dọn dẹp
- Tắt rồi xóa chiến dịch churn. Nếu để bật, lịch quét mỗi giờ vẫn phát voucher.
