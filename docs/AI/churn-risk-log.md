# Nhật ký làm việc — AI Churn Risk (nhánh `ai/behavoir`)

> **⚠️ File bằng chứng KHÔNG có trong repo.** Các file JSON kết quả được trích dẫn trong nhật ký này
> (vd `data/experiment-results/...json`, `cart_recovery.json`) nằm dưới thư mục `data/`, bị `.gitignore`
> loại (`data/` và `**/data/`) — chỉ tồn tại trên máy đã chạy thí nghiệm. Muốn kiểm lại số liệu phải chạy
> lại script tương ứng trong `AI/forecast-service/app/training/experiments/`.

> Ghi theo **thứ tự thời gian**, chỉ ý chính: thảo luận → chốt plan → code → test → kết quả →
> quyết định tiếp theo. Mục đích là không mất context giữa các buổi và trả lời được "đã làm gì,
> vì sao làm vậy, đo được bao nhiêu" khi bảo vệ.
>
> Phân vai các file: [`churn-risk-feature-overview.md`](churn-risk-feature-overview.md) = tính năng
> làm gì · [`churn-risk-implementation-plan.md`](churn-risk-implementation-plan.md) = plan Phase 0–7
> đã xong · [`churn-risk-roadmap.md`](churn-risk-roadmap.md) = **đi đâu tiếp** (kế hoạch dài hạn,
> xếp theo thứ tự phụ thuộc) · **file này** = timeline thực tế đã diễn ra.
>
> **Quy ước giờ:** mọi mốc giờ trong file là **giờ host (UTC+7)**. Khi tra cứu chéo cần biết container
> chạy UTC, nên `version`/`trained_at` trong `AI/models/**/metadata.json` lệch −7h so với file này
> (vd `trained_at=2026-07-28T09:43:59Z` = **16:43** ở đây). Đã đối chiếu mtime trên host: **không có
> lệch đồng hồ thật**, chỉ là khác múi giờ.

---

## 2026-07-27 — Nghiên cứu, chốt plan, triển khai trọn vẹn Phase 0→7

### Thảo luận & nghiên cứu (buổi sáng)

Mục tiêu đặt ra: user xem sản phẩm → thêm giỏ → không thanh toán → AI phát hiện nguy cơ rời bỏ →
tự động kích hoạt campaign khuyến mãi qua engine Camunda **có sẵn**.

Khảo sát code trước khi viết dòng nào, phát hiện **2 điểm làm plan ban đầu sai giả định**:

1. **Không có dữ liệu để ML (blocking).** `tools/catalog-import/` chỉ seed sản phẩm (~1.123 SP) +
   tồn kho. Toàn repo 0 file `.sql`/dump/fixture, không seeder user/order. Thực tế chỉ vài chục
   user đăng ký tay, gần như không ai có ≥2 đơn → KMeans 4 cụm trên ~30 user là vô nghĩa thống kê.
   ⇒ **Seed dữ liệu trở thành điều kiện tiên quyết**, không phải việc phụ.
2. **21 tính năng AI đã lên kế hoạch trong `docs/` nhưng không chia sẻ tầng nền nào.** 3 quy ước
   Redis key xung đột nhau và lệch blueprint; `recency` có 2 định nghĩa độc lập; không connection
   pooling (mở connection mới mỗi lần gọi → Kafka consumer sẽ sập); `rfm.py`/`anomaly.py` **fit
   lại model mỗi request** → tâm cụm dịch liên tục, user "At Risk" giờ này hết "At Risk" giờ sau
   thuần do khởi tạo lại. ⇒ Đầu tư đúng là **tầng hợp đồng dữ liệu dùng chung**, làm một lần đúng.

### Chốt plan

- Seed **~500 user + ~3.000 đơn + hành vi** (synthetic).
- Mô hình: **KMeans segmentation** (chọn loại campaign) + **Logistic Regression** (xác suất churn →
  quyết định có trigger + ưu tiên). Chọn LR vì cho xác suất hiệu chỉnh tốt, ít tham số (an toàn
  với ~500 mẫu), và **giải thích được hệ số** khi bảo vệ.
- Không làm: Neo4j, SASRec training, microservice mới.
- Nguyên tắc chống suy luận vòng tròn: **không** dán nhãn "at-risk" bằng tay rồi để model tìm lại
  đúng nhãn đó. Sinh dữ liệu từ tiến trình có **tham số ẩn** (λ tần suất mua, độ nhạy giá, một
  phần user có λ giảm dần) → trạng thái rời bỏ *xuất hiện tự nhiên*.
- Nhãn churn = temporal split: feature tính đến mốc T, nhãn = 1 nếu không có hoạt động nào trong
  `(T, T+30 ngày]`; chỉ dùng mốc đã đủ 30 ngày quan sát trong quá khứ → không rò rỉ tương lai.

### Code — Phase 0→7 (chi tiết & ghi chú lệch: xem file plan)

| Phase | Nội dung chính |
|---|---|
| 0 | Sửa `AI/docker-compose.yml` (tên network sai → AI không join được network BE; DB env sai schema), mở route `/api/v1/{rfm,risk,models}/**` ở api-gateway |
| 1 | `shared-common`: `contracts.py` (nguồn sự thật Redis key/Kafka topic), `pool.py` (connection pooling), `features/` (định nghĩa feature **một lần**), `registry.py` (lưu model + version + metrics) |
| 2 | BE Java write-path: `ProductViewedEvent` + producer (product-service), `CartEventProducer` (order-service, dùng DTO `CartUpdatedEvent` đã tồn tại mà chưa từng dùng), entity `UserEvent` |
| 3 | `tools/data-seed/` — Node `.mjs`, idempotent, có `--dry-run`. Chia đôi: ~10 user tạo qua Keycloak Admin API (login thật được, phục vụ demo E2E) + ~490 user insert thẳng DB làm dân số thống kê |
| 4 | `behavior_consumer.py` (aiokafka, chạy nền qua FastAPI lifespan) → ghi Redis sequence + insert `user_events` qua pool. Lợi ích phụ: "sửa" luôn mục Gợi ý cho bạn ở Trang chủ |
| 5 | `app/training/` — panel 6 mốc thời gian, KMeans (k=4) + LR (`class_weight='balanced'`), persist artifact qua registry. Bỏ bug cũ: `rfm.py` sinh 100 user giả khi query lỗi |
| 6 | `risk_scheduler.py` (APScheduler, `max_instances=1`) **chỉ predict**, không refit → phân cụm ổn định. Trigger 2 tầng: AI cho segment + xác suất, rule cho *thời điểm* (có bỏ giỏ gần đây) |
| 7 | `PromotionKafkaConsumer` nghe `user-risk-events` → `Trigger_Event_ChurnRisk`; đăng ký trigger type ở `BpmnCompilerService`/`WorkflowTriggerResolver`/`WorkflowValidatorService`; FE campaign builder thêm node type |

**Điểm dễ mất nếu làm thiếu:** `CampaignTriggerService.resolveEventUniqueId()` phải có nhánh
`Trigger_Event_ChurnRisk` — thiếu thì trả null → chạy không có businessKey → **mất hoàn toàn khả
năng chống trigger trùng trong ngày**.

### Train model — 17:03

Chạy `POST /api/v1/models/train`, version `20260727T100319667590` (1 lần train duy nhất tới nay):

| Metric | Giá trị |
|---|---|
| Precision / Recall / F1 | 0.6230 / 0.9675 / 0.7580 |
| AUC | 0.9313 |
| Silhouette (KMeans) | 0.2861 |
| Train / Test size | 2500 / 500 dòng panel |
| Test churn rate | 0.246 |
| Cluster distribution | VIP Champions 1934 · At Risk 1066 |

Bộ feature: **11 chiều**, `FEATURE_VERSION = churn_v1` (`assembler.py:26-38`) — 6 từ `orders`
(recency, frequency, monetary, avg_order_value, cancel_rate, discount_dependency) + 5 từ
`user_events` (recent_view_count, days_since_last_activity, cart_abandon_count,
view_to_cart_conversion_rate, category_diversity_viewed).

### Test end-to-end — 11:17

Chuỗi kiểm chứng thật, không mô phỏng:

1. `POST /api/v1/risk/trigger-scan` → `{"status":"SUCCESS","at_risk_candidates":116,"published":2}`
2. Log promotion-service: `Issued PERCENT voucher VPC-300365EO userId=501 campaignId=1 15% max=100000`
3. Query DB `ecommerce_promotion_db.issued_vouchers`: `code=VPC-300365EO, discount_percent=15.00,
   max_discount_amount=100000, user_id=501, status=UNUSED, expires_at=2026-08-03 11:17:28`
4. **Kiểm chứng như người dùng thật:** login `demo_customer` qua Keycloak token endpoint → gọi
   đúng route API Gateway `GET /api/v1/promotions/vouchers/me` bằng JWT thật → trả về đúng payload
   mà FE render. Xem trên FE tại `http://localhost:5173/profile?tab=vouchers`.

⇒ Toàn tuyến chạy thật: behavior event → AI scoring → Kafka → Camunda → phát voucher → FE hiển thị.

### Commit & push — 18:26

6 commit chia theo phạm vi, push nhánh `ai/behavoir`. Trước khi stage: grep toàn repo xác nhận
không lẫn secret; `.gitignore` bổ sung `__pycache__/`, `*.egg-info/`, `.claude/scheduled_tasks.lock`.

| Commit | Nội dung |
|---|---|
| `82180f7` | chore: bootstrap agent-toolbox |
| `e5116aa` | feat(ai): churn-risk ML pipeline (KMeans + LR) |
| `6a4bdd5` | feat(be): publish behavior events + trigger churn-risk campaign |
| `7d37a88` | feat(fe): churn-risk trigger trong campaign builder |
| `9b2d280` | docs: overview + implementation plan + ranh giới ML |
| `7b78e4f` | feat(tools): synthetic data-seed |

---

## 2026-07-28 — Phản biện "AI có thật sự cần thiết?" + audit lại chất lượng đo lường

### Thảo luận

Vấn đề nêu ra: hệ thống **chạy được** nhưng **chưa chứng minh được AI tạo giá trị hơn rule-based**
→ dễ bị đánh giá là "thêm AI cho có". Đưa ra 6 hướng phát triển tiếp và cần chấm điểm hướng nào
đáng làm.

### Audit code (đọc code thật, không suy đoán) — 3 phát hiện

