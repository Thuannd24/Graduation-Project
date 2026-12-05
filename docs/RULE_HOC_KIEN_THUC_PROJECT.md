# Rule chung: Xây dựng thư mục kiến thức & Học sâu từng phần trong Project

> **Cách dùng cho người học:** Mỗi khi muốn học và tổng hợp kiến thức cho một tính năng/module mới trong dự án, chỉ cần nhắn AI:
> *"Đọc `docs/RULE_HOC_KIEN_THUC_PROJECT.md` và làm theo cho tính năng `<tên tính năng>`."*

---

## 1. Xác định phạm vi & Nguồn sự thật trước khi làm

Trước khi tạo thư mục hay viết bất kỳ file nào, AI **bắt buộc** phải làm rõ và chốt với người dùng:
1. **Nhánh Git làm chuẩn nguồn code:** Kiểm tra repo xem code mới nhất/đầy đủ nhất của tính năng đang nằm ở nhánh nào (ví dụ `feat/final-integration`, `main`, hay nhánh tính năng riêng) và lấy nhánh đó làm **nguồn sự thật (source of truth)**.
2. **Phạm vi nội dung:** Xác định rõ phần nào **cần đi sâu** và phần nào **cố ý bỏ qua** (ví dụ: chỉ tập trung vào lõi thuật toán AI, hoặc chỉ tập trung vào nghiệp vụ/luồng giao dịch BE, bỏ qua phần UI/hạ tầng phụ trợ nếu người học muốn tập trung).
3. **Thống nhất cấu trúc cây thư mục trước khi viết hàng loạt:** Trình bày sơ đồ cây dự kiến để người dùng duyệt (hoặc lập plan nếu quy mô nhiều tầng) trước khi tạo đồng loạt các file.

---

## 2. Quy chuẩn cấu trúc cây thư mục đệ quy

Mỗi chủ đề kiến thức được tổ chức thành một cây thư mục tại `docs/<ten-tinh-nang>/` theo **mẫu chuẩn của `docs/churn-risk/`**:

- **Quy tắc đặt tên:** Toàn bộ tên thư mục và file dùng **chữ thường, tiếng Việt không dấu, nối bằng dấu gạch ngang (`kebab-case`)**.
- **Thư mục gốc (`docs/<ten-tinh-nang>/`):**
  - Chứa đúng **1 file tổng quan**: `00-tong-quan-<ten-tinh-nang>.md` — trình bày bài toán tổng thể, kiến trúc/bước đầu tiên cần nắm và bảng liên kết điều hướng xuống các thư mục con.
  - Chứa các thư mục con đánh số thứ tự (`01-.../`, `02-.../`, `03-.../`).
- **Thư mục trung gian (không phải lá — còn thư mục con bên trong):**
  - Áp dụng cùng quy tắc như thư mục cha: chứa đúng **1 file tổng quan** `00-tong-quan-<ten>.md` (luôn đứng đầu danh sách) + **các thư mục con** đi sâu hơn.
- **Thư mục cuối (lá — không còn thư mục con):**
  - **Chỉ chứa các file `.md`** đi sâu chi tiết từng cơ chế, bước thuật toán, hoặc phản biện.

```text
docs/<ten-tinh-nang>/
├── 00-tong-quan-<ten-tinh-nang>.md       # Tổng quan toàn cảnh + bước đầu + bản đồ điều hướng
├── 01-<chang-1>/                         # Thư mục trung gian
│   ├── 00-tong-quan-<chang-1>.md         # Tổng quan chặng 1
│   ├── 01-<nhanh-con-a>/                 # Thư mục lá: chỉ gồm các file .md
│   │   ├── <chi-tiet-1>.md
│   │   └── <chi-tiet-2>.md
│   └── 02-<nhanh-con-b>/                 # Thư mục lá: chỉ gồm các file .md
│       └── ...
└── 02-<chang-2-la>/                      # Hoặc thư mục lá trực tiếp: chỉ gồm các file .md
    └── ...
```

---

## 3. Nguyên tắc bắt buộc khi nghiên cứu & viết tài liệu

