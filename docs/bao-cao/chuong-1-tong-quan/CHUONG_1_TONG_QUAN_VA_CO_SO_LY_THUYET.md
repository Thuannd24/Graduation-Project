# CHƯƠNG 1: TỔNG QUAN VỀ ĐỀ TÀI VÀ CƠ SỞ KHOA HỌC HỆ THỐNG

### BẢN ĐỒ CHƯƠNG (CHAPTER ROADMAP)
* **Bối cảnh & Bài toán (1.1, 1.2):** Xu hướng thương mại điện tử thế hệ mới; bài toán khám phá sản phẩm (Search & Recommendation); bài toán giao dịch phân tán và kiểm soát nhất quán kho hàng (Distributed Transactions & Concurrency Control); khảo sát giải pháp liên quan (Amazon Rufus, Shopify Search, các bài báo top-tier) và định vị phạm vi đóng góp của đề tài.
* **Cơ sở Kiến trúc Phân tán (1.3):** Tổ chức Microservices (Spring Boot 3.2.5, React 19, FastAPI); định tuyến và cô lập lỗi (Spring Cloud Gateway, Resilience4j Circuit Breaker); bảo vệ truy cập đa tầng (Keycloak OAuth 2.0 / OIDC); lưu trữ đa mô hình (Polyglot Persistence); kiến trúc hướng sự kiện với Transactional Outbox (Debezium CDC + Kafka + Saga Choreography); kiểm soát đồng thời trên Redis và tự động hóa quy trình nghiệp vụ với Camunda 7 BPMN.
* **Cơ sở Lý thuyết Trí tuệ Nhân tạo & Dịch vụ Thông minh (1.4):** Hàm xếp hạng từ khóa BM25 và độ đo IDF; biểu diễn ngữ nghĩa không gian vector (Multilingual-E5-large) và chỉ mục FAISS; hợp nhất thứ hạng lai bằng Reciprocal Rank Fusion (RRF); mô hình gợi ý tuần tự SASRec (Self-Attention); kiến trúc Trợ lý ảo tư vấn thông minh Aura Chatbot (Dual-RAG, One-Pass NLU JSON Schema, Gatekeeper, No-LLM Direct Response); phân hệ dự báo rủi ro rời bỏ (AI Churn Risk & Retention).
* **Phương pháp Nghiên cứu, Khung Đánh giá & Bố cục Đồ án (1.5):** Quy trình phát triển phần mềm lặp theo mô hình Agile/Scrum (4 Sprint Roadmap); Khung đánh giá chất lượng và tính đúng đắn khoa học (Bảng 1.4); Ma trận ánh xạ Yêu cầu $\rightarrow$ Cơ sở Lý thuyết $\rightarrow$ Lựa chọn AuraTech (Bảng 1.5); Tóm tắt cấu trúc các chương tiếp theo.

---

## 1.1. Bối cảnh và Bài toán Thương mại điện tử

### 1.1.1. Bối cảnh chuyển đổi số và Xu hướng sàn thương mại điện tử thế hệ mới
Chuyển đổi số trong lĩnh vực bán lẻ là quá trình ứng dụng toàn diện các công nghệ số tiên tiến nhằm tái cấu trúc chuỗi cung ứng, tự động hóa quy trình vận hành và nâng cao trải nghiệm mua sắm của khách hàng. Trong bối cảnh cuộc Cách mạng Công nghiệp 4.0, sự phát triển vượt bậc của Trí tuệ nhân tạo (AI), Điện toán đám mây (Cloud Computing), Dữ liệu lớn (Big Data) và Kiến trúc hướng dịch vụ phân tán (Microservices Architecture) đã làm thay đổi sâu sắc phương thức thương mại truyền thống, biến các sàn thương mại điện tử thành trung tâm kết nối trực tiếp, linh hoạt giữa doanh nghiệp và người tiêu dùng.

Tại Việt Nam, thương mại điện tử được xác định là một trong những trụ cột tiên phong của nền kinh tế số theo Quyết định số 645/QĐ-TTg của Thủ tướng Chính phủ phê duyệt Kế hoạch tổng thể phát triển thương mại điện tử quốc gia giai đoạn 2021–2025. Theo Báo cáo Kinh tế số Đông Nam Á (*e-Conomy SEA 2024*) do Google, Temasek và Bain & Company công bố, tổng giá trị hàng hóa (GMV) thương mại điện tử Việt Nam duy trì tốc độ tăng trưởng kép hàng năm (CAGR) trên 18%, dự kiến đạt mốc 35 tỷ USD vào năm 2025. Người tiêu dùng hiện đại không chỉ tìm kiếm sự thuận tiện trong thanh toán và giao nhận, mà còn đòi hỏi các trải nghiệm cá nhân hóa sâu sắc, dịch vụ hỗ trợ khách hàng tức thì và khả năng đáp ứng ổn định của hệ thống trong những đợt mở bán cao điểm.

![Hình 1.1: Biểu đồ tăng trưởng quy mô thị trường Thương mại điện tử Việt Nam](images/hinh_1_1_quy_mo_tmdt.png)

*Hình 1.1: Biểu đồ tăng trưởng quy mô thị trường Thương mại điện tử Việt Nam giai đoạn 2020 – 2025 (Nguồn: Báo cáo e-Conomy SEA)*

Thị trường thương mại điện tử hiện đại đang chứng kiến sự chuyển dịch mang tính bước ngoặt từ các hệ thống nguyên khối (Monolith) truyền thống sang các nền tảng thông minh thế hệ mới với các xu hướng công nghệ tiêu biểu:
1. **Kiến trúc Microservices hướng sự kiện (Event-Driven Microservices)**: Tách biệt các miền nghiệp vụ thành những dịch vụ độc lập, giao tiếp bất đồng bộ qua hàng đợi thông điệp Apache Kafka, cho phép hệ thống mở rộng linh hoạt theo tải cục bộ và cô lập lỗi hiệu quả [1].
2. **Bộ nhớ đệm phân tán và kiểm soát truy cập đồng thời cao**: Ứng dụng Redis Cluster với các kịch bản thực thi nguyên tử (Lua Scripts) và Khóa phân tán (Distributed Locks) nhằm xử lý bài toán giữ chỗ kho và chống bán vượt tồn kho (Over-selling) trong các đợt Flash Sale [2].
3. **Tự động hóa quy trình nghiệp vụ (Business Process Automation)**: Ứng dụng các công cụ điều phối luồng công việc như Camunda 7 BPMN để cấu hình linh hoạt các chiến dịch khuyến mãi, tự động cấp phát voucher và tính điểm thưởng theo hành vi người dùng [3].
4. **Trợ lý ảo thông minh hướng tác vụ (Task-oriented Conversational Agent)**: Ứng dụng các Mô hình Ngôn ngữ Lớn (LLMs) kết hợp với kiến trúc Tăng cường Tri thức Bằng Truy xuất (RAG) để tư vấn sản phẩm, so sánh thông số kỹ thuật thời gian thực và hỗ trợ tra cứu đơn hàng trực tiếp bằng ngôn ngữ tự nhiên [4].
5. **Khám phá và gợi ý cá nhân hóa sâu**: Tích hợp tìm kiếm ngữ nghĩa, tìm kiếm kết hợp (Hybrid Search) và các mô hình học sâu đề xuất sản phẩm tuần tự (SASRec) dựa trên lịch sử tương tác thời gian thực, giúp tối ưu hóa tỷ lệ chuyển đổi đơn hàng.

---

### 1.1.2. Thách thức cốt lõi trong hệ thống bán lẻ công nghệ trực tuyến
Bên cạnh cơ hội phát triển vượt bậc, hoạt động thiết kế và vận hành các nền tảng thương mại điện tử thực tế vẫn đối mặt với hai nhóm thách thức bản chất:

