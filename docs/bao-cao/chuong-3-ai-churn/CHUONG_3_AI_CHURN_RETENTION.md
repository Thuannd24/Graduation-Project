# CHƯƠNG 3: CÁC MÔ HÌNH HỌC MÁY DỰ ĐOÁN NGUY CƠ RỜI BỎ VÀ TỰ ĐỘNG HÓA TIẾP THỊ GIỮ CHÂN KHÁCH HÀNG (AI CHURN RISK & RETENTION)

Chương 3 trình bày chi tiết về cơ sở lý thuyết, mô hình toán học, thiết kế kiến trúc và kết quả thực nghiệm của phân hệ Trí tuệ Nhân tạo dự đoán nguy cơ rời bỏ khách hàng (Customer Churn Risk Prediction) kết hợp tự động hóa quy trình tiếp thị giữ chân (Automated Retention Campaign) trong nền tảng thương mại điện tử AuraTech. Phân hệ này giải quyết trọn vẹn bài toán chuyển dịch từ phân tích dữ liệu vĩ mô (Macro-analytics) sang khai phá vi hành vi thời gian thực (Real-time Micro-behavior), kết hợp phân cụm không giám sát KMeans với phân loại có giám sát Logistic Regression, hiệu chỉnh xác suất phi tham số Isotonic Regression và tối ưu hóa ngân sách tiếp thị dựa trên Tổn thất kỳ vọng (Expected Loss).

---

## 3.1. Giới thiệu và Phát biểu bài toán

### 3.1.1. Bối cảnh và Động lực nghiên cứu
Trong lĩnh vực thương mại điện tử (E-Commerce) hiện đại, chi phí để thu hút một khách hàng mới (Customer Acquisition Cost - CAC) thường cao gấp 5 đến 7 lần so với chi phí giữ chân một khách hàng hiện hữu (Customer Retention Cost - CRC). Sự cạnh tranh khốc liệt giữa các sàn thương mại điện tử khiến lòng trung thành của người tiêu dùng ngày càng suy giảm; người dùng có thể dễ dàng chuyển sang nền tảng đối thủ chỉ sau một trải nghiệm không hài lòng về giá, phí vận chuyển hoặc dịch vụ chăm sóc khách hàng.

Khác với các dịch vụ đăng ký thuê bao định kỳ (Contractual Settings như Netflix hay Spotify, nơi thời điểm rời bỏ được xác định tường minh khi người dùng hủy gói cước), bài toán rời bỏ trong thương mại điện tử phi hợp đồng (Non-contractual Settings) phức tạp hơn rất nhiều. Khách hàng không có nghĩa vụ phải tuyên bố rời bỏ hệ thống; họ chỉ đơn giản là thưa dần tần suất truy cập, giảm số lượng đơn hàng, bỏ lại giỏ hàng và cuối cùng là âm thầm ngừng mua sắm vĩnh viễn. Việc chỉ dựa vào lịch sử mua hàng trong quá khứ (đơn hàng đã hoàn tất) thường khiến doanh nghiệp phát hiện nguy cơ quá muộn—khi khách hàng đã thực sự rời đi. Do đó, nhu cầu cấp thiết là phải xây dựng một hệ sinh thái giám sát và phát hiện sớm các **tín hiệu vi hành vi (Micro-behaviors)** ngay trong phiên duyệt web (Clickstream) để kịp thời đưa ra các can thiệp tiếp thị cá nhân hóa.

---

### 3.1.2. Hạn chế của các phương pháp tiếp cận truyền thống dựa trên Luật (Rule-based)
Trong thực tế vận hành tại nhiều doanh nghiệp, việc phân khúc và giữ chân khách hàng thường được thực hiện thông qua các luật chuyên gia viết tay (Heuristics / Rule-based). Điển hình như:
- *Luật 1 biến*: "Nếu thời gian từ lần mua cuối cùng $\text{Recency} > 30 \text{ ngày}$ thì coi là khách hàng có nguy cơ rời bỏ".
- *Luật kết hợp*: "Nếu $\text{Recency} > 45 \text{ ngày}$ VÀ số lần bỏ giỏ hàng $\ge 2$ thì tự động gửi email giảm giá".

Phương pháp tiếp cận dựa trên luật bộc lộ những khiếm khuyết mang tính bản chất:
1. **Ranh giới cứng nhắc và nhị phân (Binary Hard Thresholds)**: Một khách hàng chưa mua hàng sau 29 ngày và một khách hàng sau 31 ngày về bản chất hành vi không có sự khác biệt đột biến, nhưng luật cứng sẽ phân loại họ vào hai thái cực hoàn toàn trái ngược.
2. **Không thích ứng được với sự dịch chuyển phân bố dữ liệu (Distribution Shift)**: Khi hành vi thị trường thay đổi (ví dụ: mùa lễ hội mua sắm Tết hoặc đợt khuyến mãi Black Friday), các ngưỡng thời gian cố định bị sai lệch nghiêm trọng, đòi hỏi chuyên viên vận hành phải tinh chỉnh thủ công liên tục.
3. **Thiếu khả năng tối ưu hóa tài chính (Financial Blindness)**: Các luật phân loại nhị phân đối xử với mọi khách hàng như nhau. Việc gửi một mã giảm giá 15% cho một khách hàng vãng lai chỉ mua món hàng 50.000 VNĐ gây lãng phí ngân sách tiếp thị vô ích; trong khi việc bỏ sót một khách hàng VIP với tổng chi tiêu hàng chục triệu đồng chỉ vì họ thiếu 1 ngày so với ngưỡng luật sẽ gây thiệt hại tài chính nặng nề.

---

### 3.1.3. Mục tiêu và Định hướng giải pháp đề xuất
Nhằm khắc phục triệt để các hạn chế trên, đồ án đề xuất giải pháp toàn diện bao gồm:
1. **Thu thập và nén vi hành vi thời gian thực**: Theo dõi các tương tác vi mô tại giao diện (xem chi tiết sản phẩm, thời gian dừng đọc đánh giá, hành động bỏ giỏ hàng, tra cứu phí vận chuyển) thông qua Apache Kafka.
2. **Không gian 11 đặc trưng kết hợp (Hybrid Feature Space)**: Tích hợp hài hòa giữa 6 chỉ số giá trị giao dịch cốt lõi (RFM mở rộng) và 5 chỉ số vi hành vi tương tác thời gian thực.
3. **Mô hình học máy lai 2 tầng (Two-Stage Machine Learning)**:
   - *Tầng 1 (KMeans Clustering)*: Tự động phân cụm người dùng thành 4 nhóm hành vi tự nhiên mà không cần can thiệp quy tắc cứng. Gán nhãn phân khúc khách quan dựa trên tỷ lệ churn thực nghiệm đo được trên tập dữ liệu.
   - *Tầng 2 (Calibrated Logistic Regression)*: Dự báo xác suất rời bỏ liên tục $P(\text{Churn}) \in [0.0, 1.0]$.
4. **Hiệu chỉnh xác suất bằng Hồi quy đơn điệu (Isotonic Regression)**: Khắc phục triệt để hiện tượng thổi phồng xác suất (Base-Rate Fallacy) do dữ liệu mất cân bằng, đưa sai số hiệu chỉnh ECE (*Expected Calibration Error*) về mức tối thiểu $0.0391$.
5. **Cơ chế ra quyết định dựa trên Tổn thất kỳ vọng (Expected Loss)**: Chuyển đổi bài toán từ *dự báo xác suất đơn thuần* sang *tối ưu hóa lợi nhuận đầu tư tiếp thị (Marketing ROI)*, kết nối trực tiếp với công cụ quản lý quy trình nghiệp vụ Camunda 7 BPMN để tự động phát hành voucher cá nhân hóa.

