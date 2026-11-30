# 3.4. Phân hệ Trợ lý ảo thông minh

## 3.4.1. Tổng quan bài toán, mô hình sử dụng và tập dữ liệu

### 3.4.1.1. Phát biểu bài toán đối thoại hướng tác vụ
Trong hệ thống thương mại điện tử bán lẻ thiết bị công nghệ ArecoX, phân hệ trợ lý ảo Aura thuộc dịch vụ `AI/chatbot-service` trên nền tảng FastAPI đóng vai trò một **hệ thống đối thoại hướng tác vụ** (Task-Oriented Dialogue - TOD). Khác với chatbot trò chuyện tự do, trợ lý ảo tiếp nhận truy vấn tiếng Việt $x$ cùng ngữ cảnh phiên hội thoại $H$ và danh tính người dùng xác thực $u$, từ đó tạo ra phản hồi có cấu trúc gồm văn bản trả lời $y$, danh sách thẻ sản phẩm gợi ý và cờ điều phối chuyển nhân viên tư vấn khi cần thiết.

Cụ thể, hệ thống giải quyết 4 nhóm tác vụ nghiệp vụ cốt lõi:
1. **Khám phá, tư vấn và so sánh sản phẩm:** Tìm kiếm thiết bị theo tên gọi, thương hiệu, khoảng ngân sách hoặc so sánh thông số kỹ thuật giữa các dòng sản phẩm đang kinh doanh.
2. **Tra cứu trạng thái giao dịch thời gian thực:** Kiểm tra tiến trình xử lý đơn hàng, mã vận đơn và thông tin bảo hành theo mã đơn hàng của khách.
3. **Tra cứu quyền lợi tài khoản cá nhân:** Kiểm tra số dư điểm thưởng thành viên, danh sách mã giảm giá khả dụng và hướng dẫn quy trình hủy đơn hàng.
4. **Giải đáp chính sách vận hành:** Cung cấp thông tin chính xác về quy định đổi trả, bảo hành chính hãng hay bảo hành mở rộng, biểu phí vận chuyển, thanh toán và chính sách tích điểm thành viên.

Việc sử dụng trực tiếp một mô hình ngôn ngữ lớn thuần túy cho bài toán trên vấp phải hai rào cản kỹ thuật lớn [1]:
- **Ảo giác tri thức:** Mô hình ngôn ngữ lớn sinh từ theo phân phối xác suất từ tập dữ liệu tiền huấn luyện tổng quát, dẫn đến nguy cơ tự suy diễn sai lệch các quy định nội bộ riêng của ArecoX như mức phí vận chuyển, điều kiện hoàn tiền hay thời hạn đổi trả.
- **Thiếu hụt dữ liệu thời gian thực và dữ liệu cá nhân:** Trọng số của mô hình cố định sau giai đoạn tiền huấn luyện nên không thể truy cập giá bán khuyến mãi hiện hành, thông số chi tiết từng sản phẩm trong kho hay dữ liệu đơn hàng riêng tư của từng tài khoản.

Để khắc phục đồng thời hai hạn chế trên, phân hệ áp dụng kiến trúc lai kết hợp **mô hình ngôn ngữ lớn có sẵn**, **Truy xuất tăng cường tạo sinh** (Retrieval-Augmented Generation - RAG) [1] trên kho tài liệu chính sách tĩnh, và **định tuyến gọi API nghiệp vụ xác định** đối với dữ liệu sản phẩm và giao dịch thời gian thực.

---

### 3.4.1.2. Mô hình sử dụng sẵn và tập dữ liệu tri thức
Phân hệ trợ lý ảo **không thực hiện huấn luyện lại mô hình học sâu riêng**, mà kế thừa các mô hình tiền huấn luyện và API thương mại đã được kiểm chứng, kết hợp với dữ liệu nội miền của ArecoX. Hướng tiếp cận phân loại ý định không cần huấn luyện lại bằng mô hình ngôn ngữ lớn [2] giúp loại bỏ chi phí thu thập và gán nhãn hàng nghìn mẫu câu tiếng Việt so với hướng tự huấn luyện mô hình phân loại truyền thống, đồng thời tận dụng trực tiếp khả năng đọc hiểu ngữ cảnh đa lượt.