#### A. Thách thức về Trải nghiệm Khám phá và Tương tác Khách hàng
1. **Khoảng cách từ vựng trong tìm kiếm (Vocabulary Mismatch)**: Khách hàng thường tìm kiếm bằng các mô tả nhu cầu tự nhiên (ví dụ: *"tai nghe chống ồn tốt đi máy bay"*, *"điện thoại pin trâu chơi game mượt"*), trong khi cơ sở dữ liệu sản phẩm chỉ chứa các thông số kỹ thuật khô khan (mAh, chipset, active noise cancelling). Công cụ tìm kiếm từ khóa truyền thống (Lexical Search) hoàn toàn bất lực trước các truy vấn này. Ngược lại, nếu chỉ dựa vào tìm kiếm vector ngữ nghĩa (Semantic Search), hệ thống lại thất bại khi người dùng tra cứu chính xác theo mã sản phẩm (SKU) hoặc tên model cụ thể (ví dụ: *"iPhone 15 Pro Max 256GB"*).
2. **Vấn đề khởi đầu lạnh (Cold-start) và Sự dịch chuyển sở thích tức thời**: Hành vi của người tiêu dùng trên sàn thương mại điện tử có tính biến động rất cao theo phiên duyệt web. Một khách hàng có thể thường xuyên mua phụ kiện công nghệ giá rẻ, nhưng trong phiên hiện tại họ đang có nhu cầu tìm mua máy tính xách tay cao cấp. Các mô hình lọc cộng tác truyền thống (Collaborative Filtering) dựa vào lịch sử dài hạn thường phản ứng chậm chạp và không nắm bắt được ý định mua sắm tức thời này.
3. **Rủi ro ảo giác thông tin của Trí tuệ Nhân tạo (AI Hallucination)**: Trong thương mại điện tử, câu trả lời của trợ lý ảo đòi hỏi tính xác thực tuyệt đối về giá bán, tồn kho và chính sách bảo hành. Nếu một mô hình ngôn ngữ lớn tự ý bịa đặt thông tin về chương trình giảm giá hoặc cam kết hoàn tiền sai lệch, doanh nghiệp sẽ phải đối mặt với tổn thất tài chính và rủi ro pháp lý nghiêm trọng.

#### B. Thách thức về Hạ tầng Kỹ thuật và Tính đúng đắn của Giao dịch
1. **Tranh chấp dữ liệu tồn kho trong điều kiện tải đột biến (High Concurrency Flash Sale)**: Khi hàng ngàn người dùng cùng bấm nút đặt mua một sản phẩm có số lượng tồn kho giới hạn trong cùng một giây, các kỹ thuật khóa cơ sở dữ liệu truyền thống (Pessimistic Locking ở tầng CSDL quan hệ) sẽ gây nghẽn cổ chai (Deadlock), làm sụp đổ hệ thống hoặc dẫn đến hiện tượng bán vượt số lượng tồn thực tế (Over-selling).
2. **Tính nhất quán dữ liệu giữa các dịch vụ phân tán (Distributed Consistency)**: Trong kiến trúc Microservices, một giao dịch đặt hàng đòi hỏi sự phối hợp liên dịch vụ: trừ kho trong `inventory-service`, tạo đơn trong `order-service`, thanh toán qua `payment-service` và áp dụng mã giảm giá trong `promotion-service`. Việc sử dụng giao thức Two-Phase Commit (2PC) truyền thống làm giảm nghiêm trọng tính sẵn sàng của hệ thống. Đòi hỏi cấp thiết là phải xây dựng cơ chế giao dịch bù trừ (Saga Pattern) kết hợp đảm bảo xuất bản sự kiện tin cậy (Transactional Outbox Pattern).
3. **Hiệu ứng domino khi lỗi lan truyền (Cascading Failures)**: Nếu một dịch vụ phụ trợ (chẳng hạn như dịch vụ tư vấn AI hoặc dịch vụ đề xuất) gặp sự cố quá tải hoặc phản hồi chậm, việc không có cơ chế cô lập lỗi (Circuit Breaker) sẽ làm cạn kiệt luồng xử lý (Thread Pool Exhaustion) tại API Gateway, kéo theo sự sụp đổ của toàn bộ luồng mua sắm cốt lõi.

---

## 1.2. Khảo sát Giải pháp Liên quan, Mục tiêu và Đóng góp của Đề tài

### 1.2.1. Khảo sát các hướng tiếp cận đã được công bố
Để định vị đúng đắn vị trí học thuật và công nghệ của đề tài, nhóm nghiên cứu đã tiến hành khảo sát các nền tảng thương mại điện tử hàng đầu thế giới cùng các công trình nghiên cứu khoa học thực nghiệm tiêu biểu trong lĩnh vực:

**Bảng 1.1: Đối chiếu các hướng tiếp cận liên quan trong nghiên cứu và công nghiệp**

| Hướng tiếp cận | Giải pháp / Công trình đã công bố | Điểm cốt lõi được ghi nhận | Cách đề tài AuraTech kế thừa và áp dụng |
| :--- | :--- | :--- | :--- |
| **Trợ lý hội thoại mua sắm** | Amazon Rufus [2] | Trợ lý AI tích hợp trực tiếp vào ứng dụng mua sắm, giải đáp thắc mắc và so sánh thông số kỹ thuật sản phẩm. | Xây dựng Aura Chatbot kết nối hội thoại với danh mục sản phẩm thời gian thực, chính sách bán hàng và API tra cứu đơn hàng. |
| **Khám phá sản phẩm thương mại** | Shopify Semantic Search [3] | Kết hợp tìm kiếm ngữ nghĩa với các bộ lọc thuộc tính và phân loại ngữ cảnh nhằm tăng tỷ lệ chuyển đổi. | Triển khai kiến trúc tìm kiếm lai (Hybrid Search) kết hợp từ khóa, vector ngữ nghĩa và bộ lọc động theo danh mục. |
| **Tìm kiếm ngữ nghĩa TMĐT** | Huang và cộng sự [32] | Đối sánh ngữ nghĩa học từ hành vi tìm kiếm của khách hàng; vượt trội các phương pháp ngữ nghĩa cơ sở ở Recall@100 và MAP. | Sử dụng truy hồi ngữ nghĩa như một nhánh độc lập hỗ trợ truy hồi từ khóa, không thay thế hoàn toàn nhánh từ khóa. |
| **Truy hồi lai (Hybrid Retrieval)** | BEIR Benchmark [30], Bruch và cộng sự [31] | BM25 là baseline cực kỳ mạnh mẽ; việc kết hợp tuyến tính có thể hiệu quả hơn RRF nhưng đòi hỏi dữ liệu huấn luyện. | Kế thừa BM25 làm nhánh cốt lõi; sử dụng Reciprocal Rank Fusion (RRF) để hợp nhất thứ hạng mà không cần huấn luyện tham số nhạy cảm. |
| **Gợi ý theo phiên (Session-based Recs)** | Ludewig và cộng sự [33], SASRec (Kang & McAuley) [14] | Các phương pháp láng giềng đơn giản thường đạt kết quả ngang hoặc vượt mạng nơ-ron sâu; SASRec mô hình hóa chuỗi hiệu quả nhờ Self-Attention. | Ứng dụng mô hình tuần tự SASRec cho khách hàng có lịch sử tương tác; đồng thời giữ độ gần đây (Recency) và độ phổ biến (Popularity) làm phương án dự phòng. |

---

### 1.2.2. Mục tiêu nghiên cứu của đề tài
Từ việc phân tích bối cảnh thực tiễn và khảo sát các công trình liên quan, đề tài xác định rõ các mục tiêu:

#### A. Mục tiêu tổng quát
Nghiên cứu, thiết kế và hiện thực hóa nền tảng thương mại điện tử thế hệ mới **AuraTech**, tích hợp kiến trúc vi dịch vụ phân tán hiệu năng cao với các dịch vụ Trí tuệ Nhân tạo thông minh, giải quyết trọn vẹn bài toán từ giao dịch mua sắm đúng đắn, nhất quán, chịu lỗi cao đến nâng cao trải nghiệm khách hàng thông qua tìm kiếm lai, gợi ý cá nhân hóa, trợ lý ảo tư vấn tự động và tự động hóa tiếp thị giữ chân người dùng.

#### B. Các mục tiêu cụ thể
1. **Về hạ tầng kiến trúc phân tán**:
   - Xây dựng hệ thống backend theo kiến trúc Microservices trên nền tảng Java 17 và Spring Boot 3.2.5, sử dụng Spring Cloud Gateway làm điểm tiếp nhận tập trung và Eureka Server để quản lý khám phá dịch vụ.
   - Hiện thực hóa cơ chế bảo vệ hệ thống nhiều lớp: Xác thực tập trung và phân quyền RBAC qua Keycloak OAuth 2.0 / OpenID Connect; triển khai Circuit Breaker với Resilience4j nhằm cô lập lỗi từng phần.
   - Giải quyết bài toán nhất quán dữ liệu giao dịch phân tán thông qua mô hình **Transactional Outbox kết hợp Debezium CDC và Apache Kafka**, điều phối quy trình đặt hàng và hoàn tiền bằng mô hình Saga Choreography.
   - Đảm bảo tính đúng đắn của tồn kho trong các kịch bản Flash Sale thông qua kịch bản thực thi nguyên tử Redis Lua Script và Khóa phân tán Redisson.