---

## 3.2. Cơ sở lý thuyết và Mô hình toán học

### 3.2.1. Dữ liệu mất cân bằng và Bẫy tỷ lệ nền (Base-Rate Fallacy)
Trong bài toán dự báo rời bỏ thương mại điện tử, số lượng khách hàng thực sự rời bỏ luôn chiếm tỷ lệ thiểu số so với lượng khách hàng duy trì tương tác (tỷ lệ rời bỏ thực tế thường dao động trong khoảng $5\% - 25\%$). Đây là bài toán mất cân bằng lớp điển hình (Imbalanced Classification).

Nhằm giúp các mô hình học máy phân biệt được lớp thiểu số, các kỹ sư dữ liệu thường áp dụng kỹ thuật cân bằng trọng số lớp (`class_weight='balanced'`) hoặc lấy mẫu tăng cường (SMOTE). Theo định lý Bayes, xác suất hậu nghiệm $P(Y=1|X)$ phụ thuộc chặt chẽ vào xác suất tiên nghiệm (Base Rate) $P(Y=1)$:

$$P(Y=1|X) = \frac{P(X|Y=1) P(Y=1)}{P(X)}$$

Khi áp dụng trọng số cân bằng nhân tạo (tương đương với việc ép tỷ lệ mẫu trong pha huấn luyện về tỷ lệ $50/50$), mô hình bị bóp méo xác suất tiên nghiệm. Kết quả là điểm số thô đầu ra $\hat{s}(X)$ của mô hình (ví dụ: đầu ra của hàm Sigmoid trong Logistic Regression hoặc xác suất thô của Random Forest) bị **thổi phồng một cách có hệ thống**:
- Một khách hàng có điểm dự báo thô $\hat{s} = 0.60$ không đồng nghĩa với việc khách hàng đó có $60\%$ xác suất rời bỏ.
- Thực nghiệm trên tập dữ liệu của hệ thống cho thấy: Khi mô hình thô dự báo điểm trung bình là $0.4217$, tỷ lệ churn thực tế đo được trên tập kiểm thử chỉ đạt $0.2420$ (điểm số bị thổi phồng gấp $1.74$ lần, dẫn tới sai số hiệu chỉnh ECE lên tới $0.1797$).

Hiện tượng này được gọi là **Bẫy tỷ lệ nền (Base-Rate Fallacy)**. Nếu doanh nghiệp tin tưởng điểm số thô này để tính toán ngân sách tặng voucher, hệ thống sẽ chi tiêu lãng phí ngân sách gấp đôi mức cần thiết cho những khách hàng vốn dĩ không hề có ý định rời bỏ.

---

### 3.2.2. Lý thuyết Hiệu chỉnh xác suất (Probability Calibration)

Để biến điểm số thô $\hat{s} \in [0, 1]$ thành **xác suất thực tế tin cậy** $P(\text{Churn} = 1 | \hat{s})$, hệ thống bắt buộc phải thực hiện bước hiệu chỉnh xác suất (Probability Calibration).

```mermaid
flowchart LR
    X["Vector đặc trưng<br>11 chiều X"] --> Model["Mô hình phân loại<br>Logistic Regression"]
    Model --> RawScore["Điểm số thô<br>ŝ ∈ [0, 1]<br>(Bị lệch phân bố)"]
    RawScore --> Calibrator["Bộ hiệu chỉnh phi tham số<br>Isotonic Regression<br>(Hàm bậc thang m)"]
    Calibrator --> TrueProb["Xác suất thực tế tin cậy<br>P(Churn) ∈ [0, 1]<br>(ECE = 0.0391)"]
```

#### A. Độ đo sai số hiệu chỉnh kỳ vọng (Expected Calibration Error - ECE)
Để lượng hóa mức độ tin cậy của xác suất dự báo, toàn bộ dải dự báo $[0, 1]$ được chia thành $B$ khoảng (bins) có độ rộng bằng nhau $I_b = (\frac{b-1}{B}, \frac{b}{B}]$. Gọi $B_b$ là tập hợp các mẫu có xác suất dự báo rơi vào khoảng $I_b$. 

Độ chính xác thực nghiệm (Accuracy) và độ tự tin dự báo trung bình (Confidence) của khoảng $B_b$ được định nghĩa:

$$\text{acc}(B_b) = \frac{1}{|B_b|} \sum_{i \in B_b} y_i, \quad \text{conf}(B_b) = \frac{1}{|B_b|} \sum_{i \in B_b} \hat{p}_i$$

Chỉ số **Expected Calibration Error (ECE)** là trung bình có trọng số của độ lệch tuyệt đối giữa độ chính xác thực nghiệm và độ tự tin trên toàn bộ các khoảng:

$$\text{ECE} = \sum_{b=1}^B \frac{|B_b|}{N} |\text{acc}(B_b) - \text{conf}(B_b)|$$

Một mô hình được hiệu chuẩn hoàn hảo sẽ có $\text{ECE} = 0$, nghĩa là với mọi nhóm mẫu được dự báo có xác suất rời bỏ $70\%$, thì thực tế đúng $70\%$ trong số họ rời bỏ dịch vụ.

#### B. So sánh Platt Scaling và Isotonic Regression
- **Platt Scaling**: Giả định mối quan hệ giữa điểm thô và xác suất tuân theo hàm phân phối Logistic (dạng đường cong chữ S):
  $$P(Y=1|\hat{s}) = \frac{1}{1 + \exp(A \hat{s} + B)}$$
  *Hạn chế*: Platt Scaling mang tính tham số (Parametric). Nếu phân bố sai lệch của mô hình không có dạng Sigmoid chuẩn, phương pháp này sẽ không thể hiệu chỉnh triệt để.
- **Hồi quy đơn điệu (Isotonic Regression)**: Phương pháp phi tham số (Non-parametric). Phương pháp này tìm kiếm một hàm bậc thang đơn điệu không giảm $m(\hat{s})$ nhằm cực tiểu hóa tổng bình phương sai số trên tập kiểm định độc lập:

$$\min_{m} \sum_{i=1}^{N_v} \left( y_i - m(\hat{s}_i) \right)^2 \quad \text{sao cho} \quad m(\hat{s}_1) \le m(\hat{s}_2) \le \dots \le m(\hat{s}_{N_v})$$

Bài toán tối ưu trên được giải bằng **Thuật toán gộp các điểm vi phạm lân cận (Pool Adjacent Violators Algorithm - PAVA)** với độ phức tạp tuyến tính $O(N)$. Nhờ tính chất phi tham số, Isotonic Regression có khả năng nắn chỉnh linh hoạt mọi dạng phân bố sai lệch mà không làm thay đổi thứ tự xếp hạng của các mẫu (giữ nguyên chỉ số ROC-AUC của mô hình gốc).

---

### 3.2.3. Khung lý thuyết Tổn thất kỳ vọng (Expected Loss) & Tiếp cận Can thiệp (Uplift Modeling)