| Thành phần hệ thống | Mô hình / Công nghệ sử dụng | Đặc tả kỹ thuật và vai trò | Nguồn dữ liệu đầu vào |
|---|---|---|---|
| **Phân loại ý định & Sinh câu trả lời** | `deepseek-chat` thuộc DeepSeek-V3 [2] | API gọi qua HTTPS trong `llm_client.py`; dùng chế độ `json_object` cho bước phân tích câu hỏi và chế độ sinh văn bản thuần cho bước trả lời | Cấu hình vai trò `data/system-prompt.md`; 2 tin nhắn gần nhất cho phân loại và tối đa 10 lượt hội thoại trên Redis cho sinh phản hồi |
| **Biểu diễn ngữ nghĩa văn bản** | `intfloat/multilingual-e5-base` [3] | Mô hình Transformer đa ngôn ngữ tiền huấn luyện sẵn với vector `768` chiều, dùng tiền tố bất đối xứng `passage:` và `query:` | Tập văn bản chính sách Markdown tại `FE/src/assets/policies_source/*.md` |
| **Chỉ mục & tìm kiếm vector** | `FAISS IndexFlatIP` [4] | Thư viện tìm kiếm tương đồng vector của Meta AI; lưu trữ chỉ mục tích vô hướng chính xác trên vector chuẩn hóa L2 | Tệp chỉ mục nhị phân `data/index/policy.index` và siêu dữ liệu `data/index/policy_meta.json` gồm 50 đoạn từ 11 tài liệu |
| **Truy xuất sản phẩm & giao dịch** | REST API nội bộ qua thư viện `requests` | Giao tiếp đồng bộ chỉ đọc bằng phương thức `GET` tới các microservice Java, chuyển tiếp header xác thực từ API Gateway | Dữ liệu động thời gian thực từ `product-service`, `order-service`, `user-service`, `promotion-service` |
| **Dữ liệu kiểm thử định lượng** | `RAGAS` [5] & kịch bản đo nội bộ | Đánh giá độ chính xác phân loại ý định, độ trễ từng nhánh và chất lượng truy xuất hay tạo sinh RAG | Tệp `data/test-qa-dataset.md` gồm 100 câu hỏi tiếng Việt kèm đáp án chuẩn |

#### Chi tiết hai tập dữ liệu nội miền của phân hệ:

**1. Tập tri thức chính sách (`FE/src/assets/policies_source/*.md` $\rightarrow$ `policy_meta.json`):**
Tập dữ liệu gồm **11 tài liệu Markdown** quy định toàn bộ chính sách vận hành của ArecoX: *Chính Sách Bảo Hành Chính Hãng*, *Dịch vụ bảo hành mở rộng*, *Chính sách giao hàng*, *Chính sách khui hộp sản phẩm Apple*, *Chính sách đổi trả, hoàn tiền và thu mua máy cũ*, *Chương trình khách hàng thân thiết và tích lũy điểm thưởng ArecoX*, *Hướng dẫn mua hàng và thanh toán trực tuyến*, *Quy định về việc sao lưu dữ liệu*, *Danh mục sản phẩm & Thương hiệu kinh doanh*, *Thông Tin Cửa Hàng & Liên Hệ Hỗ Trợ — ArecoX*, và *Câu Hỏi Thường Gặp — ArecoX*.

Sau quá trình phân đoạn, 11 tài liệu này tạo thành **50 đoạn tri thức** trong `data/index/policy_meta.json`. Mỗi đoạn là một đối tượng JSON gồm 5 trường siêu dữ liệu phục vụ truy xuất và trích dẫn nguồn:
```json
{
  "slug": "bieu-phi-bao-hanh-mo-rong",
  "title": "Dịch vụ bảo hành mở rộng",
  "category": "Bảo hành & Sửa chữa",
  "heading": "Chi tiết các gói dịch vụ bảo hành mở rộng",
  "text": "--- ### I. Bảo hành 1 đổi 1 VIP - **Sản phẩm áp dụng:** Điện thoại..."
}
```

**2. Tập dữ liệu kiểm thử (`AI/chatbot-service/data/test-qa-dataset.md`):**
Tệp gồm **100 câu hỏi tiếng Việt** được chia làm 2 phần rõ ràng:
- **60 câu có phân nhóm ý định chuẩn** kèm đáp án chuẩn cho nhóm chính sách: gồm 20 câu `policy_faq`, 10 câu `order_tracking`, 10 câu `order_action`, 10 câu tìm kiếm và hỏi giá sản phẩm thuộc `product_search` hoặc `price_inquiry`, 5 câu `complaint`, và 5 câu `general_chat` hoặc `off_topic`.
- **40 câu kiểm thử thực tế:** Kiểm tra độ bền vững của hệ thống trước các tình huống nhập liệu tự nhiên như tiếng Việt không dấu (*"phi ship bao nhieu"*, *"laptop tam 15 den 20 trieu"*), từ viết tắt hay tiếng lóng (*"bh bao lau"*, *"ko thay don dau"*), câu phàn nàn gay gắt kích hoạt chuyển nhân viên, câu hỏi ngoài phạm vi và chuỗi câu hỏi lặp lại liên tiếp.

---

## 3.4.2. Phân loại ý định bằng LLM và định tuyến xử lý

### 3.4.2.1. Không gian ý định và phân tích ngữ cảnh hội thoại
Thay vì duy trì nhiều bộ phân loại tách biệt dễ gây tích lũy sai số, mô-đun phân tích trong `app/services/nlu/classifier.py` thực hiện bóc tách đồng thời 4 thông tin điều phối trong **một lần gọi duy nhất** tới `deepseek-chat` ở chế độ JSON [2].