2. **Về các dịch vụ Trí tuệ Nhân tạo thông minh (AI Services)**:
   - Xây dựng phân hệ Tìm kiếm lai (Hybrid Search) kết hợp giữa thuật toán xếp hạng từ khóa BM25 và mô hình nhúng ngữ nghĩa Multilingual-E5-large thông qua giải thuật hợp nhất thứ hạng RRF (*Reciprocal Rank Fusion*).
   - Triển khai phân hệ Gợi ý tuần tự ứng dụng mạng nơ-ron Self-Attention (SASRec), nắm bắt sự dịch chuyển sở thích mua sắm theo thời gian thực của người dùng.
   - Phát triển Trợ lý ảo tư vấn thông minh (Aura Chatbot) kết hợp mô hình ngôn ngữ lớn DeepSeek-V3 với kiến trúc Dual-RAG (Policy RAG qua FAISS và Product RAG qua REST API nội bộ), tích hợp cổng kiểm soát độ tin cậy tri thức nhằm loại bỏ hiện tượng ảo giác.
   - Xây dựng phân hệ Dự đoán nguy cơ rời bỏ khách hàng (AI Churn Risk) kết hợp mô hình KMeans và Calibrated Logistic Regression (Isotonic Regression), tối ưu hóa ngân sách tiếp thị theo Tổn thất kỳ vọng ($\text{Expected Loss}$) và tự động hóa quy trình phát voucher qua Camunda 7 BPMN.

---

### 1.2.3. Đối tượng, Phạm vi nghiên cứu và Định vị đóng góp

#### A. Đối tượng và Phạm vi nghiên cứu
- **Đối tượng nghiên cứu**:
  - Các mẫu hình kiến trúc phần mềm phân tán: Microservices, Event-Driven Architecture, Transactional Outbox Pattern, Saga Pattern, Circuit Breaker Pattern.
  - Các giải thuật và mô hình Trí tuệ Nhân tạo: Thuật toán xếp hạng BM25, Mô hình biểu diễn ngữ nghĩa E5, Thuật toán hợp nhất thứ hạng RRF, Mô hình gợi ý tuần tự SASRec, Kỹ thuật RAG, Mô hình ngôn ngữ lớn LLMs, Thuật toán hiệu chỉnh xác suất Isotonic Regression.
- **Đối tượng sử dụng hệ thống**:
  - *Khách hàng (Consumers)*: Người dùng mua sắm trực tuyến, tìm kiếm sản phẩm, nhận gợi ý cá nhân hóa, tương tác với trợ lý ảo và nhận voucher khuyến mãi.
  - *Quản trị viên & Nhân viên (Administrators / Staff)*: Quản lý danh mục sản phẩm, quản lý tồn kho, theo dõi đơn hàng, cấu hình chiến dịch tiếp thị trên Camunda BPMN và giám sát các chỉ số AI.
- **Phạm vi kỹ thuật & Chức năng**:
  - Hệ thống tập trung giải quyết bài toán thương mại điện tử chuyên ngành thiết bị công nghệ (điện thoại, máy tính, phụ kiện, thiết bị thông minh).
  - Không đi sâu vào việc xây dựng hạ tầng phần cứng hoặc triển khai mạng viễn thông vật lý; toàn bộ hệ thống được kiểm chứng trên môi trường container hóa Docker / Docker Compose.

#### B. Định vị phạm vi đóng góp của đề tài
Tìm kiếm kết hợp, gợi ý tuần tự, trợ lý RAG và mô hình dự báo rời bỏ đều đã có các cơ sở nghiên cứu lý thuyết độc lập trên thế giới. Đồ án AuraTech không đặt mục tiêu tự nhận đã phát minh ra các thuật toán học máy hoàn toàn mới. Đóng góp cốt lõi của đề tài nằm ở **phương pháp luận thiết kế, tổ chức kiến trúc và hiện thực hóa việc tích hợp liên thông** giữa các phân hệ AI tiên tiến với nền tảng giao dịch thương mại điện tử phân tán trong bối cảnh thực tiễn, đáp ứng đồng thời 3 yêu cầu nghiêm ngặt:
1. **Tính đúng đắn và khả năng phục hồi của giao dịch**: AI có thể đưa ra gợi ý thông minh, nhưng toàn bộ hành động tạo đơn, trừ kho, thanh toán và phát voucher bắt buộc phải tuân thủ các bất biến nghiệp vụ và cơ chế bảo vệ giao dịch phân tán.
2. **Khả năng thích ứng của AI trong điều kiện thiếu tài nguyên**: Hệ thống luôn có các phương án dự phòng linh hoạt (Fallback Strategies) khi dịch vụ AI phản hồi chậm hoặc khi khách hàng chưa có lịch sử duyệt web.
3. **Hiệu chỉnh xác suất và tối ưu hóa kinh tế thực tế**: Thay vì chỉ tối ưu các chỉ số học máy lý thuyết (Accuracy/F1), hệ thống đưa ra khung quyết định tài chính dựa trên Tổn thất kỳ vọng ($\text{Expected Loss}$), gắn kết trực tiếp công nghệ AI với bài toán lợi nhuận đầu tư tiếp thị (Marketing ROI) của doanh nghiệp.

---

## 1.3. Cơ sở Kiến trúc và Nền tảng Kỹ thuật Phân tán

### 1.3.1. Tổ chức thành phần và Kiến trúc Microservices
Hệ sinh thái AuraTech được tổ chức tách biệt thành ba phân hệ chính: Frontend (FE), Backend (BE) và Trí tuệ Nhân tạo (AI) [1]:
- **Phân hệ Frontend (FE)**: Sử dụng React 19, công cụ đóng gói Vite và framework CSS Tailwind CSS (`FE/package.json`). Cung cấp giao diện người dùng đáp ứng (Responsive), tổ chức theo kiến trúc thành phần (Component-driven), tích hợp widget trợ lý ảo Aura và giao diện quản trị Admin Portal.
- **Phân hệ Backend (BE)**: Được xây dựng trên nền tảng Java 17 và Spring Boot 3.2.5 (`BE/pom.xml`), bao gồm 9 dịch vụ vi mô độc lập: `api-gateway`, `eureka-server`, `user-service`, `product-service`, `order-service`, `inventory-service`, `payment-service`, `promotion-service`, `notification-service` và `chat-service`.
- **Phân hệ AI Engine**: Được phát triển bằng Python 3.11 và FastAPI, bao gồm 4 dịch vụ chuyên trách: `search-service`, `recs-service`, `chatbot-service` và `forecast-service`.

Sự phân tách này cho phép tối ưu hóa môi trường thực thi cho từng tác vụ: Java/Spring Boot tối ưu cho các luồng xử lý giao dịch tài chính đòi hỏi tính toàn vẹn cao; trong khi Python/FastAPI tối ưu cho việc nạp các tensor học máy, tính toán ma trận và tương tác với các thư viện khoa học dữ liệu (Scikit-learn, PyTorch, FAISS). Toàn bộ các cấu hình được đối chiếu trực tiếp trên nhánh `feat/final-integration` (commit `6b1e1c4`) của dự án.

---

### 1.3.2. Định tuyến, Khám phá dịch vụ và Giới hạn ảnh hưởng của lỗi (Circuit Breaker)
Trong kiến trúc phân tán, **Spring Cloud Gateway** đóng vai trò là điểm tiếp nhận duy nhất (Reverse Proxy & API Gateway), chịu trách nhiệm định tuyến các yêu cầu HTTP, kiểm tra mã thông báo JWT và cân bằng tải. **Netflix Eureka Server** cung cấp dịch vụ khám phá (Service Discovery), giúp các dịch vụ tự động đăng ký và tìm thấy nhau mà không cần cấu hình cứng địa chỉ IP.

Để ngăn chặn hiện tượng lỗi dây chuyền (Cascading Failures) khi một dịch vụ gặp sự cố, hệ thống tích hợp thư viện **Resilience4j** để thực thi mẫu hình **Circuit Breaker** (Bộ ngắt mạch). Mẫu hình này vận hành theo máy trạng thái 3 giai đoạn:
1. **Trạng thái Đóng (Closed)**: Mọi yêu cầu được chuyển tiếp bình thường tới dịch vụ đích. Hệ thống theo dõi tỷ lệ lỗi trong một cửa sổ trượt (Sliding Window).
2. **Trạng thái Mở (Open)**: Khi tỷ lệ lỗi vượt quá ngưỡng cấu hình (ví dụ: $50\%$ số yêu cầu bị lỗi hoặc phản hồi chậm quá $3$ giây), bộ ngắt mạch lập tức chuyển sang trạng thái Mở. Mọi yêu cầu tiếp theo sẽ bị từ chối ngay lập tức tại Gateway và trả về phản hồi dự phòng (Fallback Response) mà không tiếp tục gọi tới dịch vụ đang quá tải.
3. **Trạng thái Nửa mở (Half-Open)**: Sau một khoảng thời gian chờ định trước (Wait Duration in Open State), mạch cho phép một số lượng giới hạn các yêu cầu thăm dò đi qua. Nếu các yêu cầu này thành công, mạch quay về trạng thái Đóng; ngược lại, nếu vẫn xuất hiện lỗi, mạch tiếp tục duy trì trạng thái Mở.