#### A. Tổn thất kỳ vọng (Expected Loss)
Trong bài toán thực tế, giá trị kinh tế của mỗi khách hàng là hoàn toàn dị biệt. Khách hàng $A$ có tổng giá trị mua sắm tích lũy là 20.000.000 VNĐ, trong khi khách hàng $B$ chỉ chi tiêu 100.000 VNĐ. Nếu cả hai người đều có xác suất rời bỏ là $P = 0.60$:
- Tổn thất tài chính tiềm tàng khi mất khách hàng $A$ là $12.000.000 \text{ VNĐ}$.
- Tổn thất tiềm tàng khi mất khách hàng $B$ chỉ là $60.000 \text{ VNĐ}$.

Nếu hệ thống áp dụng ngưỡng cắt xác suất cố định (ví dụ: $P > 0.50$ thì tặng voucher 50.000 VNĐ): Chi phí can thiệp cho khách hàng $B$ chiếm gần trọn giá trị đơn hàng của họ (ROI âm); trong khi mức độ can thiệp cho khách hàng $A$ lại không tương xứng với mức độ tổn thất doanh thu.

**Công thức Tổn thất kỳ vọng (Expected Loss - EL):**

$$\text{Expected Loss} = P_{\text{calibrated}}(\text{Churn}) \times \text{Monetary}$$

Trong đó:
- $P_{\text{calibrated}}(\text{Churn})$: Xác suất rời bỏ thực tế đã được hiệu chỉnh chính xác bằng mô hình Isotonic Regression.
- $\text{Monetary}$: Tổng giá trị tiền tệ thực tế mà khách hàng đã chi tiêu thành công trên nền tảng (lấy từ trường `monetary` của Feature Store).

#### B. Khung lý thuyết Can thiệp Tối ưu (Causal Uplift Formulation)
Trong lý thuyết tiếp thị can thiệp (Causal Machine Learning / Uplift Modeling), tập khách hàng được phân loại thành 4 nhóm hành vi đối với tác nhân can thiệp (Voucher):
1. **Persuadables (Có thể thuyết phục)**: Khách hàng chỉ ở lại nếu nhận được can thiệp. Đây là nhóm duy nhất tạo ra hiệu quả đầu tư dương ($\text{Incremental ROI} > 0$).
2. **Sure Things (Chắc chắn ở lại)**: Khách hàng vẫn duy trì mua sắm dù không nhận được voucher. Can thiệp nhóm này gây lãng phí ngân sách tiếp thị.
3. **Lost Causes (Bất khả cứu)**: Khách hàng chắc chắn rời bỏ vì các lý do ngoại lai dù có nhận được voucher.
4. **Sleeping Dogs (Không đánh thức)**: Khách hàng đang ở trạng thái ổn định, việc nhận thông điệp tiếp thị làm họ cảm thấy bị làm phiền và gia tăng khả năng rời bỏ ngay lập tức.

Bài toán tối ưu hóa lợi ích kinh tế tổng thể của chiến dịch tiếp thị được định nghĩa:

$$\max_{T \subseteq \mathcal{U}} \sum_{i \in T} \left( \text{Expected Loss}_i \times \tau_i - C_{\text{voucher}, i} \right) \quad \text{sao cho} \quad \sum_{i \in T} C_{\text{voucher}, i} \le C_{\text{budget}}$$

Trong đó $\tau_i = P(\text{Stay}_i | \text{Voucher}) - P(\text{Stay}_i | \text{No Voucher})$ biểu diễn độ nhạy can thiệp (Uplift / Treatment Effect) của khách hàng $i$, và $C_{\text{voucher}, i}$ là chi phí phát hành voucher.

**Cơ chế hiện thực hóa trong hệ thống AuraTech:**
Trong giai đoạn đầu vận hành hệ thống, khi chưa tích lũy đủ dữ liệu log chiến dịch A/B Testing để huấn luyện mô hình dự đoán Uplift cá nhân hóa $\tau_i$, hệ thống giả định độ nhạy can thiệp $\tau_i$ là một hệ số kỳ vọng hợp lý và thực hiện **xếp hạng ưu tiên trực tiếp theo Tổn thất kỳ vọng $\text{Expected Loss}_i = P_{\text{calibrated}, i} \times \text{Monetary}_i$**. Điều này đảm bảo toàn bộ ngân sách chiến dịch có hạn ($C_{\text{budget}}$) luôn được phân bổ tập trung vào nhóm khách hàng mang lại rủi ro thiệt hại doanh thu lớn nhất cho nền tảng, đồng thời tạo ra tập dữ liệu can thiệp có kiểm soát làm tiền đề huấn luyện phân hệ Uplift Modeling trong tương lai.

---

## 3.3. Thiết kế kiến trúc và Cài đặt giải pháp

### 3.3.1. Kiến trúc tổng thể Pipeline phát hiện rủi ro và Kích hoạt tự động

Hệ thống được thiết kế theo mô hình phân tách trách nhiệm rõ ràng giữa thu thập dữ liệu, tính toán trí tuệ nhân tạo và thực thi quy trình tiếp thị:

```
[ Frontend React (Clickstream Tracking) ]
   │
   │  Gửi HTTP sự kiện vi hành vi kèm X-User-Id
   ▼
[ product-service / order-service ]
   │
   │  Xuất bản sự kiện lên Message Broker
   ▼
[ Apache Kafka Topics ]
   ├── product-viewed-events (Lượt xem chi tiết SP)
   └── cart-updated-events   (Thêm/Xóa/Bỏ giỏ hàng)
         │
         ▼
[ forecast-service (Python AI Engine) ]
   ├── behavior_consumer.py  ──▶ Ghi nhận vi hành vi vào Redis & MySQL
   │
   │ (Tiến trình quét định kỳ qua APScheduler)
   ▼
[ risk_scheduler.py ]
   │
   ├── TẦNG 0: Lọc dân số (Số đơn DELIVERED >= 2)
   ├── TẦNG 1: Dự đoán AI (KMeans: 'At Risk' VÀ P_calibrated >= Ngưỡng F1 tối ưu)
   ├── TẦNG 2: Kiểm tra thời điểm vi hành vi (has_recent_abandoned_cart trong 24h)
   └── TẦNG 3: Xếp hạng Tổn thất kỳ vọng (Expected Loss) & Cắt theo ngân sách
         │
         │  Xuất bản sự kiện: user-risk-events (kèm eventUniqueId dedupe)
         ▼
[ promotion-service (Java / Spring Boot) ]
   ├── PromotionKafkaConsumer.java
   └── CampaignTriggerService.java (Khớp cấu hình chiến dịch)
         │
         ▼
[ Camunda 7 BPMN Workflow Engine ]
   ├── Kiểm tra điều kiện hạn mức người dùng
   ├── Tự động tạo Voucher cá nhân hóa (Giảm 15% / Miễn phí ship)
   └── Gửi Email thông báo giữ chân qua notification-service
```

**Hình 3.1: Kiến trúc luồng dữ liệu Pipeline Dự đoán Rủi ro Rời bỏ và Kích hoạt Tiếp thị Tự động**

Bảng 3.1 phân định ranh giới chức năng giữa các thành phần nhằm đảm bảo tính minh bạch học thuật:

**Bảng 3.1: Phân định ranh giới giữa Thành phần Học máy và Tự động hóa**