**Đầu vào và cửa sổ ngữ cảnh ngắn hạn:**
Hàm `NluService.analyze` truyền vào câu hỏi hiện tại cùng **2 thông điệp gần nhất** qua lát cắt `chat_history[-2:]`, tương ứng 1 lượt hỏi–đáp liền trước. Cơ chế này giải quyết hiệu quả bài toán tham chiếu ngữ cảnh ngắn: chẳng hạn khi trợ lý vừa hỏi mã đơn hàng và khách chỉ nhắn `"#26"`, mô hình vẫn nhận diện được đây là `order_tracking` kèm `order_id = "26"` thay vì phân loại nhầm thành `general_chat`, trong khi vẫn giữ chi phí token ở mức tối thiểu.

**Cấu trúc đầu ra và hậu kiểm:**
Kết quả JSON từ mô hình ngôn ngữ lớn được hàm `_validate` kiểm tra tính hợp lệ và chuẩn hóa về định dạng chuẩn:
```json
{
  "intent": "order_action",
  "sentiment": "neutral",
  "order_id": "",
  "account_topic": "points"
}
```
Trong đó:
- **`intent`**: Thuộc không gian 8 nhãn nghiệp vụ trình bày ở Bảng dưới đây. Hệ thống thiết kế chỉ dẫn rõ ràng trong `NLU_SYSTEM_PROMPT` để phân tách rạch ròi giữa yêu cầu thao tác cá nhân thuộc `order_action` như *"tôi muốn hủy đơn của tôi"* với câu hỏi quy định chung thuộc `policy_faq` như *"hủy đơn thì hoàn tiền trong bao lâu?"*.
- **`sentiment` và ánh xạ thang điểm:** Gồm 3 giá trị `positive`, `neutral`, `negative`. Để tương thích với ngưỡng kiểm tra chuyển giao nhân viên `score > 0.80`, mã nguồn thực hiện ánh xạ trực tiếp nhãn sang giá trị đại diện cố định:
  $$\text{SENTIMENT\_SCORES} = \{\text{negative}: 0{,}85,\; \text{positive}: 0{,}90,\; \text{neutral}: 0{,}50\}$$
- **`order_id`**: Chuỗi số nguyên dương của mã đơn hàng, được ép kiểu sang số nguyên sau khi kiểm tra `isdigit()`.
- **`account_topic`**: Nhãn phụ cho nhánh `order_action`, nhận một trong 5 giá trị `cancel`, `points`, `voucher`, `warranty` hoặc `none`.

| Mã ý định | Phạm vi ngữ nghĩa | Cơ chế xử lý tiếp theo |
|---|---|---|
| `order_tracking` | Hỏi trạng thái giao hàng, vị trí hoặc mã vận đơn của một đơn hàng cụ thể | **No-LLM:** Gọi `order-service`, yêu cầu đăng nhập |
| `order_action` | Yêu cầu hủy đơn, tra điểm thưởng, voucher hoặc bảo hành đơn cá nhân | **No-LLM:** Trả hướng dẫn hủy hoặc gọi `user/promotion/order-service` |
| `off_topic` | Câu hỏi hoàn toàn ngoài phạm vi mua sắm và dịch vụ ArecoX | **No-LLM:** Trả thông điệp từ chối cố định `OFFTOPIC_MSG` |
| `policy_faq` | Hỏi quy định chung về đổi trả, bảo hành, vận chuyển, thanh toán, hạng thành viên | **RAG + LLM:** Truy xuất FAISS `policy.index` và `deepseek-chat` |
| `product_search` | Tìm kiếm, tư vấn chọn mua, lọc theo khoảng giá hoặc so sánh sản phẩm | **API + LLM:** Gọi `product-service` và `deepseek-chat` |
| `price_inquiry` | Hỏi giá bán hoặc chương trình ưu đãi của một sản phẩm xác định | **API + LLM:** Gọi `product-service` và `deepseek-chat` |
| `complaint` | Phàn nàn, khiếu nại về hàng lỗi hoặc chất lượng dịch vụ | **LLM + Escalate:** `deepseek-chat` xin lỗi và gắn cờ chuyển nhân viên |
| `general_chat` | Chào hỏi xã giao, cảm ơn, hỏi thông tin về trợ lý ảo | **LLM:** `deepseek-chat` phản hồi trực tiếp |

**Cơ chế sửa nhãn hậu kiểm và dự phòng lỗi:**
- Hàm `_shopping_override` trong `chatbot.py` kiểm tra lại các câu bị phân loại vào `off_topic` hoặc `general_chat`: nếu câu chứa biểu thức khoảng giá hoặc từ khóa tư vấn mua sắm như `qua tang`, `goi y`, `tu van`, `nen mua`, `can mua`, `muon mua`, hệ thống tự động ghi đè nhãn thành `product_search`.
- Khi lời gọi API tới `deepseek-chat` gặp sự cố mất mạng, quá thời gian chờ hoặc hết hạn mức, `NluService.analyze` tự động chuyển sang hàm `_heuristic_fallback` sử dụng luật từ khóa và biểu thức chính quy tại `app/services/nlu/heuristics.py` để dịch vụ không bị gián đoạn.

---

### 3.4.2.2. Tách luồng tra cứu xác định và luồng truy xuất kết hợp LLM