Đặc biệt, hệ thống tách riêng cấu hình Circuit Breaker cho phân hệ AI Chatbot (`resilience4j.circuitbreaker.instances.chatbotService`), đảm bảo rằng ngay cả khi dịch vụ LLM của bên thứ ba bị gián đoạn, các luồng duyệt hàng và đặt hàng cốt lõi của người dùng vẫn hoạt động hoàn toàn bình thường.

---

### 1.3.3. Định danh và Bảo vệ truy cập theo nhiều lớp (Identity & Security)
Hệ thống triển khai kiến trúc bảo mật phân tầng theo chuẩn công nghiệp:
- **Máy chủ định danh tập trung Keycloak**: Cung cấp giải pháp Quản lý Định danh và Truy cập (IAM) tuân thủ tiêu chuẩn OAuth 2.0 và OpenID Connect (OIDC). Keycloak chịu trách nhiệm lưu trữ thông tin tài khoản, băm mật khẩu bằng thuật toán PBKDF2/Bcrypt, quản lý phiên đăng nhập và cấp phát mã thông báo JSON Web Token (JWT) có chữ ký số RSA.
- **Xác thực và Ủy quyền phân tán**: API Gateway thực hiện giải mã và kiểm tra tính hợp lệ của chữ ký JWT (Signature Verification) ngay tại cửa ngõ hệ thống. Sau khi xác thực thành công, Gateway trích xuất thông tin người dùng (`X-User-Id`, `X-User-Roles`) và truyền tiếp vào tiêu đề HTTP nội bộ. Các microservice bên trong sử dụng Spring Security để kiểm tra quyền hạn cấp độ phương thức (Role-Based Access Control - RBAC) tương ứng với các vai trò `ROLE_CUSTOMER`, `ROLE_STAFF` và `ROLE_ADMIN`.

---

### 1.3.4. Lưu trữ đa mô hình và Trách nhiệm dữ liệu (Polyglot Persistence)
Nhằm tối ưu hóa hiệu năng lưu trữ và truy vấn theo từng đặc thù nghiệp vụ, AuraTech áp dụng triết lý lưu trữ đa mô hình (Polyglot Persistence). Bảng 1.2 mô tả phân định trách nhiệm dữ liệu trong hệ thống:

**Bảng 1.2: Vai trò và trách nhiệm của các thành phần lưu trữ và truyền sự kiện**

| Thành phần công nghệ | Mô hình dữ liệu | Vai trò nghiệp vụ trong AuraTech | Điểm then chốt trong thiết kế |
| :--- | :--- | :--- | :--- |
| **MariaDB (RDBMS)** | Dữ liệu quan hệ có cấu trúc | Lưu trữ dữ liệu nghiệp vụ cốt lõi: người dùng, sản phẩm, đơn hàng, thanh toán, kho hàng và khuyến mãi. | Ràng buộc khóa ngoại, tính toàn vẹn giao dịch ACID cục bộ và cơ chế khóa dòng tối ưu. |
| **MongoDB** | Dữ liệu dạng tài liệu (Document) | Lưu trữ lịch sử hội thoại của AI Chatbot, nhật ký thông báo và lịch sử sự kiện phi cấu trúc. | Khả năng ghi tốc độ cao, lược đồ linh hoạt (Schema-less) và hỗ trợ TTL Index tự động dọn dẹp tin nhắn cũ. |
| **Redis Cluster** | Dữ liệu khóa-giá trị trong bộ nhớ | Bộ nhớ đệm phân tán (Cache), giỏ hàng phiên, hàng đợi vi hành vi, Khóa phân tán và kịch bản trừ kho Lua Script. | Thời gian phản hồi dưới 1ms, tính nguyên tử trong thao tác đơn luồng và chính sách giải phóng bộ nhớ LRU. |
| **FAISS / Vector Index** | Chỉ mục vector đa chiều | Lưu trữ các vector nhúng ngữ nghĩa 768 chiều phục vụ tìm kiếm tương đồng văn bản chính sách và sản phẩm. | Hỗ trợ tìm kiếm tích vô hướng (Inner Product / Cosine) siêu tốc cho luồng RAG và Semantic Search. |
| **MinIO Object Storage** | Lưu trữ đối tượng (S3-compatible) | Lưu trữ hình ảnh sản phẩm, banner tiếp thị, tài liệu văn bản chính sách đính kèm và artifact mô hình học máy. | Tương thích giao thức AWS S3, phân cấp quyền đọc công khai (Public Read) và quản lý phiên bản tệp tin. |
| **Apache Kafka** | Nền tảng luồng sự kiện phân tán | Hàng đợi thông điệp trung tâm truyền tải sự kiện nghiệp vụ giữa các microservice và thu thập clickstream vi hành vi. | Đảm bảo thứ tự thông điệp theo khóa phân vùng (Partition Key), độ trễ thấp và khả năng chịu tải hàng chục ngàn msg/s. |

---

### 1.3.5. Kiến trúc Hướng sự kiện (Event-Driven), Transactional Outbox và Saga Pattern
Để duy trì tính nhất quán dữ liệu giữa các dịch vụ vi mô mà không làm nghẽn luồng xử lý đồng bộ, hệ thống áp dụng kiến trúc hướng sự kiện (EDA) kết hợp mẫu hình **Transactional Outbox** và điều phối **Saga Choreography**:

![Hình 1.2: Mô hình Transactional Outbox kết hợp Debezium CDC và Apache Kafka](images/hinh_1_2_transactional_outbox.png)

*Hình 1.2: Mô hình Giao dịch Phân tán Transactional Outbox Pattern kết hợp Debezium CDC và Apache Kafka*

1. **Transactional Outbox Pattern**: Khi có thay đổi trạng thái nghiệp vụ (ví dụ: `order-service` tạo đơn hàng mới), dịch vụ sẽ ghi đồng thời bản ghi đơn hàng (`orders`) và một sự kiện tương ứng vào bảng `outbox_events` trong **cùng một giao dịch CSDL cục bộ (Local ACID Transaction)**.
2. **Change Data Capture (Debezium CDC)**: Bộ kết nối Debezium liên tục đọc trực tiếp nhật ký nhị phân (Binary Log - binlog) của cơ sở dữ liệu MariaDB để phát hiện các bản ghi mới trong bảng `outbox_events` và ngay lập tức xuất bản sự kiện lên topic tương ứng của Apache Kafka (`order-events`). Cơ chế này loại bỏ hoàn toàn bài toán ghi kép (Dual-Write Problem) và đảm bảo sự kiện luôn được phát đi chính xác ít nhất một lần (At-least-once Delivery).
3. **Saga Choreography & Bù trừ giao dịch**: Các microservice liên quan lắng nghe sự kiện trên Kafka để thực thi bước nghiệp vụ tiếp theo:
   - `inventory-service` lắng nghe sự kiện tạo đơn để thực hiện giữ chỗ kho.
   - `payment-service` lắng nghe để xử lý thanh toán qua cổng VNPay.
   - Nếu một bước trong chuỗi gặp sự cố (ví dụ: thanh toán thất bại hoặc phát hiện hết hàng khả dụng), dịch vụ phát hiện lỗi sẽ xuất bản sự kiện thất bại, kích hoạt chuỗi **giao dịch bù trừ (Compensating Transactions)** nhằm hoàn tác trạng thái: mở lại tồn kho, hủy đơn hàng và phát hành thông báo xin lỗi tới khách hàng.

---

### 1.3.6. Kiểm soát Tồn kho Đồng thời cao và Tự động hóa Quy trình (Camunda BPMN)
- **Xử lý trừ kho Flash Sale bằng Redis Lua Script**: Nhằm triệt tiêu rủi ro bán vượt tồn kho (Over-selling) khi hàng ngàn khách hàng cùng tranh mua trong các sự kiện Flash Sale, `inventory-service` lưu trữ số lượng tồn khả dụng trên Redis. Thao tác kiểm tra tồn và trừ kho được gói gọn trong một **Lua Script nguyên tử**:
  ```lua
  local stock = redis.call('get', KEYS[1])
  if not stock or tonumber(stock) < tonumber(ARGV[1]) then
      return -1
  end
  return redis.call('decrby', KEYS[1], ARGV[1])
  ```
  Nhờ cơ chế thực thi đơn luồng của Redis, script này đảm bảo tính nguyên tử tuyệt đối, ngăn chặn triệt để điều kiện chạy đua (Race Condition) với tốc độ xử lý hàng chục ngàn yêu cầu mỗi giây trước khi đồng bộ bất đồng bộ xuống CSDL quan hệ.