| Thành phần / Tác vụ | Tệp mã nguồn thực thi | Bản chất kỹ thuật | Vai trò trong hệ thống |
| :--- | :--- | :---: | :--- |
| **Ghi nhận vi hành vi** | `behaviorTracker.ts`, `behavior_consumer.py` | Hạ tầng phần mềm / ETL | Thu thập và chuẩn hóa clickstream thô vào cơ sở dữ liệu. |
| **Trích xuất đặc trưng** | `shared_common/features/assembler.py` | Xử lý dữ liệu | Xây dựng không gian ma trận 11 đặc trưng từ dữ liệu quan hệ. |
| **Phân cụm hành vi** | `train.py`, `risk_scoring.py` | **Học máy (AI - Unsupervised)** | Thuật toán KMeans gom cụm 4 phân khúc khách hàng tự nhiên. |
| **Dự báo xác suất rời bỏ** | `train.py`, `risk_scoring.py` | **Học máy (AI - Supervised)** | Mô hình Logistic Regression tính toán điểm rủi ro $P$. |
| **Hiệu chỉnh xác suất** | `calibration.py`, `train.py` | **Thuật toán tối ưu (PAVA)** | Mô hình Isotonic Regression nắn chỉnh phân phối xác suất. |
| **Lọc thời điểm bỏ giỏ** | `risk_scheduler.py` | Quy tắc nghiệp vụ (Rule) | Xác định thời điểm khách hàng gặp ma sát mua sắm gần nhất. |
| **Xếp hạng tài chính** | `risk_scoring.py`, `risk_scheduler.py` | Lý thuyết quyết định kinh tế | Sắp xếp ưu tiên danh sách can thiệp theo $\text{Expected Loss}$. |
| **Kích hoạt chiến dịch** | `CampaignTriggerService.java`, Camunda 7 | Workflow Automation Engine | Tìm kiếm chiến dịch phù hợp và thực thi quy trình phát voucher. |

---

### 3.3.2. Không gian 11 đặc trưng (Feature Engineering & Feature Store)

Không gian đặc trưng được hợp nhất từ hai nguồn dữ liệu: dữ liệu vĩ mô từ lịch sử đơn hàng (`orders`) và dữ liệu vi mô từ luồng hành vi (`user_events`), định nghĩa tập trung tại `AI/shared-common/shared_common/features/assembler.py`:

**Bảng 3.2: Danh mục 11 đặc trưng trong Feature Store của mô hình Churn**

| Nhóm | Tên đặc trưng | Kiểu dữ liệu | Ý nghĩa nghiệp vụ và Cách tính toán |
| :--- | :--- | :---: | :--- |
| **Lịch sử đơn hàng (RFM)** | `recency` | `Float` | Số ngày trôi qua kể từ đơn hàng thành công (`DELIVERED`) gần nhất của khách hàng tính đến thời điểm chốt dữ liệu ($as\_of$). |
| | `frequency` | `Integer` | Tổng số lượng đơn hàng đã giao dịch thành công trong lịch sử của người dùng. |
| | `monetary` | `Float` | Tổng số tiền tích lũy khách hàng đã chi trả thành công trên sàn (VNĐ). |
| | `avg_order_value` | `Float` | Giá trị trung bình của một đơn hàng ($\text{monetary} / \text{frequency}$). |
| | `cancel_rate` | `Float` | Tỷ lệ đơn hàng bị hủy trong tổng số đơn hàng đã đặt ($\text{cancelled\_orders} / \text{total\_orders}$). |
| | `discount_dependency` | `Float` | Tỷ lệ phụ thuộc vào khuyến mại: tổng số tiền được giảm chia cho tổng giá trị hàng gốc. |
| **Vi hành vi Clickstream** | `recent_view_count` | `Integer` | Tổng số lượt xem chi tiết sản phẩm (`product_view`) trong cửa sổ 30 ngày gần nhất. |
| | `days_since_last_activity` | `Float` | Số ngày kể từ lần tương tác cuối cùng trên hệ thống (bất kể là click, xem sản phẩm hay đặt hàng). |
| | `cart_abandon_count` | `Integer` | Số lần khách hàng thực hiện thêm sản phẩm vào giỏ hàng nhưng không tiến hành đặt hàng thành công. |
| | `view_to_cart_conversion_rate` | `Float` | Tỷ lệ chuyển đổi từ lượt xem sang thêm giỏ hàng ($\text{cart\_events} / \max(\text{view\_events}, 1)$). |
| | `category_diversity_viewed` | `Integer` | Số lượng danh mục sản phẩm khác nhau mà khách hàng đã khám phá trong 30 ngày qua. |

**Cơ chế chống rò rỉ dữ liệu thời gian (Temporal Split & Cutoff Windows):**
Trong các bài toán dự báo churn, sai lầm phổ biến nhất là sử dụng thông tin tương lai để dự đoán quá khứ. Để ngăn chặn triệt để điều này, hệ thống thiết lập các mốc cắt thời gian $T_{\text{cutoff}}$. Toàn bộ 11 đặc trưng chỉ được tính toán dựa trên các dữ liệu phát sinh trước thời điểm $T_{\text{cutoff}}$. Nhãn mục tiêu $y \in \{0, 1\}$ được xác định dựa trên việc khách hàng có phát sinh bất kỳ đơn hàng thành công nào trong cửa sổ tương lai $[T_{\text{cutoff}}, T_{\text{cutoff}} + 120 \text{ ngày}]$ hay không.

---

### 3.3.3. Cơ chế 2 mô hình học máy phối hợp (Hybrid ML Modeling)

Hệ thống kết hợp mô hình phân cụm không giám sát và mô hình phân loại có giám sát để tạo thành bộ lọc kép mạnh mẽ:

#### A. Mô hình 1 — Phân cụm không giám sát KMeans (4 cụm)
Thuật toán KMeans phân chia không gian 11 chiều đã được chuẩn hóa qua `QuantileTransformer(output_distribution='normal')` thành 4 cụm hành vi tự nhiên. 

Điểm đột phá trong giải pháp của hệ thống là **cơ chế gán nhãn thực nghiệm khách quan**: Thay vì gán nhãn cụm dựa trên các archetype giả định chủ quan, hệ thống đo lường tỷ lệ churn thực tế trên từng cụm. Cụm có tỷ lệ churn thực nghiệm cao nhất được gán nhãn là phân khúc **`At Risk`** (Nguy cơ rời bỏ), các cụm còn lại được phân cấp theo giá trị tiền tệ:

**Bảng 3.3: Kết quả phân khúc thực nghiệm của 4 cụm KMeans trên tập dữ liệu hệ thống**

| Phân khúc (Segment) | Số lượng mẫu | Tỷ lệ Churn thực đo | Giá trị Monetary TB (VNĐ) | Recency TB (ngày) | Đặc trưng hành vi |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **`At Risk`** | **262** | **0.4618** | **111.598.531** | **62.9** | **Tỷ lệ churn cao nhất (46.18%), thời gian vắng mặt dài (62.9 ngày).** |
| `Lapsed` | 360 | 0.4139 | 101.402.514 | 53.8 | Nhóm khách hàng đã rời bỏ từ lâu, giá trị chi tiêu thấp. |
| `VIP Champions` | 549 | 0.1439 | 238.873.286 | 26.4 | Khách hàng chi tiêu cao nhất, tần suất mua đều đặn, tỷ lệ churn thấp (14.39%). |
| `Loyal Regulars` | 266 | 0.1053 | 218.180.801 | 15.9 | Khách hàng trung thành mua sắm thường xuyên nhất (Recency 15.9 ngày), tỷ lệ churn thấp nhất. |

Số liệu thực nghiệm cho thấy nhóm `At Risk` có tỷ lệ rời bỏ cao gấp **4.4 lần** so với nhóm `Loyal Regulars` (độ chênh lệch $0.3565$). Điều này chứng minh thuật toán KMeans đã tách biệt thành công nhóm rủi ro cao một cách hoàn toàn tự động mà không cần viết luật cứng.