```mermaid
flowchart TD
    U["Người dùng gửi POST /api/v1/chat"] --> GW["API Gateway xác thực JWT, gắn header X-User-Id"]
    GW --> HIST["1. Đọc tối đa 20 tin nhắn gần nhất từ Redis"]
    HIST --> NLU["2. Phân loại ý định 1 lượt qua deepseek-chat JSON Mode"]
    NLU -->|"Lỗi kết nối / Timeout"| FB["Dự phòng: heuristics.py + Regex"]
    FB --> OVR
    NLU --> OVR["3. Hậu kiểm _shopping_override & kiểm tra điều kiện handoff"]
    OVR --> SAVE["4. Lưu tin nhắn user vào Redis"]
    SAVE --> GATE{"5. Định tuyến theo intent"}

    GATE -->|"order_tracking / order_action"| T["No-LLM: Gọi REST GET tới order / user / promotion-service"]
    GATE -->|"off_topic"| OT["No-LLM: Trả thông báo từ chối OFFTOPIC_MSG"]
    GATE -->|"policy_faq"| PR["Policy RAG: Encode e5-base -> Top-5 FAISS IndexFlatIP"]
    PR -->|"s_max < 0.80"| REJ["Ngắt LLM: Trả POLICY_REJECT_MSG + Hotline"]
    PR -->|"s_max >= 0.80"| PROMPT
    GATE -->|"product_search / price_inquiry"| PD["Product API: Lọc stopwords, tách giá/so sánh -> product-service"]
    PD --> PROMPT
    GATE -->|"complaint / general_chat"| PROMPT["6. Lắp ghép System Prompt động"]
    PROMPT --> GEN["7. Gọi deepseek-chat sinh câu trả lời + gắn trích dẫn nguồn"]
    GEN --> RESP["8. Lưu phản hồi bot vào Redis -> Trả JSON"]
    T --> RESP
    OT --> RESP
    REJ --> RESP
```

*Hình 3.x: Luồng xử lý chi tiết một yêu cầu hội thoại trong `AI/chatbot-service`. Ảnh sơ đồ kiến trúc đặt tại [chatbot_architecture.png](images/chatbot_architecture.png) và giao diện thực tế đặt tại [chatbot_ui.png](images/chatbot_ui.png).*

Trong `app/api/endpoints/chatbot.py`, mỗi yêu cầu tới `/api/v1/chat` hoặc `/chatbot/message` được khai báo dưới dạng hàm đồng bộ để FastAPI tự động điều phối trên nhóm luồng xử lý riêng, tránh nghẽn vòng lặp sự kiện khi thực hiện các lời gọi mạng đồng bộ. Quy trình xử lý gồm 8 bước tuần tự với nguyên tắc thiết kế cốt lõi là **tách biệt hoàn toàn luồng tra cứu xác định khỏi luồng tạo sinh ngôn ngữ**:
1. **Nhánh tra cứu xác định (`order_tracking`, `order_action`, `off_topic`):** Sau khi phân loại ở bước đầu, hệ thống không gọi lại mô hình ngôn ngữ lớn lần thứ hai. Các số liệu giao dịch cá nhân như trạng thái đơn, điểm thưởng, danh sách voucher hay bảo hành được lấy nguyên trạng từ microservice Java qua HTTP `GET` và điền vào mẫu câu trả lời cố định. Cách làm này triệt tiêu hoàn toàn nguy cơ ảo giác số liệu giao dịch và rút ngắn thời gian phản hồi xuống chỉ còn 1 lượt gọi LLM.
2. **Nhánh truy xuất kết hợp LLM (`policy_faq`, `product_search`, `price_inquiry`):** Dữ liệu ngữ cảnh thực tế được truy xuất từ FAISS hoặc `product-service`, định dạng thành khối `## CONTEXT` trong System Prompt rồi mới chuyển tới `deepseek-chat` để tổng hợp câu trả lời tự nhiên bằng tiếng Việt.

---

## 3.4.3. Truy xuất tri thức, bộ nhớ hội thoại và an toàn hệ thống

### 3.4.3.1. Truy xuất chính sách theo kiến trúc RAG với FAISS
Đường ống RAG cho chính sách trong `app/services/rag/policy_rag.py` vận hành theo mô hình **truy xuất dày đặc** (Dense Retrieval) gồm hai pha tách biệt: lập chỉ mục ngoại tuyến và truy xuất trực tuyến.