- **Tự động hóa chiến dịch tiếp thị với Camunda 7 BPMN**: Phân hệ `promotion-service` nhúng động cơ quy trình Camunda 7 Workflow Engine. Thay vì viết cứng các điều kiện khuyến mãi bằng mã nguồn, quản trị viên có thể vẽ và triển khai trực tiếp các sơ đồ chuẩn BPMN 2.0: Định nghĩa quy trình cấp phát voucher tự động khi có sự kiện khách hàng có nguy cơ rời bỏ (`Trigger_Event_ChurnRisk`), kiểm tra điều kiện ngân sách, phân nhánh giảm giá và tích hợp dịch vụ gửi email thông báo.

---

## 1.4. Cơ sở Lý thuyết về Trí tuệ Nhân tạo và Dịch vụ Thông minh (AI Services)

### 1.4.1. Truy hồi Từ khóa và Hàm xếp hạng BM25
Trong bài toán tìm kiếm sản phẩm thương mại điện tử, truy hồi từ khóa (Lexical Retrieval) đóng vai trò là xương sống để khớp chính xác các thuộc tính cụ thể như mã sản phẩm, thương hiệu hoặc số hiệu model. Hàm xếp hạng kinh điển được hệ thống sử dụng là **Okapi BM25** [25]. Điểm số khớp giữa tài liệu sản phẩm $D$ và truy vấn $Q$ chứa các từ khóa $q_1, q_2, \dots, q_n$ được tính theo công thức:

$$\text{BM25}(D, Q) = \sum_{i=1}^n \text{IDF}(q_i) \cdot \frac{f(q_i, D) \cdot (k_1 + 1)}{f(q_i, D) + k_1 \cdot \left(1 - b + b \cdot \frac{|D|}{\text{avgdl}}\right)}$$

Trong đó:
- $f(q_i, D)$: Tần suất xuất hiện của từ khóa $q_i$ trong tài liệu mô tả sản phẩm $D$.
- $|D|$ và $\text{avgdl}$: Độ dài của tài liệu $D$ và độ dài trung bình của toàn bộ các tài liệu sản phẩm trong chỉ mục.
- $k_1$ và $b$: Các siêu tham số hiệu chuẩn tự do. Trong AuraTech, các tham số được thiết lập theo chuẩn công nghiệp: $k_1 = 1.2$ (kiểm soát mức độ bão hòa của tần suất từ) và $b = 0.75$ (mức độ phạt độ dài văn bản).

Độ đo tần suất nghịch đảo tài liệu $\text{IDF}(q_i)$ được tính theo công thức:

$$\text{IDF}(q_i) = \ln \left( 1 + \frac{N - n(q_i) + 0.5}{n(q_i) + 0.5} \right)$$

với $N$ là tổng số lượng sản phẩm trong hệ thống và $n(q_i)$ là số lượng sản phẩm chứa từ khóa $q_i$.

---

### 1.4.2. Biểu diễn Ngữ nghĩa Không gian Vector (Semantic Vector Search)
Để giải quyết bài toán khoảng cách từ vựng khi người dùng tìm kiếm bằng ngôn ngữ tự nhiên, hệ thống sử dụng mô hình học sâu ngôn ngữ đa ngôn ngữ **Multilingual-E5-large** [12]. Mô hình này chuyển đổi toàn bộ thông tin văn bản sản phẩm (tên, danh mục, thông số kỹ thuật, mô tả) thành một vector nhúng ngữ nghĩa dày đặc (Dense Vector) trong không gian $\mathbb{R}^{768}$.

Độ tương đồng ngữ nghĩa giữa vector biểu diễn câu truy vấn $q \in \mathbb{R}^{768}$ và vector sản phẩm $d \in \mathbb{R}^{768}$ được xác định thông qua độ đo Cosine (hoặc tích vô hướng Inner Product khi các vector đã được chuẩn hóa độ dài $L_2$ về $1$):

$$\text{sim}(q, d) = \frac{q^T d}{\|q\|_2 \cdot \|d\|_2}$$

Các vector sản phẩm được đánh chỉ mục trong cơ sở dữ liệu vector **FAISS** (Facebook AI Similarity Search) sử dụng cấu trúc `IndexFlatIP`. Khi có truy vấn từ người dùng, FAISS thực hiện quét song song trên CPU đa luồng để trích xuất Top-$K$ sản phẩm có độ tương đồng ngữ nghĩa cao nhất với độ trễ dưới $5\text{ms}$.

---

### 1.4.3. Hợp nhất Thứ hạng Lai bằng Reciprocal Rank Fusion (RRF)
Mỗi phương pháp truy hồi (Từ khóa BM25 và Ngữ nghĩa Vector) tạo ra một thang đo điểm số hoàn toàn khác biệt (BM25 trả về điểm số thực dương không giới hạn, trong khi Vector trả về điểm cosin trong khoảng $[-1, 1]$). Việc cộng trực tiếp điểm số đòi hỏi phải tinh chỉnh tham số chuẩn hóa rất phức tạp và nhạy cảm với dữ liệu.

Nhằm kết hợp tối ưu ưu điểm của cả hai phương pháp mà không cần bước huấn luyện tham số phức tạp, `search-service` áp dụng giải thuật **Reciprocal Rank Fusion (RRF)** [13]. Điểm hợp nhất của sản phẩm $d$ được tính toán dựa trên thứ hạng (Rank) của sản phẩm đó trong từng danh sách kết quả:

$$\text{RRF}(d) = \sum_{m \in M} \frac{1}{k + r_m(d)}$$

Trong đó:
- $M = \{\text{BM25}, \text{Vector}\}$: Tập hợp các phương pháp truy hồi thành phần.
- $r_m(d)$: Thứ vị (vị trí xếp hạng, bắt đầu từ $1$) của sản phẩm $d$ trong danh sách trả về của phương pháp $m$. Nếu sản phẩm không xuất hiện trong danh sách, $r_m(d) \to \infty$.
- $k$: Hằng số làm mượt xếp hạng, được thiết lập theo khuyến nghị chuẩn $k = 60$. Hằng số này đảm bảo các sản phẩm nằm ở vị trí đầu của mỗi danh sách có đóng góp điểm số vượt trội, trong khi giảm thiểu tác động nhiễu của các sản phẩm ở cuối danh sách.

---

### 1.4.4. Gợi ý Tuần tự với Mô hình SASRec (Self-Attention Sequential Recommendation)
Để nắm bắt sự dịch chuyển sở thích mua sắm của khách hàng trong suốt phiên duyệt web, `recs-service` ứng dụng mô hình học sâu tuần tự **SASRec** (*Self-Attention Sequential Recommendation*) [14]. Khác với các mô hình RNN truyền thống dễ quên thông tin xa hoặc mô hình Markov chỉ nhìn bước gần nhất, SASRec sử dụng cơ chế **Self-Attention** có mặt nạ nhân quả (Causal Mask) để gán trọng số chú ý thích ứng cho từng hành vi trong lịch sử.

Cho chuỗi hành vi của người dùng gồm $t$ sản phẩm đã tương tác $s = (s_1, s_2, \dots, s_t)$. Mỗi sản phẩm được biểu diễn bằng vector nhúng cộng với vector mã hóa vị trí (Positional Embedding):

$$E_i = M(s_i) + P_i$$

Ma trận biểu diễn chuỗi hành vi $E \in \mathbb{R}^{t \times d}$ được đưa qua các khối Transformer Layer với cơ chế Self-Attention:

$$\text{Attention}(Q, K, V) = \text{softmax}\left( \frac{Q K^T}{\sqrt{d_k}} + M_{\text{causal}} \right) V$$

Trong đó $Q = E W^Q, K = E W^K, V = E W^V$ là các ma trận Query, Key, Value; và ma trận mặt nạ $M_{\text{causal}}$ có giá trị $-\infty$ ở các vị trí $j > i$ nhằm ngăn chặn rò rỉ thông tin tương lai trong quá trình huấn luyện. Điểm dự đoán sở thích của người dùng cho sản phẩm ứng viên tiếp theo $j$ được tính bằng tích vô hướng giữa vector ngữ cảnh đầu ra của mô hình và vector nhúng của sản phẩm $j$.

---

### 1.4.5. Kiến trúc Trợ lý ảo Tư vấn Thông minh (AI Chatbot) kết hợp Dual-RAG
Phân hệ `chatbot-service` xây dựng trợ lý ảo Aura nhằm hỗ trợ khách hàng tự động 24/7. Để giải quyết triệt để bài toán ảo giác (Hallucination) và đảm bảo tính cập nhật thông tin, hệ thống áp dụng kiến trúc **Dual-RAG kết hợp Cơ chế Kiểm soát Độ tin cậy**:

![Hình 1.3: Sơ đồ Kiến trúc Tích hợp Cơ sở Tri thức Đa nguồn của Trợ lý AI Aura](images/hinh_1_3_dual_rag_chatbot.png)

*Hình 1.3: Sơ đồ Kiến trúc Tích hợp Cơ sở Tri thức Đa nguồn của Trợ lý AI Aura*

1. **Bộ phân loại ý định một lượt (One-Pass NLU Classifier)**: Thay vì chạy tuần tự nhiều bước phân tích cú pháp tốn kém, yêu cầu của người dùng được gửi qua mô hình ngôn ngữ lớn DeepSeek-V3 với định dạng đầu ra cưỡng bức **JSON Schema**. Trong một lần gọi suy luận duy nhất, mô hình trả về đồng thời: ý định (`intent`), sắc thái cảm xúc (`sentiment`), mã đơn hàng trích xuất (`orderCode`) và từ khóa sản phẩm liên quan.
2. **Quy trình tăng cường tri thức kép (Dual-RAG)**:
   - *Luồng Policy RAG (Chính sách & Quy định)*: Các văn bản chính sách đổi trả, bảo hành, giao hàng được chia thành các đoạn văn ngắn (Chunks), nhúng vector qua Multilingual-E5-base và lưu trữ trong FAISS. Khi có câu hỏi chính sách, hệ thống truy xuất Top-5 đoạn văn bản liên quan nhất làm ngữ cảnh.
   - *Luồng Product RAG (Thông số & Giá cả thời gian thực)*: Khi người dùng hỏi về cấu hình kỹ thuật hoặc giá bán, hệ thống không để LLM tự nhớ mà gọi API nội bộ tới `product-service` để truy vấn trực tiếp từ cơ sở dữ liệu sản phẩm, đảm bảo tính chính xác tuyệt đối tại thời điểm hội thoại.
3. **Cổng kiểm soát độ tin cậy và Phản hồi trực tiếp không qua LLM (No-LLM Direct Response)**:
   - Dựa vào điểm số cosin khi truy hồi tài liệu từ FAISS, nếu điểm số dưới ngưỡng an toàn (ngưỡng 0.65), hệ thống chủ động kích hoạt cơ chế ngắt cứng (Hard Stop), không gọi LLM sinh câu trả lời mà trả về thông báo tiêu chuẩn hướng dẫn khách hàng liên hệ nhân viên hỗ trợ.
   - Đối với các thao tác nhạy cảm (như tra cứu trạng thái đơn hàng), hệ thống gọi trực tiếp API `order-service` và trả về thẻ giao diện trực quan (Rich Card UI) mà không cần đưa qua LLM, loại bỏ 100% rủi ro xuyên tạc dữ liệu đơn hàng.

---

### 1.4.6. Phân hệ Dự đoán Nguy cơ Rời bỏ (AI Churn Risk & Retention)
Nhằm chủ động giữ chân khách hàng trước khi họ ngừng mua sắm vĩnh viễn, phân hệ `forecast-service` xây dựng quy trình giám sát vi hành vi clickstream thời gian thực:
- **Không gian 11 đặc trưng kết hợp**: Hợp nhất giữa 6 chỉ số RFM mở rộng từ lịch sử đơn hàng và 5 chỉ số vi hành vi tương tác trong 30 ngày gần nhất (xem sản phẩm, thời gian vắng mặt, tỷ lệ chuyển đổi xem sang giỏ, bỏ giỏ hàng, đa dạng danh mục).
- **Mô hình lai 2 tầng kết hợp Hiệu chỉnh xác suất (Isotonic Regression)**: Phân cụm KMeans chia tập khách hàng thành 4 nhóm hành vi tự nhiên (gán nhãn `At Risk` theo tỷ lệ churn thực đo); kết hợp với mô hình Calibrated Logistic Regression. Thuật toán Isotonic Regression (PAVA) nắn chỉnh sai số hiệu chuẩn kỳ vọng ECE từ $0.1797$ xuống $0.0391$, giải quyết triệt để Bẫy tỷ lệ nền (Base-Rate Fallacy).
- **Cơ chế ra quyết định dựa trên Tổn thất kỳ vọng ($\text{Expected Loss}$)**: Sắp xếp danh sách can thiệp theo $\text{Expected Loss} = P_{\text{calibrated}} \times \text{Monetary}$, kết nối trực tiếp với Camunda 7 BPMN để tự động phát hành voucher giữ chân cá nhân hóa đúng thời điểm khách hàng vừa phát sinh hành vi bỏ giỏ hàng.

---

## 1.5. Phương pháp Tiếp cận, Khung Đánh giá và Bố cục Đồ án

### 1.5.1. Phương pháp nghiên cứu và Quy trình phát triển Agile/Scrum
Nhằm hoàn thành khối lượng công việc lớn của một hệ sinh thái phân tán kết hợp AI trong thời gian biểu của đồ án tốt nghiệp, nhóm nghiên cứu đã áp dụng quy trình phát triển phần mềm lặp theo mô hình **Agile/Scrum**:

![Hình 1.4: Quy trình phát triển lặp theo mô hình Agile/Scrum](images/hinh_1_4_agile_scrum_roadmap.png)

*Hình 1.4: Quy trình phát triển lặp theo mô hình Agile/Scrum được áp dụng trong đồ án*

Quá trình thực thi dự án được chia thành 4 chu kỳ nước rút (Sprint) với thời lượng tổng cộng 11 tuần:

**Bảng 1.3: Kế hoạch triển khai hệ thống theo các chu kỳ Sprint (Agile/Scrum Roadmap)**

| Chu kỳ (Sprint) | Thời lượng | Nội dung công việc thực hiện chính | Kết quả đạt được (Deliverables) |
| :--- | :---: | :--- | :--- |
| **Sprint 1: Nền tảng hạ tầng & Danh mục** | 3 tuần | • Thiết lập cụm Spring Cloud: Eureka Server, API Gateway.<br>• Tích hợp Keycloak Server, thiết kế CSDL quan hệ cho người dùng và sản phẩm.<br>• Hiện thực hóa `product-service`, `user-service`.<br>• Dựng khung giao diện người dùng React 19 + Vite + Tailwind CSS. | • Hạ tầng cụm Microservices vận hành ổn định.<br>• Đăng nhập SSO và phân quyền RBAC qua Keycloak.<br>• Hiển thị danh mục sản phẩm đa biến thể trên giao diện web. |
| **Sprint 2: Đơn hàng, Tồn kho & Saga Kafka** | 3 tuần | • Xây dựng `inventory-service` tích hợp Redis Lua Script trừ kho.<br>• Xây dựng `order-service` quản lý giỏ hàng trên Redis Hash.<br>• Thiết lập Apache Kafka và Debezium CDC Transactional Outbox.<br>• Xây dựng `payment-service` tích hợp cổng thanh toán VNPay.<br>• Hoàn thiện luồng Saga Choreography xử lý đặt hàng và hoàn tiền. | • Luồng tạo đơn, trừ kho, thanh toán VNPay và bù trừ giao dịch vận hành trơn tru.<br>• Trực quan hóa dòng thời gian Saga trên Admin Portal. |
| **Sprint 3: Khuyến mãi Camunda, Chat & Push** | 2 tuần | • Nhúng động cơ Camunda 7 BPMN vào `promotion-service`.<br>• Xây dựng `chat-service` qua giao thức WebSocket STOMP, quản lý Presence trên Redis.<br>• Xây dựng `notification-service` kết nối Kafka gửi email biên lai và thông báo đẩy. | • Tự động hóa phát hành voucher và tích điểm Loyalty.<br>• Kênh Chat trực tuyến giữa Khách hàng và Nhân viên vận hành liên tục.<br>• Hệ thống gửi email tự động theo sự kiện đơn hàng. |
| **Sprint 4: Tích hợp AI Services & Đóng gói** | 3 tuần | • Phát triển `chatbot-service` (One-Pass NLU, Dual-RAG, Gatekeeper, No-LLM).<br>• Phát triển `search-service` (BM25 + E5 + RRF) và `recs-service` (SASRec).<br>• Phát triển `forecast-service` (KMeans + Calibrated Churn Risk + Expected Loss).<br>• Kiểm thử chịu tải kịch bản cao điểm, kiểm thử bảo mật và đóng gói Docker Compose. | • Toàn bộ 4 dịch vụ AI kết nối mượt mà với hệ thống Backend.<br>• Trợ lý AI Aura hoạt động ổn định, loại bỏ rủi ro ảo giác.<br>• Đóng gói trọn vẹn toàn bộ hệ thống bằng Docker sẵn sàng bảo vệ đồ án. |