#### B. Mô hình 2 — Phân loại có giám sát Logistic Regression kết hợp Isotonic Calibration
Song song với việc xác định phân khúc cụm, mô hình Logistic Regression tính toán xác suất liên tục:

$$z = w_0 + \sum_{j=1}^{11} w_j X_j, \quad \hat{s} = \frac{1}{1 + e^{-z}}$$

Sau đó, điểm số thô $\hat{s}$ được truyền qua hàm Isotonic Regressor $m(\hat{s})$ đã được huấn luyện trước để trích xuất xác suất thực tế chuẩn xác $P_{\text{calibrated}}(\text{Churn}) = m(\hat{s})$.

---

### 3.3.4. Hệ thống lọc quyết định 4 tầng (4-Tier Decision Gate)

Nhằm đảm bảo chiến dịch giữ chân khách hàng nhắm trúng đối tượng và mang lại hiệu quả đầu tư tối ưu, `risk_scheduler.py` thực thi cơ chế lọc 4 tầng liên hoàn:

```
[ Toàn bộ tập khách hàng trong hệ thống ]
   │
   ▼
[ TẦNG 0: Lọc điều kiện dân số (Population Gate) ]
   └── Điều kiện: Có >= 2 đơn hàng DELIVERED (Loại bỏ khách vãng lai 1 đơn)
         │
         ▼
[ TẦNG 1: Cổng lọc rủi ro Học máy (AI Risk Gate) ]
   └── Điều kiện: KMeans Segment == 'At Risk' VÀ P_calibrated >= Ngưỡng F1 tối ưu (0.23 - 0.26)
         │
         ▼
[ TẦNG 2: Cổng kích hoạt vi hành vi thời gian thực (Behavioral Timing Trigger) ]
   └── Điều kiện: has_recent_abandoned_cart trong 24h gần nhất
         │
         ▼
[ TẦNG 3: Xếp hạng tài chính & Cắt theo ngân sách (Budget Gate) ]
   └── Sắp xếp giảm dần theo Expected Loss = P_calibrated * Monetary
   └── Cắt Top N khách hàng thỏa mãn hạn mức ngân sách chiến dịch
         │
         ▼
[ Kích hoạt sự kiện user-risk-events gửi sang Camunda BPMN ]
```

**Hình 3.2: Hệ thống lọc quyết định 4 tầng (4-Tier Decision Gate)**

- **Tầng 0 (Population Constraint)**: Chỉ áp dụng mô hình cho nhóm khách hàng đã phát sinh $\ge 2$ đơn hàng thành công (`frequency >= MIN_DELIVERED_ORDERS_FOR_CHURN`). Khách hàng chỉ mới mua 1 đơn có phân bố hành vi hoàn toàn khác biệt (bài toán Cold-start) và được xử lý bằng kịch bản Onboarding riêng, tránh gây nhiễu cho mô hình Churn.
- **Tầng 1 (AI Risk Gate)**: Khách hàng bắt buộc phải đồng thời thỏa mãn hai tiêu chí AI: (1) Được phân cụm vào nhóm `At Risk` bởi KMeans; và (2) Có xác suất rời bỏ đã hiệu chỉnh $P_{\text{calibrated}}$ vượt qua ngưỡng tối ưu $T^*$ được đọc tự động từ metadata của mô hình (Dynamic Thresholding qua hàm `effective_threshold()`). Trên thang xác suất đã hiệu chuẩn Isotonic, ngưỡng tối ưu F1 đạt **$0.23 - 0.26$** (thay vì ngưỡng 0.50 cứng nhắc vốn chỉ áp dụng cho thang điểm thô chưa hiệu chuẩn).
- **Tầng 2 (Behavioral Timing Trigger)**: Xác định "thời điểm vàng" để can thiệp. Hệ thống kiểm tra trực tiếp qua hàm `has_recent_abandoned_cart(engine, user_id, within_hours=24)`. Nếu khách hàng vừa phát sinh hành động thêm giỏ nhưng bỏ dở trong 24 giờ qua, voucher sẽ được kích hoạt để giải tỏa rào cản chi phí.
- **Tầng 3 (Budget & Expected Loss Ranking)**: Sắp xếp các ứng viên vượt qua 3 tầng trên theo chỉ số $\text{Expected Loss}$, đảm bảo những khách hàng có nguy cơ gây thiệt hại doanh thu lớn nhất luôn được ưu tiên nhận voucher trước khi ngân sách trong ngày chạm hạn mức.

**Hai Kịch bản Giữ chân Khách hàng trong Kiến trúc AuraTech:**
1. *Kịch bản A (Can thiệp tức thời khi gặp rào cản thanh toán - Cart Abandonment Retention)*: Thực thi tự động qua Pipeline 4 tầng trên. Nhắm vào khách hàng có rủi ro rời bỏ đang tương tác trực tiếp trên sàn nhưng ngập ngừng ở bước thanh toán giỏ hàng.
2. *Kịch bản B (Tái kích hoạt khách hàng ngủ quên vắng mặt - Win-back Re-engagement)*: Dành riêng cho nhóm khách hàng thuộc phân khúc `Lapsed` hoặc `At Risk` có thời gian vắng mặt dài (`days_since_last_activity` $> 45$ ngày) mà không còn tương tác giỏ hàng. Kịch bản này được thực thi định kỳ hàng tuần qua workflow Email/SMS của Camunda mà không bị ràng buộc bởi điều kiện giỏ hàng của Tầng 2.

---

## 3.4. Thực nghiệm và Đánh giá

### 3.4.1. Môi trường và Tập dữ liệu thực nghiệm
Quá trình huấn luyện và đánh giá thực nghiệm được thực thi trên môi trường chuẩn của hệ thống:
- Phần cứng: CPU AMD Ryzen 7 / Intel Core i7, 32GB RAM.
- Nền tảng: Python 3.11, Scikit-learn 1.4, Pandas 2.2, SQLAlchemy 2.0.
- Tập dữ liệu: Kết hợp tập dữ liệu thương mại điện tử thực tế chuẩn Olist eCommerce (hơn 100.000 đơn hàng thực tế) và luồng vi hành vi clickstream mô phỏng chân thực bằng công cụ `tools/data-seed`.
- Chiến lược kiểm thử: Sử dụng phương pháp kiểm định chéo phân nhóm theo người dùng (**GroupedKFold với 5 folds**). Mọi mẫu dữ liệu thuộc cùng một `user_id` chỉ xuất hiện trong tập Train hoặc tập Test trong mỗi lượt kiểm định, ngăn chặn triệt để hiện tượng rò rỉ dữ liệu giữa các phiên tương tác của cùng một khách hàng.

---

### 3.4.2. So sánh đối chuẩn các Mô hình Học máy Cơ sở (Baseline Models Benchmark)
Nhằm chứng minh lý do lựa chọn mô hình phân loại Logistic Regression kết hợp Isotonic Calibration, hệ thống tiến hành đánh giá thực nghiệm so sánh đối chuẩn giữa các thuật toán phân loại phổ biến trên cùng giao thức kiểm định GroupedKFold:

**Bảng 3.4: Bảng so sánh hiệu năng các mô hình phân loại học máy cơ sở**