**1. Pha lập chỉ mục ngoại tuyến (`scripts/build_policy_index.py`):**
Quy trình chuyển đổi từ tài liệu thô sang cơ sở dữ liệu vector gồm 5 bước:
- **Đọc và bóc tách cấu trúc Markdown:** Đọc tuần tự các tệp `.md` trong `FE/src/assets/policies_source`, dùng biểu thức chính quy trích xuất tiêu đề `#`, danh mục tại dòng `> **Danh mục:**`, loại bỏ phần đầu trước dấu ngăn cách `---` đầu tiên, sau đó tách thân văn bản thành từng phần theo đề mục cấp 2 `##`.
- **Phân đoạn theo cửa sổ trượt có gối đầu:** Với các đề mục vượt quá ngưỡng $M = 450$ từ, hàm `chunk_words` chia văn bản thành các đoạn tối đa $450$ từ với độ gối đầu $O = 80$ từ. Vị trí bắt đầu của đoạn tiếp theo được tính theo công thức bước trượt:
  $$\text{start}_{k+1} = \text{end}_k - O \quad \Longrightarrow \quad \text{Bước trượt } S = M - O = 450 - 80 = 370\text{ từ}$$
  Cơ chế gối đầu $80$ từ giúp tránh cắt đứt mối liên hệ giữa điều kiện áp dụng và quyền lợi hay mức phí ở vùng ranh giới hai đoạn. Toàn bộ 11 tệp chính sách tạo ra đúng **50 đoạn**.
- **Định dạng tiền tố bất đối xứng và mã hóa vector:** Họ mô hình `multilingual-e5` [3] yêu cầu phân biệt vai trò giữa văn bản kho lưu trữ và câu truy vấn. Mỗi đoạn được ghép chuỗi theo mẫu `passage: {title} - {heading}\n{text}`, sau đó đưa qua `intfloat/multilingual-e5-base` với tham số `normalize_embeddings=True` để sinh vector $\mathbf{v}_p \in \mathbb{R}^{768}$ đã chuẩn hóa đơn vị L2.
- **Xây dựng chỉ mục FAISS `IndexFlatIP`:** Toàn bộ 50 vector được nạp vào `faiss.IndexFlatIP(768)` [4] để tìm kiếm chính xác không nén lượng tử, đảm bảo không suy giảm độ chính xác trên tập tri thức quy mô vừa. Kết quả được xuất ra hai tệp `data/index/policy.index` và `data/index/policy_meta.json`.

**2. Pha truy xuất trực tuyến và cơ chế kiểm soát ngưỡng tin cậy:**
Khi người dùng gửi câu hỏi $q$ thuộc nhóm `policy_faq`, quy trình truy xuất diễn ra như sau:
1. Câu hỏi được gắn tiền tố `query: {q}`, mã hóa bằng cùng mô hình `e5-base` và chuẩn hóa L2 thành vector đơn vị $\hat{\mathbf{v}}_q \in \mathbb{R}^{768}$.
2. Thực hiện `self.index.search(query_vec, top_k=5)` để lấy 5 đoạn có điểm tích vô hướng cao nhất. Do cả $\hat{\mathbf{v}}_q$ và $\hat{\mathbf{v}}_p$ đều có độ dài bằng 1, phép tích vô hướng trong `IndexFlatIP` tương đương toán học chính xác với độ đo tương đồng Cosine:
   $$\text{sim}(q, p) = \frac{\mathbf{v}_q \cdot \mathbf{v}_p}{\|\mathbf{v}_q\|_2 \, \|\mathbf{v}_p\|_2} = \hat{\mathbf{v}}_q \cdot \hat{\mathbf{v}}_p$$
3. **Cổng kiểm soát độ tin cậy 3 mức:** Giá trị điểm tương đồng lớn nhất $s_{\max} = \max_{i=1..5} \text{sim}(q, p_i)$ được đối chiếu với hai ngưỡng cấu hình trong `config.py` là `POLICY_CONFIDENCE_OK = 0.82` và `POLICY_CONFIDENCE_DISCLAIMER = 0.80`. Việc hiệu chỉnh ngưỡng cao hơn mức thông thường là do đặc trưng phân phối điểm của `multilingual-e5-base` nén các cặp câu không liên quan quanh mức `0,78–0,80` và các cặp liên quan vào dải `0,82–0,86`:
   - **$s_{\max} \ge 0{,}82$ (Mức tin cậy cao):** Nạp nội dung 5 đoạn vào khối `## CONTEXT` để `deepseek-chat` tổng hợp câu trả lời, đồng thời tự động lọc trùng danh sách `title` để nối phần trích dẫn nguồn `\n\nTheo: <tiêu đề 1>, <tiêu đề 2>` ở cuối phản hồi.
   - **$0{,}80 \le s_{\max} < 0{,}82$ (Mức trung bình):** Cho phép mô hình trả lời dựa trên ngữ cảnh nhưng chèn thêm khối `## LƯU Ý` vào System Prompt, yêu cầu nhắc khách hàng kiểm tra lại trên website hoặc gọi hotline `0389.468.847`.
   - **$s_{\max} < 0{,}80$ (Từ chối an toàn):** Ngắt luồng hoàn toàn, không gọi mô hình ngôn ngữ lớn và trả ngay thông điệp từ chối `POLICY_REJECT_MSG` nhằm chặn đứng rủi ro suy diễn chính sách sai lệch.

