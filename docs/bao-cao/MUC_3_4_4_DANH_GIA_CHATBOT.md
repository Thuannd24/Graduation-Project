# 3.4.4. Đánh giá hiệu năng và chất lượng Chatbot AI (`chatbot-service`)

---

## 3.4.4.1. Đánh giá độ trễ phản hồi và hiệu năng luồng xử lý

### Kiến trúc phân luồng thực tế
Theo [chatbot.py](../../AI/chatbot-service/app/api/endpoints/chatbot.py) và [classifier.py](../../AI/chatbot-service/app/services/nlu/classifier.py), mọi yêu cầu tới `POST /api/v1/chat` đều qua **1 lượt NLU** (`nlu_service.analyze()` gọi `deepseek-chat`, fallback `heuristics.py` nếu lỗi), sau đó tách thành 2 nhóm luồng:

1. **Luồng định tuyến xác định (No-LLM ở bước trả lời, tổng 1 lượt gọi LLM)**:
   - `order_tracking`, `order_action`: gọi REST API tới `order-service` / `user-service` / `promotion-service` ([tools.py](../../AI/chatbot-service/app/services/tools.py)), không gọi LLM lần 2.
   - `off_topic`: trả thẳng `OFFTOPIC_MSG` cố định.
2. **Luồng tạo sinh (LLM RAG, tổng 2 lượt gọi LLM)**:
   - `policy_faq`: truy xuất FAISS index `policy.index` (`intfloat/multilingual-e5-base`, ngưỡng `0.82` / `0.80`; dưới `0.80` trả `POLICY_REJECT_MSG` không gọi LLM), đạt ngưỡng mới gọi `deepseek-chat`. `PolicyRagService.warm_up()` nạp sẵn model lúc khởi động (đo thực tế mất `115,10 s` khi cold-start) để tránh timeout 30s của API Gateway cho request người dùng.
   - `product_search`, `price_inquiry`: truy vấn `product-service` (kèm lọc khoảng giá nếu có) rồi gọi `deepseek-chat`.
   - `complaint`, `general_chat`: ghép system prompt + lịch sử hội thoại và gọi `deepseek-chat`.

### Kết quả đo độ trễ thực nghiệm
Đo trực tiếp trên `chatbot-service` qua FastAPI `TestClient` (sau bước `warm_up()`), sử dụng `deepseek-chat` cho NLU và sinh câu trả lời:

| Nhánh xử lý / Intent | Số mẫu (`n`) | Số lượt LLM | Độ trễ TB (ms) | P50 (ms) | P95 (ms) |
|---|---:|---:|---:|---:|---:|
| `off_topic` *(No-LLM trả lời)* | 3 | 1 | 1.129,5 | 1.157,5 | 1.294,1 |
| `order_tracking` *(No-LLM tool)* | 3 | 1 | 1.242,5 | 948,4 | 1.771,0 |
| `order_action` *(No-LLM tool)* | 3 | 1 | 1.455,3 | 1.439,5 | 1.647,3 |
| `general_chat` *(LLM)* | 3 | 2 | 4.646,6 | 4.824,6 | 5.209,1 |
| `policy_faq` *(FAISS + LLM)* | 5 | 2 | 4.689,2 | 4.910,5 | 5.584,7 |
| `complaint` *(LLM)* | 2 | 2 | 6.392,4 | 6.392,4 | 7.022,8 |
| `price_inquiry` *(Product + LLM)* | 2 | 2 | 7.450,2 | 7.450,2 | 8.217,9 |
| `product_search` *(Product + LLM)* | 3 | 2 | 15.998,0 | 15.986,6 | 18.260,9 |

**Nhận xét:**
- Nhánh **No-LLM** (`off_topic`, `order_tracking`, `order_action`) có P50 chỉ **~0,95–1,44 giây** (P95 dưới **1,8 giây**), nhanh hơn khoảng **3,5–5 lần** so với luồng tạo sinh (`policy_faq` P50 **4,91 giây**, `general_chat` P50 **4,82 giây**) do loại bỏ được 1 lần gọi LLM sinh văn bản.
- Riêng `product_search` trong phiên đo đạt TB `15.998 ms` do `product-service` (`localhost:8089`) chưa bật lúc đo nên các lệnh gọi `_fetch` chi tiết thông số gặp read-timeout `3s` trước khi fallback sang LLM.