---

### 1.5.2. Khung đánh giá chất lượng và Tính đúng đắn khoa học
Nhằm đảm bảo tính khoa học và minh bạch, mọi kết luận về chất lượng hệ thống đều được đo lường dựa trên khung phương pháp thực nghiệm cụ thể gắn liền với từng mục tiêu:

**Bảng 1.4: Khung đánh giá chất lượng và tính đúng đắn khoa học của hệ thống**

| Phân hệ / Tiêu chí | Phương pháp & Độ đo đánh giá đề xuất | Điều kiện thực nghiệm và Bằng chứng công bố |
| :--- | :--- | :--- |
| **Tìm kiếm (Search)** | So sánh đối đầu giữa BM25 từ khóa, E5 ngữ nghĩa và Hợp nhất RRF thông qua các chỉ số **Recall@K**, **nDCG@K** và **Mean Reciprocal Rank (MRR)**. | Đánh giá trên tập dữ liệu truy vấn thực tế, nhãn liên quan chuyên gia, đo lường trên danh mục hơn 1.000 sản phẩm thiết bị công nghệ. |
| **Gợi ý (Recommendation)** | So sánh mô hình chuỗi SASRec với các phương pháp cơ sở (Popularity, Recent-views, Item-based CF) qua chỉ số **Hit Ratio (HR@K)** và **nDCG@K**. | Sử dụng chiến lược chia tập dữ liệu theo thời gian (Temporal Leave-One-Out Split), tập ứng viên kích thước 100 ngẫu nhiên kết hợp mẫu âm tính. |
| **Trợ lý ảo (AI Chatbot)** | Đánh giá qua khung chuẩn **Ragas**: Độ trung thực thông tin (*Faithfulness*), Mức độ phù hợp câu trả lời (*Answer Relevancy*), Độ bao phủ ngữ cảnh (*Context Recall*) và Tỷ lệ chặn câu hỏi ngoài phạm vi. | Bộ dữ liệu 100 câu hỏi đánh giá thực tế bao gồm cả câu hỏi đúng, câu hỏi bẫy thông tin và câu hỏi yêu cầu tra cứu đơn hàng trực tiếp. |
| **Dự báo rời bỏ (Churn Risk)** | Đo lường độ tin cậy xác suất qua sai số **ECE** (*Expected Calibration Error*), điểm số **Brier Score**, **ROC-AUC** và Doanh thu giữ được theo Tổn thất kỳ vọng (**Expected Loss**). | Kiểm định chéo phân nhóm theo người dùng (**GroupedKFold 5-folds** kết hợp Temporal Split), đối đầu thực nghiệm với lưới luật chuyên gia (Rule-based). |
| **Giao dịch phân tán (Backend)** | Kiểm thử đồng thời (Concurrency Test) kịch bản Flash Sale: Kiểm tra hai bất biến sống còn: (1) Số lượng đặt thành công không vượt quá tồn khả dụng, và (2) Tính lũy kế (Idempotency). | Chạy công cụ kiểm thử tải mô phỏng 1.000 yêu cầu/giây gửi đồng thời vào API Gateway, kiểm tra nhật ký lỗi và trạng thái CSDL. |
| **Hiệu năng hệ thống** | Đo lường thời gian phản hồi (Độ trễ p50, p95, p99), thông lượng xử lý (RPS) và tỷ lệ lỗi mạng của toàn bộ các API công khai. | Đo lường bằng công cụ k6 / Apache JMeter trên môi trường máy chủ chuẩn của đề tài trong các kịch bản tải tăng dần. |

---

### 1.5.3. Ma trận ánh xạ Yêu cầu, Cơ sở lý thuyết và Lựa chọn giải pháp
Bảng 1.5 tổng hợp mối liên kết chặt chẽ giữa các yêu cầu bài toán thương mại điện tử với nền tảng lý thuyết khoa học và phương án triển khai cụ thể của hệ sinh thái AuraTech:

**Bảng 1.5: Ánh xạ Yêu cầu, Cơ sở lý thuyết và Lựa chọn giải pháp của AuraTech**

| Yêu cầu bài toán thực tiễn | Cơ sở lý thuyết khoa học | Lựa chọn giải pháp kỹ thuật của AuraTech | Vị trí trình bày chi tiết |
| :--- | :--- | :--- | :---: |
| **Khám phá sản phẩm toàn diện theo cả mã và ý nghĩa** | Thuật toán BM25 [25]; Mô hình nhúng E5 [12]; Giải thuật hợp nhất thứ hạng RRF [13]. | Kiến trúc tìm kiếm lai (Hybrid Search) kết hợp Elasticsearch BM25, FAISS E5-large và giải thuật RRF ($k=60$). | Mục 1.4.1 $\to$ 1.4.3 |
| **Nắm bắt sở thích mua sắm tuần tự theo thời gian thực** | Mô hình Self-Attention cho dữ liệu chuỗi (SASRec) [14]; Phương pháp lọc láng giềng [33]. | Mô hình mạng nơ-ron tuần tự SASRec; tích hợp cơ chế dự phòng theo độ gần đây và độ phổ biến. | Mục 1.4.4 |
| **Tư vấn thông minh, trung thực, không ảo giác** | Kỹ thuật Tăng cường Tri thức Bằng Truy xuất (RAG) [15]; Mô hình ngôn ngữ lớn LLMs [18]; Khung Ragas [20]. | Trợ lý Aura: Dual-RAG (Policy RAG qua FAISS, Product RAG qua API), Cổng ngắt cứng Hard Stop và trả về Rich Card không qua LLM. | Mục 1.4.5 |
| **Giữ chân khách hàng và Tối ưu hóa ROI tiếp thị** | Lý thuyết Hiệu chỉnh xác suất (Isotonic Regression) [2]; Khung quyết định Tổn thất kỳ vọng ($\text{Expected Loss}$) [9]. | Phân hệ Churn Risk: KMeans 4 cụm kết hợp Calibrated Logistic Regression, xếp hạng theo $\text{Expected Loss}$ và phát voucher tự động qua Camunda. | Mục 1.4.6, Chương 3 |
| **Nhất quán dữ liệu và Không mất mát giao dịch** | Transactional Outbox Pattern [1]; Change Data Capture (CDC) [18]; Saga Choreography Pattern [17]. | Ghi outbox đồng bộ trong Spring Boot, Debezium CDC nạp sự kiện lên Kafka, bù trừ giao dịch tự động. | Mục 1.3.5, Chương 2 |
| **Chống bán vượt tồn kho trong các đợt mở bán cao điểm** | Tính toán nguyên tử trong bộ nhớ [2]; Khóa phân tán (Distributed Lock) [18]. | Kiểm tra tồn và trừ kho bằng Redis Lua Script nguyên tử đơn luồng kết hợp Redisson Distributed Lock. | Mục 1.3.6, Chương 2 |
| **Cô lập lỗi từng phần và Đảm bảo tính sẵn sàng** | Mẫu hình Bộ ngắt mạch (Circuit Breaker Pattern) [4]. | Tích hợp thư viện Resilience4j tại Spring Cloud Gateway; cấu hình ngắt mạch riêng cho dịch vụ AI Chatbot. | Mục 1.3.2 |
| **Bảo vệ quyền riêng tư và Bảo mật phân quyền** | Tiêu chuẩn mở OAuth 2.0 / OpenID Connect; Phân quyền RBAC [5]. | Máy chủ Keycloak Identity Server cấp phát mã thông báo JWT; xác thực tại Gateway và phân quyền chi tiết tại các dịch vụ con. | Mục 1.3.3 |

---