**3. Cơ chế Warm-up khi khởi động dịch vụ:**
Mô hình `intfloat/multilingual-e5-base` cần khoảng `30–45 giây` để tải và nạp vào bộ nhớ ở lần khởi tạo đầu tiên. Nếu thực hiện tải lười tại lần hỏi `policy_faq` đầu tiên, yêu cầu đó sẽ vượt quá ngưỡng giới hạn `30 giây` của API Gateway và gây lỗi kết nối giả trên giao diện người dùng. Do đó, tại sự kiện khởi động FastAPI `@app.on_event("startup")` trong `app/main.py`, hệ thống gọi đồng bộ `policy_rag_service.warm_up()` để nạp sẵn cả mô hình lẫn chỉ mục `policy.index` vào RAM trước khi mở cổng tiếp nhận lưu lượng.

---

### 3.4.3.2. Tìm kiếm sản phẩm thời gian thực qua API nội bộ
Dữ liệu sản phẩm như giá bán, khuyến mãi và tồn kho biến động liên tục nên không lập chỉ mục tĩnh vào FAISS. Thay vào đó, `ProductRagService` trong `app/services/rag/product_rag.py` kết nối trực tiếp tới endpoint tìm kiếm của `product-service` qua cơ chế tiền xử lý tiếng Việt và tìm kiếm hạ cấp đa tầng:

1. **Chuẩn hóa mã máy và lọc từ dừng:**
   - Ghép liền các mã dòng máy Samsung thường bị nhập tách rời bằng biểu thức chính quy `\b(flip|fold|s|a|m)\s+(\d+)\b` $\rightarrow$ `\1\2` như `flip 6` thành `flip6`, đồng thời giữ nguyên khoảng trắng cho các dòng Apple hay Xiaomi như `iPhone 16`, `Redmi Note 14` để khớp chính xác tên trong cơ sở dữ liệu.
   - Loại bỏ hơn 60 từ dừng mua sắm tiếng Việt trong `SEARCH_STOPWORDS`. Tập từ dừng được tự động khử dấu qua chuẩn phân rã Unicode NFD nhằm xử lý đồng bộ cả truy vấn có dấu lẫn không dấu.
2. **Tìm kiếm theo khoảng giá:**
   Khi hàm `parse_price_range` phát hiện ràng buộc ngân sách như *"tai nghe dưới 500 nghìn"* hay *"laptop từ 15 đến 20 triệu"*, hệ thống tách cụm giá, tìm tối đa `60` ứng viên theo loại sản phẩm, giữ lại sản phẩm có tên chứa đúng từ khóa loại hàng và có giá nằm trong khoảng $[P_{\min}, P_{\max}]$. Các sản phẩm thỏa mãn được sắp xếp theo thứ tự ưu tiên `(-ratingAvg, -salesCount, price)` và lấy tối đa `5` sản phẩm, xen kẽ đa dạng chủng loại nếu khách hỏi gợi ý quà tặng. Nếu không có sản phẩm nào trong khoảng giá, hệ thống chọn `3` sản phẩm có khoảng cách giá gần nhất $d(p) = \max(0, p - P_{\max}, P_{\min} - p)$ và ghi rõ vào `CONTEXT` rằng các sản phẩm này nằm ngoài khoảng giá để mô hình thông báo trung thực.
3. **Tìm kiếm hạ cấp 5 bước:**
   Do endpoint tìm kiếm của `product-service` đối sánh theo chuỗi con, nếu cụm từ khóa sạch đầy đủ không trả về kết quả, hàm `_search_one` tự động nới lỏng truy vấn theo 5 bậc: tìm theo toàn bộ cụm từ khóa sạch $\rightarrow$ loại bỏ hậu tố cấu hình `gb/tb/5g/4g/lte` $\rightarrow$ giữ lại các mã định danh chứa số hoặc hậu tố dòng `flip/fold/ultra/plus/pro/max/air` $\rightarrow$ thử lần lượt từng từ đơn có độ dài $\ge 3$ ký tự từ phải sang trái $\rightarrow$ tìm theo từ đầu tiên là tên thương hiệu.
4. **Phân tách truy vấn so sánh và tuyến tính hóa thông số:**
   Khi phát hiện dấu hiệu so sánh như `"so sanh"`, `"cai nao"`, `" vs "`, hàm `_split_comparison` cắt câu hỏi tại từ nối thành hai vế độc lập, lấy tối đa `3` sản phẩm mỗi vế để tránh một sản phẩm lấn át hoàn toàn sản phẩm còn lại. Danh sách sản phẩm sau đó được gọi song song qua `ThreadPoolExecutor` tới `/api/v1/public/products/{id}` với thời gian chờ tối đa `3 giây` mỗi yêu cầu để gắn bảng thông số kỹ thuật, làm sạch thẻ HTML mô tả dưới `350 ký tự` và tuyến tính hóa thành văn bản đưa vào khối ngữ cảnh.

---