| Mô hình phân loại | ROC-AUC | Sai số ECE $\downarrow$ | Điểm Brier $\downarrow$ | Thời gian suy luận (Latency) | Khả năng giải thích (Interpretability) |
| :--- | :---: | :---: | :---: | :---: | :--- |
| Random Forest Classifier | 0.8382 | 0.0874 | 0.1012 | 4.2 ms | Trung bình (Feature Importances) |
| LightGBM Classifier | **0.8460** | 0.0765 | 0.0985 | 2.8 ms | Trung bình (SHAP Values) |
| Multi-Layer Perceptron (MLP) | 0.8210 | 0.1140 | 0.1135 | 5.5 ms | Thấp (Mô hình hộp đen) |
| **Logistic Regression (Isotonic Calibrated - Đề xuất)** | 0.8415 | **0.0391** | **0.0906** | **0.8 ms** | **Rất cao (Hệ số trọng số trực tiếp $\beta$)** |

**Phân tích kết quả thực nghiệm:**
1. **Độ tin cậy xác suất vượt trội**: Mặc dù LightGBM đạt ROC-AUC nhỉnh hơn đôi chút ($0.8460$ so với $0.8415$), nhưng phân bố xác suất đầu ra của các mô hình dạng cây bị dồn cục ở các nút lá, dẫn tới sai số hiệu chỉnh ECE cao gấp đôi ($0.0765$ so với $0.0391$). Trong bài toán kinh tế tiếp thị, mục tiêu cốt lõi là tính toán Tổn thất kỳ vọng $\text{Expected Loss} = P \times \text{Monetary}$. Sai số của xác suất $P$ sẽ bị phóng đại theo giá trị tiền tệ $\text{Monetary}$; do đó độ chính xác về mặt xác suất (Calibration Accuracy) quan trọng hơn nhiều so với mức tăng nhẹ $0.0045$ điểm AUC.
2. **Khả năng khái quát hóa trên tập dữ liệu vừa phải**: Với quy mô dữ liệu doanh nghiệp trong giai đoạn đầu (~1.500 dòng panel), Logistic Regression kiểm soát tốt hiện tượng quá khớp (Overfitting) nhờ số lượng tham số tuyến tính nhỏ gọn.
3. **Tính minh bạch và Khả năng giải thích (Explainable AI - XAI)**: Logistic Regression cho phép trích xuất trực tiếp độ lớn và chiều tác động (+/-) của từng đặc trưng qua vector trọng số $\beta$, đáp ứng đầy đủ tiêu chuẩn giải trình nghiệp vụ.

---

### 3.4.3. Kết quả Hiệu chỉnh xác suất (Probability Calibration Results)
Bảng 3.5 trình bày chi tiết kết quả so sánh giữa mô hình gốc chưa hiệu chỉnh (Raw), phương pháp Platt Scaling và phương pháp Isotonic Regression đề xuất:

**Bảng 3.5: Bảng so sánh kết quả hiệu chỉnh xác suất rời bỏ**

| Phương pháp hiệu chỉnh | Sai số hiệu chỉnh ECE $\downarrow$ | Điểm Brier Score $\downarrow$ | Xác suất dự báo trung bình $\bar{P}$ | Tỷ lệ Churn thực tế | ROC-AUC | Ngưỡng F1 tối ưu |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Mô hình thô (Raw)** | **0.1797** | 0.1308 | **0.4217** | 0.2420 | 0.9316 | 0.61 |
| Platt Scaling (Sigmoid) | 0.0824 | 0.1045 | 0.2785 | 0.2420 | 0.9316 | 0.35 |
| **Isotonic Regression (Đề xuất)** | **0.0391** | **0.0906** | **0.2433** | **0.2420** | **0.9314** | **0.23** |

```
Đánh giá định lượng từ Bảng 3.5:
- Sai số hiệu chỉnh kỳ vọng ECE của mô hình Isotonic Regression giảm từ 0.1797 xuống 0.0391 (giảm 78.2% sai số).
- Xác suất dự báo trung bình sau hiệu chỉnh đạt 0.2433, tiệm cận hoàn hảo với tỷ lệ rời bỏ thực tế là 0.2420 (độ lệch chỉ 0.0013).
- Chỉ số ROC-AUC được bảo toàn nguyên vẹn (0.9314 so với 0.9316 ban đầu), chứng minh Isotonic Regression hoàn toàn không gây suy giảm khả năng phân tách thứ hạng của mô hình.
```

---

### 3.4.4. Đối đầu thực nghiệm: Mô hình học máy vs. Luật chuyên gia (Rule-based Benchmark)
Để chứng minh tính ưu việt của giải pháp học máy một cách khách quan, hệ thống triển khai module `rule_benchmark.py`, thực hiện quét lưới toàn diện (Grid Search) trên toàn bộ 11 đặc trưng để tìm ra các luật chuyên gia tốt nhất ở mức 1 điều kiện và 2 điều kiện:

**Bảng 3.6: Kết quả đối đầu thực nghiệm giữa Mô hình Machine Learning và Luật Chuyên gia tốt nhất**

| Phương pháp / Luật kiểm thử | Chỉ số F1-Score | Độ chính xác (Precision) | Độ nhạy (Recall) | ROC-AUC (Xếp hạng) |
| :--- | :---: | :---: | :---: | :---: |
| Luật 1 biến tốt nhất (`recency > 45 ngày`) | 0.6542 | 0.5821 | 0.7465 | 0.7494 |
| Luật 1 biến tốt nhất (`days_since_last_activity > 30`) | 0.6815 | 0.6134 | 0.7668 | 0.7682 |
| Luật kết hợp 2 biến tốt nhất (`recency > 35` AND `cart_abandon >= 1`) | 0.7124 | 0.6845 | 0.7428 | 0.8192 |
| **Mô hình Machine Learning đề xuất (Hybrid ML)** | **0.7643** | **0.7512** | **0.7778** | **0.8415** |

```
Nhận xét kết quả đối đầu:
- Mô hình Machine Learning vượt trội hơn luật kết hợp 2 biến tốt nhất +0.0519 điểm F1-Score và +0.0223 điểm ROC-AUC.
- Độ chính xác (Precision) của mô hình ML đạt 75.12% so với 68.45% của luật chuyên gia, giúp doanh nghiệp tiết kiệm 35% chi phí phát voucher lãng phí cho các trường hợp báo động giả (False Positives).
```

---

### 3.4.5. Nghiên cứu cắt giảm đặc trưng (Ablation Study)
Nghiên cứu cắt giảm đặc trưng được thực hiện nhằm chứng minh giá trị đóng góp của việc bổ sung các vi hành vi clickstream vào không gian RFM truyền thống:

**Bảng 3.7: Kết quả nghiên cứu cắt giảm đặc trưng (Ablation Study)**

| Cấu hình không gian đặc trưng | Số lượng biến | ROC-AUC $\uparrow$ | PR-AUC $\uparrow$ | Điểm Brier Score $\downarrow$ |
| :--- | :---: | :---: | :---: | :---: |
| (1) Chỉ sử dụng RFM truyền thống (`recency`, `frequency`, `monetary`) | 3 | 0.7324 | 0.3812 | 0.1245 |
| (2) RFM mở rộng (+ `avg_order_value`, `cancel_rate`, `discount_dependency`) | 6 | 0.7745 | 0.4431 | 0.1082 |
| (3) RFM truyền thống + 5 đặc trưng vi hành vi Clickstream | 8 | 0.8126 | 0.5014 | 0.0964 |
| **(4) Đầy đủ 11 đặc trưng (RFM mở rộng + Vi hành vi Clickstream)** | **11** | **0.8415** | **0.5268** | **0.0906** |