---

## 3.4.4.2. Đánh giá chất lượng phân loại ý định (NLU) và Độ chính xác truy xuất RAG

### 1. Kết quả phân loại 8 nhãn ý định NLU
Đo trên **60 câu hỏi có phân nhóm nhãn** trong [test-qa-dataset.md](../../AI/chatbot-service/data/test-qa-dataset.md) qua `nlu_service.analyze()` (`deepseek-chat`):

- **Độ chính xác tổng thể (Overall Accuracy):** **49/60 (81,7%)**

| Nhãn ý định (`intent`) | Số mẫu (`n`) | Precision | Recall | F1-Score |
|---|---:|---:|---:|---:|
| `policy_faq` | 20 | 0,667 | 1,000 | 0,800 |
| `order_tracking` | 10 | 1,000 | 0,500 | 0,667 |
| `order_action` | 10 | 1,000 | 0,500 | 0,667 |
| `product_search` | 9 | 1,000 | 0,889 | 0,941 |
| `price_inquiry` | 1 | 0,500 | 1,000 | 0,667 |
| `complaint` | 5 | 1,000 | 1,000 | 1,000 |
| `off_topic` | 2 | 1,000 | 1,000 | 1,000 |
| `general_chat` | 3 | 1,000 | 1,000 | 1,000 |

**Phân tích các ca sai khác (11/60 câu):**
- **10/11 ca** là các câu hỏi **quy định chung** được đặt trong mục `order_tracking` (câu `#25, #26, #27, #29, #30`, ví dụ *"Đơn hàng CONFIRMED nghĩa là gì?"*) và `order_action` (câu `#32, #33, #34, #39, #40`, ví dụ *"Huỷ đơn thì tiền hoàn lại bao lâu?"*), được NLU phân loại sang `policy_faq`. Điều này khớp với thiết kế trong `NLU_SYSTEM_PROMPT` của [classifier.py](../../AI/chatbot-service/app/services/nlu/classifier.py) nhằm ưu tiên trả lời quy định chung từ RAG chính sách thay vì ép gọi tool tra đơn cá nhân.
- **1/11 ca** (câu `#49`: *"Sản phẩm nào đang khuyến mãi?"*) được xếp vào `price_inquiry` thay vì `product_search` (cả hai cùng đi qua nhánh Product RAG nên không ảnh hưởng kết quả người dùng).

### 2. Kết quả đánh giá RAG bằng RAGAS (`policy_faq`, `n = 20`)
Do `OPENAI_API_KEY` trong `AI/.env` hết hạn mức (HTTP 429), thực nghiệm sử dụng **DeepSeek (`deepseek-chat`)** làm LLM giám khảo cùng embedding nội bộ **`intfloat/multilingual-e5-base`** (chạy trên 20 câu `policy_faq` từ `test-qa-dataset.md` theo pipeline của [run_ragas_eval.py](../../AI/chatbot-service/scripts/run_ragas_eval.py)):

| Chỉ số RAGAS | Giá trị đo được | Ý nghĩa |
|---|---:|---|
| **Context Precision** | **0,7500** | Tỷ lệ ngữ cảnh truy xuất thực sự liên quan tới câu hỏi chính sách |
| **Context Recall** | **0,7500** | Mức độ bao phủ thông tin chuẩn (`ground_truth`) trong các đoạn trích FAISS |
| **Faithfulness** | **0,8181** | Mức độ trung thực của câu trả lời so với ngữ cảnh truy xuất, hạn chế bịa thông tin |
| **Answer Relevancy** | **0,8728** | Mức độ bám sát và giải quyết đúng trọng tâm câu hỏi của khách hàng |

> *Ghi chú kỹ thuật:* `ragas` (v0.4.4) mặc định gửi `n=3` cho một số lượt chấm `Answer Relevancy` trong khi API `deepseek-chat` chỉ hỗ trợ `n=1`, nên một số lượt con bị từ chối HTTP 400 và điểm `Answer Relevancy` được tổng hợp trên các mẫu hợp lệ (kèm `4` job timeout mạng). Ngoài ra, `scripts/run_ragas_eval.py` bản gốc chỉ cấu hình 3 chỉ số (`faithfulness`, `answer_relevancy`, `context_recall`), khi đo thực nghiệm đã bổ sung thêm `context_precision`.