### 3.4.3.3. Bộ nhớ hội thoại Redis và kiểm soát an toàn
- **Bộ nhớ cửa sổ trượt:** Lịch sử từng phiên chat được lưu trong `app/services/memory.py` tại khóa Redis `chat:{session_id}:history` bằng thao tác `LPUSH`, `LTRIM 0 19` để giữ tối đa **20 tin nhắn tương ứng 10 lượt hội thoại**, và `EXPIRE 86400` cho thời gian sống **24 giờ**. Khi đọc lịch sử, hàm `get_history` lấy `lrange(key, 0, max_turns * 2 - 1)` rồi thực hiện `history.reverse()` để khôi phục đúng trình tự thời gian trước khi truyền cho LLM, giúp `chatbot-service` hoàn toàn phi trạng thái và kiểm soát trần lượng token.
- **Lắp ghép System Prompt động:** Hàm `build_system_prompt` trong `app/services/prompt.py` lắp ghép động tối đa 4 khối nội dung gồm vai trò cốt lõi đọc từ `data/system-prompt.md`, chỉ thị định dạng văn bản thuần cấm ký hiệu Markdown, khối `## CONTEXT` kèm `## LƯU Ý` nếu mức tin cậy ở ngưỡng trung bình, và khối thông tin khách hàng nếu đã đăng nhập.
- **Nguyên tắc chỉ đọc và phòng chống giả mạo định danh:** Toàn bộ các hàm nghiệp vụ trong `app/services/tools.py` chỉ sử dụng HTTP `GET`, tuyệt đối không tự ý gửi lệnh ghi hay hủy đơn hàng thay người dùng. Danh tính khách hàng chỉ được lấy từ header `X-User-Id` do API Gateway gắn sau khi xác thực JWT, bỏ qua hoàn toàn trường `userId` trong phần thân yêu cầu từ phía trình duyệt.
- **Chuyển giao nhân viên hỗ trợ:** Hệ thống tự động gắn `intent = "escalate"` để giao diện mở kênh kết nối tới nhân viên tư vấn khi thỏa một trong ba điều kiện: `intent == "complaint"`, cảm xúc `negative` với `sentiment_score > 0.80` ngoài nhóm câu hỏi sản phẩm/giá/chính sách/ngoài lề, hoặc người dùng lặp lại cùng một câu hỏi đã chuẩn hóa từ lần thứ 3 trở lên theo ngưỡng `REPEAT_THRESHOLD = 2`.

---

## 3.4.4. Thực nghiệm và đánh giá hệ thống

### 3.4.4.1. Thiết lập thực nghiệm và đánh giá độ trễ các luồng xử lý
Thực nghiệm đo độ trễ đầu–cuối được tiến hành trực tiếp trên `chatbot-service` thông qua FastAPI `TestClient` sau khi hoàn tất hàm `warm_up()` mô hình `intfloat/multilingual-e5-base` và chỉ mục FAISS, sử dụng API `deepseek-chat` thực tế trên từng nhóm ý định:

| Nhánh xử lý / Ý định | Số mẫu ($n$) | Số lượt gọi LLM | Độ trễ trung bình (ms) | Trung vị P50 (ms) | Phân vị P95 (ms) |
|---|---:|---:|---:|---:|---:|
| `off_topic` | 3 | 1 | 1.129,5 | 1.157,5 | 1.294,1 |
| `order_tracking` | 3 | 1 | 1.242,5 | 948,4 | 1.771,0 |
| `order_action` | 3 | 1 | 1.455,3 | 1.439,5 | 1.647,3 |
| `general_chat` | 3 | 2 | 4.646,6 | 4.824,6 | 5.209,1 |
| `policy_faq` | 5 | 2 | 4.689,2 | 4.910,5 | 5.584,7 |
| `complaint` | 2 | 2 | 6.392,4 | 6.392,4 | 7.022,8 |
| `price_inquiry` | 2 | 2 | 7.450,2 | 7.450,2 | 8.217,9 |
| `product_search` | 3 | 2 | 15.998,0 | 15.986,6 | 18.260,9 |

**Phân tích hiệu năng:**
- Các nhánh tra cứu xác định không gọi LLM ở bước tạo phản hồi gồm `order_tracking`, `order_action` và `off_topic` đạt trung vị **P50 từ 948,4 ms đến 1.439,5 ms**, với P95 dưới **1,8 giây**, nhanh hơn khoảng **3,5–5 lần** so với các nhánh cần gọi LLM lần thứ hai để tổng hợp văn bản như `policy_faq` và `general_chat`. Kết quả này xác nhận hiệu quả thực tế của kiến trúc tách luồng đối với trải nghiệm tra cứu đơn hàng và tài khoản.
- Nhánh `product_search` trong phiên đo ghi nhận độ trễ trung bình `15.998,0 ms` do dịch vụ `product-service` tại cổng `8089` chưa được khởi chạy tại thời điểm đo, khiến các lời gọi HTTP `GET` ở các bước hạ cấp phải chờ hết thời gian timeout `3 giây` trước khi chuyển sang bước LLM tổng hợp.

---

### 3.4.4.2. Đánh giá độ chính xác phân loại ý định và chất lượng RAG

**1. Kết quả phân loại 8 nhãn ý định:**
Thử nghiệm đánh giá trên **60 câu hỏi có nhãn chuẩn** thuộc tập `data/test-qa-dataset.md` thông qua `nlu_service.analyze()`. Độ chính xác tổng thể đạt **49/60**, tương ứng **81,7%**.