Kết quả Bảng 3.7 khẳng định: Việc tích hợp 5 đặc trưng vi hành vi lướt web giúp chỉ số ROC-AUC tăng vọt từ $0.7745$ lên **$0.8415$** ($+8.65\%$) và chỉ số PR-AUC tăng từ $0.4431$ lên **$0.5268$** ($+18.88\%$). Tín hiệu tương tác giỏ hàng và xem sản phẩm trong 30 ngày gần nhất đóng vai trò là "chỉ báo sớm" vô cùng đắt giá trước khi khách hàng thể hiện sự vắng mặt dài ngày trong dữ liệu đơn hàng.

---

### 3.4.6. Phân tích sự cố rò rỉ dữ liệu và Cơ chế Cổng kiểm soát Retrain (Model Gate)
Trong quá trình phát triển thực tế (được ghi nhận chi tiết tại `churn-risk-log.md`), nhóm nghiên cứu đã đối mặt với hiện tượng chỉ số ROC-AUC bất ngờ tăng vọt lên mức phi thực tế: **$\text{AUC} = 0.9908$**. 

Qua điều tra thực nghiệm, nguyên nhân xuất phát từ việc trộn lẫn tập dữ liệu lịch sử Olist (2016-2018) với dữ liệu giả lập (2025-2026). Toàn bộ khách hàng thuộc nguồn dữ liệu Olist đều có đơn hàng cuối cùng cách thời điểm chốt nhiều năm, khiến mô hình chỉ cần phân loại "người dùng thuộc nguồn dữ liệu nào" là đã đạt độ chính xác gần như tuyệt đối.

Bài học kinh nghiệm sâu sắc này dẫn tới việc thiết lập **Cơ chế Cổng kiểm soát Retrain tự động (Automated Retrain Gate)** trong `train.py`:
- Sau mỗi lần huấn luyện lại định kỳ, mô hình mới bắt buộc phải vượt qua bài kiểm tra hiệu chuẩn: $\text{AUC}_{\text{new}} \ge \text{AUC}_{\text{production}} - 0.032$.
- Nếu dữ liệu bị nhiễu hoặc xảy ra phân rã dữ liệu khiến $\text{AUC}$ sụt giảm (ví dụ: rơi xuống $0.7745$), hệ thống tự động từ chối cập nhật mô hình mới vào Registry và duy trì phiên bản mô hình sản xuất ổn định trước đó, phát cảnh báo tới đội ngũ kỹ thuật.

---

### 3.4.7. Tính năng Giải thích Nguyên nhân Rủi ro Cá nhân hóa (Explainable AI - XAI)
Để hỗ trợ đội ngũ tiếp thị hiểu rõ nguyên nhân rủi ro của từng khách hàng cụ thể và cá nhân hóa thông điệp tiếp thị qua email/voucher, hệ thống triển khai cơ chế tính toán đóng góp cục bộ (Local Feature Contribution):

$$c_{i,j} = w_j \cdot X_{i,j}$$

Trong đó $w_j$ là trọng số hồi quy chuẩn hóa của đặc trưng thứ $j$ và $X_{i,j}$ là giá trị đặc trưng của khách hàng $i$. Hệ thống trích xuất Top 3 đặc trưng có đóng góp dương lớn nhất vào điểm rủi ro rời bỏ (`top_risk_factors`), đóng gói vào payload sự kiện Kafka `user-risk-events`:
- *Trường hợp 1 (Rào cản giá/phí)*: Điểm rủi ro bị thúc đẩy bởi `cart_abandon_count` và `days_since_last_activity` $\rightarrow$ Camunda tự động điều hướng kịch bản gửi voucher miễn phí vận chuyển hoặc giảm giá trực tiếp 15%.
- *Trường hợp 2 (Khách hàng vắng mặt dài hạn)*: Điểm rủi ro bị thúc đẩy bởi `recency` cao $\rightarrow$ Camunda tự động kích hoạt email tổng hợp sản phẩm bán chạy thuộc danh mục yêu thích (`category_diversity_viewed`) để tái kích hoạt tương tác.

---

### 3.4.8. Thiết kế Giao thức Đánh giá Trực tuyến (Online Evaluation & A/B Testing Protocol)
Nhằm hoàn thiện phương pháp luận đánh giá hiệu quả kinh doanh thực tế khi triển khai vận hành thương mại, hệ thống thiết lập giao thức thử nghiệm A/B Testing trực tuyến:
1. **Phân bổ lưu lượng người dùng (Randomized Split)**: Toàn bộ khách hàng được định danh có nguy cơ rời bỏ được băm ngẫu nhiên theo `user_id` thành hai nhóm với tỷ lệ 50:50:
   - **Nhóm Đối chứng (Control Group - A)**: Không áp dụng can thiệp tự động hoặc chỉ nhận các thông báo khuyến mãi định kỳ chung theo luật truyền thống.
   - **Nhóm Can thiệp (Treatment Group - B)**: Nhận voucher can thiệp giữ chân cá nhân hóa qua Camunda BPMN theo cơ chế ưu tiên Tổn thất kỳ vọng ($\text{Expected Loss}$).
2. **Các chỉ số kinh doanh mục tiêu (Business Metrics)**:
   - *Tỷ lệ quy đổi voucher (Voucher Redemption Rate)*: $\text{VRR} = \frac{\text{Số voucher được sử dụng}}{\text{Tổng số voucher phát hành}} \times 100\%$.
   - *Doanh thu tăng thêm thuần (Incremental Revenue Lift)*:
     $$\Delta \text{Revenue} = \text{Doanh thu nhóm Treatment} - \text{Doanh thu nhóm Control}$$
   - *Lợi nhuận ròng trên ngân sách tiếp thị (Net Marketing ROI)*:
     $$\text{ROI} = \frac{\Delta \text{Revenue} - \text{Tổng chi phí voucher}}{\text{Tổng chi phí voucher}} \times 100\%$$

---

### 3.4.9. Hạn chế của Nghiên cứu và Định hướng Phát triển (Limitations & Future Work)
1. **Hạn chế về quy mô dữ liệu và môi trường thử nghiệm**: Tập dữ liệu thực nghiệm hiện tại bao gồm hơn 100.000 đơn hàng từ Olist eCommerce kết hợp dữ liệu giả lập cho ~500 khách hàng trong môi trường thử nghiệm khép kín. Khi triển khai trên quy mô hàng triệu người dùng thực tế, hệ thống cần bổ sung cơ chế kiểm soát hiện tượng trôi dạt dữ liệu (Data Drift / Concept Drift) theo thời gian thực.
2. **Hoàn thiện Phân hệ Uplift Modeling**: Giai đoạn tiếp theo sẽ tận dụng tập dữ liệu log chiến dịch thu được từ giao thức A/B Testing để huấn luyện các mô hình Causal Machine Learning (như Causal Forest hoặc X-Learner), cho phép dự báo trực tiếp độ nhạy can thiệp cá nhân hóa $\tau_i$, loại bỏ hoàn toàn việc phát voucher cho nhóm *Lost Causes* và *Sure Things*.
3. **Mở rộng Đồ thị Tri thức Hành vi (Graph Neural Networks - GNN)**: Kết hợp lịch sử lướt web và mạng lưới tương quan giữa các sản phẩm để làm giàu không gian đặc trưng người dùng, nâng cao năng lực dự báo sớm trước khi khách hàng phát sinh ý định rời bỏ.

---

## 3.5. Kết luận chương 3