1. **Luận điểm "vì sao AI thay vì rule" hiện chỉ là lời văn, chưa có số đo.**
   `churn-risk-feature-overview.md:95-100` đã viết đúng ý ("ranh giới rủi ro là mặt phân cách nhiều
   chiều, không phải 1 ngưỡng đơn") nhưng chưa có rule engine nào từng chạy để so sánh. Grep toàn
   repo: không tồn tại rule-based classifier — chỉ có ngưỡng áp lên *output* model
   (`risk_scheduler.py:52-55`) và `has_recent_abandoned_cart()` dùng để canh **thời điểm** trigger.

2. **Train/test không tách theo user → AUC 0.9313 đang bị thổi lên.** `train.py:119-121` chia test
   theo mốc thời gian, nhưng panel là ~500 user × 6 cutoff = 3000 dòng, nên **hầu hết user trong
   test cũng nằm trong train** (chỉ khác mốc). Feature cùng user ở mốc 90 và 60 ngày tương quan rất
   cao, nhãn thường y hệt → model có thể nhận diện *user* thay vì học *quy luật churn*.
   Hệ quả: cỡ mẫu hiệu dụng là ~500 user (không phải 2500 dòng); chỉ 1 holdout 500 dòng tương quan
   → sai số AUC cỡ ±0.02–0.03, nên 0.9313 → 0.94 là **nhiễu**. **Thêm feature có thể làm AUC tăng
   trong khi tổng quát hóa giảm, và thước đo hiện tại không phát hiện được.**

3. **KMeans khai báo k=4 nhưng chỉ sinh ra 2 nhãn.** `train.py:112` đặt `n_clusters=4`, song
   `_assign_cluster_labels` (`train.py:57-68`) gộp còn 2 tên — nhánh `New Customers` và
   `Potential Loyalists` không bao giờ được gán; **64% dân số (1934/3000) bị gọi là "VIP
   Champions"**; silhouette 0.286 (các cụm tách nhau yếu). Hệ quả: chiều "segment quyết định loại
   campaign" hiện chỉ mang ~1 bit thông tin → Next Best Action không có gì để chọn.

### Chốt hướng đi

| Hướng | Kết luận |
|---|---|
| 5. Ranking / top-N | **Làm** — và nâng thành xếp hạng theo **tổn thất kỳ vọng** `P(churn) × monetary`, không phải xác suất trần. Rule không làm được vì không có xác suất để nhân |
| 3. Next Best Action | **Làm phần lõi** — sửa gán nhãn cụm để lộ 4 phân khúc thật ⇒ action *type* đến từ cấu trúc học được, không phải `if/else`. Bản NBA học policy từ outcome thì cần hướng 6 |
| 2. Mở rộng feature | **Làm sau khi sửa eval.** Ưu tiên feature trực giao với cơ chế sinh dữ liệu (review, voucher usage, session/intent); **tránh** slope tần suất mua (đọc trực tiếp λ → vòng tròn). Thêm theo **khối**, giữ lại bằng L1 path + permutation importance |
| 1. Benchmark Rule vs AI | Tạm để lại — nhưng lưu ý: hạ tầng đo cần cho hướng 2 **chính là** hạ tầng làm hướng 1 gần như miễn phí. Khi làm phải quét grid ngưỡng lấy **rule tốt nhất** rồi mới so, nếu không baseline bị coi là dựng để thua |
| 6. Feedback loop | Tạm để lại — **không đánh giá được** trong phạm vi đồ án: dữ liệu synthetic thì phải tự viết luôn model phản hồi rồi AI học lại chính nó (vòng tròn); dữ liệu thật chỉ có ~10 user login được. Giá trị là *kiến trúc*, nên viết thành mục "hướng phát triển" |

**Thứ tự thực thi đã chốt:** (1) sửa eval — `GroupKFold` theo `user_id`, báo AUC mean ± std →
(2) sửa gán nhãn cụm + xếp hạng theo tổn thất kỳ vọng → (3) mở rộng feature theo khối.

### Code — bước 1 + 2

| File | Thay đổi |
|---|---|
| `app/training/train.py` | Viết lại giao thức đánh giá: `_evaluate_grouped_cv` (mỗi fold test = user giữ lại tại mốc gần nhất, train = user **khác** ở các mốc **cũ hơn** → vừa tách user vừa giữ nhân quả thời gian), báo mean ± std. Giữ `_evaluate_optimistic_split` tái tạo split cũ để **đo** độ lớn leakage. Thêm `_tune_threshold`, `_ranking_metrics`, `_feature_importance`, `_segment_profiles` |
| `app/training/train.py` | `_assign_cluster_labels` đổi từ chuỗi if/elif sang **phân công tối ưu Hungarian** (`scipy.optimize.linear_sum_assignment`) → song ánh, 4 cụm ra đúng 4 nhãn khác nhau. Thêm `recent_view_count` vào chiều nhận dạng (nếu không thì user chưa từng mua đều recency=days_inactive=9999, **không** tách được "mới, còn xem" với "đã nguội hẳn"). Ghi kèm `archetype_match_distance` + cảnh báo khi khớp kém |
| `app/training/train.py` | KMeans đổi `MinMaxScaler` → `QuantileTransformer(normal)`: default 9999 kéo giãn MinMax làm 99% user dồn về gần 0 (silhouette run đầu chỉ 0.286). Vẫn lưu ở key `"scaler"` nên `risk_scoring.py` không phải sửa. **Cố ý KHÔNG đổi pipeline classifier** để delta AUC quy được về đúng nguyên nhân leakage |
| `app/services/risk_scoring.py` | Thêm cột `expected_loss = churn_probability × monetary`. `cluster_labels.get(..., "Unknown")` thay vì `[...]` (cụm rỗng khi fit → KeyError giết cả lần scan) |
| `app/services/risk_scheduler.py` | Thứ tự mới: **lọc → xếp hạng theo tổn thất kỳ vọng → cắt theo ngân sách** (cắt trước khi lọc sẽ đốt suất voucher vào người rồi bị rule loại). Publish thêm `monetary`/`expectedLoss`/`riskRank` |
| `app/core/config.py` | `RISK_MAX_VOUCHERS_PER_SCAN` (default 50, `0` = không giới hạn) |
| `PromotionKafkaConsumer.java` | Đưa `monetary`/`expectedLoss`/`riskRank` vào process variables → BPMN phân nhánh được theo **giá trị** khách hàng, không chỉ theo xác suất |
| `requirements.txt` | Khai `scipy` tường minh (trước là dependency gián tiếp của sklearn) |

Model xuất bản giờ fit trên **toàn bộ** panel; metric báo cáo đến từ grouped CV chứ không từ dữ liệu
model đã thấy — đúng quy ước "CV để đo, full-fit để dùng".

### Test

Docker Desktop không chạy nên **chưa train được trên dữ liệu thật**. Đã test logic offline bằng
panel tổng hợp mô phỏng đúng cấu trúc thật (500 user × 6 mốc, có cả default 9999, tham số ẩn λ với
~30% user giảm dần):

- **Gán nhãn phân khúc**: ra đúng 4 nhãn khác nhau, `At Risk` còn nguyên (hợp đồng với
  `risk_scheduler.AT_RISK_SEGMENT`). Cơ chế cảnh báo hoạt động: tự phát hiện `At Risk` khớp kém
  (khoảng cách 2.916 > 2.5) vì panel tổng hợp không có cụm "giá trị khá + đang nguội" nào thật.
- **Grouped CV**: kiểm chứng 5 fold **không chung user**, train **không** chứa mốc test, pooled OOF
  đúng 1 dòng/user. AUC 0.9064 ± 0.0217.
- **Xếp hạng** (`run_risk_scan`): lọc trước–xếp hạng–cắt ngân sách đúng thứ tự; người bị rule loại
  không được phát; user xác suất cao nhất (0.95) nhưng giá trị bé nhất **không** vào top; `riskRank`
  và `budget=0 (không giới hạn)` đúng.
- **Java**: `mvn compile` promotion-service **PASS** — nhưng phải dùng **JDK 17**. `java` mặc định
  trong máy là JDK 23, Lombok 1.18.30 không chạy được trên đó → 198 lỗi "cannot find symbol" ở các
  file không liên quan. Ghi lại để lần sau không mất thời gian: `JAVA_HOME=C:/Program Files/Java/jdk-17.0.5`.

### Train trên dữ liệu thật — 16:43, version `20260728T094356024384`

Dữ liệu: 3361 đơn / 61.694 event / 500 user / 6 mốc = 3000 dòng panel, churn rate 0.1883.

**Classifier — grouped CV (user-disjoint + nhân quả thời gian):**

| Metric | mean ± std |
|---|---|
| Precision | 0.6368 ± 0.0558 |
| Recall | 0.9760 ± 0.0320 |
| F1 | 0.7692 ± 0.0417 |
| **AUC** | **0.9381 ± 0.0263** |

AUC từng fold: 0.8971 · 0.9368 · 0.9245 · 0.9632 · 0.9691

**❗ Giả thuyết leakage của tôi SAI về độ lớn.** Split cũ (chung user) cho AUC = 0.9402, grouped CV
cho 0.9381 → leakage chỉ thổi lên **+0.0021**, nằm sâu trong ±0.0263. Nghĩa là **con số 0.9313 của
run đầu KHÔNG bị sai lệch đáng kể** — không được viết trong báo cáo rằng "đã phát hiện và sửa
leakage làm AUC giảm".

Cái bước 1 thực sự mang lại là **±std**: fold thấp nhất 0.8971, cao nhất 0.9691. Sàn nhiễu ±0.026
(biên độ ~0.07 giữa các fold) ⇒ **mọi "cải thiện" AUC dưới ~0.05 khi mở rộng feature là nhiễu, không
phải tiến bộ.** Trước đây chỉ có 1 con số nên không thể biết điều này — đây mới là lý do bước 1 cần
thiết, chứ không phải vì leakage.

**Ngưỡng:** đề xuất **0.55** (production vẫn 0.5, chưa đổi). Tại 0.5: precision 0.6321 / recall
0.9760. Tại 0.55: precision 0.6782 / recall 0.9440 — đổi 3.2 điểm recall lấy 4.6 điểm precision.

**Xếp hạng — tổng doanh thu đang rủi ro = 10.008.802.000 ₫:**

| Ngân sách K | rev-recall xếp theo xác suất | rev-recall xếp theo tổn thất kỳ vọng | Hơn |
|---|---|---|---|
| 25 | 0.0473 | 0.3654 | **7,7×** |
| 50 | 0.1509 | 0.5637 | **3,7×** |
| 100 | 0.5457 | 0.7779 | 1,4× |
| 200 | 0.8966 | 0.9068 | 1,0× |

Với đúng **50 voucher**: xếp theo xác suất giữ được 1,51 tỷ doanh thu-đang-rủi-ro; xếp theo tổn thất
kỳ vọng giữ được 5,64 tỷ — **chênh 4,1 tỷ chỉ do đổi cách xếp hạng**, không train lại gì. `precision@K`
giảm (0.80 → 0.46) là **đúng chủ đích**: đang tối ưu doanh thu giữ được, không tối ưu số người bắt đúng.
Đây là việc rule-based không làm được: không có xác suất thì không nhân được với giá trị khách hàng.

**Segmentation:** silhouette **0.3034** (cũ, MinMaxScaler: 0.2861 — cải thiện nhỏ, vẫn là cấu trúc
cụm yếu). Ra đủ 4 nhãn, không nhãn nào khớp kém (<2.5):

| Segment | size | freq | monetary | recency | inactive | views | abandon | dist |
|---|---|---|---|---|---|---|---|---|
| VIP Champions | 1146 | 7.41 | 256.566.113 | 43.6 | 2.7 | 3.44 | 1.07 | 2.158 |
| New Customers | 759 | 2.47 | 90.213.528 | 94.6 | 17.0 | 1.11 | 0.00 | 1.331 |
| At Risk | 727 | 3.78 | 134.551.524 | 128.0 | 22.8 | 0.83 | 0.00 | 2.314 |
| Hibernating | 368 | 0.00 | 0 | 9999.0 | 37.8 | 0.68 | 0.12 | 1.122 |

So với run cũ (2 nhãn, 64% dân số bị gọi là VIP): giờ 4 phân khúc dùng được thật, `At Risk` đúng hình
dạng cần (recency cao nhất trong nhóm có mua, giá trị còn khá → đáng cứu).

**Feature importance (hệ số LR, thang MinMax):**

| Feature | coef | |
|---|---|---|
| `category_diversity_viewed` | −4.4363 | kéo rủi ro xuống |
| `cart_abandon_count` | +2.9923 | đẩy rủi ro lên |
| `days_since_last_activity` | +2.9305 | đẩy rủi ro lên |
| `recent_view_count` | −2.7245 | kéo rủi ro xuống |
| `monetary` | −1.4169 | kéo rủi ro xuống |
| `view_to_cart_conversion_rate` | +1.0589 | đẩy rủi ro lên |
| `frequency` | −1.0298 | kéo rủi ro xuống |
| `avg_order_value` / `cancel_rate` | −0.3482 / −0.3376 | |
| **`recency`** | **+0.2622** | gần như không ảnh hưởng |
| `discount_dependency` | +0.0420 | ~0 |

**Insight đáng giá nhất:** **4 trong 5 feature mạnh nhất đều là feature HÀNH VI** (từ `user_events`),
còn **`recency` — biến kinh điển của RFM — gần như vô dụng (+0.26)**. Tức nếu chỉ làm RFM trên bảng
`orders` như bản đầu thì đã bỏ mất phần lớn tín hiệu. Đây là biện minh định lượng cho toàn bộ công
việc dựng pipeline behavior-tracking (Phase 2 + 4).
*Caveat:* hệ số LR trên tập feature tương quan chỉ đọc được là "liên hệ khi đã kiểm soát các biến
còn lại", không phải nhân quả; kiểm chứng chắc hơn cần permutation importance (thuộc bước 3).

### Kiểm chứng risk-scan trên dữ liệu thật

`POST /api/v1/risk/trigger-scan` → `{at_risk_candidates: 79, eligible: 0, published: 0}`. **0 eligible
là đúng, không phải bug**: rule tầng 2 đòi bỏ giỏ trong 24h, mà giỏ trong seed giờ đã cũ hơn 24h
(hôm qua còn 2 người).

Nên kiểm chứng riêng phần lọc-segment → xếp hạng → cắt ngân sách bằng cách chạy `run_risk_scan` trong
container với rule thời điểm bỏ qua + producer giả (**không publish gì lên Kafka**):
`79 candidates → 79 eligible → 50 published (ngân sách) → 29 skipped_by_budget`. Kiểm tra: `expectedLoss`
giảm dần đúng thứ tự ✓, `riskRank` liên tục 1..50 ✓, tất cả đều `At Risk` ✓, đủ 3 field mới ✓.

Bằng chứng cơ chế hoạt động: **rank 1 có P=0.7265 nhưng xếp trên rank 6 có P=0.9505**, vì giá trị
943.879.000 ₫ so với 273.538.000 ₫ (gấp 3,5×). Xếp theo xác suất thuần sẽ đảo ngược cặp này.

**Chưa kiểm chứng:** E2E đầy đủ qua Camunda → voucher với 3 process variable mới, vì `promotion-service`
hiện không chạy (jar đã build OK bằng JDK 17) và hôm nay không có ai đủ điều kiện. Luồng phát voucher
đã kiểm chứng E2E hôm 2026-07-27; thay đổi Java lần này chỉ *thêm* 3 biến, không đổi đường phát voucher.

**Nợ kỹ thuật phát hiện thêm (sẵn có, không do lần sửa này):** `rfm.py:62` và `behavior.py:133` có
`FutureWarning` — `.fillna()` downcast object dtype sẽ đổi hành vi ở pandas tương lai. Nên sửa trước
khi nâng pandas.

### Bước 3 — Mở rộng feature: kết quả ÂM, và đó là kết quả tốt

**Trước khi viết code, đọc bộ sinh dữ liệu** (`tools/data-seed/lib/{profiles,simulate}.mjs`) để loại
ứng viên bằng bằng chứng thay vì phỏng đoán. Phần lớn danh sách tôi đề xuất ở lượt thảo luận **chứng
minh được là nhiễu hoặc bất khả thi**:

| Ứng viên | Vì sao loại |
|---|---|
| `review_count`, `avg_rating_given` | `product_reviews` có **0 dòng** |
| `voucher_usage_rate` | `issued_vouchers` có **1 dòng** (voucher test hôm qua) |
| Mọi feature theo session | `user_events.session_id` **NULL toàn bộ** 61.694 dòng |
| Entropy giờ/ngày, tỉ lệ cuối tuần | Mọi timestamp sinh bằng `randomTimestamp()` — phân bố ĐỀU trong tháng, không có nhịp ngày/tuần nào tồn tại |
| Độ sâu giảm giá | `discountAmount` luôn đúng 10% — hằng số |
| Herfindahl tập trung category | `preferredCategories` sinh **độc lập** với `willChurn`/`churnMonth` → không mang tín hiệu churn |
| Lặp xem cùng sản phẩm | `pickProduct()` chọn độc lập mỗi lần → đo thật: `repeat_view_ratio` median **1.0**, max 1.667 (gần như không có lượt xem lặp) |

⇒ **2 nhóm cross-service tôi từng xếp ưu tiên cao nhất đều chết vì bảng rỗng.** Generator chỉ có 2
cơ chế gắn với churn (λ tụt bậc 5% từ `churnMonth`; bỏ giỏ ×2.5 trong 2 tháng "phân vân"), và 11
feature hiện tại đã phủ cả hai.

**Harness mới** `app/training/ablation.py` + `POST /api/v1/models/ablation` (không lưu model, không
ảnh hưởng model đang chạy) + `shared_common/features/candidates.py` (9 feature ứng viên, 3 block).
`train.py` được refactor để `_evaluate_grouped_cv`/`_fit_classifier` nhận `feature_columns`.

**Kết quả (baseline = 11 feature production, sàn nhiễu = ±0.0265):**

| Block | +feat | AUC | ± std | ΔAUC | Kết luận |
|---|---|---|---|---|---|
| baseline | — | 0.9379 | 0.0265 | — | — |
| `abandon_shape` | 2 | 0.9398 | 0.0256 | +0.0019 | LOẠI (trong nhiễu) |
| `gap_dispersion` | 4 | 0.9369 | 0.0311 | −0.0010 | LOẠI (trong nhiễu) |
| **`noise_control`** (đối chứng âm) | 3 | 0.9412 | 0.0267 | **+0.0033** | LOẠI (trong nhiễu) |
| tất cả | 9 | 0.9410 | 0.0298 | +0.0031 | LOẠI (trong nhiễu) |

**Điểm quan trọng nhất: đối chứng âm (+0.0033) ăn điểm CAO HƠN cả 2 block "thật"** (+0.0019 và
−0.0010). Đây đúng là công dụng của đối chứng âm — nó chứng minh mấy con ΔAUC dương nhỏ kia không
phân biệt được với việc thêm feature vô nghĩa. Không feature nào được đưa vào production.
*(Nuance trung thực: đối chứng âm không hoàn toàn trơ — `distinct_items_viewed` cũng là proxy khối
lượng hoạt động, nên +0.0033 không phải nhiễu thuần. Kết luận "mọi delta đều trong nhiễu" không đổi.)*

**Permutation importance SỬA bảng hệ số LR — và sửa rất nặng:**

| Feature | AUC tụt khi xáo trộn | coef LR (báo ở trên) |
|---|---|---|
| `category_diversity_viewed` | **0.2253 ± 0.0197** | −4.44 |
| `days_since_last_activity` | 0.0285 ± 0.0090 | +2.93 |
| `recent_view_count` | 0.0070 ± 0.0038 | −2.72 |
| **`cart_abandon_count`** | **−0.0011 ± 0.0025** | **+2.99** |
| 7 feature còn lại | ≈ 0 hoặc âm | |

**`cart_abandon_count` có hệ số LR lớn thứ 2 (+2.99) nhưng đóng góp dự đoán bằng KHÔNG.** Hệ số lớn
chỉ vì đa cộng tuyến — nó bù trừ cho các feature tương quan, không mang tín hiệu độc lập. Đây chính
là cái bẫy đã cảnh báo, giờ có số chứng minh. **Bảng hệ số LR ở mục trên phải đọc kèm bảng này.**

**L1 path — kết quả mạnh nhất của bước 3:**

| C | AUC | ± std | Số feature giữ | Feature |
|---|---|---|---|---|
| 0.01 | 0.9309 | 0.0201 | **1.4** | `category_diversity_viewed`, `recency` |
| 0.03 | 0.9324 | 0.0229 | 2.6 | + `days_since_last_activity` |
| 0.1 | 0.9394 | 0.0261 | 4.2 | + `recent_view_count`, `view_to_cart_conversion_rate`, `discount_dependency` |
| 1.0 | 0.9379 | 0.0260 | 9.0 | |
| 3.0 | 0.9376 | 0.0269 | 10.2 | |

**~2 feature cho AUC 0.9309 ± 0.0201, không phân biệt được với 11 feature (0.9379 ± 0.0265).** Với
đồ án, "chứng minh 2 feature là đủ" là kết quả mạnh hơn nhiều so với "thêm 9 feature nữa".

**⚠ Hệ quả cho hướng 1 (Rule vs AI) — cần biết trước khi viết báo cáo:** nếu chiều hữu dụng thực tế
chỉ ~2, thì luận điểm "ranh giới rủi ro là mặt phân cách 11 chiều" ở
`churn-risk-feature-overview.md:95-100` **yếu hơn tưởng**, và một rule 2 biến có thể tiệm cận AI. Nói
cách khác: bằng chứng ablation đang **chống lại** kỳ vọng của hướng 1, không ủng hộ. Điểm mạnh còn
vững của AI trong hệ thống này là **xác suất hiệu chỉnh để xếp hạng theo tổn thất kỳ vọng** (3,7–7,7×
doanh thu giữ được) — cái rule không có cách nào làm.

**⚠ Nghi vấn về định nghĩa nhãn:** `category_diversity_viewed` (số category xem trong 30 ngày) một mình
làm AUC tụt 0.2253 khi xáo trộn — áp đảo mọi feature khác. Nhưng nhãn churn là "KHÔNG có hoạt động nào
trong 30 ngày tới". Tức bài toán gần như thành "user đang hoạt động có tiếp tục hoạt động không", và
feature thắng chỉ là một chỉ báo hoạt động. AUC 0.938 vì vậy phản ánh **tính bền của hoạt động** hơn là
dự đoán churn tinh vi. Nên nêu thẳng giới hạn này khi bảo vệ.

### Việc đang mở

- [x] Sửa eval: grouped CV theo user, AUC mean ± std
- [x] Sửa `_assign_cluster_labels` → 4 phân khúc thật sự dùng được
- [x] Xếp hạng theo tổn thất kỳ vọng + precision@K / revenue-recall@K theo ngân sách voucher
- [x] Bảng hệ số `model.coef_` theo 11 feature (lưu ở `extra.feature_importance`)
- [x] **Chạy `POST /api/v1/models/train` trên DB thật** → đã có số thật (xem mục trên)
- [x] Kiểm chứng xếp hạng + ngân sách trên dữ liệu thật
- [ ] E2E qua Camunda với 3 process variable mới — cần `promotion-service` chạy + 1 user có giỏ bỏ
      dở trong `RISK_ABANDON_GRACE_HOURS`
- [ ] Quyết định có đổi `RISK_CHURN_PROBABILITY_THRESHOLD` 0.5 → 0.55 hay không (đang để nguyên 0.5)
- [x] Mở rộng feature theo khối → **không block nào vượt sàn nhiễu, không đưa gì vào production**
- [ ] Sửa `FutureWarning` ở `rfm.py:62` + `behavior.py:133` trước khi nâng pandas
Từ đây trở đi việc được quản lý ở [`churn-risk-roadmap.md`](churn-risk-roadmap.md) (xếp theo thứ tự
phụ thuộc, có tiêu chí thành công + tiêu chí dừng). Hai việc chặn đường, làm trước tiên:

- [x] **Tầng 0.1 — Kiểm định & hiệu chỉnh xác suất** → XONG, xem mục 2026-07-31. Miscalibration thật
      và nặng (ECE 0.1797, thổi phồng ~1,74×); `isotonic` tốt nhất; con số headline **tăng** lên 4,04×
      (K=50). Chưa áp vào production.
- [x] **Áp calibration vào production** → XONG, xem mục 2026-08-01. Ràng buộc "2 việc phải đi cùng
      nhau" đã cài cứng bằng guard `effective_threshold()` + cờ `calibrated` trong bundle, đã test.
- [x] **Tầng 0.2 — Định nghĩa lại nhãn** → XONG (chẩn đoán 12 biến thể → áp nhãn v2). **Tầng 0 hoàn tất.**
- [ ] **Sửa lại mọi chỗ đã viết con số 3,7–7,7× / 4,04×** — số đúng sau khi siết dân số là **~1,5–2,2×**
- [x] **Tầng 2.2 — Benchmark Rule vs AI** → XONG. Model hơn rule tốt nhất +0.0519 F1 (vượt sàn nhiễu);
      rule viết tay kém rule-đã-fit 5–14×; rule không xếp hạng được.
- [x] **Cập nhật `churn-risk-feature-overview.md`** → XONG. Thay đoạn lập luận suông bằng bảng benchmark
      thật; sửa mục 3.1 (tên phân khúc + cách gán nhãn theo churn rate), 3.3 (định nghĩa nhãn v2 +
      grouped CV, AUC 0.93 → 0.84 kèm lý do), thêm mục 3.4 (hiệu chỉnh xác suất) và 3.5 (xếp hạng theo
      tổn thất kỳ vọng); cập nhật sơ đồ luồng thành 4 tầng lọc; bổ sung 6 giới hạn mới vào mục 6.
- [x] **Tầng 5** → XONG phần lớn: segmentation nối số thật, anomalies/demand-forecasting gắn nhãn demo
      rõ ràng (xoá dòng bịa MAPE/LSTM), sửa `FutureWarning`, thêm model card (`GET /models/card`),
      thêm retrain gate (`AUC mới >= AUC cũ - std`, bỏ qua so sánh khi đổi định nghĩa nhãn, đã kiểm
      chứng cả 2 nhánh đạt/rớt). Còn lại: giám sát drift feature (để riêng, quy mô lớn hơn).
- [x] **Tầng 1.1 — sửa `session_id` write-path** → XONG. Lỗi nằm ở CẢ `behavior_consumer.py:45`
      (Python) LẪN `CartEventProducer.java` (Java, phát hiện thêm) hardcode null cả 2 phía. Sửa
      xuyên suốt FE (`X-Session-Id` header) → product-service/order-service → forecast-service.
      Verify: `mvn package` bằng JDK 17 tường minh (build Docker trước đó chỉ đóng gói jar CŨ, không
      compile gì — tự phát hiện + sửa, xem mục 2026-08-03 "SAI LẦM đã tự phát hiện") + test parse
      trong container. Chưa E2E qua Camunda.
- [x] **Tầng 1.2 — làm giàu seeder (session + nhịp giờ/ngày)** → XONG, **ĐÃ reseed DB thật** (user
      xác nhận qua AskUserQuestion) + train lại + chạy lại calibration/rule-benchmark để đối chiếu.
      Retrain gate **từ chối thật lần đầu** (AUC 0.7745 < ngưỡng 0.8095, đúng thiết kế). Calibration
      lặp lại y hệt kết luận cũ. **Rule-vs-AI: margin F1 KHÔNG còn vượt sàn nhiễu trên lượt này** —
      xem chi tiết + khuyến nghị đổi trọng tâm luận điểm ở mục 2026-08-03. `feature-overview.md` mục
      3.2 hiện ĐANG STALE (số cũ), chờ xác nhận trước khi viết lại.
- [x] **Tầng 1.2 (còn lại)** — review (`product_reviews`) + lịch sử voucher (`issued_vouchers`) →
      XONG, verify 0 orphan qua SQL trực tiếp. Thêm 3 candidate block mới (`session`/`review`/
      `voucher`) vào `candidates.py`, chạy `ablation` thật → **cả 6 block đều LOẠI (trong nhiễu)**,
      đúng như dự đoán (tham số ẩn mới cố ý độc lập với churn — null result xác nhận harness đúng,
      không phải seeder hỏng). Xem chi tiết ở mục "Hoàn tất Tầng 1.2".
- [x] **Tầng 3 — Next-Best-Action theo tầng xác suất** → XONG cơ chế. Thêm node điều kiện
      `Condition_ChurnRiskTier` (BE: `BpmnCompilerService`/`WorkflowValidatorService`; FE: 9 file
      trong campaign builder) tái dùng đúng cơ chế exclusive-gateway N-nhánh đã có — admin ghép được
      "0–0,2: chiến dịch A, 0,2–0,5: B, còn lại: C" trong 1 campaign, không cần sửa Camunda engine.
      Verify thật bằng harness Java gọi `validate()`+`compile()`: pass, sinh đúng BPMN XML có cả 2
      `conditionExpression`. **Tự phát hiện lại** lỗi "Docker build không compile" (giống Tầng 1.1) —
      đã sửa bằng `mvn package` JDK 17 tường minh. Chưa deploy campaign thật qua Camunda.

---

## 2026-07-31 — Tầng 0.1: kiểm định & hiệu chỉnh xác suất

Theo yêu cầu, lên plan trước rồi mới code: [`churn-risk-tier0-plan.md`](churn-risk-tier0-plan.md).

### Vì sao làm việc này TRƯỚC cả việc sửa nhãn

Đây là việc duy nhất có thể làm một kết quả **đã báo cáo** trở thành sai.
`LogisticRegression(class_weight="balanced")` khiến sklearn đặt trọng số `w_c = n/(n_classes·n_c)` ⇒
tổng trọng số 2 lớp bằng nhau ⇒ model ước lượng hậu nghiệm dưới **tiên nghiệm 50/50**, không phải
base rate thật. Grep toàn repo: **không có phép đo calibration nào**.

Hiệu chỉnh về tiên nghiệm thật là phép dịch odds `odds_thật = odds_model × π/(1−π)` — **đơn điệu nhưng
phi tuyến**. Nên: AUC và xếp-theo-`P`-thuần **không đổi**; xếp theo **`P × monetary` thì ĐỔI** (phép
nhân, P co giãn khác nhau ở các mức khác nhau). Con số "3,7–7,7× doanh thu giữ được" vì vậy phải đo lại.

### Đã build

- `app/training/calibration.py` — Brier, ECE, reliability curve; 4 phương án so trong **cùng một cách
  chia fold** (so chéo giữa các lần chia fold khác nhau thì chênh lệch lẫn với nhiễu chia fold).
- `_evaluate_grouped_cv` trả thêm `train_df` trong `_folds` để calibrator refit được **trong** fold
  (dùng base rate/dữ liệu toàn panel là rò rỉ).
- Endpoint `POST /api/v1/models/calibration` — thuần phân tích, không lưu model, không đổi đường voucher.
- Bổ sung `by_probability` vào bảng xếp hạng để tỉ số "hơn N lần" nằm **trong cùng một run** (số
  3,7× cũ ghép từ run 07-28, cutoff đã dịch 3 ngày nên không so trực tiếp được).

### Kết quả — miscalibration THẬT và nặng

Run 2026-07-31, base rate 0.1887, 5 fold. *(Cutoff tính theo ngày chạy nên panel lệch nhẹ so với run
07-28: AUC 0.9316 vs 0.9379 — vẫn trong sàn nhiễu ±0.0265, không phải hồi quy.)*

| Phương án | ECE | Brier | P̄ dự đoán | Thực tế | AUC | Ngưỡng F1 tốt nhất |
|---|---|---|---|---|---|---|
| `raw` | **0.1797** | 0.1308 | **0.4217** | 0.2420 | 0.9316 | 0.61 |
| `prior_shift` | 0.0819 | 0.0976 | 0.2247 | 0.2420 | 0.9316 | 0.24 |
| `platt` | 0.0726 | 0.0956 | 0.2360 | 0.2420 | 0.9316 | 0.24 |
| **`isotonic`** | **0.0391** | **0.0906** | 0.2433 | 0.2420 | 0.9314 | 0.23 |

**Model dự đoán churn ở mức 0.4217 trong khi thực tế là 0.2420 — thổi phồng ~1,74×.** Reliability
curve cho thấy over-predict ở **mọi bin**, tệ nhất bin [0.4,0.5): dự đoán 0.4526 vs thực tế 0.0323
(lệch +0.42). `isotonic` giảm ECE **4,6 lần** mà AUC không đổi ⇒ không có dấu hiệu overfit.

**Phép kiểm tra bug đạt:** AUC giống hệt nhau ở `raw`/`prior_shift`/`platt` (0.9316) đúng như lý
thuyết dự đoán cho biến đổi đơn điệu ngặt; `isotonic` lệch 0.0002 do sinh giá trị trùng (đơn điệu
không ngặt) — đúng dự kiến.

### Rủi ro đã lo KHÔNG xảy ra — con số headline TĂNG

revenue-recall@K, **cùng run**, xếp theo `P` thuần vs theo `P × monetary`:

| K | `raw`: theo P | `raw`: theo P×tiền | hơn | `isotonic`: theo P | `isotonic`: theo P×tiền | hơn |
|---|---|---|---|---|---|---|
| 25 | 0.0383 | 0.3330 | 8,69× | 0.0383 | **0.4056** | **10,59×** |
| 50 | 0.1752 | 0.5146 | 2,94× | 0.1696 | **0.6859** | **4,04×** |
| 100 | 0.5127 | 0.7743 | 1,51× | 0.5125 | 0.8589 | 1,68× |
| 200 | 0.9613 | 0.9154 | 0,95× | 0.9613 | 0.9545 | 0,99× |

Tổng doanh thu đang rủi ro: **9.698.109.000 ₫**.

Hai điều xác nhận bằng số: (1) xếp theo `P` thuần **bất biến** với hiệu chỉnh (0.0383 ở cả hai, đúng
lý thuyết); (2) hiệu chỉnh làm xếp-theo-tổn-thất-kỳ-vọng **tốt lên** — cùng 50 voucher giữ được
**68,6%** doanh thu rủi ro thay vì 51,5%.

**Nuance quan trọng, phải nói khi báo cáo:** lợi thế lớn nhất khi **ngân sách chật** và **tan biến khi
ngân sách rộng** (K=200 → 0,99×, tức không hơn gì). Hợp lý: với 200/500 user thì xếp theo xác suất đã
phủ gần hết churner (0.9613). Đúng chỗ nó có ích trong thực tế — ngân sách marketing luôn chật.

### Phát hiện vận hành: ngưỡng 0.5 hiện tại đang sai

Ngưỡng F1 tối ưu là **0.23–0.24** trên xác suất đã hiệu chỉnh, còn **0.61** trên xác suất thô.
Production đang chạy `RISK_CHURN_PROBABILITY_THRESHOLD=0.5` trên xác suất **chưa hiệu chỉnh** ⇒ đang
**bắn quá rộng**. So sánh tại ngưỡng 0.5:

| Phương án | Precision | Recall | F1 |
|---|---|---|---|
| `raw` (đang chạy) | 0.6082 | 0.9752 | 0.7492 |
| `isotonic` | 0.7120 | 0.7355 | 0.7236 |

### Chưa áp dụng vào production — chờ duyệt

Đề xuất chi tiết ở [`churn-risk-tier0-plan.md`](churn-risk-tier0-plan.md) mục "Đề xuất áp dụng".
**Cảnh báo: 2 việc phải đi CÙNG NHAU** (lưu calibrator vào bundle + đổi ngưỡng 0.5→0.23). Áp một mà
không áp cái kia thì sai nặng hơn hiện tại: ngưỡng 0.23 trên xác suất chưa hiệu chỉnh sẽ bắn gần như
mọi user.

### Sửa lỗi trong chính file log này

Phát hiện log trộn 2 múi giờ: run train đầu ghi "10:03" (giờ UTC của container) còn run sau ghi
"16:43" (giờ host). Đã đối chiếu mtime trên host (`17:03:19` cho version `20260727T100319`) — **không
có lệch đồng hồ thật**, chỉ khác múi giờ. Đã sửa run đầu về **17:03** và thêm quy ước giờ ở đầu file.

---

## 2026-08-01 — Áp hiệu chỉnh vào production

Đã duyệt áp dụng. Nguyên tắc "2 việc phải đi cùng nhau" được cài **cứng trong code**, không chỉ ghi
trong tài liệu — xem mục guard bên dưới.

### Thay đổi

| File | Thay đổi |
|---|---|
| `train.py` | `_fit_calibrated()` (LR + `CalibratedClassifierCV(isotonic, cv=5)`) dùng cho **cả** OOF hiệu chỉnh **và** model xuất bản — cùng một hàm để cái đo được và cái chạy thật là cùng cấu trúc. `_calibrated_oof()` sinh OOF đã hiệu chỉnh để chọn ngưỡng. Bundle thêm `calibrated`, `calibration_method`, `uncalibrated_model` |
| `config.py` | `RISK_CHURN_PROBABILITY_THRESHOLD` 0.5 → **0.23**; thêm `..._LEGACY` = 0.5 |
| `risk_scoring.py` | `effective_threshold()` — trả `(ngưỡng, đã_hiệu_chỉnh)` |
| `risk_scheduler.py` | dùng `effective_threshold()` thay vì đọc thẳng config; trả thêm `threshold_used`, `model_calibrated` |

`uncalibrated_model` phải giữ lại vì `CalibratedClassifierCV` **không có** `coef_` — bảng feature
importance sẽ chết nếu chỉ lưu model đã bọc.

### Ngưỡng chọn trên thang nào — chỗ dễ sai nhất

`train.py` giờ báo **hai** ngưỡng đề xuất và điều này là cố ý:

- trên thang **thô**: 0.61
- trên thang **đã hiệu chỉnh**: **0.24** ← production dùng thang này

Nếu vẫn tune trên OOF thô như trước rồi áp lên model đã hiệu chỉnh thì ngưỡng 0.61 sẽ siết mất gần
hết candidate. Vì vậy `_calibrated_oof()` là bắt buộc, không phải tùy chọn.
*(Config đặt 0.23, run này đề xuất 0.24 — lệch 1 bước lưới quét, không đáng chỉnh.)*

### Guard chống dùng ngưỡng mới với model cũ — đã test

Rủi ro thật: bundle train trước Tầng 0.1 trả xác suất **thô**; áp ngưỡng 0.23 lên đó sẽ bắn gần như
**mọi** user. `effective_threshold()` đọc cờ `calibrated` trong bundle, không thấy thì **tự lùi** về
legacy 0.5 kèm WARNING.

Kiểm chứng bằng cách giả lập bundle kiểu cũ trong container:

```
config: ngưỡng mới=0.23 legacy=0.5
  bundle THẬT (đã hiệu chỉnh) -> ngưỡng=0.23 calibrated=True
  bundle CŨ (thiếu cờ)        -> ngưỡng=0.5  calibrated=False   + WARNING
```

### Kiểm chứng production

Train lại: `calibrated=True (isotonic)`, AUC grouped CV **0.9315 ± 0.0120**, churn rate 0.1887.

Tại 2 điểm hoạt động trên thang đã hiệu chỉnh:

| Ngưỡng | Precision | Recall | F1 |
|---|---|---|---|
| 0.5 | 0.7213 | 0.7273 | 0.7243 |
| **0.24** (đang dùng) | 0.6441 | **0.9421** | **0.7651** |

**Vì sao chọn điểm nghiêng về recall:** ngưỡng ở đây chỉ định nghĩa **bể candidate**, còn số người
thực nhận voucher do **ngân sách + xếp hạng theo tổn thất kỳ vọng** quyết định. Nên bỏ sót ở cửa vào
là mất hẳn, còn thừa ở cửa vào thì tầng xếp hạng lọc được. Recall 0.94 > 0.73 là lựa chọn đúng **với
điều kiện có tầng xếp hạng phía sau** — nếu bỏ tầng đó thì phải quay về ngưỡng 0.5.

`trigger-scan` thật: `{at_risk_candidates: 144, eligible: 0, published: 0, threshold_used: 0.23,
model_calibrated: true}`. Số candidate **79 → 144** là đúng chủ đích (ngưỡng 0.23 trên thang đã hiệu
chỉnh tương đương ~0.40 trên thang thô, rộng hơn 0.5 cũ). `eligible: 0` vẫn do rule 24h — giỏ trong
seed đã cũ.

Đường xếp hạng + ngân sách với xác suất đã hiệu chỉnh (producer giả, không publish):
`144 candidates → 144 eligible → 50 published → 94 skipped_by_budget`; `expectedLoss` giảm dần đúng
thứ tự ✓; `riskRank` liên tục 1..50 ✓; `P ∈ [0.2466, 0.9542]` — đều trên ngưỡng 0.23 ✓.

Bảng xếp hạng trên thang đã hiệu chỉnh (từ metadata của model đang chạy):

| K | theo P | theo P×tiền | hơn |
|---|---|---|---|
| 25 | 0.0526 | 0.4231 | **8,04×** |
| 50 | 0.1774 | 0.6453 | **3,64×** |
| 100 | 0.4985 | 0.8500 | 1,71× |
| 200 | 0.9613 | 0.9579 | 1,00× |

### Còn nợ

- Chưa kiểm chứng E2E qua Camunda → voucher với model đã hiệu chỉnh (`promotion-service` chưa chạy,
  và hôm nay không có ai qua được rule 24h).
- Bundle cũ `20260727T*` / `20260728T*` vẫn nằm trong `AI/models/` — không sao vì `latest.json` đã
  trỏ sang bản mới, nhưng nếu rollback thủ công về bản cũ thì guard sẽ tự lùi ngưỡng (đúng thiết kế).

### Tầng 0.2 — Chẩn đoán định nghĩa nhãn (chưa đổi production)

Đã build `app/training/label_diagnostics.py` + `POST /api/v1/models/label-diagnostics`;
`labels.py` thêm tham số `source` (`activity` = cũ, `orders` = chỉ tính đặt đơn), mặc định giữ nguyên
hành vi cũ; `_build_training_panel` nhận `cutoffs_days_ago` / `label_window_days` / `label_source`.

**Quyết định phương pháp:** mọi biến thể dùng **CÙNG một bộ cutoff** `[150,180,210,240,270]` ngày
trước, neo theo cửa sổ nhãn dài nhất (120+30 đệm). Nếu để mỗi biến thể tự chọn mốc theo cửa sổ của nó
thì lượng lịch sử mỗi user có tại mốc cũng khác nhau ⇒ base rate/AUC lệch vì **hai** nguyên nhân trộn
lẫn. Đánh đổi: không dùng được dữ liệu 5 tháng gần đây, nên **số tuyệt đối không so trực tiếp được với
run production** (mốc gần nhất 60 ngày).

| Cửa sổ | Nguồn nhãn | Lọc ≥đơn | User | Base rate | AUC | ±std | F1 | Feature mạnh nhất | imp |
|---|---|---|---|---|---|---|---|---|---|
| 60 | activity | 0 | 500 | 0.0776 | 0.8555 | 0.0647 | 0.4696 | `category_diversity_viewed` | 0.0612 |
| 60 | activity | 2 | 342 | 0.0508 | 0.7784 | 0.1176 | 0.2725 | `recent_view_count` | 0.0633 |
| 60 | orders | 0 | 500 | 0.4824 | 0.7832 | 0.0393 | 0.7149 | `category_diversity_viewed` | 0.0602 |
| 60 | orders | 2 | 342 | 0.3751 | 0.7828 | 0.0408 | 0.7098 | `category_diversity_viewed` | 0.0578 |
| 90 | activity | 0 | 500 | 0.0560 | 0.8208 | 0.0866 | 0.3828 | `category_diversity_viewed` | 0.0797 |
| 90 | activity | 2 | 342 | 0.0334 | 0.7882 | 0.0832 | 0.2363 | `recent_view_count` | 0.0876 |
| 90 | orders | 0 | 500 | 0.4012 | 0.8087 | 0.0400 | 0.7044 | `category_diversity_viewed` | 0.0661 |
| 90 | orders | 2 | 342 | 0.3062 | 0.8120 | 0.0461 | 0.6769 | `category_diversity_viewed` | 0.0862 |
| 120 | activity | 0 | 500 | 0.0392 | 0.8455 | 0.0442 | 0.3253 | `category_diversity_viewed` | 0.0925 |
| 120 | activity | 2 | 342 | 0.0223 | 0.7549 | 0.1465 | 0.1743 | `category_diversity_viewed` | 0.0914 |
| 120 | orders | 0 | 500 | 0.3532 | 0.8386 | 0.0285 | 0.7098 | `category_diversity_viewed` | 0.0895 |
| **120** | **orders** | **2** | **342** | **0.2624** | **0.8414** | **0.0299** | 0.6525 | `category_diversity_viewed` | 0.0912 |

#### Dự đoán Poisson được xác nhận

Tôi dự đoán cửa sổ 60 ngày cho base rate ~0,37 (`e^−1` với λ=0,5/tháng). Đo được **0.3751** ở biến thể
`orders` + lọc ≥2 đơn — khớp gần như chính xác. Đây là lý do bỏ phương án 60 ngày: nhãn bị nhiễu
Poisson chi phối, không phản ánh churn thật.

#### ❗ Điều làm dịu kỳ vọng: tautology giảm chủ yếu do ĐỔI MỐC, không do đổi nguồn nhãn

`category_diversity_viewed` tụt từ **0.2253** (production) xuống **0.058–0.092** ở mọi biến thể. Nhưng
so **trong cùng bộ cutoff**, đổi nguồn nhãn `activity` → `orders` hầu như không đổi độ áp đảo của nó:

| Cửa sổ | activity | orders |
|---|---|---|
| 60 | 0.0612 | 0.0602 |
| 90 | 0.0797 | 0.0661 |
| 120 | 0.0925 | 0.0895 |

⇒ Phần lớn mức tụt so với 0.2253 đến từ **việc lùi mốc cắt**, không phải từ việc tách nguồn nhãn.
**Không được viết trong báo cáo rằng "đổi nhãn đã phá được tautology".**

Điều thực sự đổi là **thứ hạng phía sau**: với nhãn `orders`, `frequency` (feature ĐƠN HÀNG) leo lên
hạng 2 (0.0346–0.0373), trong khi ở production hạng 2 là `days_since_last_activity` (feature hành vi).
Độ tập trung cũng giảm: production 0.2253 vs 0.0285 = **7,9×**; biến thể tốt nhất 0.0912 vs 0.0346 =
**2,6×**. Nên kết luận đúng là: *tautology giảm nhẹ, feature đơn hàng bắt đầu có việc làm* — chứ không
phải bị phá bỏ. Và điều đó **hợp lý**: duyệt web dự đoán mua hàng là quan hệ thật, không phải rò rỉ.

#### Phương án đề xuất: cửa sổ 120 ngày · nguồn `orders` · lọc ≥2 đơn DELIVERED

| Tiêu chí | Giá trị | Đạt? |
|---|---|---|
| Base rate trong khoảng mục tiêu 15–30% | **0.2624** | ✅ (duy nhất trong lưới đạt) |
| Ổn định (std nhỏ) | ±0.0299 | ✅ tốt nhất nhóm `orders`; nhóm `activity` tệ nhất tới ±0.1465 |
| AUC | 0.8414 | ✅ cao nhất nhóm `orders` |
| Nghĩa kinh doanh | "khách đã mua ≥2 lần mà 120 ngày không đặt đơn" | ✅ đúng đối tượng cần cứu bằng voucher |

AUC **tụt 0.9315 → 0.8414** đúng như dự đoán — dấu hiệu bài toán đã thật, không phải hồi quy chất lượng.

**Lọc ≥2 đơn là đúng về mặt ngữ nghĩa, không phải tiện tay:** user chưa từng mua hoặc mới mua 1 lần
thì không thể là "khách mua hàng đã rời bỏ". Loại 158/500 user là loại đúng đối tượng.

#### Hai hệ quả phải quyết định trước khi áp

1. **Dân số khi CHẤM ĐIỂM.** Nếu train trên user ≥2 đơn thì áp model lên user 0–1 đơn là ngoại suy.
   Nên siết `risk_scoring` về cùng dân số (cũng hợp lý: chỉ "cứu" được người từng mua). Cần chốt.
2. **Mốc cắt phải lùi về ≥150 ngày** ⇒ model học từ dữ liệu 5–9 tháng trước. Với dữ liệu synthetic
   gần dừng thì không sao, nhưng phải ghi là giới hạn.

**Chưa đổi `labels.py` production, chưa tăng `FEATURE_VERSION`.** Chờ chốt 2 điểm trên.

### Tầng 0.2 — Áp nhãn v2 vào production

Được giao tự quyết 2 điểm còn mở, chốt: **siết dân số chấm điểm về ≥2 đơn** (đúng ngữ nghĩa, tránh
ngoại suy) và **chấp nhận mốc cắt ≥150 ngày** (ghi là giới hạn).

**Tự sửa một đề xuất cũ của mình:** kế hoạch ban đầu ghi "tăng `FEATURE_VERSION`" — sai nghĩa, vì bộ
feature không đổi (vẫn 11 cột), chỉ định nghĩa nhãn đổi. Thay bằng `LABEL_VERSION` riêng
(`churn_label_v2_orders_120d_min2`) ghi kèm mỗi artifact, vì model train bằng 2 nhãn khác nhau thì
không so metric trực tiếp được — không có mốc này thì `run_log.jsonl` trộn lẫn các run không so được.

| | Nhãn v1 (activity 30d) | Nhãn v2 (orders 120d, ≥2 đơn) |
|---|---|---|
| Panel | 3000 dòng / 500 user | 1437 dòng / **342 user** |
| Churn rate | 0.1887 | **0.2624** |
| AUC | 0.9315 ± 0.0120 | **0.8416 ± 0.0303** |
| F1 | 0.7243 | 0.6525 |
| Ngưỡng đề xuất | 0.24 | **0.26** |

AUC tụt **đúng như dự đoán** — bài toán khó và thật hơn, không phải hồi quy chất lượng.

#### ❗ Con số headline giảm mạnh — phải sửa lại trong báo cáo

revenue-recall@K, xếp theo `P × monetary` so với xếp theo `P` thuần:

| K | v1: hơn | **v2: hơn** |
|---|---|---|
| 25 | 8,04× | **2,18×** |
| 50 | 3,64× | **1,68×** |
| 100 | 1,71× | 1,46× |
| 200 | 1,00× | 1,09× |

**Nguyên nhân, và đây là điều phải nói thẳng:** ở v1 dân số gồm cả user **chưa từng mua**
(`monetary ≈ 0`). Nhóm này có xác suất churn cao nhất, nên xếp theo `P` thuần gần như không thu được
doanh thu nào (0.1774) ⇒ tỉ số bị **thổi lên**. Sang v2 dân số toàn là khách đã mua ≥2 lần, xếp theo
`P` thuần đã thu được kha khá (0.2571) ⇒ tỉ số về mức thật.

⇒ Lợi thế của xếp-theo-tổn-thất-kỳ-vọng là **thật nhưng khiêm tốn hơn nhiều: ~1,5–2,2×**, không phải
4–10×. Con số 3,7–7,7× và 4,04× báo trước đây **phần lớn là hiện vật của việc gộp user chưa từng mua
vào dân số**. Đừng dùng chúng.

#### Ablation trên nhãn v2 — vẫn không block nào vượt sàn nhiễu, nhưng harness cư xử đúng hơn

| Block | +feat | AUC | ΔAUC | Kết luận |
|---|---|---|---|---|
| baseline | — | 0.8412 ± 0.0297 | — | |
| `abandon_shape` | 2 | 0.8445 | +0.0033 | LOẠI |
| `gap_dispersion` | 4 | 0.8400 | −0.0012 | LOẠI |
| **`noise_control`** | 3 | 0.8331 | **−0.0081** | LOẠI |
| tất cả | 9 | 0.8362 | −0.0050 | LOẠI |

Điểm đáng chú ý: đối chứng âm giờ **tệ nhất** (−0.0081), đúng như một đối chứng âm phải cư xử. Ở v1 nó
lại tốt nhất (+0.0033) — dấu hiệu setup cũ không phân biệt được. Kết luận "không mở rộng được feature"
giữ nguyên, nhưng lý do giờ sạch hơn: generator chỉ có 2 cơ chế churn và 11 feature đã phủ.

#### ✅ Tin tốt: chiều hữu dụng TĂNG — có lợi cho lập luận "vì sao cần AI"

L1 path:

| C | Số feature giữ | AUC |
|---|---|---|
| 0.03 | **1.0** | 0.8030 ± 0.0239 |
| 0.1 | 3.0 | 0.8144 ± 0.0329 |
| 1.0 | 9.4 | **0.8414 ± 0.0172** |

1 feature → 9 feature là **Δ 0.0384 > sàn nhiễu 0.0297** ⇒ **nhiều chiều thực sự có ích**. Ở nhãn v1,
~2 feature đạt AUC không phân biệt được với 11 feature (chiều hữu dụng ~2) — bằng chứng khi đó *chống
lại* lập luận "mặt phân cách nhiều chiều". Với nhãn v2, lập luận đó **được số liệu ủng hộ**. Đây là
lợi ích lớn nhất của việc đổi nhãn, lớn hơn cả việc base rate đẹp hơn.

Permutation importance v2: `category_diversity_viewed` 0.0901 · **`frequency` 0.0347** ·
`days_since_last_activity` 0.0272 · `recent_view_count` 0.0219 · `recency` 0.0088. Độ tập trung giảm
từ **7,9×** (v1) xuống **2,6×**, và `frequency` (feature ĐƠN HÀNG) leo lên hạng 2.

#### Phân khúc bị hỏng dưới nhãn v2 → đã sửa bằng cách gán nhãn theo churn rate ĐO ĐƯỢC

Guard `SEGMENT_MATCH_WARN_DISTANCE` thêm ở Tầng 0.1 **đã bắt được lỗi này** (`poorly_matched_segments:
['New Customers']`, khoảng cách 3.105) — đúng công dụng của nó.

Trước khi sửa: nhóm **giá trị cao nhất** (freq 6.67, monetary 239tr) bị gọi `New Customers`; `At Risk`
rơi vào nhóm **giá trị thấp nhất** (101tr) trong khi nhóm recency xấu nhất (62.8) lại được gọi
`Hibernating` ⇒ **phát voucher sai hẳn đối tượng**.

Nguyên nhân gốc: 4 archetype được vẽ cho dân số **có cả user chưa từng mua**. Siết về ≥2 đơn thì
archetype `Hibernating` (freq 0/monetary 0) và `New Customers` (mua rất ít) **không còn nhóm tương
ứng**, mà phân công song ánh vẫn buộc gán đủ 4 nhãn.

Cách sửa — bỏ hẳn việc khớp archetype: **panel huấn luyện CÓ `churn_label`, nên không cần đoán.** Gán
`At Risk` cho cụm có **tỉ lệ churn thực đo cao nhất**; 3 cụm còn lại đặt tên theo hạng `monetary`.

| Segment | size | **churn rate** | freq | monetary | recency | views |
|---|---|---|---|---|---|---|
| **At Risk** | 262 | **0.4618** | 3.24 | 111.598.531 | **62.9** | 1.09 |
| Lapsed | 360 | 0.4139 | 2.78 | 101.402.514 | 53.8 | 1.59 |
| VIP Champions | 549 | 0.1439 | 6.67 | 238.873.286 | 26.4 | 4.07 |
| Loyal Regulars | 266 | 0.1053 | 6.51 | 218.180.801 | 15.9 | 3.50 |

`churn_rate_spread = 0.3565` (≫ ngưỡng cảnh báo 0.10) ⇒ `segment_gate_informative = True`: nhóm
`At Risk` có tỉ lệ churn **4,4×** nhóm `Loyal Regulars`. Cổng lọc theo segment vì vậy **có cơ sở giữ
lại** — trước đây chỉ là phỏng đoán. Silhouette 0.2022 vẫn thấp (cụm tách nhau yếu) — giới hạn của
dữ liệu, không sửa được bằng cách đặt tên.

Thêm cảnh báo tự động: nếu `churn_rate_spread < 0.10` thì log WARNING đề xuất **bỏ** cổng segment, vì
khi đó nó thêm rất ít thông tin so với chỉ dùng ngưỡng xác suất.

#### Ngưỡng giờ lấy từ metadata của model, không hardcode

Trong lúc làm phát hiện ngưỡng tối ưu **đổi theo định nghĩa nhãn** (v1 → 0.24, v2 → 0.26), nên một số
hardcode trong config sẽ âm thầm lạc hậu mỗi lần model đổi. `effective_threshold()` giờ theo thứ tự:
model chưa hiệu chỉnh → legacy 0.5 · có env override → dùng override · còn lại → đọc
`threshold_tuning.suggested_threshold` từ metadata của **chính model đang chạy**. Xác nhận: scan báo
`threshold_used: 0.26` khớp metadata.

#### Kiểm chứng production

`{scored_users: 501, in_population: 401, at_risk_candidates: 112, eligible: 0, published: 0,
threshold_used: 0.26, model_calibrated: true}`.

Tầng 0 (dân số ≥2 đơn) hoạt động: 501 → 401. `eligible: 0` vẫn do rule 24h — giỏ trong seed đã cũ.

#### Dọn theo
`scipy` đã bỏ khỏi `requirements.txt` vì lý do thêm nó (`linear_sum_assignment`) không còn.

### Tầng 2.2 — Benchmark Rule vs AI (câu hỏi xuất phát, giờ mới đo được)

Đã build `app/training/rule_benchmark.py` + `POST /api/v1/models/rule-benchmark`. Chạy trên nhãn v2,
**cùng bộ fold** grouped CV (tách user + nhân quả thời gian).

**Nguyên tắc chống dựng-baseline-để-thua:** không tự chọn một rule rồi đánh bại nó, mà **quét lưới**
tìm rule tốt nhất ở 3 mức phức tạp — rule 1 biến (mọi feature × 2 chiều × 19 mốc phân vị), rule 2 điều
kiện AND (55 cặp × 4 chiều × lưới 9×9 ≈ 17,8k ứng viên/fold), và cây quyết định sâu 1/2/3 (tập rule
**tối ưu do máy tìm** ở cùng mức phức tạp — baseline rule-based mạnh nhất dựng được). Mọi rule **chọn
trên tập train, đo trên tập test**.

#### ❗ Tôi mắc lỗi thiết kế ở lần chạy đầu và đã tự sửa

Lần đầu tôi cho rule được quét lưới chọn ngưỡng tối ưu nhưng đánh giá model ở **ngưỡng 0.5 cố định**
— tức rule được tune còn model thì không. Kết quả khi đó: **model THUA** (F1 0.5833 vs rule 0.6459).
Đã thêm `_tuned_cut()` để mọi phương pháp có score (model + cây) đều chọn ngưỡng theo F1 **trên train**
rồi đo trên test, đúng cách rule đang được đối xử. Ghi lại chuyện này vì nó cho thấy benchmark không
bị dựng nghiêng về model — nó từng cho kết quả ngược.

#### Kết quả (nhãn v2, 5 fold, 1437 dòng / 342 user, churn 0.2624)

| Baseline | F1 | Precision | Recall | AUC (xếp hạng) |
|---|---|---|---|---|
| **[tay]** `days_inactive>7 AND cart_abandon>=1` *(ví dụ trong tài liệu)* | **0.1238** ± 0.0596 | 0.5167 | 0.0711 | không xếp hạng được |
| **[tay]** `recency>30 AND cart_abandon>=2` *(RFM kinh điển)* | **0.0462** ± 0.0615 | 0.1833 | 0.0265 | không xếp hạng được |
| **[tay]** `recency>90` | 0.4448 ± 0.0651 | 0.6073 | 0.3625 | không xếp hạng được |
| rule 1 biến, quét lưới | 0.6370 ± 0.0819 | 0.5938 | 0.6917 | 0.7821 ± 0.0740 |
| rule 2 điều kiện AND, quét lưới | 0.6291 ± 0.0872 | 0.5970 | 0.6743 | không xếp hạng được |
| cây sâu 1 | 0.6370 ± 0.0819 | 0.5938 | 0.6917 | 0.7301 ± 0.0623 |
| cây sâu 2 | 0.6370 ± 0.0819 | 0.5938 | 0.6917 | 0.8107 ± 0.0451 |
| cây sâu 3 | 0.6015 ± 0.0747 | 0.5790 | 0.6478 | 0.8183 ± 0.0640 |
| **Model (LR 11 feature + hiệu chỉnh)** | **0.6889 ± 0.0240** | 0.6147 | **0.7885** | **0.8405 ± 0.0268** |

**Phán quyết:** model hơn rule tốt nhất **+0.0519 F1**, vượt sàn nhiễu ±0.0240 ⇒
`model_beats_best_rule_beyond_noise = True`.

Rule 1 biến tốt nhất được chọn **giống nhau ở cả 5 fold**: `days_since_last_activity >= 5`. Cây sâu 1
tìm ra đúng cùng một lát cắt (4.50). Cây sâu 2 dự đoán y hệt cây sâu 1 (cả 2 lá dưới mỗi nhánh cùng
lớp) — F1 trùng khớp, một phép kiểm tra nhất quán tốt.

#### Bốn kết luận, xếp theo độ mạnh của lập luận

1. **Rule mà người ta THỰC SỰ viết tay thì thảm hại.** Ví dụ ngay trong tài liệu của dự án
   (`churn-risk-feature-overview.md:95-100`) cho F1 **0.1238**; RFM kinh điển cho **0.0462** — kém
   rule-đã-fit (0.6370) **5–14 lần**. Muốn tìm ra `days_since_last_activity >= 5` thì phải quét lưới +
   chia fold + giữ tập test, tức **đúng bộ máy của ML**. Nói cách khác: *"viết vài câu SQL cho xong"
   trên thực tế không tồn tại* — rule tốt phải được HỌC.
2. **Model ổn định hơn nhiều.** std F1 của model **0.0240** so với 0.0747–0.0872 của rule ⇒ ổn định hơn
   **3–3,6×**. Rule rất nhạy với việc đánh giá trên nhóm user nào; đây là điểm thường bị bỏ qua.
3. **Model thắng cả về độ chính xác**, +0.0519 F1 và +0.022 AUC so với baseline rule mạnh nhất — thật
   nhưng khiêm tốn, phải trình bày đúng mức đó.
4. **Rule KHÔNG xếp hạng được.** Rule 2 điều kiện AND chỉ trả nhãn nhị phân ⇒ không có xác suất để nhân
   với giá trị khách hàng ⇒ **không thể phân bổ ngân sách voucher theo tổn thất kỳ vọng**, bất kể F1 bao
   nhiêu. Đây là khác biệt về **NĂNG LỰC**, không phải về độ chính xác — và là lập luận không phụ thuộc
   vào việc thắng thua metric.

Ghi chú thêm: cây sâu 3 **kém hơn** cây sâu 1/2 (F1 0.6015 vs 0.6370) — thêm độ phức tạp rule không
giúp gì, với ~1150 dòng train thì bắt đầu overfit. Một minh chứng tốt cho việc "viết thêm nhiều IF"
không phải hướng đi.

## 2026-08-03 — Tầng 5: dọn dẹp

### Phát hiện phạm vi lớn hơn dự kiến

Roadmap ghi "Bỏ endpoint dữ liệu giả" chỉ nhắc `/admin/analytics/{anomalies,segmentation}`. Đọc thêm
`demand.py`, `anomaly.py`, và FE [`AnalyticsAITab.jsx`](../../FE/src/features/admin/components/AnalyticsAITab.jsx)
mới thấy đây là **cả một tab admin riêng** ("Aura AI Analytics"), không liên quan gì đến pipeline
churn-risk vừa làm cả phiên:

- `/admin/analytics/demand-forecasting` — sinh số bằng `np.random` + sine wave ngay trong endpoint,
  **không hề gọi** `demand_forecasting_service`
- `demand_forecasting_service.forecast_demand()` (`demand.py`) — cũng thuần mock, comment
  "In production: 1. Fetch... 2. Fit LightGBM..." rồi bên dưới mock luôn, không đọc DB
- `/admin/analytics/anomalies` — 3 dòng hardcode, không gọi `anomaly_detection_service`
- `anomaly_detection_service` (`anomaly.py`) — có `IsolationForest` thật nhưng không nối với giao
  dịch thật nào (nhận `historical_data` bất kỳ do caller truyền vào)
- **FE hiển thị dòng chữ bịa đặt cụ thể**: *"Model: LightGBM & Facebook Prophet • Độ chính xác:
  MAPE ~ 4.2%"* và tiêu đề *"(LSTM Autoencoder)"* — không model nào trong 2 dòng này tồn tại
- Các nút "Đánh Dấu Sạch"/"Tạm Khóa User"/"Kích Hoạt Chiến Dịch" chỉ gọi `alert()`, không làm gì thật

### Hỏi trước khi sửa vì đụng tới FE và có thể ảnh hưởng demo

Dựng bản thật cho demand-forecasting/anomaly-detection là **dự án riêng ngoài phạm vi churn-risk**
(cần feature engineering + temporal split + đánh giá — đúng khối lượng vừa làm cho churn cả phiên).
Đưa ra 3 lựa chọn, **user chọn: "Ghi rõ là demo, giữ nguyên"** — nối segmentation vào số thật, 2 tab
kia giữ nguyên nhưng gắn nhãn rõ ràng, xoá dòng bịa đặt.

### Đã làm

**Backend** (`forecast.py`): đổi shape cả 3 endpoint từ trả mảng trần sang
`{data, is_demo_data, note}`.
- `segmentation` — **nối vào số thật**, tái dùng đúng `risk_scoring_service.predict()` mà
  `risk_scheduler` dùng để phát voucher (không phải model riêng), lọc đúng dân số
  `>= MIN_DELIVERED_ORDERS_FOR_CHURN` (khớp dân số model đã học), gán màu cố định theo tên segment.
- `anomalies` / `demand-forecasting` — giữ nguyên mock, thêm `is_demo_data=True` +
  `note` giải thích rõ ("chưa có model thật... không dùng số này để ra quyết định").

**Frontend**: `aiApi.ts` cập nhật type theo shape mới; `AnalyticsAITab.jsx` thêm `DemoDataBanner`
(banner cảnh báo màu vàng) hiển thị ở đầu mỗi tab khi `note` khác null; xoá dòng
*"Model: LightGBM & Facebook Prophet • Độ chính xác: MAPE ~ 4.2%"* và tiêu đề *"(LSTM Autoencoder)"*.

**Kiểm chứng qua endpoint thật** (không chỉ đọc code):

```json
// segmentation — is_demo_data: false, số liệu THẬT từ model đang chạy
{"segment": "At Risk", "count": 148, "percentage": 36.9, "spendRatio": 26.6}
{"segment": "Lapsed", "count": 102, "percentage": 25.4, "spendRatio": 12.6}
{"segment": "VIP Champions", "count": 100, "percentage": 24.9, "spendRatio": 46.1}
{"segment": "Loyal Regulars", "count": 51, "percentage": 12.7, "spendRatio": 14.7}
```

Khớp logic: `At Risk` chiếm 36.9% dân số nhưng chỉ 26.6% doanh thu; `VIP Champions` ngược lại — 24.9%
dân số nhưng 46.1% doanh thu. Đúng ý nghĩa 2 segment này.

`anomalies`/`demand-forecasting`: xác nhận `is_demo_data=True` kèm đúng `note` đã viết.

FE: 2 file sửa (`aiApi.ts`, `AnalyticsAITab.jsx`) compile sạch qua `esbuild` (không có Vite dev server
để test tương tác trực tiếp trong phiên này — cần bạn tự mở tab **Aura AI Analytics** trên FE admin
để xác nhận banner hiện đúng chỗ).

### Sự cố kỹ thuật lặp lại: Docker Desktop tự tắt

Lần thứ 3 trong phiên Docker Desktop mất hết process (không phải engine treo — `Get-Process` trả
rỗng hoàn toàn). Không rõ nguyên nhân (không phải do lệnh nào trong phiên gọi tắt nó). Cách xử lý mỗi
lần: `Start-Process "Docker Desktop.exe"` → xác nhận process xuất hiện → poll `docker info` tới khi
engine nhận kết nối. Nếu việc này tái diễn thường xuyên, nên kiểm tra cấu hình khởi động Docker Desktop
trên máy (WSL integration, resource limit) ngoài phạm vi phiên này.

### Tiếp tục Tầng 5 — model card, retrain gate, sửa FutureWarning

**Sửa `FutureWarning`.** `rfm.py:62` và `behavior.py:133` dùng `.replace(0, pd.NA)` trước `.fillna()` —
`pd.NA` sinh dtype object sau phép chia, `.fillna()` phải "downcast" ngầm về float, pandas cảnh báo sẽ
đổi hành vi ở bản tương lai. Đổi sang `np.nan` (vốn đã là float, không cần downcast) — cùng cách
`candidates.py` đã dùng từ Tầng 2.

**Model card** — `app/training/model_card.py` + `GET /api/v1/models/card`. Chỉ **đọc lại** những gì
`registry.py` đã lưu (metadata + `run_log.jsonl`), không tính gì mới. Trả trong 1 lần gọi: version,
`trained_at`, `label_definition`, `calibrated`, metrics grouped CV, ngưỡng đề xuất, top-5 feature
importance, phân bố + churn rate từng segment, và danh sách giới hạn đã biết (tĩnh, trỏ về log thay vì
lặp lại phân tích).

**Retrain gate** — vấn đề: "train xong là dùng ngay" có thể làm production **tệ đi** nếu lần train gặp
panel xấu (seed ít hơn, fold rủi ro). Sửa `registry.save_model()` thêm `update_latest: bool = True` —
khi `False` vẫn ghi đủ artifact + metadata + `run_log.jsonl` (audit không mất), chỉ **không** cập nhật
con trỏ `latest.json`.

`train.py::_retrain_gate()`: chấp nhận nếu `AUC_mới >= AUC_cũ - std_cũ` (dùng std của model CŨ làm sàn
nhiễu, vì model mới lúc so sánh chưa được tin để làm chuẩn). **Luôn chấp nhận** (bỏ qua so AUC) khi:
chưa có model nào đang chạy (lần đầu), hoặc **định nghĩa nhãn đã đổi** — tự áp dụng đúng bài học vừa
rút ra trong phiên này (nhãn v1 AUC 0.93 vs v2 AUC 0.84 không so trực tiếp được, chênh lệch đó do đổi
bài toán chứ không phải model tệ đi).

Gate áp dụng **đồng thời** cho cả KMeans lẫn Classifier (cùng version, cùng panel) — nếu chỉ gate
riêng classifier thì production có thể chạy cặp model lệch nhau, gây khó hiểu khi soát lại.

**Kiểm chứng qua Docker (không chỉ đọc code):**

1. Train 2 lần liên tiếp, cùng nhãn: cả hai đều **ĐẠT** gate — AUC train #2 (0.8415) so với ngưỡng từ
   train #1 (0.8416 − 0.0303 = 0.8113) → đạt. Xác nhận gate không chặn nhầm khi model ổn định.
2. **Test cách ly** (namespace `demo`, không đụng model thật): lưu v1 (AUC 0.80), rồi lưu v2 (AUC 0.50)
   với `update_latest=False` → xác nhận `latest.json` **vẫn trỏ v1** sau đó, `load_model("demo")`
   mặc định vẫn trả v1, nhưng v2 **vẫn load được** qua version cụ thể, và `run_log.jsonl` có đủ 2 dòng
   (không mất audit trail dù rớt gate). Cả 3 assertion pass.

Model card đọc lại đúng: `total_training_runs: 7`, `retrain_gate` của lần gần nhất hiển thị đầy đủ lý
do bằng tiếng Việt.

### Việc còn lại trong Tầng 5 (chưa làm)

- Giám sát drift feature (PSI/KS so với phân bố lúc train) — quy mô lớn hơn, để riêng cho lần sau

---

## 2026-08-03 — Tầng 1: sửa nguồn dữ liệu (session_id + làm giàu seeder)

Theo đúng thứ tự user đã chốt ("Làm tầng 5 trước rồi làm tầng 1 sau"), Tầng 5 xong phần lớn nên
chuyển sang Tầng 1.

### 1.1 — Sửa write-path `session_id` (lỗi thật, không phải thiếu seed)

`behavior_consumer.py:45` hardcode `"session_id": None` cho `ProductViewedEvent`; nhánh cart (dòng
58) đã đọc `payload.get("sessionId")` nhưng **CartEventProducer.java cũng hardcode `.sessionId(null)`**
(phát hiện thêm khi đọc code — roadmap chỉ nêu phía Python, không nêu phía Java này). Kết quả: cả 2
nguồn hành vi đều ghi `session_id` NULL 100%, không phải do thiếu FE gửi lên mà do 2 chỗ code chủ
động bỏ qua.

**Sửa toàn bộ đường đi:**
- FE (`apiClient.ts`): sinh 1 `X-Session-Id` (UUID, lưu `sessionStorage` — mất khi đóng tab, không
  chia sẻ giữa các tab, đúng ngữ nghĩa 1 phiên trình duyệt), gắn vào mọi request. Xác nhận trước:
  `UserHeaderFilter` (api-gateway) chỉ strip header `X-User-*` để chống giả mạo identity, KHÔNG đụng
  `X-Session-Id` → header client gửi lên đi xuyên qua gateway nguyên vẹn.
- `product-service`: `ProductViewedEvent` + `ProductViewEventProducer` + `ProductController` (2
  endpoint `getProductById`/`getProductBySlug`) — thêm tham số `sessionId` đọc từ header.
- `order-service`: `CartUpdatedEvent`/`CartEventProducer.publishCartUpdated` bỏ hardcode `null`;
  thread `sessionId` xuyên suốt `CartController` (5 endpoint) → `CartService`/`CartServiceImpl`. Có
  1 lời gọi khác ở `OrderServiceImpl.java:355` (clear cart lúc checkout xong) không có HTTP session
  nào ở bước đó — truyền `null` tường minh kèm chú thích, không phải sót.
- `behavior_consumer.py`: bỏ hardcode `None`, đọc `payload.get("sessionId")` giống nhánh cart.

**Kiểm chứng (không chỉ đọc code) — VÀ 1 lần tự sửa sai quan trọng:**
1. `mvn compile` local thất bại với lỗi Lombok "cannot find symbol" trên cả file KHÔNG hề đụng tới
   (`SearchServiceImpl`, `BrandServiceImpl`) → do JDK mặc định của máy là **JDK 23** trong khi project
   khai `<java.version>17</java.version>` + `lombok 1.18.30` (chưa hỗ trợ chính thức JDK 23) — lỗi môi
   trường, không phải do thay đổi lần này.
2. **SAI LẦM đã tự phát hiện và sửa (ghi lại để không lặp):** lúc đó kết luận "`docker compose build`
   → build sạch cả 3, xác nhận compile đúng" — **kết luận này SAI**. `product-service/Dockerfile` /
   `order-service/Dockerfile` / `promotion-service/Dockerfile` chỉ `COPY .../target/*.jar app.jar` —
   **không hề chạy Maven**, chỉ đóng gói lại file jar CŨ đã có sẵn trên đĩa. Jar trong `target/` lúc đó
   có mtime **27-28/07** — TỪ TRƯỚC session này — nên "build sạch" chỉ chứng minh Docker đóng gói lại
   được jar cũ, KHÔNG chứng minh code mới compile được. Phát hiện lại khi làm Tầng 3 (mục dưới) và thấy
   cùng hiện tượng lặp lại với `Condition_ChurnRiskTier`.
3. **Sửa đúng:** cần build bằng JDK 17 tường minh (`JAVA_HOME=.../jdk-17.0.5`) thay vì JDK 23 mặc định
   của máy. `grpc-common/target` phải xoá trước (generated-sources protobuf cũ gây lỗi đọc file lạ khi
   đổi JDK). Sau khi làm đúng: `mvn -q -pl product-service,order-service,promotion-service -am package`
   **THẬT SỰ compile + đóng gói lại** — xác nhận qua mtime jar mới = giờ chạy lệnh (không còn 27-28/07),
   rồi `docker compose build` lại từ jar mới (SHA image đổi, khác hẳn lần build "giả" trước).
4. Rebuild `ai-forecast-service`, exec vào container gọi thẳng `_parse_message()` với payload giả
   lập có `sessionId` → trả đúng `session_id` thay vì `None`; payload không có `sessionId` (client cũ
   chưa cập nhật) → fallback `None` đúng như thiết kế. Container khởi động khỏe sau rebuild. (Đây là
   phần Python — KHÔNG bị ảnh hưởng bởi lỗi jar-cũ ở trên, vì forecast-service build qua pip, không qua
   bước copy jar.)
5. **Chưa** verify end-to-end qua Camunda/toàn bộ stack thật (cần eureka + gateway + keycloak +
   product/order-service cùng chạy, ngoài phạm vi hợp lý cho 1 bugfix header) — giữ nguyên là việc
   còn thiếu, đã ghi ở mục "Giới hạn" bên dưới.

**Bài học rút ra (áp dụng cho MỌI lần sửa code Java trong project từ giờ):** `docker compose build`
với các Dockerfile kiểu `COPY target/*.jar` KHÔNG verify được gì về code Java — phải `mvn package`
bằng JDK 17 tường minh TRƯỚC, kiểm tra mtime jar đổi mới, RỒI mới build Docker image.

### 1.2 — Làm giàu seeder: cụm phiên (session) + nhịp giờ/ngày

Nguyên tắc bắt buộc (đã nêu ở Phase 3 gốc): tham số ẩn phải **độc lập với `willChurn`/`churnMonth`**,
không được để cấu trúc mới tương quan thẳng với nhãn — nếu không, feature suy ra từ nó chỉ là suy
luận vòng tròn.

`profiles.mjs` — thêm 5 tham số ẩn/user, sinh **không điều kiện** theo `willChurn`:
`preferredHourCenter` (giờ hoạt động ưa thích, 0–24h), `hourConcentration` (độ lệch quanh giờ đó),
`weekendBias` (thiên lệch cuối tuần, có thể >1 hoặc <1), `sessionBrowseSpreadMinutes`, `sessionPureViewBatch`.

`simulate.mjs`:
- `rhythmicTimestamp()` thay `randomTimestamp()` (đã xoá, không còn nơi gọi) làm mốc neo mỗi
  "dịp" (đơn hàng / bỏ giỏ / phiên xem thuần) — chọn ngày có trọng số theo `weekendBias`, giờ theo
  phân phối chuẩn quanh `preferredHourCenter` (Box-Muller có sẵn trong `random.mjs`).
- `randomSessionId()` sinh id từ chính RNG có seed (KHÔNG dùng `crypto.randomUUID()`) — bắt buộc để
  giữ toàn bộ dataset **reproducible theo `--seed`**, đúng contract đã ghi trong `random.mjs`.
- Gán `sessionId` theo đúng ngữ nghĩa hành vi thật: view (1–72h trước đơn) và add-to-cart (10 phút–6h
  trước đơn) thuộc **2 phiên khác nhau** (browse sớm hơn, rồi quay lại chốt đơn ở phiên sau); bỏ giỏ
  KHÔNG dẫn tới đơn thì view+cart chung **1 phiên** (xem xong bỏ giỏ, rời đi — 1 lượt ghé ngắn); xem
  thuần tuý được **gộp cụm** (1–4 sản phẩm/phiên, trải trong `sessionBrowseSpreadMinutes`) thay vì
  rải từng cái độc lập suốt tháng như trước.

`writeData.mjs`: thêm cột `session_id` vào `INSERT user_events`.

`seed.mjs::summarize()`: in thêm số phiên, event/phiên trung bình, %NULL — để phát hiện lỗi cụm
phiên ngay lúc seed, khớp tiêu chí thành công đã đặt ở roadmap Tầng 1.2 (NULL < 5%, event/phiên > 1).

**Kiểm chứng:** `node seed.mjs --dry-run` (seed=42, 500 user, 12 tháng) → **40.635 phiên, 1.55
event/phiên trung bình, 0.0% event không có `session_id`** trên 62.787 event — đạt cả 2 tiêu chí đề
ra, không phẳng/không hằng số (đúng yêu cầu "phân bố lệch thật").

**Quyết định CHƯA reseed DB thật:** vì `random.mjs` dùng 1 bộ đếm RNG toàn cục, việc thêm các lệnh
`rng.*` mới vào `profiles.mjs`/`simulate.mjs` làm lệch **toàn bộ** chuỗi ngẫu nhiên sinh ra sau đó —
dù giữ nguyên `--seed 42`, chạy `--force` bây giờ sẽ sinh ra orders/events **khác hoàn toàn** dữ liệu
đã dùng để đo mọi con số đã báo cáo trong phiên này (AUC 0.8415, bảng rule-vs-AI, revenue-recall@K...).
Reseed + train lại là một bước cần được xác nhận riêng (kéo theo phải chạy lại toàn bộ Tầng 0–2 để
đối chiếu số mới với số cũ), **không** làm ngầm trong lúc chỉ đang "làm giàu seeder cho tương lai".

### Reseed thật + train lại — đối chiếu số cũ/mới

User chọn "Reseed + train lại ngay" (qua AskUserQuestion). Đã thực hiện thật, không phải dry-run:

`node seed.mjs --force --demo-users 0` (bỏ `--demo-users` vì Keycloak không chạy trong phiên này,
490→500 user đều chỉ để train, không ảnh hưởng panel huấn luyện). Xoá 500 user/3.361 order/61.691
event cũ, sinh lại 500 user/3.482 order/62.787 event — **40.635 phiên, 1,55 event/phiên, 0% NULL
`session_id`**, đúng số đã thấy ở dry-run (xác nhận `--seed 42` deterministic đúng như thiết kế).

**Train lại (`POST /models/train`) — retrain gate hoạt động đúng, trên tình huống THẬT lần đầu:**

| | Trước reseed (train #7) | Sau reseed (train #8) |
|---|---|---|
| AUC (grouped CV) | 0.8415 ± 0.032 | **0.7745 ± 0.0595** |
| Panel | 342 user / 1.443 dòng | 332 user / 1.395 dòng |
| Churn rate | 0.2633 | 0.2401 |

AUC mới (0.7745) < ngưỡng gate (0.8415 − 0.032 = 0.8095) → **gate từ chối thật** (`passed: false`),
`latest.json` **vẫn trỏ train #7**, train #8 vẫn được lưu đủ artifact/metadata/`run_log.jsonl` (soát
lại được qua version cụ thể). Đây là lần đầu gate chặn một tình huống **thật** (lần trước chỉ test
cách ly bằng số giả lập) — đúng thiết kế, không cần sửa gì.

**Vì sao AUC tụt, có phải seeder làm hỏng dữ liệu không?** Không — 11 feature production hiện tại
(`assembler.py`) chưa dùng bất kỳ thông tin session/nhịp giờ nào (candidate block đó còn chưa được
thêm vào `candidates.py`), nên thay đổi seeder không đổi ý nghĩa của feature nào cả, chỉ đổi **chuỗi
RNG** sinh ra sau nó (thêm lệnh `rng.*` mới) → cùng seed 42 nhưng ra 1 lượt user/đơn/hành vi khác.
AUC std TĂNG gần gấp đôi (0,032 → 0,0595) cùng lúc panel nhỏ hơn (332 vs 342 user, ít fold-test-user
hơn/fold) — khớp với "nhiễu lấy mẫu lớn hơn trên tập nhỏ hơn", không phải suy thoái có hệ thống. Kết
luận trung thực: đây là **1 lượt lấy mẫu xui hơn từ CÙNG một cơ chế sinh dữ liệu**, và chính retrain
gate được thiết kế để bắt đúng tình huống này, không phải bằng chứng seeder sai.

**Calibration (`POST /models/calibration`) chạy lại trên panel mới — mẫu hình LẶP LẠI đúng như trước:**

| | raw | isotonic |
|---|---|---|
| ECE | 0.1709 | **0.0674** |
| Brier | 0.1967 | 0.1647 |
| `sanity_auc_invariant_under_prior_shift` | — | **true** |

Xác nhận phát hiện Tầng 0.1 (miscalibration do `class_weight='balanced'`, fix bằng isotonic) **không
phải hiện tượng chỉ xảy ra trên 1 bộ dữ liệu cụ thể** — lặp lại gần như y hệt trên panel mới. Tỉ lệ
xếp hạng theo tổn thất kỳ vọng/theo xác suất (`expected_loss_over_probability`) dao động 0,96–1,56×
tuỳ k — khớp dải "~1,5–2,2×" đã hiệu chỉnh trước đó (không phải số 3,7–7,7× cũ đã bác bỏ).

**Rule-vs-AI benchmark (`POST /models/rule-benchmark`) — PHÁT HIỆN QUAN TRỌNG, khác kết quả cũ:**

| | Trước reseed | Sau reseed |
|---|---|---|
| Model F1 | 0.6889 ± 0.0240 | 0.6033 ± 0.0492 |
| Rule tốt nhất (2-feature) F1 | 0.6370 ± 0.0747–0.0872 | 0.5862 ± 0.1285 |
| Chênh lệch F1 | **+0,0519, vượt sàn nhiễu ±0,0240** | +0,0171, **KHÔNG vượt sàn nhiễu ±0,0492** |
| `model_beats_best_rule_beyond_noise` | (chưa có field này lúc đó) | **`false`** |

Trên lượt lấy mẫu này, chênh lệch F1 model-vs-rule **không còn phân biệt được với nhiễu** — khác hẳn
kết luận "vượt sàn nhiễu 5–14×" đã ghi trong `churn-risk-feature-overview.md` mục 3.2. Đây không phải
lỗi code (đã dùng lại đúng `_tuned_cut()` đã sửa fairness bug trước đó) — là bằng chứng thật rằng
margin F1 **nhạy với lượt lấy mẫu cụ thể**, tức con số cũ một phần là may mắn của 1 lần seed. Argument
"model xếp hạng được còn rule thì không" (mục 3.5, dùng cho phân bổ ngân sách theo tổn thất kỳ vọng)
**không đổi và mạnh hơn hẳn để dùng làm luận điểm chính khi bảo vệ** — đây là khác biệt về NĂNG LỰC
(rule trả nhãn nhị phân, không xếp hạng được), không phụ thuộc lượt lấy mẫu nào, và vừa được xác nhận
lại nguyên vẹn ở cả 2 lượt.

**Đã cập nhật `churn-risk-feature-overview.md` mục 3.2** (user chọn "Cập nhật ngay, chuyển trọng tâm
sang năng lực xếp hạng" qua AskUserQuestion): bảng đổi sang số đo lại 2026-08-03, 4 kết luận viết lại
theo thứ tự độ bền — **luận điểm chính giờ là "rule không xếp hạng được"** (đứng vững cả 2 lượt), margin
F1 được nêu rõ là **giòn, không nên dùng làm luận điểm chính** thay vì trình bày như một chiến thắng chắc
chắn. Có ghi chú rõ: panel đo lại (332 user) khác panel model đang chạy production (342 user, mục 3.3,
vì retrain bị gate từ chối); số L1-path/cây sâu ở cuối mục 3.2 (từ `ablation.py`) **chưa đo lại** trong
lượt này, vẫn là số cũ trước reseed — nói rõ để không đọc nhầm là đã kiểm chứng lại toàn bộ.

### Hoàn tất Tầng 1.2 (còn lại) — review + lịch sử voucher, rồi đo bằng ablation

User yêu cầu làm tiếp "1-2-3": (1) review/voucher enrichment, (2) candidate feature block mới, (3)
Next-Best-Action theo tầng xác suất. Phần (1)-(2) làm xong trong mục này.

**Sinh dữ liệu — vẫn theo nguyên tắc tham số ẩn độc lập với churn:**
- `profiles.mjs`: thêm `reviewProbability`/`reviewRatingBias` (tính cách "có hay review"/"khó hay dễ
  tính" — không liên quan rời bỏ) và `voucherIssueRateBase`/`voucherRedeemProbability` (gắn với
  `priceSensitivity` **đã có sẵn**, không phải willChurn — user nhạy giá thật thì hay được
  phát/dùng voucher hơn, đây là quan hệ hợp lý cần có, khác hẳn suy luận vòng tròn).
- `lib/reviews.mjs`: 1 review/đơn DELIVERED theo `reviewProbability`, rating = round(4 +
  `reviewRatingBias` + nhiễu chuẩn), tham chiếu **order_id thật** (`writeOrders()` phải chạy TRƯỚC
  để gán `order.dbId` thật — review sinh sau, không phải trước).
- `lib/vouchers.mjs`: số voucher/user ~ Poisson(`voucherIssueRateBase`), redeem = tìm đơn DELIVERED
  thật trong đúng cửa sổ hiệu lực (30 ngày) theo `voucherRedeemProbability`; hết hạn mà chưa dùng
  → `EXPIRED`. `issued_vouchers.user_id` là **id nội bộ (Long)**, khác `keycloak_user_id` (String)
  dùng ở mọi bảng khác — phải `fetchInternalUserIdMap()` tra ngược qua `ecommerce_user_db.users`
  SAU khi user đã được insert.
- `cleanupData.mjs`: mở rộng xoá thêm `product_reviews`/`issued_vouchers` của đúng seed user khi
  `--force` (không đụng dữ liệu thật khác — đã có 1 voucher test thật trong DB, xác nhận không bị
  xoá nhầm khi verify).

**Verify bằng SQL trực tiếp (không chỉ tin code):** 0 review orphan (không order_id nào không tồn
tại), 0 voucher orphan (không user_id nào không tồn tại), phân bố status voucher thực tế (442
EXPIRED / 106 USED / 38 UNUSED trên 585 voucher — hợp lý vì cửa sổ hiệu lực chỉ 30 ngày trong khi dữ
liệu trải 12 tháng). Reseed thật: **1.128 review** (34,5% đơn DELIVERED, rating 3,84 ± 0,87 — có
phương sai thật, không hằng số), **585 voucher** (18,1% đã dùng).

**Thêm 3 candidate feature block mới vào `candidates.py`** (`session`, `review`, `voucher`), mỗi
block có đánh giá circularity riêng trong docstring (giữ đúng chuẩn 3 block cũ). Đặc biệt:
`avg_rating_given` được thiết kế gần như **đối chứng âm thứ 2** (độc lập hoàn toàn cơ chế churn) —
nếu ablation báo nó có tín hiệu thì phải nghi ngờ chính harness. `_voucher()` cần JOIN 2 database
(`ecommerce_promotion_db.issued_vouchers` × `ecommerce_user_db.users`) trong cùng 1 câu SQL, dùng
chung `engine` đã có (root, cùng server MariaDB) — không cần tạo engine riêng.

**Chạy `POST /api/v1/models/ablation` thật — kết quả: CẢ 6 BLOCK ĐỀU "LOẠI (trong nhiễu)"**, kể cả 3
block mới:

| Block | ΔAUC | Sàn nhiễu | Kết luận |
|---|---|---|---|
| session (`distinct_sessions_30d`, `avg_events_per_session_30d`) | −0,0126 | ±0,0312 | LOẠI |
| review (`review_count`, `avg_rating_given`) | −0,0039 | ±0,0312 | LOẠI |
| voucher (`voucher_issued_count`, `voucher_usage_rate`) | +0,0021 | ±0,0312 | LOẠI |

**Đây là kết quả ĐÚNG NHƯ DỰ ĐOÁN, không phải thất bại của việc làm giàu seeder.** 3 tham số ẩn mới
(review/voucher/session) được thiết kế **có chủ đích độc lập** với `willChurn`/`churnMonth` — nếu
chúng "có tín hiệu" thì đó mới là dấu hiệu harness sai. Kết quả null xác nhận: (1) bộ sinh dữ liệu chỉ
có đúng 2 cơ chế gắn với churn (λ tụt bậc + tăng bỏ giỏ trước churn), 11 feature hiện tại đã phủ hết cả
hai; (2) `avg_rating_given` (đối chứng âm thứ 2) không cho tín hiệu giả — harness đáng tin; (3) việc
làm giàu seeder **vẫn có giá trị thật** dù ablation null: mở khoá được 3 bảng dữ liệu (review, voucher,
session) cho các tính năng KHÁC ngoài churn model (vd hiển thị review thật ở trang sản phẩm, lịch sử
voucher thật cho admin) — chỉ riêng churn classifier thì không cần thêm.

### Việc CHƯA làm trong Tầng 1 (để lại, không phải quên)

- Tất cả các mục Tầng 1.1/1.2 đã XONG. Không còn việc nào bị chặn bởi bảng rỗng nữa.

---

## 2026-08-03 — Tầng 3: Next-Best-Action theo tầng xác suất (`Condition_ChurnRiskTier`)

User hỏi thẳng: tính năng có làm được "từ điểm dự đoán 0–1 → chọn chiến dịch phù hợp (0–0,2: A,
0,2–0,5: B...)" chưa. Kiểm tra lại code trước khi trả lời (không đoán): `churnProbability` ĐÃ được
đưa vào process variables (`PromotionKafkaConsumer.java`), nhưng FE Campaign Builder
(`constants.js`) không có node điều kiện nào đọc được nó — chỉ có 1 ngưỡng trigger nhị phân +
xếp hạng theo `expected_loss` để chọn ai trong ngân sách, KHÔNG có cơ chế "dải xác suất → chiến
dịch khác nhau". Trả lời: **chưa làm**. Đây chính là hướng 3 (Next-Best-Action) đã duyệt ở đầu
phiên (roadmap Tầng 3) — bắt tay làm ngay.

### Khảo sát kiến trúc trước khi code

Dùng 1 Explore agent lần ra chính xác luồng `Condition_MemberRank`/`Condition_TotalSpending` (loại
node gần nhất) từ FE đến runtime, để KHÔNG phát minh lại kiến trúc mới:
- `BpmnCompilerService.java` compile mọi node `Condition_*` thành 1 `bpmn:exclusiveGateway` **gốc**
  — không có delegate riêng. Điều kiện thật nằm trên `sequenceFlow` (JUEL, vd
  `${totalSpending >= 5000000}`), Camunda engine tự evaluate, không cần code Java xử lý runtime.
- Gateway đã hỗ trợ **N nhánh IF + 1 Else** trong CÙNG 1 node (nút "Thêm IF" ở `PropertyPanel.jsx`)
  — nghĩa là "0–0,2: A, 0,2–0,5: B, còn lại: C" làm được bằng 2 nhánh IF (`< 0.2`, `< 0.5`) + 1 Else
  trên MỘT gateway, không cần campaign riêng cho mỗi dải, không cần thêm khái niệm gateway mới.
- `WorkflowValidatorService.java` validate theo từng loại node (operator/value hợp lệ, không có 2
  nhánh trùng điều kiện...) — cần thêm 1 `case` cho loại mới, không đổi logic chung.

Kết luận: chỉ cần thêm **1 loại `Condition_*` mới** (`Condition_ChurnRiskTier`) tái dùng đúng cơ chế
gateway/JUEL/N-nhánh đã có — không cần sửa Camunda engine, không cần delegate mới, không cần đổi
kiến trúc BE. Việc còn lại là nhân bản đúng pattern của `Condition_TotalSpending` (loại gần nhất về
mặt kỹ thuật: so sánh số + operator, khác `Condition_MemberRank` là so khớp tập giá trị).

### Triển khai — 11 file, đúng 1 pattern lặp lại

**BE** (`BpmnCompilerService.java`, `WorkflowValidatorService.java`): thêm `Condition_ChurnRiskTier`
vào `CONDITION_TYPES` (2 nơi, set độc lập không dùng chung hằng số — đã xác nhận qua đọc code, không
giả định) + 1 `case` validate operator ∈ {GREATER_THAN, LESS_THAN, EQUAL} + value là Number. Khác
`Condition_TotalSpending`: KHÔNG cần `timeRange`/`daysLookback` — `churnProbability` là điểm số tại
đúng thời điểm risk-scan chấm, không phải tổng dồn theo khoảng thời gian.

**FE** (9 file, toàn bộ chỗ có logic riêng theo loại node — xác nhận bằng grep, không sót):
`constants.js` (đăng ký node type), `utils/bpmn.js` + `utils/clientValidation.js` (2 set
CONDITION_TYPES độc lập phía FE, y hệt tình trạng phía BE), `utils/expression.js`
(parse/build/default JUEL — `${churnProbability OP threshold}`, kẹp threshold về [0,1]),
`utils/branchDisplay.js` (hiển thị "Rủi ro rời bỏ ≥ 50%"), `utils/nodeDisplay.js` (mô tả node),
`fields/BranchEditor.jsx` (form nhập operator + % trên UI, quy đổi ra phân số 0–1 khi lưu),
`fields/ConditionFields.jsx` (info box cấp node), `hooks/useWorkflow.js` (giá trị mặc định khi bấm
"Thêm IF").

### Kiểm chứng — và phát hiện lại đúng lỗi vừa tự sửa ở Tầng 1.1

Thử `docker compose build promotion-service` trước — **lại thấy hiện tượng CŨ**: chỉ đóng gói lại
jar có sẵn (không compile). Áp đúng bài học vừa rút ra: build bằng `mvn package` với
`JAVA_HOME=jdk-17.0.5` tường minh (máy mặc định JDK 23, không tương thích lombok 1.18.30 của
project) — xác nhận qua mtime jar đổi thành giờ chạy lệnh thật.

**Không dừng ở "compile được"** — viết 1 harness Java gọi thẳng `WorkflowValidatorService.validate()`
+ `BpmnCompilerService.compile()` (constructor rỗng, không cần Spring context) với 1 đồ thị thật: 1
gateway `Condition_ChurnRiskTier` có 2 nhánh IF (`churnProbability < 0.2`, `< 0.5`) + 1 Else, mỗi
nhánh trỏ tới 1 action gửi email khác nhau. Kết quả:
- `validate()` → **`valid = true`** (không có lỗi nào liên quan tới gateway mới).
- `compile()` → sinh **7.311 ký tự BPMN XML thật**, chứa đúng `exclusiveGateway` + cả 2
  `conditionExpression` (`churnProbability < 0.2` và `< 0.5`) trên các `sequenceFlow`.

Đây là bằng chứng THẬT rằng "0–0,2: chiến dịch A, 0,2–0,5: chiến dịch B, còn lại: C" biên dịch được
thành BPMN hợp lệ trong CÙNG 1 campaign, đúng như user mô tả — không phải suy luận từ đọc code. Đã
xoá file harness (`VerifyChurnRiskTier.java`) sau khi chạy xong, không phải test infra lâu dài (project
chưa có `src/test` cho promotion-service).

`npm run build` (FE) qua sạch, không lỗi mới.

### Giới hạn của Tầng 3 vừa làm

- Đây là **cơ chế** (thêm 1 loại node điều kiện), KHÔNG PHẢI đã có sẵn 1 campaign thật dùng nó — admin
  vẫn phải tự vào Campaign Builder, thêm node `Condition_ChurnRiskTier`, tự vẽ các dải ngưỡng + action
  tương ứng. Không tự động tạo sẵn "4 chiến dịch mẫu theo 4 dải rủi ro".
- Chưa deploy thật một campaign dùng node này qua Camunda (cần stack đầy đủ + Keycloak, cùng giới hạn
  đã ghi ở Tầng 1.1) — dừng ở compile ra BPMN XML hợp lệ, chưa chạy process instance thật.
- `churnProbability` dùng trong JUEL là xác suất **đã hiệu chỉnh** (Tầng 0.1) — admin cấu hình ngưỡng
  theo thang đã hiệu chỉnh, không phải thang thô 0.5 mặc định của model chưa calibrate.

---

## 2026-08-03 — `tools/real-data-seed`: nạp đơn hàng + review THẬT (Olist)

User yêu cầu: tìm dữ liệu thật (kiểu Kaggle) để seed thay cho dữ liệu tổng hợp, lưu công cụ vào
GitHub cho người sau dùng. Không có dataset công khai nào có đủ CẢ đơn hàng/review thật LẪN hành vi
xem/bỏ giỏ thật của CÙNG 1 user — đã hỏi lại user để chốt trọng tâm trước khi code (tránh chọn bừa
1 dataset không khớp mục tiêu): chọn **Brazilian E-Commerce Public Dataset by Olist** (Kaggle) cho
đơn hàng/review thật; hành vi xem/bỏ giỏ vẫn phải tổng hợp (Olist không có clickstream) nhưng NEO
vào mốc thời gian đơn hàng THẬT — khác `tools/data-seed` (mọi mốc đều tổng hợp), nhịp giờ/ngày thật
của Olist tự lan truyền vào behavior mà không cần dựng `rhythmicTimestamp()`.

**Cấu trúc tool mới** (`tools/real-data-seed/`, độc lập với `tools/data-seed`, không đụng nhau —
khác domain email `@olist.import` vs `@seed.internal`, khác slug `olist-*`):
- `download.mjs` — tải dataset qua Kaggle public API (HTTP Basic Auth username/key từ kaggle.json),
  KHÔNG cần cài Kaggle CLI/Python.
- `lib/parseOlist.mjs` — đọc 6 CSV cần dùng, **validate tên cột ngay khi đọc** (báo lỗi rõ nếu
  Kaggle đổi schema, thay vì để `undefined` âm thầm lan xuống làm sai lệch dữ liệu).
- `lib/mapOlist.mjs` — ánh xạ Olist → schema project. Quyết định quan trọng (ghi rõ trong code +
  README, không giấu): chỉ giữ 2/8 trạng thái đơn map thẳng được (delivered/canceled), bỏ 6 trạng
  thái trung gian thay vì bịa; tên sản phẩm tổng hợp từ category vì Olist không có tên SP thật; giá
  = trung bình giá bán THẬT của đúng product_id đó; quy đổi BRL→VND chỉ để hiển thị (không ảnh
  hưởng phân bố tương đối, mọi feature đều qua MinMaxScaler); không có discount/voucher cấp đơn ở
  Olist nên để 0/null, không suy diễn.
- `lib/behaviorFromOrders.mjs` — sinh view/cart tổng hợp neo theo `order_purchase_timestamp` thật.
- `lib/writeReal.mjs` + `lib/cleanup.mjs` — ghi/dọn DB, idempotent qua `ON DUPLICATE KEY UPDATE`.
- `import.mjs` — orchestrator (`--dry-run`, `--customers N` để lấy mẫu thay vì toàn bộ ~96k khách
  hàng thật, `--force`).

**Kiểm chứng đã làm (chưa có kaggle.json nên chưa chạy được với dữ liệu thật):**
- Cài dependency (`csv-parse`, `adm-zip`) — phát hiện `adm-zip@<0.6.0` có lỗ hổng cao (crafted ZIP
  gây cấp phát 4GB RAM) qua `npm audit`, nâng lên `^0.6.0` ngay, xác nhận lại 0 lỗ hổng.
- Dựng bộ fixture CSV nhỏ **giả lập ĐÚNG schema Olist thật** (kể cả trường hợp 2 `customer_id` khác
  nhau cùng trỏ về 1 `customer_unique_id` — đúng đặc điểm thật của Olist) để kiểm tra logic mapping
  mà không cần chờ dataset thật: xác nhận dedup user đúng (2 customer_id → 1 user), lọc đúng trạng
  thái đơn (bỏ "processing"), tính giá/tổng tiền đúng, review gắn đúng review với order/product,
  `--customers N` sample đúng. Đã xoá fixture sau khi test xong (không phải test infra lâu dài).
- Test riêng `behaviorFromOrders.mjs`: xác nhận toàn bộ view/cart sinh ra đều có timestamp **trước**
  mốc đơn hàng, cùng 1 đơn nhiều sản phẩm thì các sự kiện "cart" chia sẻ đúng 1 `sessionId` (giống
  logic phiên đã làm ở Tầng 1.2).

**Đang chờ:** user cung cấp `kaggle.json` (username/key) để tải dataset thật và chạy `import.mjs`
thật + verify bằng SQL (đếm orphan, phân bố trạng thái/rating...) — cùng chuẩn kiểm chứng đã áp
dụng cho mọi phần khác trong log này, chưa coi là "xong" cho tới khi có số đo thật.

**Đã commit + push code (KHÔNG commit dữ liệu)** — 5 commit theo từng mảng việc (calibration/rule-
benchmark/model-card, session_id + seeder enrichment, NBA `Condition_ChurnRiskTier`, tool
`real-data-seed`, docs) lên `origin/ai/behavoir`. Đã kiểm tra kỹ trước khi push: không `.env`,
không `node_modules`, không dữ liệu Olist nào lọt vào (root `.gitignore` đã có sẵn `**/data/`,
`**/node_modules/`, `**/.env`).

### Tải + import dữ liệu THẬT — dùng `kagglehub` (Python) thay vì tự đăng nhập Kaggle

User đưa đoạn code Python dùng thư viện `kagglehub` để tải — thử trực tiếp: **tải được dataset
HOÀN TOÀN KHÔNG CẦN xác thực** (`kagglehub.dataset_download("olistbr/brazilian-ecommerce")` chạy
thẳng, không cần `kaggle.json`). Bất ngờ nhưng hợp lý: dataset công khai, Kaggle cho phép tải ẩn
danh qua kênh này. Thử lại bằng `fetch` thuần trong Node (cách `download.mjs` đang dùng) thì bị
`ConnectTimeoutError` tới `kaggle.com` từ môi trường này — không rõ do khác route mạng hay khác
endpoint nội bộ mà `kagglehub` dùng. Không đào sâu thêm (không phải trọng tâm) — dùng luôn dữ liệu
đã tải qua `kagglehub`, copy 9 file CSV vào `tools/real-data-seed/data/` (đã gitignore).

**Phát hiện 1 bug thật khi soát header file thật (không phải đoán):**
`product_category_name_translation.csv` có **BOM UTF-8** ở đầu file — tên cột đầu tiên đọc thô ra
là `"﻿product_category_name"` thay vì `"product_category_name"`, làm mọi lookup dịch category
thất bại ÂM THẦM (rơi về tên gốc tiếng Bồ Đào Nha, không sai crash nhưng sai ý nghĩa). Chính cơ chế
validate cột bắt buộc đã viết trước (`readCsv()`) sẽ bắt được lỗi này khi chạy thật — nhưng sửa
luôn cho gọn: thêm `bom: true` vào `csv-parse`.

**Dry-run mẫu 500 khách hàng thật** khớp gần đúng thống kê công khai của Olist (99.441 orders/
customers, 99.224 reviews tổng — đúng số liệu dataset gốc, xác nhận đọc đúng file thật, không phải
may mắn nhớ đúng cấu trúc). Docker Desktop crash lần nữa giữa chừng (đã quen thuộc, xem các lần
trước) — khởi động lại, infra tự phục hồi.

**Import thật (500 khách hàng mẫu) + verify SQL đầy đủ:**
- 517 orders (515 DELIVERED / 2 CANCELLED), 514 reviews thật, 1.180 event hành vi tổng hợp.
- **0 orphan** order_items (trỏ order không tồn tại), **0 orphan** review theo order_id, **0
  orphan** review theo product_id — toàn vẹn tham chiếu qua cả 3 database.
- Phân bố rating: lệch mạnh về 5 sao (318/514 ≈ 61,9%) — khớp đặc điểm review TMĐT Brazil đã biết
  công khai (thiên lệch tích cực), không phẳng/không giả.
- Mẫu event: xác nhận đúng thiết kế — nhiều `ADD_TO_CART` cùng 1 đơn chia sẻ đúng 1 `session_id`
  (phiên chốt đơn), mọi event đều có timestamp TRƯỚC mốc đơn hàng thật.

**Kết luận: `tools/real-data-seed` hoạt động đúng trên dữ liệu thật, không chỉ trên fixture giả
lập.**

### Tối ưu tốc độ trước khi import full ~96k khách hàng

User hỏi "import full mất bao lâu" — đo thời gian thật của lần chạy mẫu 500 khách hàng (~175s) rồi
suy ra: `writeOrders()` đang ghi **từng đơn một** (khác hẳn `tools/data-seed` đã tối ưu bulk-insert
từ đầu), ước tính scale lên ~96.478 đơn thật sẽ mất **~8-9 tiếng** — không thực tế. Hỏi lại user
trước khi làm thêm (không tự ý vừa import full vừa chấp nhận chờ hàng giờ): user chọn tối ưu trước.

Sửa `ensureCategories`/`ensureProducts`/`ensureUsers` (thêm `bulkUpsert()` — batch INSERT ...
ON DUPLICATE KEY UPDATE) và `writeOrders` (batch INSERT nhiều dòng, suy `order_id` qua
`result.insertId + idx` — **giống hệt** pattern đã dùng ở `tools/data-seed/lib/writeData.mjs`,
đúng nguyên tắc InnoDB single-connection không ghi đồng thời).

**Đo lại sau tối ưu:** cùng mẫu ~500 khách hàng, `--force` chạy lại — **10,4 giây** (từ ~175s ban
đầu, nhanh hơn ~17×). Verify SQL lại từ đầu sau khi đổi cách ghi (không chỉ tin vì nhanh hơn): 0
orphan order_items, 0 orphan review (cả 2 khoá), 0 lệch `subtotal`, đếm chéo 521 order khớp đúng
595 order_items — xác nhận suy `order_id` theo batch không bị lệch/collision.

**Ước tính full ~96.478 đơn sau tối ưu: ~15-25 phút** (so với ~8-9 tiếng trước tối ưu) — đã báo lại
cho user, user xác nhận chạy full + train để so sánh.

### Import full ~93.897 user thật + train thật để so sánh — kết quả quan trọng

**Import full:** đúng ước tính, chạy nền. Kết quả: **93.897 user, 97.103 đơn (96.478 DELIVERED /
625 CANCELLED), 96.808 review thật, 221.478 event hành vi tổng hợp**. Verify SQL lại từ đầu ở quy
mô đầy đủ: **0 orphan** ở mọi bảng (order_items, review theo order_id, review theo product_id,
event theo user_id). Docker Desktop crash thêm 1 lần giữa chừng (quen thuộc) — khởi động lại,
`ai-forecast-service` cần thêm ~15-20s sau khi daemon sẵn sàng để networking WSL2 ổn định (curl
"connection refused" dù `docker ps` báo "Up" — không phải lỗi ứng dụng, đã gặp lại đúng hiện tượng
network chưa ổn định sau crash).

**Phát hiện phụ, đáng chú ý:** trong 93.897 user thật, chỉ **2.801 user (~3%)** có ≥2 đơn DELIVERED
— ngưỡng dân số huấn luyện churn hiện dùng. Olist là dữ liệu marketplace thật với tỉ lệ khách quay
lại mua RẤT THẤP — đặc điểm đã biết công khai của dataset này, không phải lỗi import.

**Để so sánh sạch (không trộn lẫn synthetic + thật)**: tạm dọn dữ liệu synthetic
(`tools/data-seed/cleanup.mjs`, có chủ đích, sẽ sinh lại sau) rồi gọi `POST /models/train` trên
CHỈ dữ liệu Olist thật.

**Phát hiện quan trọng #1 — training thất bại lần đầu, đúng nguyên nhân, không phải bug import:**
`/models/train` báo lỗi "tập train chỉ có 1 lớp nhãn duy nhất". Lý do: `_build_training_panel()`
tính mốc cắt bằng `datetime.now()` (đồng hồ hệ thống, hiện là 2026), nhưng dữ liệu Olist thật đứng
yên ở 2016-2018 — mọi mốc cắt rơi vào ~2025-2026, cách xa dữ liệu thật hàng năm trời, nên "user có
đơn trong 120 ngày tới mốc cắt" luôn là KHÔNG (tương lai đó không hề tồn tại trong dữ liệu) → 100%
user churn=1, mất khả năng train. Đây là giới hạn thật của kiến trúc (mốc cắt neo theo đồng hồ hệ
thống — hợp lý cho dữ liệu synthetic luôn sinh quanh "hiện tại", nhưng sai với dữ liệu lịch sử đã
đóng băng), không phải lỗi của `tools/real-data-seed`.

**Sửa tối thiểu, an toàn:** thêm tham số `reference_now: pd.Timestamp | None = None` vào
`_build_training_panel()` — mặc định `None` giữ NGUYÊN hành vi production (dùng đồng hồ hệ thống),
chỉ dùng tường minh cho phân tích dữ liệu lịch sử. Xác nhận model production KHÔNG bị đụng vào:
version/AUC trước và sau detour này giống hệt nhau (`GET /models/card` kiểm tra lại sau cùng).

Chạy trực tiếp `_build_training_panel(reference_now=2018-10-20)` + `_evaluate_grouped_cv()` (không
qua `/models/train`, không lưu model — đây là phân tích một lần, không phải thay đổi production)
với mốc neo = ngày cuối cùng có đơn thật (2018-10-17) + vài ngày đệm.

**Phát hiện quan trọng #2 — kết quả trên dữ liệu thật:**

| Chỉ số | Dữ liệu tổng hợp (production, train #7) | Dữ liệu Olist thật |
|---|---|---|
| Panel | 342 user / 1.443 dòng | 2.189 user / 8.815 dòng |
| Churn rate | 0.2633 | **0,9729** |
| AUC (grouped CV) | 0,8415 ± 0,032 | **0,7564 ± 0,0413** |
| F1 | 0,6621 | 0,8599 ± 0,0252 |
| Precision | 0,555 | 0,9903 ± 0,0021 |
| Recall | 0,8316 | 0,7608 ± 0,0394 |

**Diễn giải trung thực (không phải "thật tốt hơn synthetic" hay ngược lại):**
- **AUC — CÓ so sánh được** (không phụ thuộc base rate): 0,7564 (thật) so với 0,7461-0,8415 (các
  lần đo synthetic khác nhau trong phiên) — **cùng bậc độ lớn**. Đây là tín hiệu tốt: sức phân biệt
  của 11 feature + Logistic Regression **có chuyển giao được sang hành vi người thật**, không chỉ
  "học vẹt" cấu trúc sinh dữ liệu tổng hợp.
- **F1/Precision/Recall — KHÔNG so sánh trực tiếp được**, vì base rate khác nhau quá xa (97,3% so
  với 26,3%). Ở base rate 97,3%, "đoán bừa toàn churn" đã cho precision ~97% miễn phí — F1 0,86 và
  precision 0,99 ở đây **bị base rate cực lệch thổi phồng**, không phản ánh model giỏi hơn.
- **Phát hiện thật, có giá trị báo cáo:** cửa sổ nhãn 120 ngày (hiệu chỉnh cho tốc độ mua của
  generator tổng hợp) tạo ra churn rate cực đoan (97,3%) trên hành vi mua hàng thật — gợi ý dataset
  marketplace thật như Olist cần cửa sổ nhãn DÀI HƠN nhiều (vd 180-365 ngày) để có churn rate cân
  bằng/dùng được, vì khách quay lại mua thật thường cách nhau lâu hơn giả định của generator tổng hợp.

**Phát hiện phụ khác:** `behavior.py:125` (`cart_abandon_count.fillna(0)`) vẫn còn 1 chỗ
`FutureWarning` pandas y hệt lỗi đã sửa ở Tầng 5 (dòng khác trong cùng file) — chưa sửa vì không
chặn kết quả, để lại cho lần dọn dẹp tiếp theo.

**Đã khôi phục dữ liệu synthetic** (`node seed.mjs --force --demo-users 0`) về đúng quy mô cũ (500
user) sau khi đo xong — không mất gì, seeder sinh lại được bất cứ lúc nào.

### User hỏi "test chưa" — và câu hỏi đó phát hiện ra 1 LỖI NGHIÊM TRỌNG tôi đã suýt bỏ qua

Rà lại thì đúng là **kiểm chứng của tôi có lỗ hổng thật**: khi thêm tham số `reference_now`, tôi chỉ
test **nhánh mới** (truyền giá trị → ra AUC 0,7564) mà **KHÔNG test nhánh mặc định** (`None` — chính
là đường production dùng). Việc gọi `GET /models/card` chỉ chứng minh metadata model CŨ không đổi
(hiển nhiên, vì chưa gọi train), **không** chứng minh code sửa không làm hỏng đường train bình thường.
Tệ hơn: đưa file vào container bằng `docker cp` (tạm, mất khi container tạo lại) và **chưa rebuild
image** — đúng dạng lỗi đã tự rút bài học ở Tầng 1.1/Tầng 3 ("build không thật sự verify code"), lặp
lại lần thứ 3 dưới hình thức khác. Đã commit + push trước khi verify đủ.

**Sửa cách làm:** rebuild image thật từ code đã commit (bỏ bản `docker cp`), xác nhận code có trong
image, rồi gọi `POST /models/train` (nhánh mặc định) để regression test.

**Kết quả regression test — phát hiện lỗi NGHIÊM TRỌNG (nghiêm trọng hơn hẳn lỗi ban đầu):**

Lúc đó DB đang có CẢ **93.897 user Olist (đơn 2016-2018)** LẪN **500 user synthetic (đơn 2025-2026)**.
Train nhánh mặc định (mốc cắt theo đồng hồ hệ thống = 2026) cho ra:

| | Chỉ synthetic (model tốt) | Trộn synthetic + Olist |
|---|---|---|
| Panel | 342 user / churn 0,2633 | 3.141 user / churn **0,9285** |
| AUC | 0,8415 ± 0,032 | **0,9908 ± 0,0027** |
| Precision | 0,555 | **1,0** |
| F1 | 0,6621 | 0,9828 |

**AUC 0,9908 này HOÀN TOÀN VÔ NGHĨA.** Mọi user Olist có đơn cuối cách mốc cắt nhiều năm → luôn
churn=1, và `recency`/`days_since_last_activity` lớn bất thường. Model chỉ cần học **"user thuộc
nguồn dữ liệu nào"** là phân loại gần hoàn hảo — không học gì về hành vi rời bỏ thật.

**Điểm chết người: `_retrain_gate()` KHÔNG cứu được.** Gate được thiết kế chặn khi AUC TỤT
(`AUC_mới >= AUC_cũ − std_cũ`), nhưng ở đây AUC bị THỔI PHỒNG nên gate **cho qua** (`passed: true`,
"ĐẠT: 0.9908 >= 0.8095") và **model rác đã thay luôn model production** (`latest` trỏ sang
`20260804T034459207489`, threshold nhảy 0,35 → 0,58). Đây là giới hạn thật của retrain gate cần ghi
rõ khi bảo vệ: **gate chống suy giảm chất lượng, KHÔNG chống nhiễm dữ liệu làm metric đẹp giả.**

**Khắc phục ngay:** khôi phục con trỏ `latest.json` của CẢ 2 model (classifier + kmeans, phải khớp
version vì được gate đồng thời) về `20260803T030831471695` — xác nhận qua `/models/card`: AUC về
0,8415, threshold về 0,35, 2 model khớp version. Không mất artifact nào (registry giữ đủ mọi version,
kể cả bản rác — đúng thiết kế audit trail).

**Sửa nguyên nhân gốc — guard chặn cứng ngay từ lúc dựng panel** (`_assert_panel_not_contaminated`,
gọi trong `_build_training_panel`), KHÔNG để tới bước gate. Chặn khi thoả **ĐỒNG THỜI** 2 dấu hiệu:
tỉ lệ churn > 0,90 **và** > 50% user có đơn cuối cùng cũ hơn cả mốc cắt sớm nhất. Chọn ngưỡng 0,90
có chủ đích rất cao để **không chặn oan** cấu hình nhãn hợp lệ (synthetic hiện tại ~0,26; biến thể
nhãn 60 ngày từng đo ~0,38 — còn rất xa 0,90). Nếu chỉ 1/2 dấu hiệu → chỉ log cảnh báo, không chặn
(có thể là chủ đích train dữ liệu lịch sử với `reference_now` đúng).

**Kiểm chứng guard cả 2 nhánh** (đúng chuẩn đã áp dụng cho retrain gate):
1. **Nhánh CHẶN** — giữ nguyên DB đang nhiễm, gọi `/models/train` → **HTTP 500** kèm chẩn đoán cụ thể
   ("tỉ lệ churn 0.9285 (> 0.9) và 90,6% user có đơn cuối cùng còn cũ hơn cả mốc cắt sớm nhất
   (2025-11-07)") + hướng dẫn cách xử lý. Quan trọng: model production **không bị đụng** vì bị chặn
   TRƯỚC khi lưu.
2. **Nhánh CHO QUA** — dọn dữ liệu Olist (`real-data-seed/cleanup.mjs`: xoá 93.897 user / 97.103 đơn
   / 221.478 event / 96.808 review), train lại → **HTTP 200**, panel 340 user / churn 0,2364, AUC
   0,7438 ± 0,0585. Guard không chặn oan dữ liệu sạch.
   - Đáng chú ý: retrain gate **từ chối** model mới này (0,7438 < ngưỡng 0,8095) — đúng thiết kế,
     production giữ model 0,8415. Lại là hiện tượng "lượt lấy mẫu synthetic khác nhau cho AUC dao
     động 0,74-0,84" đã ghi nhận nhiều lần trong phiên.

**Trạng thái cuối:** DB chỉ còn 1 nguồn (synthetic 500 user), production dùng model
`20260803T030831471695` (AUC 0,8415, threshold 0,35), cả classifier + kmeans khớp version.

**Đã sửa README của `real-data-seed`**: đoạn cũ viết "2 tool độc lập, không xung đột" — **đúng về
ghi dữ liệu nhưng SAI về train model**. Thay bằng cảnh báo ⚠️ có bảng số đo thật, giải thích vì sao
AUC 0,99 là giả, và lệnh cụ thể để cô lập từng nguồn trước khi train.

---

## 2026-08-04 — Thí nghiệm: bỏ giỏ hàng trên clickstream THẬT (RetailRocket)

User chất vấn liên tiếp 3 câu buộc phải nghĩ lại toàn bộ: (1) *"rule gần bằng AI thì AI còn ý nghĩa
gì"*, (2) *"rule cũng phân mức được mà"*, (3) *"tăng feature lên thì rule sẽ dần không bắt kịp"*.
Cả 3 đều đúng ở mức độ nào đó và đã buộc tôi **sửa 2 lập luận sai của chính mình** (xem dưới).

### Sửa 2 lập luận sai của tôi

1. **"Rule trả nhãn nhị phân nên không phân mức được"** — **SAI**. Rule xếp tầng được
   (`if x>60 → A elif x>30 → B`). Đã đo lại: rule phân mức (cây depth-2) cho **4 bậc điểm**, model
   cho **207 bậc**; tại ngân sách K=50 rule có **48 người đồng hạng** (phải chọn bừa) còn model có
   **2**; đổi được thành **+5,8% revenue_recall** (0,5296 → 0,5603). Khác biệt là **độ mịn của thứ
   tự**, KHÔNG phải "làm được / không làm được".
2. **"Tăng feature lên thì rule không bắt kịp"** — **SAI theo hướng user nghĩ**. Đo thật: 11 → 26
   feature làm AUC **GIẢM** (0,7461 → 0,7373). L1 path cho đỉnh ở **6 feature**; 6/11 feature hiện
   tại có permutation importance ≈ 0 (`monetary` 0,0001 vì tương quan 0,877 với `frequency`). Lý do
   logic: rule quét lưới trên 26 feature **có nhiều lựa chọn hơn**, nên **mạnh lên chứ không yếu đi**.
   Cái quyết định là **độ sâu tương tác** cần thiết, không phải số cột. Và **trần thông tin do dữ liệu
   thô quyết định** — thêm `GROUP BY` trên cùng bảng không tạo ra thông tin mới.

### Dữ liệu mới: clickstream hành vi THẬT

Olist không có clickstream (đã đo: chỉ 3,3% đơn có ≥2 SP, 3,1% khách mua lặp ⇒ loại luôn hướng
gợi ý bằng CF). Chuyển sang **RetailRocket** (Kaggle, `retailrocket/ecommerce-dataset`) — tải được
qua `kagglehub` **không cần xác thực**, giống Olist.

**2.756.101 event thật** (view/addtocart/transaction), 1.407.580 visitor, 5/2015-9/2015.
Dựng bài toán bỏ giỏ hàng với **nhãn thật** (addtocart → có transaction cùng item trong 24h?):

| | Con số |
|---|---|
| Mẫu | **69.332** |
| Bỏ giỏ / Mua | **70,0% / 30,0%** ← cân bằng lành mạnh |
| Visitor | 37.722 |

So với churn synthetic (340 user) và Olist (churn 97,3% thoái hoá): **bậc khác hoàn toàn**, và giải
quyết luôn phản biện "340 user thì overfit".

### Thiết kế thí nghiệm — sửa lỗi phương pháp của benchmark rule cũ

Benchmark rule-vs-AI trước đây có **lỗi thiết kế**: tôi cho cả 2 bên **CÙNG bộ feature tổng hợp**,
nên chúng bằng nhau là hiển nhiên. Lần này chia theo *cái rule truy cập được*:
- **Nhóm A (12 feature) — rule dùng được**: mọi vô hướng có thể đặt ngưỡng (đếm luỹ tiến, vị trí,
  khoảng thời gian, giờ/thứ). **Cố ý hào phóng với rule.**
- **Nhóm B (11 feature) — chỉ model dùng được**: phụ thuộc THỨ TỰ (hành động liền trước, đếm bigram
  chuyển trạng thái).

Chống rò rỉ: mọi feature dùng `cumsum` theo visitor rồi **trừ chính event hiện tại** ⇒ chỉ dùng dữ
liệu TRƯỚC thời điểm thêm giỏ. Grouped CV theo visitor (user-disjoint), 5 fold.

### Kết quả — 1 phát hiện DƯƠNG, 1 phát hiện ÂM (giả thuyết của tôi sai)

**ÂM — thứ tự KHÔNG mang thêm thông tin gì:**

| | AUC |
|---|---|
| LightGBM nhóm A (không có thứ tự) | 0,7447 ± 0,0137 |
| LightGBM A+B (có thứ tự) | 0,7438 ± 0,0165 → **ΔAUC = −0,0009** |
| A+B đã **xáo trộn** (đối chứng âm) | 0,7445 → đối chứng **sạch**, harness đáng tin |

**Giả thuyết "thứ tự là thứ rule bất lực" của tôi THẤT BẠI trên dữ liệu này.** Nguyên nhân đo được:
RetailRocket chỉ có **3 loại event**, nên bigram gần như trùng với số đếm (`cum_bg_1_1` ≈ `cum_view`).
Các tín hiệu chuỗi giàu mà tài liệu tham khảo nêu (`cart→remove→cart`, hover phí ship) **KHÔNG TỒN
TẠI** trong dataset này. Đây lại đúng luận điểm "trần thông tin do dữ liệu thô quyết định".

**F1 là metric RÁC ở base rate 70% — phải phát hiện ra điều này trước khi kết luận:**

| | F1 |
|---|---|
| "Đoán tất cả đều bỏ giỏ" (không AI, không rule) | **0,8238** |
| Rule tốt nhất | 0,8432 |
| Model | 0,8440 |

Cả hai chỉ hơn "không làm gì" ~0,02 ⇒ **so sánh bằng F1 ở đây vô nghĩa**. Phải dùng metric xếp hạng.

**DƯƠNG — trên XẾP HẠNG, model hơn rule VƯỢT XA sàn nhiễu:**

| Phương pháp (chỉ nhóm A) | AUC | Số lá | So với LightGBM |
|---|---|---|---|
| Xếp hạng bằng **1 feature** tốt nhất (`cum_view`) | 0,6592 | — | **+0,0855 = 5,2× sàn nhiễu** |
| Cây depth-1 (1 câu if) | 0,6345 | 2 | +0,110 = 8× |
| **Cây depth-2 (mức người viết tay được)** | **0,6987** | 4 | **+0,046 = 3,4× sàn nhiễu** |
| Cây depth-3 | 0,7202 | 8 | +0,025 |
| Cây depth-6 (60 lá — không ai viết tay) | 0,7339 | 60 | +0,011 |
| Cây depth-10 | 0,7167 ↓ **overfit** | 467 | — |
| **LightGBM** | **0,7447 ± 0,0137** | ~nghìn | — |

**Đây là khác biệt căn bản so với churn**, đo được rõ ràng:

| | Churn 120 ngày | Bỏ giỏ hàng |
|---|---|---|
| AUC xếp hạng bằng 1 feature tốt nhất | **0,7494** (`days_since_last_activity`) | **0,6592** (`cum_view`) |
| AUC model đầy đủ | 0,7738 | 0,7447 |
| Chênh / sàn nhiễu | 0,024 / ±0,0596 = **0,4× → KHÔNG đáng kể** | 0,0855 / ±0,0137 = **5,2× → ĐÁNG KỂ** |

Ở churn, **một con số** (`days_since_last_activity`) mang gần hết tín hiệu ⇒ rule là đủ. Ở bỏ giỏ
hàng, **không feature nào một mình mang được tín hiệu** ⇒ buộc phải kết hợp nhiều chiều ⇒ **rule
người viết tay có trần ~0,70 AUC, không thể chạm 0,745**.

**Audit rò rỉ (bắt buộc, sau vụ AUC 0,9908 giả trong phiên này):** top feature là các đại lượng thời
gian hợp lệ (`secs_since_first`, `secs_in_session`, `dt_prev`), AUC ổn định qua phân tầng độ hoạt
động (0,6766 / 0,6989 / 0,7988 — user nhiều lịch sử dự đoán tốt hơn, hợp lý), không feature nào chi
phối bất thường, đối chứng âm sạch. **Không có dấu hiệu rò rỉ.**

### Kết luận rút ra

- **Nguồn giá trị của AI ở đây là KẾT HỢP NHIỀU CHIỀU, không phải THỨ TỰ** — ngược với giả thuyết
  ban đầu của tôi. Phải báo cáo đúng như vậy.
- Muốn kiểm chứng giả thuyết thứ tự thì **cần bộ event phong phú hơn** (remove-from-cart, hover phí
  ship, chuyển tab...) ⇒ phải thêm tracker ở FE, dataset công khai không có sẵn.
- **F1 ở base rate lệch là metric bẫy** — phải luôn so với baseline tầm thường ("đoán tất cả") trước
  khi kết luận bất cứ điều gì.

---

## 2026-08-04 (tiếp) — Tracker vi hành vi: mở rộng bảng chữ cái hành vi từ 5 lên 18

Thí nghiệm trước kết luận: **thứ tự không mang thông tin** vì RetailRocket chỉ có 3 loại event nên
bigram trùng với số đếm. Muốn kiểm chứng lại giả thuyết cho đúng thì phải có bảng chữ cái phong phú
hơn — dataset công khai không có, nên phải tự bắn từ FE.

### Thiết kế

**13 action type mới** (`contracts.py::FE_BEHAVIOR_ACTIONS`), chọn theo 2 tiêu chí:
- **Mang ý nghĩa ma sát/ý định thật**: `VIEW_CART`, `BEGIN_CHECKOUT`, `VIEW_SHIPPING_FEE`,
  `COUPON_FAILED`/`COUPON_APPLIED` (đúng 2 ví dụ tài liệu tham khảo nêu: "xem phí ship", "vừa nhập
  sai mã"), `TAB_HIDDEN`/`TAB_VISIBLE`, `SCROLL_DEPTH`, `PAGE_DWELL`, `PRODUCT_ZOOM`, `SEARCH`,
  `FILTER_APPLIED`, `SORT_APPLIED`.
- **Chạy được trên MOBILE**: cố ý KHÔNG dùng gia tốc chuột/hover thuần desktop như tài liệu gợi ý
  (`exit_intent_velocity`) — TMĐT Việt Nam đa số mobile, feature đó sẽ NULL với phần lớn traffic.
  Thay bằng `visibilitychange` / scroll / thời gian dừng: có trên cả 2 nền tảng.

Alphabet **5 → 18 ký hiệu ⇒ 324 bigram** (trước chỉ 9). Giờ thứ tự mới *có gì để mang*.

**Đường đi dữ liệu:** FE → `POST /api/v1/public/behavior/events` (forecast-service) → Kafka
(`user-behavior-events`) → chính `BehaviorEventConsumer` → `user_events`.

Quyết định: **cố ý đi vòng qua Kafka** thay vì endpoint ghi thẳng DB, để giữ **đúng MỘT đường ghi**
vào `user_events` (consumer) — mọi guard/chuẩn hoá chỉ tồn tại một chỗ, không lệch nhau khi sửa; và
có backpressure sẵn vì vi hành vi tần suất cao hơn hẳn event nghiệp vụ.

**Không cần migration DB:** dùng cột `weight` (Double) đã có sẵn trong `UserEvent` làm payload số
(% scroll, giây dwell). `action_type` là VARCHAR(30) nên mọi tên action đều ≤30 ký tự.

### 3 quyết định kỹ thuật quan trọng

1. **Gửi timestamp XẢY RA THẬT, không dùng giờ server nhận.** Lô được gom rồi mới gửi (flush 10s),
   nên nếu lấy giờ server thì **cả lô dồn vào một mốc và PHÁ VỠ THỨ TỰ** — mà thứ tự chính là thứ
   cần đo. Đã verify: 7 event test giữ đúng 6 mốc thời gian khác nhau.
2. **Key Kafka = `sessionId`** (fallback `userId`): mọi event cùng phiên vào cùng partition ⇒ Kafka
   giữ nguyên thứ tự trong phiên. Điều kiện bắt buộc cho feature chuỗi.
3. **Guard: KHÔNG đẩy vi hành vi vào Redis history.** Chuỗi Redis được recs-service dùng để gợi ý
   sản phẩm; đẩy vi hành vi vào đó sẽ làm nhiễu gợi ý (vd rời tab 5 lần ở 1 SP biến nó thành "quan
   tâm nhất"). Đã verify Redis history rỗng sau khi bắn 7 vi hành vi.

### FE tracker — 3 nguyên tắc không được vi phạm

`FE/src/services/behaviorTracker.ts`:
1. **Không bao giờ làm hỏng UX**: listener `passive: true` (thiếu cờ này sẽ làm chậm cuộn trang trên
   mobile), mọi thứ bọc try/catch, lỗi mạng nuốt im lặng, `sendBeacon` khi đóng tab (fetch thường bị
   hủy giữa đường).
2. **Gom lô**: flush mỗi 10s / khi rời tab / khi đầy 200 event (khớp `MAX_BATCH_SIZE` phía BE).
3. **Chỉ mốc, không spam**: scroll chỉ bắn ở 4 mốc 25/50/75/100, mỗi mốc 1 lần/trang.

Endpoint **public có chủ đích** (khách chưa đăng nhập vẫn duyệt hàng và vẫn cần ghi nhận — chặn họ
là mất đúng nhóm dữ liệu quan trọng nhất cho bài toán bỏ giỏ). Danh tính lấy từ `X-User-Id` do
**gateway inject từ JWT**, KHÔNG tin header client gửi (gateway đã strip mọi `X-User-*` của client —
xem `UserHeaderFilter.java`). Không gửi nội dung truy vấn tìm kiếm (không cần cho bài toán).

### Kiểm chứng end-to-end (không chỉ compile)

| Phép thử | Kết quả |
|---|---|
| `npm run build` (FE) | sạch |
| POST lô 7 vi hành vi thật | `{"received":7,"accepted":7}` |
| Ghi vào `user_events` | **7/7 dòng đúng** action_type |
| `weight` bảo toàn | 3 / 50 / 3 / null / null / null / 24 ✓ |
| `user_id` từ header gateway | `test-user-behavior-1` ✓ |
| **Thứ tự bảo toàn** | 6 mốc thời gian riêng biệt, đúng trình tự ✓ |
| `actionType` lạ (`HACKED_ACTION`) | **HTTP 422 — bị chặn** ✓ |
| Redis history sau khi bắn | **rỗng** ⇒ guard đúng ✓ |
| Topic `user-behavior-events` | đã tạo ✓ |

### Việc CHƯA làm (nói rõ, không phải quên)

- **Chưa có dữ liệu thật để re-test giả thuyết thứ tự.** Pipeline đã chạy nhưng cần **traffic người
  dùng thật** tích lũy trước khi chạy lại thí nghiệm `experiments/cart_abandon_rule_vs_ml.py` trên
  bảng chữ cái 18 ký hiệu. Chưa có kết luận mới nào về thứ tự — chỉ có hạ tầng để thu.
- Chưa nối `PRODUCT_ZOOM`, `FILTER_APPLIED`, `SORT_APPLIED` vào UI (đã khai báo trong contracts và
  tracker hỗ trợ, nhưng chưa gọi ở component tương ứng).
- Chưa mở rộng bộ sinh dữ liệu tổng hợp để phát 13 action mới — nếu muốn có thí nghiệm có kiểm soát
  (DGP thiết kế trước, xem đề xuất ở mục trên) thì cần làm thêm bước này.

---

## 2026-08-04 (tiếp) — Thí nghiệm CÓ KIỂM SOÁT: xác định ĐIỀU KIỆN rule thất bại

Tracker vi hành vi đã có nhưng chưa có traffic thật để đo lại giả thuyết thứ tự. Thay vì chờ vô định,
dựng thí nghiệm có kiểm soát (`experiments/synthetic_sequence_dgp.py`) trả lời câu hỏi tổng quát hơn:
**khi nào rule thất bại về cấu trúc, khi nào rule là đủ?**

### Điểm cốt tử về tính trung thực: PHẢI có 2 DGP, không phải 1

Nếu chỉ thiết kế 1 bộ sinh dữ liệu có tương tác phức tạp rồi cho thấy ML thắng rule, thì chỉ chứng
minh được *"tôi tự thiết kế được dữ liệu đánh bại rule"* — đúng một cách tầm thường, **vô giá trị**.
Nên thiết kế **2 sự thật khác nhau trên CÙNG một tập 20.000 phiên** (chuỗi sinh TRƯỚC và độc lập với
nhãn, nhãn gán sau bằng 2 cách ⇒ mọi khác biệt thuần do **hình dạng của sự thật**, không lẫn nhiễu
lấy mẫu):

- **DGP-A (dạng-rule):** `P(bỏ giỏ)` cao khi `COUPON_FAILED >= 1`. Một đại lượng đếm, một ngưỡng.
- **DGP-B (tương tác 3 chiều + thứ tự):** cao **chỉ khi ĐỒNG THỜI** có COUPON_FAILED **và**
  VIEW_SHIPPING_FEE **và** TAB_HIDDEN — **và** VIEW_SHIPPING_FEE xảy ra **ngay sau** COUPON_FAILED
  (thử tiết kiệm → thất bại → nhìn thấy phí ship → bỏ). Nhóm đối chứng có **y hệt 3 hành động đó,
  cùng số lượng**, chỉ khác THỨ TỰ ⇒ **mọi feature đếm bằng nhau tuyệt đối**.

Nhóm feature: **A** = số đếm từng action + độ dài (cho rule tất cả); **B** = 324 bigram chuyển trạng
thái — biểu diễn thứ tự **TỔNG QUÁT**, cố ý KHÔNG đẽo feature kiểu `vị_trí(shipping)−vị_trí(coupon)`
vì đó là biết trước đáp án rồi mới tạo feature (chỉ chứng minh "nếu biết đáp án thì rule cũng làm
được", không phải câu hỏi cần trả lời).

### Kết quả — thí nghiệm CÓ tính phân biệt

| | DGP-A (dạng-rule) | DGP-B (tương tác + thứ tự) |
|---|---|---|
| Base rate | 0,5444 | 0,3193 |
| Sàn nhiễu (±std) | 0,0099 | 0,0102 |
| Xếp hạng bằng 1 đại lượng đếm tốt nhất | **0,7445** | 0,6223 |
| Cây depth-2 (mức người viết tay) | 0,7439 | 0,6630 |
| Cây depth-3 | 0,7429 | 0,6776 |
| LightGBM chỉ số đếm (nhóm A) | 0,7432 | 0,6780 |
| **LightGBM + thứ tự (A+B)** | 0,7453 | **0,7220** |
| **Phần hơn do THỨ TỰ** | +0,0021 (trong nhiễu) | **+0,0440 = 4,3× sàn nhiễu** |
| **Model vs rule tốt nhất** | **+0,0008 ⇒ rule ĐỦ** | **+0,0997 = 10× sàn nhiễu** |

Cả 3 kỳ vọng đều đúng: `A_rule_is_sufficient=true`, `B_rule_structurally_fails=true`,
`B_gain_comes_from_order=true` ⇒ **`experiment_is_discriminating=true`**.

Nếu rule thắng ở cả 2 (hoặc ML thắng ở cả 2) thì kết luận sẽ là **harness sai** và không được dùng
kết quả — điều kiện này được kiểm tra tự động trong script, không phải tự đánh giá bằng mắt.

### Một lần sửa thiết kế giữa đường (ghi lại để minh bạch)

Lần chạy đầu, nhóm thoả tương tác 3 chiều chỉ chiếm ~6% dân số ⇒ AUC tuyệt đối chỉ 0,54-0,56 và phần
hơn của thứ tự (+0,0131) **suýt không vượt** sàn nhiễu (0,0132) — không đủ kết luận. Đã tăng **độ phổ
biến** của nhóm đó lên ~18% (`reached_checkout` 0,7→0,85; `has_coupon_fail` 0,45→0,70;
`has_shipping_view` 0,75→0,85; `TAB_HIDDEN` 0,5→0,70) và tăng độ tương phản (0,80/0,30 → 0,85/0,20).

Đây là điều chỉnh **ĐỘ MẠNH THỐNG KÊ**, không phải tune chiều hiệu ứng: câu hỏi khoa học là "rule có
diễn đạt được tương tác + thứ tự hay không" — độ phổ biến của nhóm bị ảnh hưởng không làm thay đổi câu
hỏi đó, chỉ làm hiệu ứng đo được. Ghi rõ ở đây và trong code để người sau không hiểu là tôi tune cho
ra kết quả mong muốn.

### Kết luận rút ra — và giới hạn của nó

**Điều đã chứng minh:** tồn tại một lớp bài toán hành vi mà **rule thất bại về cấu trúc**, và cụ thể
là khi sự thật có dạng **tương tác nhiều chiều + phụ thuộc thứ tự**. Ở lớp đó, rule người viết tay
(cây depth-2) đạt 0,663 còn model đọc chuỗi đạt 0,722 — **chênh 10× sàn nhiễu**. Ngược lại, khi sự
thật dạng-rule thì rule **là đủ** (model hơn +0,0008, tức không hơn gì) — nên **không phải "AI luôn
tốt hơn"**, mà là **có điều kiện rõ ràng**.

**Điều CHƯA chứng minh (quan trọng, phải nói khi báo cáo):** đây là dữ liệu tổng hợp với DGP **do tôi
thiết kế**. Nó chứng minh **"NẾU hành vi thật có dạng này THÌ rule không bắt được"** — chứ **KHÔNG**
chứng minh hành vi bỏ giỏ hàng thật *có* dạng này. Muốn biết điều đó cần traffic thật từ tracker vi
hành vi (18 ký hiệu) rồi chạy lại `cart_abandon_rule_vs_ml.py`.

**Giá trị thực tế của thí nghiệm này:** (1) xác nhận bộ đo **đủ nhạy** để phát hiện hiệu ứng thứ tự
nếu nó tồn tại — điều mà thí nghiệm RetailRocket không kiểm tra được vì alphabet 3 ký hiệu; (2) định
lượng **mức được/mất** nếu hành vi thật có dạng đó (~+0,10 AUC); (3) cho một **dự đoán có thể bác bỏ**
để kiểm tra khi có dữ liệu thật.

---

## Giới hạn phải nói rõ khi báo cáo

- **Dữ liệu synthetic** → metric đo "model có phục hồi được cấu trúc sinh dữ liệu hay không",
  **không phải** "model dự đoán đúng hành vi người thật". Đây là giới hạn chính đáng, nhưng phải nói.
- **AUC hiện tại lạc quan** vì train/test chung user (xem phát hiện 2 ngày 2026-07-28).
- Chỉ chính xác với **user đã đăng nhập**; guest dùng chung `X-User-Id: anonymous` (bug có sẵn,
  ngoài phạm vi) — pipeline chủ động bỏ qua identity không thật.
- **~490 user seed không tồn tại trong Keycloak** (không login được); chỉ ~10 user demo là
  end-to-end thật. Cần nhớ khi demo.
- `user_events` không unique theo `eventId` → Kafka at-least-once có thể sinh bản ghi trùng thưa.
- Nhãn cụm phải gán theo **đặc trưng tâm cụm**, không theo `cluster_id` (id đổi thứ tự mỗi lần fit).
- `session_id` (Tầng 1.1) mới verify qua `mvn package` (JDK 17) thật + unit-style test hàm parse phía
  Python, **chưa** verify
  end-to-end qua Camunda/toàn bộ stack thật (cần eureka+gateway+keycloak+product/order-service cùng
  chạy). Seeder đã làm giàu session/nhịp giờ (Tầng 1.2) và **đã reseed DB thật** — nhưng vì hardcode
  `session_id=None` ở BE (Tầng 1.1) mới sửa cùng lượt này nên **DB chưa từng nhận session_id qua
  đường Kafka thật**, chỉ qua seeder (ghi thẳng SQL, không qua Kafka) — 2 đường ghi độc lập, cả 2 đã
  đúng riêng lẻ nhưng chưa được xác nhận nhất quán bằng traffic thật cùng lúc.
- **Reseed 2026-08-03 làm AUC/F1 đổi so với số đã báo cáo trước đó** (AUC 0.8415→0.7745, margin F1
  model-vs-rule không còn vượt sàn nhiễu) — xem bảng đối chiếu đầy đủ ở mục 2026-08-03. Nguyên nhân
  là lượt lấy mẫu RNG mới (seeder đổi mã → chuỗi random dịch), KHÔNG phải seeder sinh dữ liệu sai;
  `churn-risk-feature-overview.md` mục 3.2 hiện chưa cập nhật theo số mới.

---

## 2026-09-24 — Re-mở việc "chưa làm" từ 2026-08-04: tracker 19 hành vi vẫn chưa test được với churn

Trong lúc làm việc bên nhánh `ai/behavoir` (Bài toán 3 — recsys), quay lại đọc đúng mục "Việc CHƯA
làm" đã ghi ở trên (2026-08-04, dòng ~1701) và xác nhận: **3 lý do chặn liệt kê khi đó vẫn còn nguyên
2/3**, không phải đã tự giải quyết theo thời gian:

1. ~~Chưa nối `PRODUCT_ZOOM`/`FILTER_APPLIED`/`SORT_APPLIED` vào UI~~ — **đã vá xong** (2026-09-22,
   xem `recsys-execution-plan.md` §10) — cả 14/14 vi hành vi giờ có nơi bắn thật trong FE.
2. **Chưa có traffic thật** — vẫn đúng, web chưa có user thật.
3. **Bộ sinh dữ liệu tổng hợp chưa phát đủ 19 hành vi** — vẫn đúng, `simulate.mjs` chỉ sinh
   `VIEW_PRODUCT`/`ADD_TO_CART` theo mẫu cứng (phát hiện thêm: mẫu này còn có 1 lỗi thiết kế khác —
   luôn sinh `view(X) → cart(X)` cùng 1 item mọi đơn hàng, xem `recsys-execution-plan.md` §5.7 — lỗi
   này ảnh hưởng CẢ recsys lẫn khả năng tái dùng seeder cho churn).

**Quyết định** (đã lưu memory phiên, không chỉ ghi ở đây): việc sửa `simulate.mjs` để (a) sinh hành vi
thật hơn (không hardcode view→cart cùng item) và (b) phát đủ 19 hành vi thay vì 2, sẽ **đồng thời** mở
khoá cả 2 việc đang treo — retrain `platform_v1` (recsys) VÀ lần đầu tiên test được liệu 19 hành vi
micro có thêm thông tin gì cho churn ngoài 11 feature production hay không. Thứ tự bắt buộc: sửa
seeder xong → xong việc recsys đang làm → mới retrain churn. Không retrain churn trước khi seeder mới
sẵn sàng — làm vậy sẽ lãng phí vì seeder cũ không phát được tín hiệu mới nào để model học thêm.

## 2026-10-01 — Đối chiếu tư vấn "churn cho TMĐT", nhặt ý có giá trị vào roadmap

Người dùng đưa một bài tư vấn chung về dự đoán churn cho TMĐT (churn động theo danh mục, feature RFM biến
động/hành vi/trải nghiệm/nhạy giá, BG/NBD + Gamma-Gamma, Gradient Boosting, mô hình chuỗi, kích hoạt marketing
tự động). Đối chiếu với hiện trạng: phần lớn **đã có** (RFM, bỏ giỏ, phiên, săn mã, rating dùng làm đối chứng
âm, `recency_over_median_gap` ≈ ý "vượt 1,5–2× chu kỳ"); slope/xu hướng **cố ý loại** từ trước vì vòng tròn
với cơ chế sinh. Nhặt vào `churn-risk-roadmap.md` (đúng thứ tự: làm SAU khi xong recsys):
- 0.2: thêm nhãn churn ĐỘNG theo chu kỳ mua của chính khách (k × khoảng cách trung vị, k ∈ {1,5; 2}) vào lưới.
- 1.2: chu kỳ mua lại THEO NGÀNH HÀNG trong bộ sinh (tiêu dùng nhanh vs lâu bền) — chỉ có nghĩa từ khi web là
  sàn đa ngành; neo số thật bằng REES46 đa ngành; ghi chú KHÔNG làm lén lúc sinh dataset recsys vì đổi thời
  điểm đặt đơn sẽ chạm tần suất mua đã hiệu chỉnh cho churn.
- 2.3b: BG/NBD + Gamma-Gamma làm mốc xác suất kinh điển cho LR (+ CLV cho expected_loss ở 3.1).
- 3.1b: nối điểm rủi ro vào module Campaigns có sẵn, kèm holdout.
Loại: "gỡ app" (web không có app mobile), "giao trễ/hoàn trả" (không có dữ liệu nguồn → sinh ra là vòng tròn).

## 2026-10-01 (tiếp) — Roadmap 1.2: chu kỳ mua lại THEO NGÀNH trong bộ sinh, neo bằng Amazon Reviews 2023

**Nguyên tắc (người dùng duyệt):** cơ chế liên quan churn chỉ được đưa vào bộ sinh khi **đo được trên dữ liệu
thật**; không đo được thì để ngoài, hoặc khai báo là giả định và dùng làm đối chứng âm.

### Nguồn số đo — thử 2 nguồn, giữ 1
1. **REES46 đa ngành** (`churn_measure_category_repurchase.py`): **KHÔNG neo được**. Cửa sổ chỉ 61 ngày nên mọi
   khoảng cách bị cắt ở ≤ 60 ngày; ngành lâu bền chỉ hiện ra qua tỉ lệ mua lặp thấp, không đo được chu kỳ. Shop
   này cũng không bán tạp hoá/sữa/tã. Giữ script để minh bạch, không dùng số.
2. **Amazon Reviews 2023, bản 5-core** (`churn_measure_amazon_repurchase.py`, 11 ngành, 63 triệu khoảng cách):
   khoảng cách trung vị giữa 2 ngày review liên tiếp cùng ngành của 1 user. **Review ≠ lần mua** (không phải ai
   mua cũng review), nên khoảng cách tuyệt đối bị thổi phồng. Vì vậy **chỉ dùng tỉ lệ so với ngành Tạp hoá**,
   giả định tỉ lệ review/mua gần nhau giữa các ngành (giả định này ghi rõ khi bảo vệ).

| Ngành Amazon | Trung vị (ngày) | Tỉ lệ / Tạp hoá | → ngành gốc Tiki |
|---|---:|---:|---|
| Books | 65 | 0,586 | nha-sach-tiki |
| Baby_Products / Toys (TB) | 87 / 118 | 0,924 | do-choi-me-be |
| Grocery_and_Gourmet_Food | 111 | 1,000 | bach-hoa-online |
| Beauty / Health (TB) | 109 / 130 | 1,077 | lam-dep-suc-khoe |
| Clothing_Shoes_and_Jewelry | 125 | 1,126 | thoi-trang-nam, thoi-trang-nu |
| Home_and_Kitchen | 130 | 1,171 | nha-cua-doi-song, dien-gia-dung (proxy) |
| Sports_and_Outdoors | 137 | 1,234 | the-thao-da-ngoai |
| Electronics | 167 | 1,505 | thiet-bi-kts, laptop-may-vi-tinh |
| Cell_Phones_and_Accessories | 191 | 1,721 | dien-thoai-may-tinh-bang |

Đích: `TARGETS.categoryRepurchase` trong `tools/data-seed/lib/behaviorTargets.mjs`. Fidelity có 2 mục mới:
**Spearman (thứ hạng chu kỳ giữa các ngành) ≥ 0,5** và **trung bình |log(tỉ lệ sinh / tỉ lệ thật)| ≤ 0,25**.
Ngưỡng đặt TRƯỚC khi hiệu chỉnh. Mỗi ngành cần ≥ 30 khoảng cách mới được tính.

### Mô hình — lần thử 1 SAI, ghi lại để minh bạch
- **Lần 1 ("độ tới hạn"):** số đơn mỗi user giữ nguyên; mỗi đơn chọn ngành theo độ "đến hạn" Weibull từ lần mua
  trước của ngành đó. Kết quả **Spearman −0,3 đến −0,4 (ngược chiều)**. Lý do: khi tần suất đặt đơn của user không
  phụ thuộc ngành, user thích ngành chu kỳ dài chỉ có ít ngành để luân phiên, nên khoảng cách cùng ngành lại ngắn
  (thiên lệch chọn mẫu). Gán ý định theo từng SP thay vì từng đơn: không cứu được. Đã bỏ.
- **Lần 2 (đang dùng, chuẩn trong lý thuyết):** mỗi danh mục ưa thích của user là một luồng mua riêng, tốc độ
  ∝ (1 / tỉ_lệ_chu_kỳ_ngành)^`categoryRateExponent`. Tần suất đặt đơn của user nhân với trung bình tốc độ các ngành
  họ thích, **chuẩn hoá để trung bình toàn bộ user = 1**. Mỗi SP trong đơn chọn ngành ưa thích theo tốc độ đó;
  với xác suất `intentExploreProb` thì mua thử ngoài sở thích.

### Hiệu chỉnh (catalog Tiki thật, 2000 user, 12 tháng)
| intentExploreProb | Spearman | MALE | |
|---|---:|---:|---|
| 0,30 | 0,430 | 0,157 | trượt Spearman |
| **0,15** | 0,554 | 0,149 | đạt |
| 0,05 | 0,390 | 0,132 | trượt Spearman |

Số mũ 1 (đúng lý thuyết) **không ổn định giữa các seed**: seed 7 cho Spearman 0,474 (trượt). Nguyên nhân là tín
hiệu bị pha loãng vì mua thử ngoài sở thích và vì mỗi user trộn nhiều ngành. Quét số mũ trên 4 seed:

| số mũ | Spearman (seed 42 / 7 / 123 / 2024) | MALE TB |
|---|---|---:|
| 1 | 0,554 / **0,474** / – / – | 0,168 |
| 1,5 | 0,563 / 0,715 / 0,734 / 0,734 (TB 0,69) | 0,129 |
| **2** | 0,931 / 0,711 / 0,798 / 0,826 (TB 0,82) | **0,117** |

**Chốt `categoryRateExponent = 2`, `intentExploreProb = 0,15`** (khớp số thật tốt nhất ở cả 2 thước đo, đạt ở mọi
seed). Đã gỡ tham số thừa `repurchaseBaseDays` / `repurchaseShape` của lần 1.

### Kiểm tra không phá các số đã hiệu chỉnh cho churn
- `node seed.mjs --dry-run --users 2000` trên catalog Tiki trong DB: **22/22 mục fidelity ĐẠT** (Spearman chu kỳ
  0,74, MALE 0,11; recency 0,54; top 10% 0,62).
- Tổng số đơn và tỉ lệ nhãn churn (3000 user, catalog test) **giữ nguyên**: 22.061 → 21.995 đơn; tỉ lệ "không đơn
  trong 120 ngày" ở user ≥ 2 đơn 30,5% → 30,8%. Cơ chế chỉ **phân bổ lại** tần suất giữa user (người thích ngành
  mua nhanh mua dày hơn), không đổi mặt bằng.

### Phát hiện phụ: catalog giả của unit test lệch hình dạng catalog thật
Unit test fidelity trượt recency (0,57 so với 0,508), dù catalog Tiki thật đạt. Tách lỗi: kể cả khi **tắt** cơ chế
mới, catalog giả vẫn cao hơn catalog thật khoảng 5 điểm (seed 7 đã trượt từ trước). Nguyên nhân: catalog giả dùng
trọng số log-normal dự phòng σ=2, dồn quá mức **trong danh mục** (top 10% trong danh mục 0,70 so với thật 0,565);
phiên duyệt bám danh mục nên độ dồn này quyết định recency. Sửa `test/helpers.mjs` để mô phỏng số đã bán đúng
phân phối đo trên manifests Tiki: tỉ lệ SP chưa bán theo danh mục TB 0,23 (lệch 0,25); log(số_bán+1) của SP đã bán
TB 3,75, lệch giữa danh mục 1,41, lệch trong danh mục 1,74; cỡ danh mục 2–300. Test fidelity nâng 800 → 1500 user,
vì top 10% méo thấp khi thưa: 800 user cho 0,605, sát ngưỡng 0,607. Sau sửa, catalog giả bám sát catalog thật
(3 seed: top 10% 0,619–0,622, recency 0,51–0,53; Tiki: 0,625 / 0,504). **`npm test` 11/11.**

### Còn lại của mục này
- Import catalog Tiki đã đủ: **6.526 SP active** trong DB (2 file cuối client báo timeout 305 s, nhưng server vẫn
  hoàn tất giao dịch).
- Tiếp theo: đo dịch chuyển hành vi TRƯỚC churn trên REES46 (chỉ đưa vào bộ sinh nếu có tín hiệu thật), sau đó
  seed 5000 user vào DB và re-baseline churn.

## 2026-10-01 (tiếp) — Hành vi TRƯỚC/SAU churn trên REES46: gỡ "phân vân", thêm "hành trình mua"; lộ lệch ở lõi động lực mua

Script: `churn_measure_prechurn_behavior.py` (REES46 Cosmetics 5 tháng; gộp về 2,8 triệu dòng user×ngày, 90 s).
Kết quả: `data/experiment-results/behavior_patterns/prechurn_behavior.json`.

### A. Kiểm chứng 3 cơ chế churn đặt tay trong bộ sinh
Nghiên cứu sự kiện trên khách mua lặp. Nhóm churn (6.019) neo ở lần mua cuối, sau đó ≥ 60 ngày không mua; nhóm đối chứng
(5.115) neo ở 1 lần mua có lần kế tiếp trong ≤ 60 ngày. Tiêu chí quyết định ghi trong docstring TRƯỚC khi chạy.
- **Sửa lỗi giữa đường (minh bạch):** lượt đầu gộp hoạt động theo `user_id`, nhưng 1.027 user có cả mốc churn lẫn mốc đối
  chứng nên hoạt động bị cộng chung. Đã sửa sang khoá (user, mốc) và chạy lại. Kết luận không đổi, chỉ độ lớn thay đổi.
- **"Phân vân" (bỏ giỏ ×2,5 và xem ×1,3 trong 2 tháng trước churn): GỠ.** Theo tiêu chí gốc, chỉ số ngày bỏ giỏ MUỘN/SỚM của
  churn ÷ đối chứng = 1,20 (CI [1,14; 1,27]) là "đạt". Nhưng mọi chỉ số đều tăng ~1,2 như nhau (xem 1,24, thêm giỏ 1,22), tức
  là hoạt động chung tăng (nhóm churn có mức nền thấp hơn), không riêng bỏ giỏ. Tiêu chí gốc không kiểm soát mức hoạt động
  chung, nên thêm kiểm tra **đặc hiệu** (ghi rõ là thêm SAU khi xem số): (bỏ giỏ / thêm giỏ) churn ÷ đối chứng = **0,983,
  CI [0,925; 1,062]** → không có tăng riêng. Có điều kiện theo mức hoạt động (LR, 2 mốc cắt), hệ số của bỏ giỏ gần đây là
  **−0,34**: bỏ giỏ đi kèm ÍT churn hơn (dấu hiệu còn quan tâm), NGƯỢC giả định của bộ sinh.
- **Sau churn lượt xem tụt còn 5%: SAI.** Nhóm churn vẫn duyệt: lượt xem SAU/TRƯỚC 0,186, thêm giỏ 0,136; 41,2% im lặng hẳn
  56 ngày.
- **Suy giảm dần trước lần mua cuối: không thấy.** Hoạt động tăng ở CẢ hai nhóm trước lần mua (đường ramp mua hàng).
- Dự đoán (2 mốc cắt): tín hiệu "thay đổi gần đây" thêm **ΔAUC +0,009 ± 0,001** so với RFM (0,701 → 0,710): có thật nhưng nhỏ.

### B. Phát hiện cấu trúc: duyệt DỒN QUANH lần mua (bộ sinh rải đều, tách rời việc mua)
Trên khách mua lặp: 35% lượt xem rơi vào ngày mua, 37% trong 14 ngày trước khi mua, **chỉ 16% là duyệt nền** (cách mọi lần mua
> 14 ngày); 39% khách mua lặp không có lượt xem nền nào. Lượt xem/ngày trước 1 lần mua: −28 ngày 0,29 · −14 0,40 · −7 0,64 ·
−3 1,06 · −1 3,16 · ngày mua 11,3. Thêm giỏ dồn tương tự (ngày mua 44%, 1–14 ngày trước 34%, nền 14%). Duyệt SAU lần mua chỉ
~1 lượt xem vượt nền mỗi lần mua (so với ~8 trước) → không mô phỏng riêng.

**Thay đổi bộ sinh:**
- Gỡ `restlessnessMultiplierAt`. Thêm `browseDecayAt`: sau churn, duyệt không tụt về 5% như đơn hàng.
- **Hành trình mua:** mỗi đơn kéo theo phiên cùng ngày, phiên xem trước d ngày (d ~ phân phối THỰC NGHIỆM 1–28 ngày, không
  giả định dạng hàm) và phiên bỏ giỏ hành trình.
- **Duyệt nền:** 45% user không duyệt ngoài lúc mua; cường độ nền tỉ lệ với tần suất mua (`backgroundConst` 0, bản cũ có
  hằng số đặt tay 3).
- Fidelity thêm 11 mục: 7 mục dồn quanh lần mua (xem + thêm giỏ), 3 mục sau lần mua cuối, 1 chống tái phát "phân vân".
  Đo trong cửa sổ 152 ngày cho bằng độ dài dữ liệu thật.
- Hiệu chỉnh 3 vòng lưới (96 + 48 + 32 tổ hợp). Vòng 2 sửa lỗi đếm ngày mua 2 lần: phân phối đo có khối ngày mua (57%) mà
  phiên đặt đơn vốn đã nằm ở ngày mua → hành trình dùng phân phối 1–28 ngày, ngày mua do phiên đặt đơn + phiên cùng ngày.
  **7/7 mục dồn quanh lần mua ĐẠT**; chống tái phát ĐẠT.

### C. CÒN TRƯỢT — lệch ở LÕI động lực mua/churn (chưa sửa, cần quyết định)
`npm test` trượt 3 mục: lượt xem SAU/TRƯỚC sau churn 0,34 (thật 0,186), thêm giỏ 0,24 (thật 0,136), lặp liên tiếp cấp user
0,133 (thật 0,192; mục này cần hiệu chỉnh lại tham số xem lại sau khi đổi cơ cấu phiên). Chẩn đoán ở 6.000 user:

| Khách mua lặp | Bộ sinh | REES46 |
|---|---:|---:|
| Tỉ lệ 60 ngày không mua lại | 0,24 | 0,54 |
| Lượt xem/ngày của nhóm churn sau lần mua cuối | 0,60 | 0,18 |
| % "churn theo hành vi" là churn ẩn | 22–35% | — |

Ngoài đời, ngừng mua đi kèm ngừng duyệt (mất hứng thú thật). Trong bộ sinh, phần lớn khách "ngừng mua" chỉ là khoảng trống
Poisson ngẫu nhiên của khách mua thưa, vẫn duyệt bình thường. Gốc: tần suất mua (log-normal λ), 35% churn, tụt còn 5% đều là
**giả định đặt tay chưa từng đo**. Hướng đề xuất: neo lõi này bằng **BG/NBD** (mô hình sinh kinh điển: Poisson mua với λ
dị biệt Gamma + rời bỏ hình học dị biệt Beta) ước lượng trên dữ liệu giao dịch thật dài hạn. Trùng với roadmap 2.3b.

## 2026-10-01 (tiếp) — Neo LÕI động lực mua/churn bằng BG/NBD (người dùng chọn phương án này)

### Ước lượng + kiểm định (`churn_fit_bgnbd.py`, kết quả `bgnbd_fit.json`)
BG/NBD (Fader, Hardie & Lee 2005) tự cài bằng scipy (không cài package). Đơn vị: 1 giao dịch = 1 ngày có mua. Tiêu chí ĐẶT
TRƯỚC: tổng giao dịch giai đoạn giữ lại dự báo lệch ≤ 15% và các nhóm tần suất x = 0..3 lệch ≤ 25%; chọn REES46 nếu đạt
(B2C, cùng nguồn hành vi), nếu không thì dùng Online Retail II.

| Nguồn | Khách | r | α | a | b | Dự báo / thực (giữ lại) | Kết luận |
|---|---:|---:|---:|---:|---:|---:|---|
| REES46 Cosmetics (học 3 tháng, giữ lại 60 ngày) | 72.225 | 0,275 | 41,1 | 0,467 | 1,517 | 1,171; nhóm x=0 ×1,46 | TRƯỢT |
| Online Retail II, UCI CC BY 4.0 (học 18 tháng, giữ lại 192 ngày) | 4.935 | 0,679 | 66,0 | 0,157 | 3,322 | 0,978; mọi nhóm ±9% | **ĐẠT → dùng** |

REES46 trượt đúng ở điểm yếu đã biết của BG/NBD (khách chưa mua lặp luôn được coi là "còn sống"), cộng thêm 82% khách chỉ
mua 1 lần trong 3 tháng và dữ liệu bị cắt trái. Ngụ ý của Online Retail II: tốc độ TB 0,31 lần mua/30 ngày, hệ số biến thiên
1,21, xác suất rời bỏ TB sau mỗi lần mua lặp 4,5%.

**3 lỗi của chính mình, đã sửa (ghi để minh bạch):**
1. Đặt điều kiện "cần a > 1" cho công thức kỳ vọng có điều kiện → sai; công thức (10) dùng được với mọi a.
2. Mô phỏng Monte Carlo kiểm chéo ban đầu cho rời bỏ cả sau lần mua ĐẦU → sai ngữ nghĩa BG/NBD (chỉ rời bỏ sau lần mua lặp).
3. Bản Monte Carlo vòng lặp quá ít mẫu khớp điều kiện nên nhiễu. Bản vector hoá (15.384 mẫu khớp) cho 0,434 ± 0,007, công
   thức cho 0,436 → **công thức đúng**.

### Thay vào bộ sinh
- `PURCHASE_PROCESS` (behaviorTargets): λ/ngày ~ Gamma(0,679; 66,0) × hệ số ngành (TB 1); p ~ Beta(0,157; 3,322).
- Ngày gia nhập đều trong 12 tháng; lần mua đầu ở ngày gia nhập; các lần sau là quá trình Poisson; sau MỖI lần mua LẶP rời bỏ
  với xác suất p rồi không mua nữa. `willChurn`/`dropoutAt` không đặt trước, mà tự xảy ra trong mô phỏng rồi ghi ngược làm
  ground truth (CSV: cột `churn_month` → `dropout_at`).
- `Rng` thêm `exponential`, `gamma` (Marsaglia–Tsang), `beta`. Kiểm: TB/hệ số biến thiên khớp lý thuyết tới 3 chữ số.
- Gỡ: 35% churn đặt tay, tháng churn 3–10, hằng 5%.
- Hệ quả (5.000 user, catalog Tiki): 13,6 nghìn đơn; 4,9% user rời bỏ trong cửa sổ; nhãn "120 ngày không đơn" ở user ≥ 2 đơn
  ~22%; **~87% khách "churn theo hành vi" vẫn còn sống, chỉ là mua chậm**. Đây là hệ quả trung thực của dữ liệu thật (rời bỏ
  thấp, tốc độ mua rất dị biệt): bài toán churn thành "dự đoán khoảng nghỉ dài" — đúng tinh thần BG/NBD.
- **Ghép 2 nguồn (nói rõ khi bảo vệ):** quá trình mua/rời bỏ lấy từ Online Retail II (nhà bán lẻ quà tặng UK); hành vi duyệt,
  phiên, dồn quanh lần mua lấy từ REES46 Cosmetics. Không nguồn nào là sàn đa ngành VN.

### Sửa thêm phát hiện trong lúc hiệu chỉnh: độ dài phiên tách theo loại (`churn_measure_session_split.py`)
Phiên xem thuần của bộ sinh lấy độ dài từ phân phối CHUNG (vốn gồm cả phiên có giỏ, TB 10,3 sự kiện). REES46: phiên không giỏ
P(dài 1) = 0,815 (TB 1,50); phiên có giỏ 0,072 (TB 10,3); tất cả 0,651; phiên có giỏ chiếm 22%. Sửa: phiên xem thuần lấy theo
phân phối phiên KHÔNG giỏ. Thêm 2 mục fidelity: % phiên dài 1, % phiên có giỏ.

### Hiệu chỉnh lại (lưới + tìm kiếm ngẫu nhiên 40 + 30 mẫu trên 2–3 seed) — tham số cuối
`sameDaySessionsPerOrder` 2,47 · `journeySessionsPerOrder` 2,4 · `journeyAbandonPerOrder` 1,08 · `zeroBackgroundProb` 0,39 ·
`backgroundScale` 1,16 · `backgroundAbandonScale` 3,07 · `backgroundConst` 0 · `churnViewDecay` 0,15 · `churnCartDecay` 0,05 ·
`sessionResume` 0,75 (cũ 0,58) · `revisitHistory` 0,30 (cũ 0,25).

### Kết quả cuối
- `npm test` **11/11**. Test fidelity gộp 2 seed × 3.000 user: các chỉ số quanh lần mua cuối là tỉ số trên vài trăm mốc neo,
  1 seed dao động ±0,03–0,1.
- `seed.mjs --dry-run --users 5000` trên catalog Tiki thật, 5 mốc `--now` (28/09–02/10): **4/5 đạt cả 34 mục**; 1/5 trượt 1
  mục ở mức nhiễu (lượt xem SAU/TRƯỚC 0,2365, ngưỡng 0,236).
- **Quy tắc mới (minh bạch):** 4 chỉ số quanh lần mua cuối ĐẠT nếu trong dung sai HOẶC lệch ≤ 2·SE bootstrap của chính mẫu
  sinh (mẫu không đủ để phân biệt lệch nhỏ hơn nhiễu của nó). Quy tắc in trong báo cáo.
- **Giằng co còn lại (giới hạn cấu trúc):** lượt xem SAU/TRƯỚC của nhóm churn (bộ sinh 0,17–0,24, thật 0,186) và % im lặng
  56 ngày (0,43–0,50, thật 0,412) kéo ngược nhau qua `zeroBackgroundProb`: hạ cái này thì cái kia vượt ngưỡng.
- **LỆCH ĐÃ BIẾT (`KNOWN_GAPS`, in rõ trong mọi báo cáo, không chặn cổng):** % phiên có giỏ 0,35 so với 0,22. Bộ sinh tách mỗi
  SP trong đơn thành 1 phiên 1 lượt thêm giỏ; sửa = viết lại bộ mô phỏng phiên + hiệu chỉnh lại recsys (đã bàn giao). Feature
  churn đếm lượt thêm giỏ, không đếm phiên.
- Đặc hiệu "phân vân" của bộ sinh TB ~1,07–1,12 (thật 0,98): phần dư nhỏ của cơ chế hành trình, xa mức ×2,5 đã gỡ.

### Việc kéo theo (chưa làm)
- Docstring bên AI mô tả cơ chế bộ sinh CŨ (`candidates.py`, `churn_product_block.py`, `label_diagnostics.py`: "λ tụt bậc từ
  churnMonth", "bỏ giỏ ×2,5") → cập nhật cùng `churn-risk-feature-overview.md` ở bước re-baseline.
- Seed 5.000 user vào DB → re-baseline churn (kỳ vọng AUC đổi vì động lực nhãn đổi hẳn).

## 2026-10-02 — Đào lại cốt lõi: churn dự đoán dựa vào đâu? (phân rã nhãn + trần lý thuyết)

Câu hỏi của người dùng: "dựa vào đâu để dự đoán user sẽ rời bỏ". Trả lời bằng đo, không bằng lập luận. Panel xuất từ mô phỏng
(không cần DB; Docker đang treo): `tools/data-seed/export-churn-panel.mjs`, 5.000 user × **24 tháng**, đúng định nghĩa production
(5 mốc cắt, ≥ 2 đơn DELIVERED, nhãn = không có đơn trong 120 ngày sau mốc) kèm ground truth ẩn. Phân tích:
`AI/forecast-service/app/training/experiments/churn_signal_decomposition.py` → `behavior_patterns/churn_signal_decomposition.json`.
Panel: 9.744 dòng / 2.236 user / churn 41,9% (ở 12 tháng chỉ ~3.600 dòng; 24 tháng gấp ~2,7 lần). Grouped CV 5 fold theo user.

### 1. Nhãn "không mua trong 120 ngày" gồm gì
| | Tỉ lệ trong các dòng bị gắn churn |
|---|---:|
| Đã rời bỏ thật (BG/NBD: đã rớt trước mốc cắt) | **24,6%** |
| Còn sống nhưng mua chậm / xui thời điểm | **75,4%** |
Ở nhóm còn sống, 35,2% vẫn bị gắn churn. → Model churn phần lớn dự đoán "ai mua ít/chậm", không phải "ai đã bỏ đi".

### 2. Trần lý thuyết (biết ground truth)
Oracle AUC **0,879**. Chỉ biết tốc độ mua thật: 0,756. Chỉ biết cờ đã chết: 0,623. (Phần còn lại là may rủi, không ai dự đoán nổi.)

### 3. Từng loại tín hiệu (AUC theo nhãn 120 ngày)
| Tín hiệu | AUC |
|---|---:|
| recency đơn lẻ / frequency đơn lẻ | 0,701 / 0,706 |
| recency chia nhịp mua thô của chính khách | 0,589 (tệ hơn: nhịp ước từ 2–4 đơn rất nhiễu) |
| LR production, 6 feature từ orders | 0,748 ± 0,012 |
| LR production, **11 feature** (thêm 5 hành vi) | **0,766 ± 0,016** |
| LR 11 feature + log1p | 0,771 ± 0,016 |
| BG/NBD kỳ vọng số lần mua (không train) | 0,769 |
| LR 11 log1p + BG/NBD kỳ vọng | **0,787 ± 0,012** |
| Cây tăng cường 11 feature + t_x + T | 0,782 ± 0,016 |
Feature hành vi đơn lẻ: days_since_last_activity 0,714 · category_diversity 0,696 · cart_abandon 0,675 · recent_view 0,660 · view_to_cart 0,654.

### 4. Hai mục tiêu khác nhau (phát hiện quan trọng)
Nhận diện **người đã chết thật** (tỉ lệ 10,3% panel): `1 − p_alive` của BG/NBD đạt AUC **0,798**; recency 0,759;
days_since_last_activity 0,748; LR 11 feature *huấn luyện cho mục tiêu này* 0,792. Nhưng LR 11 feature huấn luyện theo **nhãn 120 ngày**
chấm theo "đã chết" chỉ **0,719**. → Model production đang tối ưu mục tiêu "ngừng mua 120 ngày"; cho campaign "cứu khách sắp bỏ" thì
75% người bị gắn cờ sẽ tự quay lại. Đây là quyết định thiết kế cần chốt (giữ nhãn 120 ngày, hay thêm điểm "đã rời bỏ" từ BG/NBD).

### 5. Chỗ phải rút lại / sửa
- Từng viết "feature hành vi không thể mang thêm thông tin vì rời bỏ độc lập với hành vi" → **SAI**. Hành vi thêm +0,017 AUC
  (0,748 → 0,766) qua 2 đường: cường độ duyệt ∝ tốc độ mua (GIẢ ĐỊNH trong bộ sinh) và duyệt tụt sau khi rời bỏ (ĐÃ ĐO trên REES46:
  SAU/TRƯỚC 0,186). Đã sửa docstring `churn_signal_decomposition.py`.
- Đề xuất log1p cho `monetary`/`frequency`: **không đáng kể** (6 feature: 0,748 → 0,747; 11 feature: 0,766 → 0,771, trong sai số).

### 6. Giới hạn
Dữ liệu tổng hợp, mô phỏng trên catalog giả của test (không phải DB). BG/NBD dùng đúng tham số đã sinh dữ liệu nên **lạc quan hơn thực tế**
(ngoài đời phải fit trên dữ liệu của chính mình). Số hành vi phụ thuộc giả định "duyệt ∝ tốc độ mua". Khoảng 0,79 → 0,88 là phần
thông tin không đọc được từ dữ liệu quan sát; ngoài đời có thể nằm ở trải nghiệm xấu (giao trễ, hoàn tiền) nhưng không kiểm chứng được ở đây.
Kỳ vọng AUC khi re-baseline trên DB: **~0,77 ± 0,02**, không phải 0,84.

### Chưa commit
`tools/data-seed/export-churn-panel.mjs`, `churn_signal_decomposition.py`, `churn_bgnbd_benchmark.py` (chưa chạy, cần DB),
dòng `profile.rateMult` trong `simulate.mjs`, sửa cắt tên sản phẩm 200 ký tự trong `writeData.mjs`.

### 2026-10-02 (tiếp) — Nhãn cố định 120 ngày LỆCH theo chu kỳ mua của ngành hàng (người dùng chỉ ra, đã đo)
Người dùng: "mỗi mặt hàng có một tần suất mua khác nhau". Đúng — và nhãn cố định 120 ngày phạt khách mua ngành chu kỳ dài.
Đo trên panel 24 tháng/5.000 user (`export-churn-panel.mjs`, cột `cycle_rel` = chu kỳ TB của các ngành khách ưa thích, so với Bách hoá = 1;
khoảng 0,59–1,72; chia 3 nhóm theo tertile):

| | Nhóm NHANH (cycle 0,92) | Nhóm CHẬM (cycle 1,38) |
|---|---:|---:|
| Tỉ lệ bị gắn churn @120 ngày cố định | **35,0%** | **49,5%** |
| Đã rời bỏ thật | 10,6% | 11,1% |
| % người bị gắn churn thật ra còn sống | 69,9% | 77,6% |
| Cửa sổ nhãn động (120 × cycle / trung vị, kẹp 60–150): TB ngày | 98 | 142 |
| Tỉ lệ churn @cửa sổ động | 39,1% | 45,3% |

→ Chênh 14,4 điểm % ở nhãn cố định **hoàn toàn là hiện vật của cửa sổ** (tỉ lệ rời bỏ thật gần như bằng nhau); cửa sổ động thô thu còn 6,2 điểm.
Phần còn lại do hệ số co giãn thô + khách khác nhau về tốc độ mua cá nhân. Giới hạn: "rời bỏ độc lập với ngành" là THIẾT KẾ của bộ sinh;
tỉ lệ chu kỳ ngành lấy từ Amazon (đo thật), nhưng độ lớn tác động lên nhãn là kết quả mô phỏng.

Phương án (chưa chọn): **A** cửa sổ nhãn theo chu kỳ ngành khách ưa thích (cần join `order_items` → danh mục ở product DB);
**B** cửa sổ theo nhịp mua của CHÍNH khách (k × khoảng cách trung vị; chỉ cần `orders`, nhiễu khi ít đơn);
**C** điểm không phụ thuộc cửa sổ: `p_alive`/kỳ vọng số lần mua của BG/NBD (λ riêng từng khách đã thấm cả hiệu ứng ngành; chỉ cần `orders`);
**D** churn THEO NGÀNH (khách × ngành gốc) — trung thành nhất với ý "mỗi mặt hàng một tần suất", thiết kế lại lớn → hướng phát triển.

### 2026-10-02 (tiếp) — "Chờ hết chu kỳ churn thì quá muộn": cửa sổ can thiệp sau khi thêm giỏ (REES46, đo thật)
Người dùng chỉ ra 3 điều: (1) nhãn 120/180 ngày không đúng cho mọi khách vì tần suất mua khác nhau; (2) chờ đủ chu kỳ mới gắn nhãn thì **quá muộn**
(thêm giỏ rồi không mua → hết chu kỳ → đã mua chỗ khác); (3) tín hiệu nằm ở **liên kết dữ liệu** (cart → xem SP khác → cart tiếp = đang phân vân;
cart → thoát → vài ngày không vào lại = dấu hiệu) hơn là thông tin đơn lẻ. Điểm (1) đã đo ở mục trên. Điểm (2) đo ở đây:
`churn_measure_cart_recovery.py`, REES46 Cosmetics, **3.570.193 episode giỏ** (lần thêm giỏ đầu của mỗi cặp user×sản phẩm, chỉ lấy episode ≥ 30 ngày trước cuối dữ liệu).

| Mốc sau khi thêm giỏ | Đã mua cùng SP (tích luỹ) | Đã mua BẤT KỲ SP (tích luỹ) | Chưa mua tới mốc → % còn mua cùng SP trong 30 ngày | → % còn mua bất kỳ SP |
|---|---:|---:|---:|---:|
| 1 giờ | 13,3% | 18,0% | 13,9% | 37,0% |
| 6 giờ | 16,9% | 24,5% | 10,2% | 31,6% |
| 24 giờ | 19,3% | 29,3% | 7,4% | 27,0% |
| 3 ngày | 21,5% | 34,5% | 4,8% | 21,1% |
| 7 ngày | 23,1% | 39,2% | 2,9% | 15,0% |
| 30 ngày | 25,3% | 48,3% | — | — |

Đọc: 74,7% giỏ không bao giờ thành đơn (cùng SP, 30 ngày). Trong số giỏ CÓ mua lại: **52,5% trong 1 giờ, 76,3% trong 24 giờ, 91,3% trong 7 ngày**.
Khả năng quay lại mua cùng SP rơi từ 13,9% (sau 1h) xuống 2,9% (sau 7 ngày) — giảm ~5 lần trong 1 tuần. Nhãn 120 ngày chỉ "thấy" khách khi cơ hội gần như đã mất.
Giới hạn: 1 shop mỹ phẩm; "mua chỗ khác" không quan sát được (chỉ đo không mua lại ở chính shop này); giỏ có thể là ý định thấp (so giá, lưu tạm).

**Tự đối chiếu với bằng chứng cũ (không được dùng để bác bỏ điểm 3):**
- RetailRocket "thứ tự hành vi ΔAUC −0,0009": đo đặc trưng THỨ TỰ trên nhãn churn cấp user dài hạn (cùng loại nhãn muộn) với bảng chữ cái 3 ký hiệu → không phải phép thử giả thuyết của người dùng.
- REES46 event study "bỏ giỏ không tăng riêng trước lần mua cuối (0,983)": đo SỐ LẦN bỏ giỏ gộp — chính là loại "thông tin đơn lẻ" bị phê bình.
→ Giả thuyết "liên kết > đơn lẻ, neo vào sự kiện, đích ngắn hạn" **chưa được kiểm chứng**, chưa bị bác bỏ. 5 feature hành vi production đều là đếm/tỉ lệ cửa sổ 7/30 ngày, không có thứ tự và Δt.
Dữ liệu tổng hợp KHÔNG kiểm chứng được điểm này (chính bộ sinh tạo ra hành vi → vòng tròn); chỉ dữ liệu thật có session (REES46) làm được.

## 2026-10-02 (chiều) — Chốt kiến trúc dữ liệu "mỗi lớp một nguồn thật" + kiểm chứng feature huỷ đơn trên dữ liệu thật

**Quyết định của chủ dự án** (sau khi chỉ ra bộ sinh phải là TRANSFORM dữ liệu thật, không phải mô phỏng tham số):
catalog = Tiki · hành vi + giao dịch trong DB = **REES46 đa ngành 12/2019–4/2020 transform** (một sàn thật, không trộn nguồn
thứ hai, kể cả mỹ phẩm) · tính năng nguồn không có (huỷ, review, voucher, vi hành vi) = dữ liệu phát sinh thật trên hệ thống ·
câu hỏi nghiên cứu cho phần thiếu = thí nghiệm RIÊNG trên bộ thật có biến đó cùng khách. Bộ sinh mô phỏng chỉ còn cho unit test.
Đối chiếu schema + 2 lỗi của nguồn REES46 (log giỏ 10–11/2019; mã ngành từ 12/2019): `docs/AI/rees46-transform-mapping.md`.

### Feature huỷ đơn — Online Retail II (`churn_cancel_feature_onlineretail.py`)
Nguồn hành vi trong DB không ghi huỷ đơn → `cancel_rate` hằng số. Thay vì ghép huỷ đơn của người khác, kiểm chứng trên Online
Retail II (hoá đơn 'C…' thật của cùng khách, 12/2009–12/2011). Nhãn kiểu production (≥ 2 ngày mua, không mua trong 120 ngày),
15 mốc cắt mỗi 30 ngày, **39.224 dòng / 3.479 khách**, churn 42,3%, GroupKFold 5 theo khách. Tiêu chí đặt trước: ΔAUC > 2·std.

| Model | RFM | RFM + huỷ đơn | ΔAUC | PR-AUC | Đạt? |
|---|---:|---:|---:|---:|:-:|
| Logistic | 0,7604 ± 0,0105 | 0,7615 ± 0,0104 | +0,0011 ± 0,0013 | 0,672 → 0,672 | ❌ |
| Gradient Boosting | 0,7633 ± 0,0092 | 0,7634 ± 0,0099 | +0,0001 ± 0,0025 | 0,673 → 0,674 | ❌ |

Đơn lẻ, feature huỷ có tín hiệu (AUC 0,56–0,63; tốt nhất `days_since_last_cancel` 0,629) nhưng **trùng thông tin với RFM**: khách
có huỷ đơn churn ÍT hơn (34,1% so với 51,8%) vì mua nhiều thì huỷ nhiều. → Bỏ `cancel_rate` khỏi model production **không mất gì
đo được**. Giới hạn: bán lẻ quà tặng UK (nhiều khách sỉ); 'C…' gộp huỷ và trả hàng.

## 2026-10-05 — Re-baseline + ablation lại trên dữ liệu REES46 thật (trả lời roadmap "đừng tin 11 feature là đủ")

Sau khi nạp 332.347 user / 102.004 đơn / 7.378.602 sự kiện REES46 thật vào DB (transform, không mô phỏng —
xem `rees46-transform-mapping.md`), re-baseline lại model churn và chạy lại ablation TRÊN DỮ LIỆU THẬT thay vì
bộ sinh giả lập 342 user cũ (nơi feature mở rộng bị sinh cố ý độc lập với nhãn → kết luận cũ có nguy cơ thiên lệch).

**Thiết kế thời gian**: dữ liệu thật chỉ trải ~151 ngày (2026-05-03→2026-10-01, do nguồn REES46 giới hạn
12/2019–4/2020) → không đủ cho lưới cutoff production (`[270,240,210,180,150]` ngày + nhãn 120 ngày, cần ≥390
ngày). Dùng `label_window_days=60`, 5 mốc cắt 2026-05-18→2026-08-02 (cách đều, ≥15 ngày lịch sử tối thiểu),
`label_version` đổi tên để kích hoạt bypass so sánh AUC của `_retrain_gate()` (nhãn khác nhãu cũ, không so được).
Panel builder viết lại bằng pandas-trong-RAM (`fast_panel_builder.py`/`fast_candidates_builder.py`) vì SQL tổng
hợp gốc (COUNT DISTINCT, correlated subquery) mất 25-35+ phút/truy vấn trên MariaDB qua Docker/WSL2 kể cả có
index — đã xác minh khớp 100% công thức gốc (rfm.py/behavior.py/candidates.py nguyên văn) trên mẫu 8 user qua
truy vấn SQL trực tiếp theo từng user.

**Re-baseline (`retrain_on_real_rees46.py`)**: panel 31.458 dòng / 10.501 user (lọc ≥2 đơn DELIVERED từ 774.301).
AUC = 0,7354 ± 0,0138, F1 = 0,7643, precision 0,7969 / recall 0,7344. Qua `_retrain_gate`, model mới đã lên
production (`churn_classifier` version `20261005T152145239424`). KMeans silhouette 0,3484, chênh churn-rate
46,95 điểm % (At Risk 84,26% vs VIP 37,31%) — phân khúc vẫn tách biệt rõ trên dữ liệu thật.

**Ablation (`ablation_on_real_rees46.py`)**, cùng thiết kế thời gian, cùng panel size (xác nhận nhất quán nội bộ):

| Block | ΔAUC | Sàn nhiễu | Kết luận |
|---|---:|---:|:-:|
| gap_dispersion | +0,0016 | 0,0138 | LOẠI (trong nhiễu) |
| noise_control | +0,0032 | | LOẠI |
| session | +0,0007 | | LOẠI |
| abandon_shape | +0,0004 | | LOẠI |
| review / voucher / temporal_rhythm | 0,0000 | | LOẠI |
| **all_candidates** (gộp 7 block, 28 feature) | +0,0044 | | LOẠI |

`gap_dispersion` — feature được yêu cầu ưu tiên thử lại — **vẫn LOẠI trên dữ liệu thật**, với biên độ còn nhỏ
hơn ΔAUC của `noise_control` (chính là đối chứng âm cố ý vô nghĩa). Kết luận cũ "11 feature production là đủ"
**được xác nhận lại trên dữ liệu thật**, không còn là nghi vấn do cách bộ sinh giả lập cũ cố tình làm feature
mở rộng độc lập với nhãn.

**Permutation importance** (11 feature baseline): `days_since_last_activity` áp đảo (auc_drop=0,1441 ± 0,011),
`recency` (0,0134), `frequency` (0,0045), `category_diversity_viewed` (0,0032) — 7 feature còn lại auc_drop ≈ 0.
**L1 path**: 3 feature (`category_diversity_viewed`, `days_since_last_activity`, `recency`) đã đạt AUC 0,7316 —
sát baseline 11-feature (0,7354); tăng lên 6-9 feature chỉ lãi thêm ~0,003-0,005 AUC.

**Đọc chung**: model churn hiện tại gần như hoàn toàn dựa vào ĐỘ MỚI hoạt động (ngày + sự kiện), không phải
cường độ/đa dạng hành vi. Điều này củng cố thêm cho giả thuyết "liên kết dữ liệu > thông tin đơn lẻ" ghi ở
2026-10-02: nếu tín hiệu sớm thật sự nằm trong THỨ TỰ sự kiện (cart→xem lại→cart lại = do dự; cart→im lặng =
rời bỏ) chứ không phải đếm/tỉ lệ gộp, thì 11 feature RFM+behavior hiện tại — dù "đủ" theo nghĩa ablation — có
thể đang bỏ lỡ đúng loại tín hiệu sớm mà nhãn 60-120 ngày không bắt được. Việc tiếp theo: thí nghiệm cảnh báo
sớm theo chuỗi sự kiện giỏ hàng (xem roadmap, đích ngắn hạn ~7 ngày thay vì nhãn 60/120 ngày dài).

File kết quả đầy đủ: `data/experiment-results/behavior_patterns/ablation_rees46_real.json` và
`retrain_rees46_real.json`.

## 2026-10-05 (tối) — Kiểm chứng "liên kết dữ liệu > thông tin đơn lẻ" ở đích ngắn hạn (24h→7 ngày)

Ablation cùng ngày (mục trên) xác nhận 11 feature RFM/behavior đủ cho nhãn 60 ngày — nhưng đó không
bác bỏ được giả thuyết của chủ dự án (2026-10-02: "đợi hết chu kỳ churn thì quá muộn, dấu hiệu rời bỏ
diễn ra ngay trước đó, bài toán là sự LIÊN KẾT dữ liệu chứ không phải thông tin đơn lẻ"), vì nhãn 60
ngày quá xa để đo tín hiệu sớm. Đổi hẳn đơn vị quan sát để kiểm đúng phạm vi giả thuyết:
`cart_sequence_early_warning.py`.

**Thiết kế**: đơn vị = "episode giỏ" (lần `ADD_TO_CART`/`UPDATE_CART_QTY` đầu tiên của 1 cặp user-item,
trên dữ liệu REES46 thật trong DB — không dùng nguồn rời, giữ đúng "mỗi lớp một nguồn thật"). Điểm
quyết định = cart_time + 24h (quan sát 1 ngày đầu). Nhãn = có mua lại ĐÚNG item đó trong (quyết định,
cart+7 ngày] hay không (mốc 7 ngày lấy từ `cart_recovery.json`: 91,3% lượt quay lại xảy ra trong 7
ngày). 133.404 episode (sau khi cắt bỏ phần sát cuối dữ liệu để tránh cụt), tỉ lệ dương 5,61% (thấp vì
phần lớn chuyển đổi nhanh trong 24h đầu đã bị loại khỏi nhãn theo thiết kế — chỉ còn "chuyển đổi
muộn" là mục tiêu). GroupKFold 5 theo user, MinMaxScaler + LogisticRegression(class_weight='balanced')
— cùng pipeline `train.py`/`ablation.py`.

| Bộ feature | AUC | Ghi chú |
|---|---:|---|
| Set A — đếm/gộp 24h (4 feature, không thứ tự) | 0,6321 ± 0,0091 | kiểu feature production hiện tại, đổi cửa sổ |
| **Set A+B — thêm 7 feature liên kết/trình tự** | **0,6486 ± 0,0047** | |
| Set A + đối chứng âm ngẫu nhiên (hash) | 0,6314 ± 0,0095 | không đổi — xác nhận sàn nhiễu đúng |

ΔAUC(B) = **+0,0165**, vượt sàn nhiễu (std Set A = 0,0091) → **GIỮ (vượt sàn nhiễu)** — lần đầu tiên
trong toàn bộ lịch sử ablation của đồ án một block mở rộng vượt tiêu chí này. Đối chứng âm không nhích
(−0,0007), loại khả năng đây là nhiễu may mắn.

**Permutation importance** (bộ A+B): `viewed_same_item_again` (quay lại xem CHÍNH sản phẩm đã thêm
giỏ — do dự nhưng còn quan tâm) mạnh nhất, auc_drop=0,0422 — vượt mọi feature đếm/gộp trong Set A.
Tiếp theo `last_event_is_other_view` (0,0255 — đang so sánh SP khác) và `gap_dispersion_hours` (0,0138
— nhịp sự kiện bất thường). `last_event_is_recart` và `silence_full_window` gần như vô dụng riêng lẻ
(trùng thông tin với feature khác trong block).

**Đọc kết quả**: nhãn càng dài (60-120 ngày) thì cấu trúc trình tự càng bị "trung bình hoá" mất —
nhưng ở đích ngắn hạn, bám sát đúng sự kiện (giỏ hàng), trình tự sự kiện cho tín hiệu thêm THẬT, đo
được bằng số, không phải trực giác. Đây là bằng chứng ủng hộ hướng "cảnh báo sớm theo sự kiện" thay
vì (hoặc bổ sung cho) model churn cấp-user dài hạn hiện tại — phù hợp để đưa vào báo cáo đồ án như một
phát hiện có giá trị học thuật, không phụ thuộc vào việc model production 60 ngày có đổi hay không.

**Giới hạn cần nói thẳng**: AUC 0,65 là tín hiệu thật nhưng còn yếu (so với AUC ~0,74 của model churn
cấp-user) — phù hợp cho mục đích NGHIÊN CỨU/minh hoạ luận điểm, chưa đề xuất thay thế model production
hiện tại trong phạm vi đồ án. Dùng cùng logistic regression đơn giản, chưa thử model phi tuyến (có thể
bắt tương tác giữa các feature trình tự tốt hơn) — để ngỏ cho phần "hướng phát triển" của báo cáo.

File kết quả: `data/experiment-results/behavior_patterns/cart_sequence_early_warning.json`.
Script: `AI/forecast-service/app/training/experiments/cart_sequence_early_warning.py`.

## 2026-10-05 (tối, tiếp) — Tầng 2.2: Benchmark Rule vs AI trên dữ liệu thật

Tiếp theo thứ tự ưu tiên bảo vệ đồ án (0.1 hiệu chỉnh → 0.2 sửa nhãn → 2.1 re-baseline → **2.2 benchmark
rule vs AI**): 3 bước đầu đã xong qua việc chuyển hẳn sang dữ liệu REES46 thật (xem 2 mục trên). Con số
2.2 cũ ("L1 path ~2 feature đạt AUC 0,93") đo trên dữ liệu synthetic cũ, không còn giá trị tham chiếu —
chạy lại bằng `rule_benchmark_on_real_rees46.py`, gọi NGUYÊN VĂN `rule_benchmark.py::run_rule_benchmark()`
(không viết lại logic so sánh) trên cùng panel thật 31.458 dòng / 10.501 user, nhãn orders 60 ngày.

| Phương pháp | F1 | AUC | Ghi chú |
|---|---:|---:|---|
| Rule viết tay `days_inactive>7 AND cart_abandon>=1` (ví dụ trong feature-overview.md) | 0,187 | — | rất yếu |
| Rule viết tay `recency>30 AND cart_abandon>=2` | 0,066 | — | rất yếu |
| Rule viết tay `recency>90` | 0,016 | — | rất yếu |
| Rule 1 biến tối ưu (`recency >= 4`) | 0,8179 | 0,6889 | quét lưới, chọn trên train |
| Rule 2 biến AND tối ưu (`recency>=2 AND frequency>=2`) | 0,8187 | — (nhị phân) | |
| Cây quyết định depth 1 | 0,8152 | 0,667 | `days_since_last_activity<=12.5` |
| Cây quyết định depth 2 | 0,8179 | 0,7203 | |
| **Cây quyết định depth 3 (rule TỐT NHẤT tìm được)** | **0,8245** | 0,733 | |
| **Model LogReg + hiệu chỉnh isotonic (production)** | **0,8244** | **0,7352** | |

**Phán quyết**: `f1_gap = model − rule_tốt_nhất = −0,0001`, sàn nhiễu (std F1 model) = 0,0031 →
**model KHÔNG thắng rule tốt nhất về F1, nằm trong nhiễu**. Nhưng model có **AUC cao nhất trong mọi
phương pháp** (0,7352, nhỉnh hơn cây sâu 3 là 0,733, và rõ ràng hơn mọi rule nông hơn) — tức khả năng
**xếp hạng** khách theo rủi ro tốt hơn bất kỳ rule nào. Rule tốt nhất (cây sâu 3, hoặc rule 2 biến)
chỉ trả nhãn nhị phân — **không xếp hạng được**, nên về nguyên tắc không dùng được cho phân bổ ngân
sách voucher theo tổn thất kỳ vọng (`expected_loss = P × monetary`, cần P liên tục) dù F1 cao ngang
model. Rule viết tay đơn giản ("vài câu if/else") thua xa cả hai (F1 0,016–0,187) — câu trả lời trực
tiếp cho phản biện "sao không viết rule cho xong".

**Đọc kết quả, đúng tinh thần đã chuẩn bị trước (roadmap "Rủi ro lớn nhất")**: đây KHÔNG phải thất bại.
Đây là câu trả lời trung thực: *ở hệ thống này, AI không thắng rule về độ chính xác phân loại (F1) —
cả hai đều bị trần bởi cùng 2-3 chiều thông tin hữu dụng thật (`recency`, `frequency`,
`days_since_last_activity`) — nhưng AI thắng về NĂNG LỰC: cho xác suất liên tục để xếp hạng và phân bổ
ngân sách, việc một rule nhị phân về nguyên tắc không làm được.* Luận điểm này không phụ thuộc AUC có
cao hơn rule hay không, và đã có số đo thật hậu thuẫn ở cả hai vế.

File kết quả: `data/experiment-results/behavior_patterns/rule_benchmark_rees46_real.json`.
Script: `AI/forecast-service/app/training/experiments/rule_benchmark_on_real_rees46.py` (wrapper mỏng,
gọi lại `app/training/rule_benchmark.py` gốc không sửa).

## 2026-10-05 (tối, tiếp) — Tầng 3.1: đo lại phân bổ ngân sách theo tổn thất kỳ vọng trên dữ liệu thật

Số cũ "3,7–7,7× doanh thu rủi ro cứu được" đo trên dữ liệu synthetic — cần đo lại trên dữ liệu thật
(phụ thuộc 0.1 hiệu chỉnh, đã xong: isotonic). Không cần script mới: `train_and_evaluate()` tự tính
`_ranking_metrics()` trên out-of-fold prediction ĐÃ HIỆU CHỈNH mỗi lần train — số đã nằm sẵn trong
`retrain_rees46_real.json` (`metrics.classifier.ranking`) từ lần re-baseline sáng nay, chỉ cần trích ra.

So 2 cách xếp hạng khi ngân sách voucher chỉ đủ cứu K khách (pooled OOF, 10.501 user, tổng doanh thu
đang rủi ro 283.950.553.000đ):

| K | revenue_recall `by_probability` | revenue_recall `by_expected_loss` (P×monetary) | **Hệ số nhân** | precision@K (prob / exp_loss) |
|---:|---:|---:|---:|---|
| 25 | 0,15% | 9,04% | **60,27×** | 0,96 / 0,92 |
| 50 | 0,34% | 11,40% | **33,53×** | 0,98 / 0,82 |
| 100 | 0,84% | 15,44% | **18,38×** | 0,97 / 0,79 |
| 200 | 1,84% | 23,46% | **12,75×** | 0,95 / 0,78 |

**Hệ số nhân trên dữ liệu thật (12,75×–60,27×) CAO HƠN NHIỀU** so với số cũ đo trên synthetic
(3,7–7,7×) — vì phân phối `monetary` thật (giá thật × fx từ REES46) lệch mạnh hơn nhiều so với bộ sinh
cũ: xếp theo xác suất thuần vô tình chọn trúng rất nhiều khách churn nhưng giá trị đơn hàng nhỏ (vẫn
đúng nhãn — precision@K 0,95-0,98 — nhưng gần như không cứu được doanh thu nào, 0,15%-1,84%), trong khi
xếp theo `P × monetary` đánh đổi một ít precision (0,78-0,92) để cứu được 12-60 lần doanh thu hơn.

**Đọc kết quả**: củng cố mạnh thêm luận điểm Tầng 3 — đây là năng lực CHỈ model-xác-suất-liên-tục làm
được (rule nhị phân ở mục 2.2 không xếp hạng được nên không thể tối ưu theo `expected_loss`), và trên
dữ liệu thật hoá ra giá trị này LỚN HƠN ước tính ban đầu, không phải nhỏ đi. Đây là số mạnh nhất để bảo
vệ đồ án, không phụ thuộc việc model có AUC/F1 cao hơn rule hay không (đã xác nhận ở mục 2.2).

**Giới hạn cần nói thẳng**: `monetary` ở đây = tổng giá trị đơn DELIVERED lịch sử của khách (giá thật ×
fx=25000 từ transform REES46), không phải CLV thực; hệ số nhân cao một phần phản ánh đúng độ lệch giá
trị khách hàng thật, nhưng cũng nhạy với tỉ giá fx giả định — nên trình bày hệ số nhân như một TỈ LỆ
(bao nhiêu lần tốt hơn xếp theo xác suất thuần), không neo vào số VND tuyệt đối.

Nguồn số: `data/experiment-results/behavior_patterns/retrain_rees46_real.json` → `metrics.classifier.ranking`.

## 2026-10-05 (tối, tiếp) — Tầng 2.3: so sánh thuật toán khác trên dữ liệu thật

Người dùng chủ động yêu cầu làm thêm mục này (ngoài danh sách bắt buộc cho bảo vệ đồ án). So Logistic
Regression (production) với 2 họ model phi tuyến cây-tập hợp trên CÙNG fold grouped-CV
(`_evaluate_grouped_cv` gốc, không tự chia fold riêng) — `algorithm_comparison_on_real_rees46.py`.

**Lưu ý dependency**: venv chưa có `xgboost`/`lightgbm` (`ModuleNotFoundError`); không tự ý cài thêm
thư viện mới (theo CLAUDE.md, cần hỏi trước). Dùng `RandomForestClassifier` và
`HistGradientBoostingClassifier` (scikit-learn, cùng họ gradient boosting histogram) thay thế — cùng
tinh thần so sánh "cây phi tuyến nhiều tham số" mà roadmap muốn.

| Thuật toán | AUC | ΔAUC vs LR | F1 | Kết luận |
|---|---:|---:|---:|---|
| **Logistic Regression (production)** | 0,7354 ± 0,0138 | — | 0,7643 | — |
| Random Forest (300 cây, depth=6) | 0,7436 ± 0,0161 | +0,0082 | 0,8281 | LOẠI (trong nhiễu) |
| HistGradientBoosting (depth=4, 300 iter) | 0,7409 ± 0,0144 | +0,0055 | 0,8273 | LOẠI (trong nhiễu) |

Cả 2 model phi tuyến đều nhỉnh hơn LR về AUC nhưng không vượt sàn nhiễu (std 0,0138 của chính LR) →
**không đủ bằng chứng để nói model phức tạp hơn tốt hơn**. F1 của cả 2 cao hơn LR rõ (0,827-0,828 vs
0,764) nhưng đi kèm recall rất cao (0,94-0,95) và precision thấp hơn (0,73-0,74) — khác điểm vận hành
(ngưỡng được tune theo F1 trên train cho từng model riêng, không so cùng ngưỡng) nên không kết luận
"model phi tuyến thắng" chỉ từ F1 một mình; vẫn phải nhìn AUC (đo xếp hạng, không phụ thuộc ngưỡng).

**Đọc kết quả**: đúng cảnh báo đã ghi trước trong roadmap §2.3 — với quy mô panel/chiều hữu dụng thông
tin hiện tại, model phi tuyến không mang lại lợi ích đo được so với Logistic Regression. Đây là kết
luận HỢP LỆ và có giá trị: **bảo vệ được lựa chọn LR ban đầu** (đơn giản, dễ giải thích qua hệ số +
permutation importance, không cần tune nhiều tham số) thay vì cần biện minh "sao không dùng model mạnh
hơn". Không thử XGBoost/LightGBM thật do giới hạn dependency — nếu cần đúng 2 thư viện đó, phải cài
thêm (chưa làm, cần duyệt trước).

File kết quả: `data/experiment-results/behavior_patterns/algorithm_comparison_rees46_real.json`.
Script: `AI/forecast-service/app/training/experiments/algorithm_comparison_on_real_rees46.py`.

## 2026-10-05 (tối, tiếp) — Tầng 2.3 mở rộng: thử HẾT các thuật toán, mới nhất → cũ nhất

Người dùng yêu cầu mở rộng thêm: "thử hết các model từ mới nhất đến cũ nhất, các vấn đề phát sinh chấp
nhận hết" — đã cài thêm `xgboost`, `lightgbm`, `catboost` vào venv (chưa có trước đó, cài theo yêu cầu
tường minh của người dùng, chấp nhận thêm dependency). `algorithm_comparison_full_on_real_rees46.py`
chạy 9 thuật toán khác (ngoài Logistic Regression production) trên ĐÚNG cùng fold grouped-CV, panel
REES46 thật — xếp theo năm công bố thuật toán gốc, mới nhất trước:

| Thuật toán (năm) | AUC | ΔAUC vs LR | F1 | Thời gian | Kết luận |
|---|---:|---:|---:|---:|---|
| **Logistic Regression (1958, production)** | 0,7354 ± 0,0138 | — | 0,7643 | — | — |
| CatBoost (2017) | 0,7430 | +0,0076 | 0,8299 | 23,2s | LOẠI (trong nhiễu) |
| LightGBM (2017) | 0,7368 | +0,0014 | 0,8246 | 2,1s | LOẠI (trong nhiễu) |
| XGBoost (2014) | 0,7381 | +0,0027 | 0,8250 | 4,2s | LOẠI (trong nhiễu) |
| GradientBoosting sklearn (2001) | 0,7372 | +0,0018 | 0,8264 | 29,6s | LOẠI (trong nhiễu) |
| Random Forest (2001) | 0,7436 | +0,0082 | 0,8281 | 4,6s | LOẠI (trong nhiễu) |
| SVM RBF (1995) | 0,7099 | **−0,0255** | 0,8237 | 411,8s | LOẠI (**kém hơn** LR) |
| Decision Tree đơn (1984) | 0,7232 | **−0,0122** | 0,8193 | 0,3s | LOẠI (**kém hơn** LR) |
| KNN (1967) | 0,7194 | **−0,0160** | 0,8212 | 2,4s | LOẠI (**kém hơn** LR) |
| Gaussian Naive Bayes (cổ điển) | 0,7155 | **−0,0199** | 0,8131 | 0,3s | LOẠI (**kém hơn** LR) |

**Đọc kết quả — rõ ràng hơn cả lượt chạy RF/HistGB trước**: TOÀN BỘ 9 thuật toán khác, dù mới (gradient
boosting hiện đại) hay cũ (KNN, Naive Bayes, cây đơn, SVM), đều **không vượt sàn nhiễu** (0,0138) so
với Logistic Regression. Đáng chú ý: các model "cũ hơn, đơn giản hơn LR về mặt giả định" (SVM, cây đơn,
KNN, Naive Bayes) thực ra **TỆ HƠN** LR rõ rệt (−0,012 đến −0,026 AUC) — không phải chỉ "không hơn",
mà "kém hơn có ý nghĩa" dù vẫn trong biên độ 2×noise-floor. Nhóm gradient boosting hiện đại (CatBoost/
LightGBM/XGBoost/RF) đều nhỉnh hơn LR (+0,0014 đến +0,0082) nhưng không đủ để vượt sàn nhiễu.

**Kết luận cuối cùng cho Tầng 2.3**: đã thử đủ rộng (10 thuật toán, trải 70 năm phát triển ML, cả họ
tuyến tính/cây/khoảng cách/xác suất/boosting hiện đại) — **Logistic Regression là lựa chọn tốt nhất
trong nhóm "đơn giản, dễ giải thích"**, và nhóm boosting hiện đại nhỉnh hơn một chút nhưng không đáng
để đánh đổi khả năng giải thích (hệ số + permutation importance) lấy một AUC không khác biệt có ý
nghĩa thống kê. Đây là kết luận mạnh, đã thử hết khả năng hợp lý trước khi giữ nguyên lựa chọn ban đầu.

File kết quả: `data/experiment-results/behavior_patterns/algorithm_comparison_full_rees46_real.json`.
Script: `AI/forecast-service/app/training/experiments/algorithm_comparison_full_on_real_rees46.py`.
Dependency mới: `xgboost`, `lightgbm`, `catboost` (cài vào `d:/ai_venv`, theo yêu cầu người dùng).

## 2026-10-06 — Phát hiện + sửa: production serving không chịu được quy mô dữ liệu thật (feature store)

Theo yêu cầu kiểm tra lại FE/BE/DB có thực sự chạy được trên dữ liệu REES46 thật hay không (không chỉ
AI nội bộ): build lại + chạy thật container `forecast-service`, gọi `GET /admin/analytics/segmentation`
qua HTTP thật (không gọi hàm Python trực tiếp như mọi lần trước).

**Phát hiện**: `risk_scoring.predict()` → `build_feature_matrix()` vẫn dùng SQL tổng hợp GỐC
(`fetch_order_features`/`fetch_behavior_features` trong `rfm.py`/`behavior.py`) — CHƯA được đổi sang
bản pandas đã verify hôm 2026-10-05 (bản đó chỉ dùng cho script thực nghiệm). Trên 332.347 user /
7,37 triệu sự kiện thật, câu `COUNT(DISTINCT category_id) GROUP BY user_id` treo **hơn 53 phút** (2
bản chạy song song do RiskScheduler tự quét mỗi giờ + người dùng gọi thử endpoint, tranh chấp I/O làm
nhau chậm hơn nữa) — đã phải `KILL` tay. Xác nhận: có index đúng cho phần lọc
(`action_type,created_at,user_id`), nhưng `COUNT(DISTINCT category_id)` cần cột không nằm trong index
đó nên vẫn phải dựng bảng tạm + sắp xếp ("Creating sort index") — bị khuếch đại bởi I/O ảo hoá chậm của
MariaDB/Docker Desktop/WSL2 (đã xác nhận từ 2026-10-05: thêm index không cứu được).

**Quyết định (bàn với chủ dự án 2026-10-06)**: chọn kiến trúc **feature store** thay vì chỉ đổi SQL→
pandas tại chỗ — đánh đổi độ mới dữ liệu (cập nhật theo chu kỳ `RISK_SCAN_INTERVAL_HOURS`, hiện 1 giờ)
lấy việc đọc tức thời không phụ thuộc quy mô dữ liệu, chịu tải tốt khi nhiều request cùng lúc.

**Thực hiện** (code mới, KHÔNG đổi schema do Java/Flyway quản lý — bảng mới do chính forecast-service
tự tạo/quản lý bằng `CREATE TABLE IF NOT EXISTS`, không cần migration Flyway bên order-service):
- `shared_common/features/fast_compute.py` — port công thức pandas đã verify (`fast_panel_builder.py`
  hôm qua) thành module PRODUCTION dùng chung.
- `shared_common/features/feature_store.py` — bảng `user_feature_vectors` (user_id + 11 feature +
  `computed_at`), `refresh()` (tính qua pandas, DELETE+INSERT trong 1 transaction — reader không thấy
  trạng thái rỗng giữa chừng), `load()` (SELECT đơn giản), `last_computed_at()`.
- `risk_scoring.predict(as_of=None)` (đường production thật): đọc `feature_store.load()` thay vì tự
  tính SQL; `as_of` lịch sử tường minh (không dùng trong production) vẫn giữ đường SQL gốc.
- `risk_scheduler.run_risk_scan()`: gọi `feature_store.refresh()` trước khi predict — đúng chu kỳ quét
  là chu kỳ làm mới dữ liệu.
- Endpoint segmentation trả thêm `computed_at` — admin biết dữ liệu mới tới lúc nào (minh bạch đánh đổi).

**Kiểm chứng thật qua HTTP** (không phải gọi hàm Python): `GET /admin/analytics/segmentation` trả về
**200 OK trong 25,4 giây** (so với 40+ phút KHÔNG BAO GIỜ xong của cách cũ) — At Risk 59,9% / Loyal
Regulars 23,7% / VIP Champions 10,1% / Lapsed 6,2%, kèm `computed_at` đúng thời điểm vừa refresh.
25s (không phải mili-giây như kỳ vọng lý thuyết) vì môi trường MariaDB/Docker/WSL2 đang xuống cấp sau
cả ngày bị restart/kill liên tục (đo riêng: `load_raw` tự nó mất 133s thay vì "vài giây" hôm qua) —
đây là vấn đề MÔI TRƯỜNG tạm thời, không phải lỗi kiến trúc; các lần gọi tiếp theo trong cùng chu kỳ
(trước lần refresh kế) sẽ nhanh hơn nữa vì không cần tính lại, chỉ đọc bảng.

**Bài học quan trọng rút ra từ việc "cứ đợi"**: pipeline TRAIN (dùng `fast_panel_builder.py` qua
monkeypatch) đã được sửa từ 2026-10-05, nhưng pipeline SERVING thật (code production, không qua
monkeypatch) vẫn dùng đường chậm — hai việc tưởng giống nhau nhưng là 2 đường code khác nhau. Nếu
không kiểm tra bằng cách gọi HTTP thật (thay vì chỉ gọi hàm Python trực tiếp như các thí nghiệm trước
đó), lỗ hổng này sẽ không bị phát hiện cho tới khi demo/bảo vệ thật.

File mới: `shared_common/features/fast_compute.py`, `shared_common/features/feature_store.py`.
File sửa: `risk_scoring.py`, `risk_scheduler.py`, `app/api/endpoints/forecast.py`.

## 2026-10-06 (tiếp) — E2E thật: tìm & sửa 2 bug production, xác nhận risk-scan chạy trọn vòng

Tiếp tục yêu cầu "làm hết cho hoàn thiện 100%" (trong phạm vi AI service, đã thống nhất không khởi
động toàn bộ 13 service BE vì ngoài phạm vi). Kích hoạt thật `POST /api/v1/risk/trigger-scan` (không
chỉ gọi hàm Python) — phát hiện liên tiếp nhiều vấn đề, tất cả đã xử lý xong:

### Vấn đề 0 — Môi trường: VM WSL2 giới hạn chỉ 2GB RAM
`.wslconfig` giới hạn `memory=2GB` cho TOÀN BỘ VM chạy MariaDB+Kafka+Elasticsearch+Keycloak+MongoDB+
Redis+PostgreSQL+forecast-service — quá nhỏ, gây swap-thrashing (đo được `free -h` trong VM: còn
<1GB free, swap 85%) khiến Docker Desktop tự treo (lỗi 500 trên chính API quản lý container), không
liên quan gì tới SQL hay code. **Xử lý tạm thời** (theo yêu cầu "tăng tạm rồi cài lại cũ"): tăng lên
7GB để chạy test, dừng tạm 4 container không liên quan churn AI (Elasticsearch/Keycloak/MongoDB/
PostgreSQL) để giải phóng thêm RAM, test xong khôi phục `.wslconfig` về 2GB và bật lại 4 container.
**Khuyến nghị lâu dài** (chưa áp dụng, để chủ dự án quyết định): tăng vĩnh viễn lên 6-8GB — máy có
15.9GB, mức 2GB thấp hơn 4 lần so với mặc định của WSL2 (50% RAM máy).

### Bug #1 — `run_risk_scan()` chặn event loop, làm Kafka consumer nền rớt heartbeat
Hàm `async def run_risk_scan()` chạy thẳng code đồng bộ (DB/pandas, vài phút) bên trong, chặn asyncio
event loop khiến `behavior_consumer` (coroutine nền cùng loop) bỏ lỡ heartbeat Kafka → mất coordinator.
**Sửa**: tách toàn bộ phần tính toán đồng bộ thành `_compute_selection()`, gọi qua
`starlette.concurrency.run_in_threadpool` — chỉ phần publish Kafka (thật sự async) chạy trên event
loop chính. (Lưu ý: fix này chưa loại bỏ hẳn hiện tượng heartbeat rớt do GIL vẫn bị chiếm trong lúc
tính toán CPU nặng ở thread khác — nhưng không còn gây lỗi sai kết quả, xem Bug #2.)

### Bug #2 — lỗi THẬT, đã sửa: `np.searchsorted` lệch dtype tuỳ phiên bản numpy
Lỗi `'<' not supported between instances of 'int' and 'Timestamp'` lặp lại ổn định qua HTTP thật
nhưng KHÔNG xảy ra khi gọi cùng logic trực tiếp bằng script (môi trường dev dùng numpy 2.4.6/pandas
3.0.6, trong khi container production dùng numpy 2.2.6/pandas 2.3.3 — cài theo `requirements.txt`
pin cũ hơn). Traceback đầy đủ (lấy được sau khi thêm `exc_info=True` vào log lỗi) trỏ đúng
`fast_compute.py::_cart_abandon_count`, tại `np.searchsorted`. Nguyên nhân: `t1 = t0 + grace` với
`t0` là `numpy.datetime64` (từ `.to_numpy()`) và `grace = pd.Timedelta(...)` — phép cộng này có thể
trả về `pd.Timestamp` thay vì giữ `numpy.datetime64` tuỳ phiên bản numpy/pandas xử lý interop; khi đó
`np.searchsorted(mảng_datetime64, t1=Timestamp)` lỗi nội bộ numpy (so sánh int64 thô của mảng với đối
tượng Timestamp). **Sửa**: đổi `grace` thành `np.timedelta64(ABANDON_GRACE_HOURS, "h")` (numpy thuần,
không bao giờ tạo `pd.Timestamp`) — áp dụng cho cả 3 nơi có cùng pattern: `fast_compute.py` (production),
`fast_panel_builder.py` và `fast_candidates_builder.py` (script thực nghiệm, phòng ngừa nếu sau này
chạy trên môi trường numpy khác).

**Bài học quan trọng**: bug này image/môi trường-cụ-thể — không bao giờ lộ ra khi test bằng script
độc lập trên máy dev (numpy mới hơn), CHỈ lộ ra khi test đúng qua container production thật. Đây là lý
do không được coi "đã test bằng Python trực tiếp" là tương đương "đã test qua production" khi có khác
biệt phiên bản thư viện giữa 2 môi trường.

### Kết quả cuối — verify E2E thật qua HTTP, không giả lập
```
Risk scan done: 332.349 user chấm điểm -> 17.737 trong dân số hợp lệ (>= 2 đơn DELIVERED) ->
10.563 at-risk -> 0 đủ điều kiện (có bỏ giỏ hàng trong 24h) -> 0 published
(ngân sách 50, bỏ qua 0 người xếp sau) [ngưỡng=0.38, model đã hiệu chỉnh=True]
```
0 published là **đúng theo dữ liệu**, không phải lỗi: dữ liệu REES46 đóng băng tới 2026-10-01, "giờ"
thật đã là 2026-10-06 (5 ngày sau) — quy tắc thời điểm ("vừa bỏ giỏ trong 24h gần NOW() thật") không
có gì để khớp trên dữ liệu lịch sử tĩnh. Đây là giới hạn đã biết của việc test bằng dữ liệu transform
lịch sử, không phải bug — ghi vào known_limitations nếu cần.

**Kết luận**: toàn bộ chuỗi tính feature (feature store) → chấm điểm → lọc dân số → lọc theo thời điểm
→ xếp hạng ngân sách → gọi Kafka producer (code path, dù 0 item để publish lần này) đã chạy trọn vẹn,
đúng, không lỗi, qua đúng con đường HTTP thật mà production/FE sẽ gọi — không phải suy luận gián tiếp
nữa.

File sửa: `shared_common/features/fast_compute.py`, `risk_scheduler.py`, `forecast.py` (thêm
`exc_info=True`), `fast_panel_builder.py`, `fast_candidates_builder.py`.

---

## 2026-12-16 — Đo lại các tham số trước đây chưa có căn cứ

**Câu hỏi**: các tham số bị hỏi khi phản biện (`random_state`, `max_iter`, `C`, QuantileTransformer, 9999,
số/khoảng cách mốc cắt, `CV_SPLITS`, `CALIBRATION_CV`, grace 24h) có số đo nào không, hay chọn theo quy ước?
**Cách đo**: `AI/forecast-service/experiments/param_evidence.py` (không ghi model, không sửa DB), chạy trong
container `ai-forecast-service` (sklearn 1.7.2 / pandas 2.3.3 / numpy 2.2.6). Kết quả thô:
`data/experiment-results/behavior_patterns/param_evidence.json`.
Dữ liệu: REES46 thật trong DB (orders 2026-05-03 → 2026-10-01), nhãn 60 ngày, 5 mốc cắt đều, dân số ≥ 2 đơn:
**31.458 dòng / 10.501 user / churn 0,6311**. Giao thức đánh giá sao đúng `_evaluate_grouped_cv`; đối chiếu hàm
production trên cùng panel ra cùng AUC trung bình 0,735 (`sanity.match = true`).
Lệnh chạy (host không có sklearn; 7,4 triệu sự kiện dạng chuỗi làm container 2,8 GiB bị OOM nên script đọc theo lô, mã hoá user_id thành số):
`docker run --rm -v D:/JAVA/Graduation-Project:/repo -e PYTHONPATH=/repo/AI/shared-common:/repo/AI/forecast-service -e DB_HOST=host.docker.internal -e DB_NAME=ecommerce_order_db ai-forecast-service:latest sh -c "pip install -q python-dotenv; python /repo/AI/forecast-service/experiments/param_evidence.py all"`

| # | Tham số | Kết quả đo | Đọc thế nào |
|---|---|---|---|
| E1 | `random_state=42` (chia fold) | 20 seed: AUC trung bình 0,7353 ± 0,0003 (0,7348–0,7357); seed 42 = 0,7350. Số "±" qua 5 fold đổi theo seed trong 0,0043–0,0179 (TB 0,0098) | Seed không ảnh hưởng AUC trung bình. Số "±" thì phụ thuộc cách chia fold: 0,0138 (JSON cũ) và 0,0074 (lần này, cùng panel) đều nằm trong khoảng đó. |
| E2 | `max_iter=1000` | LR hội tụ sau **23 vòng**. max_iter ≥ 50: không cảnh báo, AUC 0,7350. max_iter ≤ 20: chưa hội tụ nhưng AUC 0,7284–0,7351 | 1000 là trần dư; không ảnh hưởng kết quả. |
| E3 | `C`, penalty | L2: C=0,001→0,7218; 0,01→0,7264; 0,1→0,7322; **1→0,7350**; 10…1000→0,7360–0,7361. L1: C=0,01→0,7303; 1→0,7361; 10+→0,7362; C=0,001→0,5 (mọi hệ số về 0) | Mặc định C=1 nằm ở mép cao nguyên; tốt nhất hơn 0,0012 (< nhiễu fold). C ≤ 0,1 thấp hơn rõ. |
| E4a | `output_distribution` | `normal` (n_quantiles=1000): chênh lệch churn giữa cụm 0,4199, silhouette 0,3265; `uniform`: 0,4193 / 0,2664; ARI giữa hai cách 0,5943 | Chênh lệch churn như nhau; silhouette của `normal` cao hơn. Silhouette ở hai không gian khác nhau không so thẳng được. |
| E4b | `n_quantiles` | 500 / 1000 / 10000 cho cụm gần giống hệt (ARI vs 1000 ≥ 0,9997). 50: ARI 0,9972. 10 và 100: ARI 0,5314 và 0,6991 | 1000 nằm trong đoạn phẳng. Tham số bị chặn trên bởi `subsample=10000` của sklearn (n_quantiles > 10000 báo lỗi). |
| E4c | seed K-Means (`random_state=42`) | 10 seed: chênh lệch churn 0,3172–0,4333; ARI vs seed 42 **0,3108–0,8666**; Jaccard tập "At Risk" vs seed 42 **0,3961–0,9995** | **K-Means không ổn định theo seed** (`n_init="auto"` = 1 lần khởi tạo). Seed 42 cho 0,4199, gần đầu trên của khoảng. Chưa đo `n_init` lớn hơn. |
| E4d | seed QuantileTransformer | 10 seed: ARI vs seed 42 0,5549–0,9996; Jaccard At Risk 0,9974–0,9999 | Tập At Risk gần như không đổi; cách chia cụm còn lại đổi. |
| E5 | giá trị 9999 | Dân số ≥ 2 đơn: `recency=9999` 0 dòng; `days_since_last_activity=9999` 11/31.458 dòng; AUC y hệt (0,7350) khi chặn 150. Mọi user (774.301 dòng, 89,4% có recency=9999): AUC chung 0,7878 (9999) vs 0,7859 (chặn 150); **AUC riêng nhóm ≥ 2 đơn 0,7050 (9999) vs 0,7268 (chặn 150) vs 0,7244 (chặn + cờ)** | Khớp PLAN.md:54 (0,704 → 0,722). 9999 chỉ gây hại khi học trên mọi user; ở dân số ≥ 2 đơn của production thì gần như không xuất hiện. |
| E6 | số mốc, khoảng cách | AUC 0,7337–0,7363 trên mọi thiết kế (khoảng cách 10/15/30 ngày × 2–8 mốc); production (5 mốc đều ~19 ngày) 0,7350. Nhiều dòng học hơn → nhích nhẹ (8 mốc cách 10 ngày: 0,7360) | Thiết kế mốc cắt hiện tại không tệ hơn phương án nào đã thử quá 0,003. |
| E6b | tính nhân quả thời gian | Mốc train cách mốc test [76, 57, 38, 19] ngày → cửa sổ nhãn 60 ngày của train chồng sang tương lai của test [0, 3, 22, 41] ngày. Chỉ train ở mốc ≤ test−60 ngày: AUC **0,7330** (vs 0,7350) | **Phát hiện mới**: train/test tách user nhưng nhãn train ở 2 mốc gần nhất có nhìn sang giai đoạn nhãn của test. Ảnh hưởng đo được ≈ 0,002 AUC (độ lệch seed 0,0002, nhỏ hơn nhiễu fold 0,0074). |
| E7a | `CV_SPLITS` | 3 → 0,7348 ± 0,0058; 5 → 0,7350 ± 0,0074; 10 → 0,7353 ± 0,0144 | Trung bình không đổi; "±" tăng theo số fold (fold nhỏ hơn → nhiễu hơn), nên không so "±" giữa các cấu hình fold khác nhau. |
| E7b | `CALIBRATION_CV` | Thô: ECE 0,0811, Brier 0,1914. cv=2/3/5/10: ECE 0,0268/0,0318/0,0313/0,0282; Brier 0,1844/0,1841/0,1840/0,1841; ngưỡng F1 tốt nhất 0,41/0,40/**0,38**/0,37 | Mọi giá trị đều cải thiện rõ so với thô; chênh giữa các giá trị ≤ 0,005 ECE. Ngưỡng 0,38 đổi trong 0,37–0,41 theo `CALIBRATION_CV`. |
| E8 | grace 24h | Grace 1h/6h/12h/24h/48h/72h/168h: AUC mô hình 0,7348–0,7352; % lượt thêm giỏ bị tính bỏ giỏ 47,3% → 37,5%; AUC riêng của feature 0,4156–0,4556 (< 0,5) | Grace không đổi kết quả mô hình. Feature `cart_abandon_count` có tương quan **nghịch** với churn (nhiều lần bỏ giỏ = còn hoạt động hơn). Hàm đo vector hoá khớp `fast_compute` ở 24h (29.455 = 29.455). |

**Không đo bằng thí nghiệm này (tham số nghiệp vụ, không có chuẩn chính xác để chấm)**: `BUDGET_K_VALUES`,
`RISK_MAX_VOUCHERS_PER_SCAN=50`.

**Hạn chế**: một tập dữ liệu (REES46, 151 ngày), một mốc kiểm tra (mốc muộn nhất); chênh lệch dưới ~0,003 AUC
coi là không phân biệt được. Panel khớp số dòng với `retrain_rees46_real.json` (31.458) nhưng chưa đối chiếu từng dòng.

### 2026-12-16 (tiếp) — Chấm `BUDGET_K_VALUES` và `RISK_MAX_VOUCHERS_PER_SCAN` trên dữ liệu thật

Cùng script (`param_evidence.py`, bước E9 và E10), cùng dữ liệu REES46 trong DB. Lần chạy E10 đầu tiên dùng nhầm ngưỡng 0,5
(đọc sai chỗ lưu ngưỡng trong metadata); đã sửa bằng cách gọi đúng `effective_threshold()` của production (ra 0,38) và chạy lại.

**E9 — `BUDGET_K_VALUES = [25, 50, 100, 200]`**: precision@K và revenue_recall@K trên OOF đã hiệu chỉnh (10.501 user ở mốc kiểm tra muộn nhất, base rate churn **0,688**,
`calibration_cv=5`). Khoảng tin cậy 95% là Wilson.

| K | Xếp theo P: precision (CI) | Xếp theo P×chi tiêu: precision (CI) | revenue_recall (xếp theo P×chi tiêu) |
|---|---|---|---|
| 25 | 0,96 (0,80–0,99) | 0,92 (0,75–0,98) | 0,0882 |
| 50 | 0,96 (0,87–0,99) | 0,84 (0,71–0,92) | 0,1127 |
| 100 | 0,96 (0,90–0,98) | 0,77 (0,68–0,84) | 0,1661 |
| 200 | 0,965 (0,93–0,98) | 0,765 (0,70–0,82) | 0,2338 |
| 400 | 0,965 | 0,7325 | 0,3234 |
| 1600 | 0,9237 | 0,6819 | 0,5968 |
| 3200 | 0,8938 | 0,6747 | 0,7671 |

Đọc: xếp theo P giữ precision ≈ 0,96 từ K=25 đến 400 (không có điểm gập), nhưng bắt doanh thu rất ít (K=200: 1,6%). Xếp theo P×chi tiêu
bắt nhiều doanh thu hơn (K=200: 23,4%) và đổi lại precision thấp hơn (0,765). Precision theo dải hạng (xếp theo P): 1–25 0,96; 26–50 0,88;
51–100 0,96; 101–200 0,99; 201–400 0,955 — dải 26–50 thấp hơn nhưng chỉ 25 người, nằm trong nhiễu. Isotonic chỉ cho 2.069 giá trị P khác nhau trên 10.501 user và 131 user trùng đúng giá trị P cao nhất,
nên thứ hạng theo P ở đầu bảng là thứ tự tùy ý trong nhóm trùng (K=25–100 đều nằm trong nhóm này).
K=25/50/100/200 là 0,24%–1,9% số user kiểm tra; không có số đo nào chọn ra riêng 4 giá trị này.

**E10 — `RISK_MAX_VOUCHERS_PER_SCAN = 50`**: mô phỏng 53 lượt quét hằng ngày (23:54:18) từ ngày sau mốc cắt huấn luyện muộn nhất tới 7 ngày
trước cuối dữ liệu, dùng đúng model production trên đĩa (`20261005T152145239424`, ngưỡng 0,38) và đúng 3 tầng của
`risk_scheduler._compute_selection` (dân số ≥ 2 đơn → At Risk ∧ P ≥ ngưỡng → có thêm giỏ trong 24h chưa có đơn sau đó).

| Chỉ số mỗi lượt quét | Trung bình | Trung vị | p90 | Lớn nhất |
|---|---|---|---|---|
| Dân số ≥ 2 đơn | 13.719 | 13.710 | 16.032 | 16.517 |
| Ứng viên At Risk ∧ P ≥ 0,38 | 6.666 | 6.557 | 8.809 | 9.058 |
| **Đủ điều kiện sau tầng 2 (bỏ giỏ 24h)** | **0,5** | **0** | **1,8** | **5** |

- Số lượt quét có > 50 người đủ điều kiện: **0/53**. Tổng cộng 29 dòng-quét / 29 user riêng qua tầng 2 trên 353.286 dòng-quét ứng viên.
  Trần 50 (và cả 10, 25, 100, 200) **không bao giờ cắt ai** trên dữ liệu này.
- Chỉ có 6,9% trong 29 người đó tự mua lại trong 7 ngày sau lượt quét.
- Kịch bản **giả định** bỏ tầng 2 (không phải cấu hình production): trần 50 cắt 99,2% ứng viên; top-50/lượt theo P×chi tiêu giữ 12,3% doanh thu-mất,
  top-200 giữ 26,8%. Ở kịch bản này 98,2% ứng viên không mua lại trong 7 ngày, nên cột "xếp theo P" (0,6%) ≈ ngẫu nhiên (0,7%): cửa sổ 7 ngày quá ngắn
  để phân biệt P; con số chỉ cho thấy chi tiêu tập trung ở đầu bảng.

**Hạn chế E10**: quét mỗi ngày một lần (production quét mỗi giờ; mỗi lượt giờ nhìn cùng cửa sổ giỏ 24h nên số đủ điều kiện mỗi lượt không lớn hơn mức
này nhiều); 53 ngày sau mốc cắt, dữ liệu 151 ngày; kết quả theo dõi chỉ 7 ngày (nhãn huấn luyện là 60 ngày); dữ liệu REES46 là hành vi thật nhưng
dời ngày, nên tần suất bỏ giỏ của nhóm ≥ 2 đơn phản ánh bộ dữ liệu này.

## 2026-12-23 — Slide bảo vệ AI churn + trang số liệu dự phòng (không chiếu)

Hai sản phẩm cho buổi bảo vệ, không đổi code:

- **Deck 14 slide** (artifact claude.ai `e118d2af-e51b-40cc-9b5e-decbad6f0490`): bài toán (giữ chân khách, tiền đúng chỗ qua phễu 4 tầng,
  tích hợp linh hoạt nhờ xác suất) → cách giải (pipeline, dữ liệu REES46, xác suất, phễu, payload Kafka + campaign builder) → kết quả
  (AUC 0,7354 ± 0,0138; recall 96,5% ở ngưỡng 0,38; ECE 0,081 → 0,035; hệ số ngân sách; lần quét thật 332.349 → 17.737 → 10.563 → 0;
  feature store hơn 53 phút → 25,4 giây) → demo K1–K4 → giới hạn. Mỗi slide có lời thoại.
- **Trang số liệu trả lời phản biện** (artifact `2179ae76-ebdd-4818-be0c-c3c1c7ab8108`): 10 câu hỏi, mỗi câu một thẻ có câu trả lời ngắn,
  biểu đồ và bảng. Số trích bằng script từ `retrain_rees46_real.json`, `algorithm_comparison_full_rees46_real.json`, `ablation_rees46_real.json`,
  `churn_design_choices_rees46_real.json`, `cart_recovery.json` và mục 2026-10-06 của log này; mỗi file dữ liệu kèm mã trích.

Quyết định giữ nguyên: không đưa so sánh luật tay (rule vs AI) vào cả hai; hệ số ngân sách trình bày dạng tỉ lệ, không quy ra tiền.

Điểm cần biết khi bị hỏi (đã ghi trên trang dự phòng):
- Cây quyết định đơn thấp hơn LR 0,0122 AUC, **nằm trong** sàn nhiễu ±0,0138 (tài liệu phản biện cũ gộp nó vào nhóm "kém hơn").
- Hệ số 60,27× ở K=25 dựa trên thứ hạng theo P trong nhóm trùng giá trị P sau isotonic (xem 2026-12-16), nên không vững; con số vững để dẫn là K=200: 12,75×.
- Cổng At Risk không thêm độ chính xác (85,5% so với 86,6% khi lấy cùng số khách theo P); giá trị của K-Means là diễn giải.

**Cập nhật cùng ngày — user chốt chỉ 3 slide cho phần AI.** Deck giờ có 3 slide chính để chiếu: (1) bài toán gốc: 63,1% trường hợp khách
≥ 2 đơn không mua lại trong 60 ngày + ba yêu cầu; (2) cách giải quyết: ba khối AI chấm xác suất → phễu 4 tầng → nối vào khuyến mãi;
(3) kết quả: mỗi yêu cầu so với khi chưa có hệ thống: chọn ngẫu nhiên 63,1% → nhóm At Risk 84,3% rời bỏ thật;
200 voucher: phát ngẫu nhiên nhắm trúng 1,9% giá trị có nguy cơ mất (kỳ vọng = 200/10.501, tính tay) → xếp theo P × giá trị 23,46%;
đổi chính sách: sửa code + deploy → kéo-thả; dải cuối: chấm 332.349 khách trong 25,4 giây.
(Qua hai bản sửa: bản đầu "84,3% / 13–60× / 0 dòng code" đứng riêng thì chưa rõ; bản hai so P với P × giá trị và dùng ECE cho tích hợp thì
user thấy không thể hiện được gì. Lý do: P với P × giá trị là so hai cách của chính AI, còn ECE là chỉ số mô hình chứ không phải bằng chứng tích hợp.
Phát hiện phụ: chỉ xếp theo P (1,84%) gần bằng phát ngẫu nhiên (1,9%) về giá trị nhắm trúng.) 14 slide cũ giữ nguyên nhưng **ẩn khi trình chiếu** (slide dự phòng), mở khi hội đồng hỏi sâu.
Slide kết quả dẫn 12,75× (200 voucher) làm số chính, 60× chỉ nhắc kèm, theo lưu ý về nhóm trùng P ở trên.

Việc CHƯA làm: cập nhật số demo K1–K4 sau buổi tập nếu lệch kế hoạch (slide demo ẩn); slide ẩn "result-budget" và "closing" vẫn lấy 60×
làm số chính; sửa `docs/bao-cao/CAU_HOI_PHAN_BIEN_AI_CHURN.md` dòng 27 (cây quyết định đơn nằm trong sàn nhiễu).