1. **Research kỹ trong source code thật trước khi viết từng file:**
   - Phải đọc trực tiếp code trên nhánh chuẩn (bằng `git show <nhanh>:<path>` hoặc đọc file trực tiếp), kiểm tra cả code nguồn lẫn bộ test/tài liệu kỹ thuật liên quan.
   - **Tuyệt đối không** viết theo trí nhớ, không bịa tên hàm/hằng số/file hay số đo thực nghiệm.
2. **Ghi rõ nguồn tham chiếu ở đầu mỗi file chi tiết:**
   - Liệt kê các file code (và nhánh) đã đối chiếu để người đọc dễ kiểm chứng lại.
   - Nếu có sự khác nhau giữa **cấu hình mặc định trong code** và **số liệu thí nghiệm/báo cáo**, phải ghi tách bạch rõ ràng.
3. **Không đụng chạm ngoài phạm vi:**
   - Không sửa code ứng dụng, không xóa hay sửa các file tài liệu/nhật ký lịch sử có sẵn ở thư mục khác.

---

## 4. Quy tắc học sâu tương tác & File `phan-bien.md`

Khi người dùng chuyển sang chế độ **học sâu / tự giải / phản biện từng phần** (thay vì tạo toàn bộ tài liệu một lần):

1. **Nguyên tắc "Chưa bảo ghi thì chưa ghi":**
   - Nếu người dùng tạo file ghi chú/phản biện (như `phan-bien.md`) để học dần, **không tự ý ghi thêm nội dung** vào đó khi chưa có lệnh *"lưu / ghi vào"* từ người dùng.
   - Khi được bảo ghi, chỉ chép đúng phần kiến thức vừa thảo luận xong và giữ nguyên các mục đã có trước đó.
2. **Giải thích đi từ bản chất, không nhảy cóc:**
   - Trình bày rõ theo trục: **Giải quyết bài toán gì? $\rightarrow$ Bản chất là gì? $\rightarrow$ Tại sao phải làm thế? $\rightarrow$ Mục đích / đầu ra dùng làm gì?**
   - Luôn kèm **ví dụ số nhỏ tính tay được** hoặc sơ đồ ASCII trực quan cho các công thức/vòng lặp khó.
3. **Khuyến khích người học tự giải & tự phản biện (khi học theo bài toán):**
   - Nêu bài toán + input/output + ca biên để người học tự suy luận hướng giải $\rightarrow$ gợi ý từng nấc nếu vướng $\rightarrow$ đối chiếu với code thật để chỉ ra lý do thiết kế và các bẫy thực tế.
   - Nếu người học tóm tắt lại, kiểm tra kỹ từng ý và sửa thẳng các điểm dễ nhầm (ví dụ: ranh giới `train` vs `test`, giả định thuật toán, giới hạn dữ liệu).
4. **Phản biện trung thực (không tô hồng):**
   - Với mỗi mô hình/thiết kế, luôn nêu rõ **điểm yếu thật sự**, điều kiện để nó thất bại, các chỉ số dễ gây hiểu nhầm và cách trả lời trung thực dựa trên bằng chứng đo được.

---

## 5. Kiểm chứng & Quy tắc Git khi hoàn tất

1. **Kiểm tra cấu trúc & liên kết:**
   - Xác nhận mọi thư mục không phải lá có đúng 1 file `00-tong-quan-*.md`; mọi thư mục lá không có thư mục con và chỉ chứa `.md`.
   - Kiểm tra toàn bộ relative markdown link giữa các file trong `docs/<ten-tinh-nang>/` đều trỏ tới file tồn tại (`0` link gãy).
2. **Chạy kiểm tra repo:**
   - Thực hiện `.agent/scripts/agent-check.ps1` và `.agent/scripts/review-diff.ps1` theo quy định của `AGENTS.md`.
3. **Commit & Push:**
   - **Chỉ commit/push khi người dùng yêu cầu rõ**; chỉ stage đúng các file trong phạm vi đã thống nhất (tránh lẫn file untracked khác).
   - Lưu ý kỹ tên nhánh trước khi push (tránh xung đột tên nhánh nếu repo đã có prefix `docs/...`).