| Nhãn ý định | Số mẫu ($n$) | Precision | Recall | F1-Score |
|---|---:|---:|---:|---:|
| `policy_faq` | 20 | 0,667 | 1,000 | 0,800 |
| `order_tracking` | 10 | 1,000 | 0,500 | 0,667 |
| `order_action` | 10 | 1,000 | 0,500 | 0,667 |
| `product_search` | 9 | 1,000 | 0,889 | 0,941 |
| `price_inquiry` | 1 | 0,500 | 1,000 | 0,667 |
| `complaint` | 5 | 1,000 | 1,000 | 1,000 |
| `off_topic` | 2 | 1,000 | 1,000 | 1,000 |
| `general_chat` | 3 | 1,000 | 1,000 | 1,000 |

*Phân tích nguyên nhân sai lệch:* Trong 11 trường hợp khác nhãn gốc của tập kiểm thử, **10/11 câu** là các câu hỏi về quy định chung nhưng được đặt trong mục `order_tracking` gồm các câu `#25, #26, #27, #29, #30` và mục `order_action` gồm các câu `#32, #33, #34, #39, #40` như *"Đơn hàng CONFIRMED nghĩa là gì?"* hay *"Huỷ đơn thì tiền hoàn lại bao lâu?"*. Mô hình phân loại của hệ thống đã xếp các câu này sang `policy_faq` đúng theo chỉ dẫn nghiệp vụ trong `NLU_SYSTEM_PROMPT` nhằm trả lời từ kho tài liệu chính sách thay vì yêu cầu khách đăng nhập tra cứu đơn hàng cá nhân. Trường hợp còn lại là câu `#49` (*"Sản phẩm nào đang khuyến mãi?"*) được xếp vào `price_inquiry` thay vì `product_search`; do hai nhãn này cùng đi qua `ProductRagService` nên không làm sai kết quả trả về cho người dùng.

**2. Kết quả đánh giá chất lượng truy xuất và tạo sinh RAG bằng khung RAGAS:**
Áp dụng khung đánh giá tự động RAGAS [5] phiên bản `0.4.4` đối với toàn bộ **20 câu hỏi `policy_faq`** có đáp án chuẩn trong `data/test-qa-dataset.md`. Do `OPENAI_API_KEY` hết hạn mức tín dụng, thực nghiệm sử dụng `deepseek-chat` làm mô hình giám khảo kết hợp vector nhúng nội bộ `intfloat/multilingual-e5-base`.

| Chỉ số RAGAS | Giá trị đo được | Ý nghĩa đánh giá |
|---|---:|---|
| **Context Precision** | **0,7500** | Tỷ lệ các đoạn ngữ cảnh truy xuất từ FAISS thực sự liên quan tới câu hỏi |
| **Context Recall** | **0,7500** | Mức độ bao phủ thông tin đáp án chuẩn trong 5 đoạn ngữ cảnh truy xuất được |
| **Faithfulness** | **0,8181** | Độ trung thực của câu trả lời sinh ra so với ngữ cảnh, hạn chế tự suy diễn |
| **Answer Relevancy** | **0,8728** | Mức độ câu trả lời bám sát và giải quyết đúng trọng tâm câu hỏi khách hàng |

*Ghi chú thực nghiệm:* Thư viện `ragas==0.4.4` mặc định gửi tham số `n=3` cho một số lượt đánh giá `Answer Relevancy` trong khi API `deepseek-chat` hiện chỉ hỗ trợ `n=1`, khiến một số tác vụ con bị từ chối với mã HTTP 400 cùng 4 tác vụ con gặp timeout mạng, nên điểm `Answer Relevancy` được tổng hợp trên các mẫu hợp lệ. Kết quả `Faithfulness = 0,8181` và `Answer Relevancy = 0,8728` chứng minh cơ chế phân đoạn cửa sổ trượt `450 / 80` từ kết hợp cổng kiểm soát ngưỡng `0,82 / 0,80` giúp trợ lý ảo bám sát tài liệu chính sách và kiểm soát hiệu quả hiện tượng ảo giác.

---

## Tài liệu tham khảo

[1] Lewis, P., Perez, E., Piktus, A., Petroni, F., Karpukhin, V., Goyal, N., ... & Kiela, D. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks*. NeurIPS, 33, 9459–9474. https://arxiv.org/abs/2005.11401

[2] DeepSeek-AI. (2024). *DeepSeek-V3 Technical Report*. arXiv:2412.19437. https://arxiv.org/abs/2412.19437

[3] Wang, L., Yang, N., Huang, X., Yang, L., Majumder, R., & Wei, F. (2024). *Multilingual E5 Text Embeddings: A Technical Report*. arXiv:2402.05672. https://arxiv.org/abs/2402.05672

[4] Johnson, J., Douze, M., & Jégou, H. (2019). *Billion-scale similarity search with GPUs*. IEEE Transactions on Big Data, 7(3), 535–547. https://arxiv.org/abs/1702.08734

[5] Es, S., James, J., Espinosa-Anke, L., & Schockaert, S. (2024). *Ragas: Automated Evaluation of Retrieval Augmented Generation*. EACL: System Demonstrations, 150–158. https://arxiv.org/abs/2309.15217
