# **K-MEANS: PHÂN CỤM KHÁCH HÀNG VÀ CÁCH XÁC ĐỊNH TỶ LỆ CHURN**

Một điểm quan trọng cần hiểu khi sử dụng K-Means trong bài toán phân khúc khách hàng là: **K-Means chỉ có nhiệm vụ phân nhóm khách hàng dựa trên mức độ tương đồng của dữ liệu, chứ không tự xác định nhóm nào là khách hàng VIP hay khách hàng có nguy cơ rời bỏ.**

Có thể hiểu quy trình qua 3 giai đoạn:

### **1. Giai đoạn 1: K-Means phân cụm khách hàng**

Ban đầu, hệ thống có dữ liệu của toàn bộ khách hàng. Mỗi khách hàng được biểu diễn bằng 11 đặc trưng (features).

K-Means sử dụng cả 11 đặc trưng này để tính toán khoảng cách giữa các khách hàng, từ đó gom những khách hàng có đặc điểm tương đồng vào cùng một cụm (cluster).

Ví dụ, sau khi chạy K-Means, hệ thống có thể chia khách hàng thành 4 cụm:

- Cluster 0: Nhóm khách hàng thứ nhất.
- Cluster 1: Nhóm khách hàng thứ hai.
- Cluster 2: Nhóm khách hàng thứ ba.
- Cluster 3: Nhóm khách hàng thứ tư.

Lưu ý: K-Means chỉ tạo ra các cụm dựa trên đặc điểm dữ liệu. Nó chưa hiểu ý nghĩa kinh doanh của từng cụm.

### **2. Giai đoạn 2: Tính toán các chỉ số để mô tả từng cụm**

Sau khi phân cụm, hệ thống tiếp tục phân tích dữ liệu của từng nhóm.

Ví dụ, với mỗi cụm, hệ thống có thể tính:

- `size`: Số lượng khách hàng trong cụm.
- `churn_rate`: Tỷ lệ khách hàng đã rời bỏ trong cụm.
- Các giá trị trung bình của một số đặc trưng như Recency, Frequency, Monetary...

Công thức tính tỷ lệ churn:

$$
\text{Churn Rate} = \frac{\text{Số khách hàng đã churn}}{\text{Tổng số khách hàng trong cụm}} \times 100\%
$$

Ví dụ:

| Cụm       | Tổng khách hàng | Khách hàng churn | Churn rate |
| --------- | --------------- | ---------------- | ---------- |
| Cluster 0 | 100             | 70               | 70%        |
| Cluster 1 | 200             | 10               | 5%         |
| Cluster 2 | 150             | 45               | 30%        |

Nhờ đó, ta biết được mỗi cụm có quy mô bao nhiêu và mức độ rời bỏ của khách hàng trong cụm như thế nào.

**Điểm cần nhớ:** `churn_rate` được tính sau khi K-Means đã phân cụm, không phải là yếu tố mà K-Means trực tiếp sử dụng để quyết định khách hàng thuộc cụm nào (trừ khi churn được đưa vào bộ feature huấn luyện).

### **3. Giai đoạn 3: Diễn giải và đặt tên cho từng cụm**

Sau khi có kết quả phân cụm và các chỉ số mô tả, hệ thống sử dụng logic nghiệp vụ để diễn giải đặc điểm của từng nhóm.

Ví dụ:

- Cluster 0 có churn rate cao, khách hàng ít tương tác hoặc lâu không mua hàng → có thể được đặt tên `At Risk`.
- Cluster 1 có giá trị mua hàng cao, mua thường xuyên và churn rate thấp → có thể được đặt tên `VIP Champions`.
- Các cụm khác được diễn giải theo đặc điểm dữ liệu tương ứng.

Tên gọi `At Risk`, `VIP Champions` không phải do thuật toán K-Means tự sinh ra mà do hệ thống hoặc người thiết kế quy tắc nghiệp vụ gán vào.

### **Tổng kết: Phân biệt 3 nhiệm vụ**

| Thành phần               | Nhiệm vụ                                                 |
| ------------------------ | -------------------------------------------------------- |
| **K-Means**              | Phân nhóm khách hàng dựa trên 11 features                |
| **Profile & Churn Rate** | Thống kê, mô tả đặc điểm và tỷ lệ churn của từng nhóm    |
| **Business Logic**       | Diễn giải và gán tên có ý nghĩa kinh doanh cho từng nhóm |

**Điều thú vị cần ghi nhớ:** Thuật toán không nhất thiết phải hiểu ý nghĩa kinh doanh của dữ liệu. Nó chỉ cần tìm ra cấu trúc và những nhóm có đặc điểm tương đồng. Sau đó, con người hoặc hệ thống nghiệp vụ mới phân tích kết quả để biến những nhóm dữ liệu đó thành thông tin có giá trị cho việc ra quyết định.

Ví dụ, K-Means chỉ phát hiện một nhóm khách hàng có đặc điểm tương đồng. Nhưng khi kết hợp với `churn_rate`, ta nhận ra nhóm đó có tỷ lệ rời bỏ lên tới 70%. Từ đó, doanh nghiệp có thể xác định đây là nhóm cần ưu tiên triển khai chiến dịch giữ chân khách hàng.