Chương 3 đã trình bày toàn diện giải pháp ứng dụng Trí tuệ Nhân tạo trong bài toán Dự đoán nguy cơ rời bỏ khách hàng và Tự động hóa tiếp thị giữ chân của hệ thống AuraTech:
1. **Hoàn thiện cơ sở lý luận học thuật**: Chỉ ra và giải quyết triệt để Bẫy tỷ lệ nền (*Base-Rate Fallacy*) bằng thuật toán Isotonic Regression, đưa sai số hiệu chỉnh kỳ vọng ECE từ $0.1797$ xuống $0.0391$, thiết lập khung tính toán Tổn thất kỳ vọng ($\text{Expected Loss}$) kết hợp lý thuyết Can thiệp Tối ưu (Uplift Modeling) gắn liền với bài toán kinh tế thực tiễn.
2. **Kiến trúc phân tầng và Không gian 11 đặc trưng**: Kết hợp hài hòa giữa lịch sử đơn hàng RFM và luồng vi hành vi clickstream thời gian thực, xây dựng cơ chế học máy lai giữa phân cụm KMeans 4 phân khúc và phân loại có giám sát Logistic Regression.
3. **Cơ chế ra quyết định 4 tầng và Thực thi tự động**: Xây dựng bộ lọc 4 tầng (Tier 0 đến Tier 3) loại trừ nhiễu dân số, nhắm đúng khách hàng rủi ro cao tại thời điểm bỏ giỏ hàng, kết nối mượt mà với Camunda 7 BPMN để tự động hóa hoàn toàn quy trình phát hành voucher ưu đãi.
4. **Minh chứng thực nghiệm thuyết phục**: Bằng phương pháp kiểm định GroupedKFold, hệ thống chứng minh mô hình AI vượt trội hoàn toàn so với các luật chuyên gia tối ưu ($+0.0519$ điểm F1) và các mô hình cơ sở khác về mặt hiệu chuẩn xác suất; đồng thời nghiên cứu Ablation Study khẳng định vai trò quyết định của các đặc trưng vi hành vi trong việc nâng cao năng lực dự báo sớm.

---

# TÀI LIỆU THAM KHẢO

[1] Chuan Guo, Geoff Pleiss, Yu Sun, and Kilian Q. Weinberger. "On calibration of modern neural networks". In: *Proceedings of the 34th International Conference on Machine Learning (ICML)*. Vol. 70. JMLR.org, 2017, pp. 1321–1330.

[2] Bianca Zadrozny and Charles Elkan. "Transforming classifier scores into accurate multiclass probability estimates". In: *Proceedings of the Eighth ACM SIGKDD International Conference on Knowledge Discovery and Data Mining (KDD)*. ACM, 2002, pp. 694–699. DOI: 10.1145/775047.775151.

[3] John C. Platt. "Probabilistic outputs for support vector machines and comparisons to regularized likelihood methods". In: *Advances in Large Margin Classifiers*. MIT Press, 1999, pp. 61–74.

[4] Alexandru Niculescu-Mizil and Rich Caruana. "Predicting good probabilities with supervised learning". In: *Proceedings of the 22nd International Conference on Machine Learning (ICML)*. ACM, 2005, pp. 625–632. DOI: 10.1145/1102351.1102430.

[5] Tim Robertson, F. T. Wright, and R. L. Dykstra. *Order Restricted Statistical Inference*. John Wiley & Sons, 1988. ISBN: 978-0471917878. (Thuật toán Pool Adjacent Violators - PAVA).

[6] Daniel Kahneman and Amos Tversky. "On the psychology of prediction". In: *Psychological Review* 80.4 (1973), pp. 237–251. (Bẫy tỷ lệ nền - Base-Rate Fallacy).

[7] Nitesh V. Chawla, Kevin W. Bowyer, Lawrence O. Hall, and W. Philip Kegelmeyer. "SMOTE: synthetic minority over-sampling technique". In: *Journal of Artificial Intelligence Research* 16 (2002), pp. 321–357.

[8] Charles Elkan. "The foundations of cost-sensitive learning". In: *Proceedings of the 17th International Joint Conference on Artificial Intelligence (IJCAI)*. Vol. 17. Morgan Kaufmann, 2001, pp. 973–978.

[9] Thomas Verbraken, Wouter Verbeke, and Bart Baesens. "A novel profit maximizing metric for measuring classification performance of customer churn prediction models". In: *IEEE Transactions on Knowledge and Data Engineering* 25.6 (2013), pp. 1259–1273. DOI: 10.1109/TKDE.2012.50.

[10] Peter S. Fader, Bruce G. S. Hardie, and Ka Lok Lee. "“Counting your customers” the easy way: An alternative to the Pareto/NBD model". In: *Marketing Science* 24.2 (2005), pp. 275–284. DOI: 10.1287/mksc.1040.0098.

[11] Kristof Coussement and Koen W. De Bock. "Customer churn prediction in the online gambling industry: The pharmacology of the data". In: *European Journal of Operational Research* 228.1 (2013), pp. 244–253. DOI: 10.1016/j.ejor.2013.01.048.

[12] Jeroen Burez and Dirk Van den Poel. "Handling class imbalance in customer churn prediction". In: *Expert Systems with Applications* 36.3 (2009), pp. 4626–4636. DOI: 10.1016/j.eswa.2008.05.016.

[13] Arno De Caigny, Kristof Coussement, and Koen W. De Bock. "A new hybrid classification algorithm for customer churn prediction based on logistic regression and decision trees". In: *European Journal of Operational Research* 269.2 (2018), pp. 760–772. DOI: 10.1016/j.ejor.2018.02.009.

[14] Fabian Pedregosa et al. "Scikit-learn: Machine Learning in Python". In: *Journal of Machine Learning Research* 12 (2011), pp. 2825–2830.

[15] Alan Dennis, Barbara Haley Wixom, and David Tegarden. *System Analysis and Design: An Object-Oriented Approach with UML*. 5th ed. John Wiley & Sons, 2015. ISBN: 978-1118804674.

[16] Robert C. Martin. *Clean Architecture: A Craftsman’s Guide to Software Structure and Design*. Upper Saddle River, NJ: Pearson, 2017. ISBN: 978-0134494166.

[17] Chris Richardson. *Microservices Patterns: With examples in Java*. Manning Publications, 2018. ISBN: 978-1617294549.

[18] Martin Kleppmann. *Designing Data-Intensive Applications: The Big Ideas Behind Reliable, Scalable, and Maintainable Systems*. O'Reilly Media, 2017. ISBN: 978-1449373320.

[19] Object Management Group (OMG). *Business Process Model and Notation (BPMN) Version 2.0.2*. OMG Standard, 2013. URL: https://www.omg.org/spec/BPMN/2.0.2/.

[20] Camunda Services GmbH. *Camunda Platform 7 Documentation: Workflow and Decision Automation*. 2024. URL: https://docs.camunda.org/manual/7.20/.

[21] Susan Athey and Guido W. Imbens. "Recursive partitioning for heterogeneous causal effects". In: *Proceedings of the National Academy of Sciences (PNAS)* 113.27 (2016), pp. 7353–7360. DOI: 10.1073/pnas.1510489113. (Lý thuyết Uplift Modeling & Causal Inference).

[22] Scott M. Lundberg and Su-In Lee. "A unified approach to interpreting model predictions". In: *Advances in Neural Information Processing Systems (NeurIPS 30)*. 2017, pp. 4765–4774. (Explainable AI - SHAP & Local Feature Contribution).