### 1.5.4. Bố cục tổng thể các chương trong đồ án
Đồ án tốt nghiệp được tổ chức thành 5 chương với cấu trúc nội dung logic chặt chẽ:
- **Chương 1: Tổng quan về đề tài và cơ sở khoa học hệ thống**: Trình bày bối cảnh chuyển đổi số, phân tích các thách thức cốt lõi của thương mại điện tử, khảo sát các công trình liên quan, xác định mục tiêu, phạm vi nghiên cứu, cơ sở kiến trúc phân tán và các nền tảng lý thuyết Trí tuệ Nhân tạo.
- **Chương 2: Phân tích yêu cầu và Thiết kế hệ thống giao dịch cốt lõi (Đặt hàng & Thanh toán)**: Đặc tả chi tiết các ca sử dụng (Use Case), mô hình hóa quy trình nghiệp vụ bằng biểu đồ hoạt động (Activity) và tuần tự (Sequence), thiết kế cơ sở dữ liệu quan hệ, thiết kế chi tiết kiến trúc Saga Choreography và luồng trừ kho Flash Sale.
- **Chương 3: Các mô hình học máy dự đoán nguy cơ rời bỏ và Tự động hóa tiếp thị giữ chân khách hàng (AI Churn Risk & Retention)**: Trình bày cơ sở toán học về Base-Rate Fallacy, thuật toán hiệu chỉnh xác suất Isotonic Regression, khung lý thuyết Tổn thất kỳ vọng ($\text{Expected Loss}$), hệ thống lọc 4 tầng liên hoàn và kết quả đối đầu thực nghiệm với luật chuyên gia.
- **Chương 4: Hiện thực hóa và Tích hợp các phân hệ Trí tuệ Nhân tạo thông minh**: Trình bày chi tiết giải pháp kỹ thuật cài đặt phân hệ Tìm kiếm lai (BM25 + E5 + RRF), phân hệ Gợi ý tuần tự SASRec, Trợ lý ảo tư vấn thông minh Aura Chatbot (Dual-RAG, NLU Schema) và cơ chế đóng gói triển khai Docker.
- **Chương 5: Thực nghiệm, Đánh giá hệ thống và Kết luận**: Báo cáo kết quả thử nghiệm hiệu năng chịu tải, đo lường độ trễ và thông lượng của hệ thống phân tán; đánh giá định lượng chất lượng của các phân hệ AI bằng các độ đo khoa học chuẩn mực; tổng kết các đóng góp chính và đề xuất hướng phát triển tiếp theo của đề tài.

---

# TÀI LIỆU THAM KHẢO CHƯƠNG 1

[1] S. Newman, *Building Microservices: Designing Fine-Grained Systems*, 2nd ed., Sebastopol, CA: O'Reilly Media, 2021.

[2] Amazon, "Meet Rufus, Amazon's new generative AI-powered conversational shopping assistant," Amazon News, Feb. 2024. [Online]. Available: https://www.aboutamazon.com/news/retail/amazon-rufus

[3] Shopify, "Semantic Search: How Shopify uses AI to help merchants sell more," Shopify Engineering Blog, 2023.

[4] R. Montesi and J. Weber, "Circuit Breakers, Discovery, and API Gateways in Microservices: A survey of design patterns," *IEEE Software*, vol. 38, no. 3, pp. 45–53, 2021.

[5] D. Hardt, Ed., "The OAuth 2.0 Authorization Framework," RFC 6749, Internet Engineering Task Force (IETF), Oct. 2012.

[6] J. Carlson, *Redis in Action*, Shelter Island, NY: Manning Publications, 2013.

[7] N. Narkhede, G. Shapira, and T. Palino, *Kafka: The Definitive Guide: Real-Time Data and Stream Processing at Scale*, Sebastopol, CA: O'Reilly Media, 2017.

[8] DeepSeek-AI, "DeepSeek-V3 Technical Report," *arXiv preprint arXiv:2412.19437*, Dec. 2024.

[9] J. Johnson, M. Douze, and H. Jégou, "Billion-scale similarity search with GPUs," *IEEE Transactions on Big Data*, vol. 7, no. 3, pp. 535–547, 2019. (FAISS).

[10] L. Wang, N. Yang, X. Huang, B. Jiao, L. Yang, D. Jiang, R. Majumder, and F. Wei, "Text Embeddings by Weakly-Supervised Contrastive Pre-training," *arXiv preprint arXiv:2212.03533*, 2022. (Multilingual-E5).

[11] P. Lewis et al., "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks," in *Advances in Neural Information Processing Systems (NeurIPS 33)*, 2020, pp. 9459–9474.

[12] L. Wang, N. Yang, X. Huang, L. Yang, D. Jiang, and F. Wei, "Improving text embeddings with large language models," *arXiv preprint arXiv:2401.00368*, 2024.

[13] G. V. Cormack, C. L. A. Clarke, and S. Büttcher, "Reciprocal rank fusion outperforms Condorcet and individual rank learning methods," in *Proceedings of the 32nd International ACM SIGIR Conference on Research and Development in Information Retrieval*, 2009, pp. 758–759.

[14] W.-C. Kang and J. McAuley, "Self-Attentive Sequential Recommendation," in *IEEE International Conference on Data Mining (ICDM)*, 2018, pp. 197–206.

[15] Y. Gao et al., "Retrieval-Augmented Generation for Large Language Models: A Survey," *arXiv preprint arXiv:2312.10997*, 2023.

[16] M. Douze et al., "The FAISS library," *arXiv preprint arXiv:2401.08281*, 2024.

[17] C. Richardson, *Microservices Patterns: With examples in Java*, Shelter Island, NY: Manning Publications, 2018.

[18] M. Kleppmann, *Designing Data-Intensive Applications: The Big Ideas Behind Reliable, Scalable, and Maintainable Systems*, Sebastopol, CA: O'Reilly Media, 2017.

[19] D. Q. Nguyen and A. T. Nguyen, "PhoBERT: Pre-trained language models for Vietnamese," in *Findings of the Association for Computational Linguistics: EMNLP 2020*, 2020, pp. 1037–1042.

[20] S. Es, J. James, L. Espinosa-Anke, and S. Schockaert, "RAGAS: Automated Evaluation of Retrieval Augmented Generation," in *Proceedings of the 18th Conference of the European Chapter of the Association for Computational Linguistics: System Demonstrations*, 2024, pp. 150–158.

[21] Y. Saad-Falcon et al., "ARES: An automated evaluation framework for retrieval-augmented generation systems," *arXiv preprint arXiv:2311.09476*, 2023.

[22] S. Falahah, S. G. P. Wardhana, and D. I. Sensuse, "Circuit Breaker pattern in microservices architecture: A systematic literature review," in *IEEE International Conference on Cybernetics and Computational Intelligence (CyberneticsCom)*, 2022, pp. 1–6.

[23] E. Gamma, R. Helm, R. Johnson, and J. Vlissides, *Design Patterns: Elements of Reusable Object-Oriented Software*, Reading, MA: Addison-Wesley, 1994.

[24] A. Dehghani, *Spring Microservices in Action*, 2nd ed., Shelter Island, NY: Manning Publications, 2021.

[25] S. Robertson and H. Zaragoza, "The probabilistic relevance framework: BM25 and beyond," *Foundations and Trends in Information Retrieval*, vol. 3, no. 4, pp. 333–389, 2009.

[26] A. Vaswani et al., "Attention is all you need," in *Advances in Neural Information Processing Systems (NeurIPS 30)*, 2017, pp. 5998–6008.

[27] J. Devlin, M.-W. Chang, K. Lee, and K. Toutanova, "BERT: Pre-training of deep bidirectional transformers for language understanding," in *Proceedings of NAACL-HLT*, 2019, pp. 4171–4186.

[28] B. Zadrozny and C. Elkan, "Transforming classifier scores into accurate multiclass probability estimates," in *Proceedings of the Eighth ACM SIGKDD International Conference on Knowledge Discovery and Data Mining (KDD)*, 2002, pp. 694–699.

[29] T. Verbraken, W. Verbeke, and B. Baesens, "A novel profit maximizing metric for measuring classification performance of customer churn prediction models," *IEEE Transactions on Knowledge and Data Engineering*, vol. 25, no. 6, pp. 1259–1273, 2013.

[30] N. Thakur et al., "BEIR: A heterogeneous benchmark for zero-shot evaluation of information retrieval models," in *Thirty-fifth Conference on Neural Information Processing Systems Datasets and Benchmarks Track*, 2021.

[31] S. Bruch, C. Han, M. Bendersky, and M. Najork, "A programmatic approach to search rank fusion," *arXiv preprint arXiv:2305.10688*, 2023.

[32] J. Huang, R. Sharma, S. Guo, and H. Raghavan, "Embedding-based retrieval in Taobao search," in *Proceedings of the 26th ACM SIGKDD International Conference on Knowledge Discovery & Data Mining*, 2020, pp. 2653–2661.

[33] M. Ludewig and D. Jannach, "Evaluation of session-based recommendation algorithms," *User Modeling and User-Adapted Interaction*, vol. 28, no. 4-5, pp. 331–390, 2018.

[34] D. Jannach, L. Lerche, I. Kamehkhosh, and M. Jugovac, "What recommenders recommend: an analysis of recommendation biases and possible countermeasures," *User Modeling and User-Adapted Interaction*, vol. 25, no. 5, pp. 427–491, 2015.

[35] A. K. Kabbur, H. Ning, and C. Karypis, "FISM: factored item similarity models for top-N recommender systems," in *Proceedings of the 19th ACM SIGKDD International Conference on Knowledge Discovery and Data Mining*, 2013, pp. 659–667.
