import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

OUT_DIR = "docs/bao-cao/chuong-1-tong-quan/images"
os.makedirs(OUT_DIR, exist_ok=True)


def setup_canvas(width_in=13.5, height_in=7.6, title=""):
    fig, ax = plt.subplots(figsize=(width_in, height_in), dpi=220)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#FFFFFF")
    if title:
        ax.text(
            50, 96.0, title,
            ha="center", va="center",
            fontsize=14.2, fontweight="bold", color="#0F172A",
            fontfamily="DejaVu Sans",
        )
    return fig, ax


def draw_container(ax, x, y, w, h, title, fc="#F8FAFC", ec="#94A3B8", title_color="#1E293B", ls="--"):
    box = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.4,rounding_size=1.4",
        facecolor=fc, edgecolor=ec, linewidth=1.4, linestyle=ls, zorder=1,
    )
    ax.add_patch(box)
    if title:
        ax.text(
            x + 1.5, y + h - 2.1, title,
            ha="left", va="center",
            fontsize=10.3, fontweight="bold", color=title_color,
            fontfamily="DejaVu Sans", zorder=3,
        )


def draw_node(ax, cx, cy, w, h, title, subtitle="", fc="#EFF6FF", ec="#2563EB", title_color="#1E3A8A", sub_color="#334155", title_size=10.2, sub_size=8.6):
    shadow = FancyBboxPatch(
        (cx - w / 2 + 0.35, cy - h / 2 - 0.45), w, h,
        boxstyle="round,pad=0.3,rounding_size=1.3",
        facecolor="#E2E8F0", edgecolor="none", alpha=0.6, zorder=2,
    )
    ax.add_patch(shadow)
    box = FancyBboxPatch(
        (cx - w / 2, cy - h / 2), w, h,
        boxstyle="round,pad=0.3,rounding_size=1.3",
        facecolor=fc, edgecolor=ec, linewidth=1.7, zorder=3,
    )
    ax.add_patch(box)
    if subtitle:
        lines_sub = subtitle.count("\n") + 1
        title_y = cy + h * (0.24 if lines_sub >= 3 else 0.21)
        sub_y = cy - h * (0.14 if lines_sub >= 3 else 0.16)
        ax.text(
            cx, title_y, title,
            ha="center", va="center",
            fontsize=title_size, fontweight="bold", color=title_color,
            fontfamily="DejaVu Sans", zorder=4,
        )
        ax.text(
            cx, sub_y, subtitle,
            ha="center", va="center",
            fontsize=sub_size, color=sub_color, linespacing=1.35,
            fontfamily="DejaVu Sans", zorder=4,
        )
    else:
        ax.text(
            cx, cy, title,
            ha="center", va="center",
            fontsize=title_size, fontweight="bold", color=title_color,
            fontfamily="DejaVu Sans", zorder=4,
        )


def draw_arrow(ax, p1, p2, label="", color="#334155", rad=0.0, ls="-", lw=1.6, label_pos=(0.5, 0.0, 0.0), ha="center"):
    arr = FancyArrowPatch(
        p1, p2,
        connectionstyle=f"arc3,rad={rad}",
        arrowstyle="-|>,head_length=7,head_width=4.2",
        color=color, linewidth=lw, linestyle=ls, zorder=5,
        shrinkA=2, shrinkB=2,
    )
    ax.add_patch(arr)
    if label:
        lx = p1[0] + (p2[0] - p1[0]) * label_pos[0] + label_pos[1]
        ly = p1[1] + (p2[1] - p1[1]) * label_pos[0] + label_pos[2]
        ax.text(
            lx, ly, label,
            ha=ha, va="center",
            fontsize=8.3, fontweight="bold", color=color,
            fontfamily="DejaVu Sans", zorder=6,
            bbox=dict(boxstyle="round,pad=0.22", facecolor="#FFFFFF", edgecolor=color, linewidth=0.7, alpha=0.95),
        )


def make_recs_diagram():
    fig, ax = setup_canvas(
        13.5, 7.6,
        "KIẾN TRÚC TỔNG QUAN PHÂN HỆ GỢI Ý SẢN PHẨM CÁ NHÂN HÓA",
    )

    # Top row: User & Gateway
    draw_node(
        ax, 23, 84.5, 34, 11.2,
        "Khách hàng (Web Storefront)",
        "Tương tác xem sản phẩm, thêm giỏ hàng\nvà nhận các khối gợi ý cá nhân hóa",
        fc="#F5F3FF", ec="#7C3AED", title_color="#4C1D95",
    )
    draw_node(
        ax, 74, 84.5, 39, 11.2,
        "API Gateway & Định danh",
        "Định tuyến truy vấn gợi ý cá nhân & giỏ hàng\nXác định ngữ cảnh người dùng hoặc phiên ẩn danh",
        fc="#EFF6FF", ec="#2563EB", title_color="#1E3A8A",
    )
    draw_arrow(ax, (40.5, 84.5), (54.0, 84.5), "Yêu cầu gợi ý", color="#2563EB", label_pos=(0.5, 0, 2.7))

    # Left column: Real-time events & data
    draw_container(
        ax, 3.0, 14.0, 28.5, 57.5,
        "Dữ liệu Hành vi & Danh mục",
        fc="#FFFBEB", ec="#D97706", title_color="#92400E",
    )
    draw_node(
        ax, 17.25, 58.8, 24.0, 11.5,
        "Hàng đợi Apache Kafka",
        "Luồng sự kiện xem sản phẩm\nvà cập nhật giỏ hàng",
        fc="#FEF3C7", ec="#D97706", title_color="#92400E",
    )
    draw_node(
        ax, 17.25, 41.2, 24.0, 12.2,
        "Bộ đệm Redis (In-Memory)",
        "Lưu chuỗi hành vi gần nhất\ntheo tài khoản và phiên truy cập",
        fc="#FEF2F2", ec="#DC2626", title_color="#7F1D1D",
    )
    draw_node(
        ax, 17.25, 22.8, 24.0, 12.0,
        "Cơ sở dữ liệu Sản phẩm & Đơn",
        "Trạng thái kinh doanh, tồn kho\nvà lịch sử đồng mua",
        fc="#ECFDF5", ec="#059669", title_color="#065F46",
    )
    draw_arrow(ax, (26.5, 78.6), (26.5, 65.0), "Clickstream", color="#D97706", label_pos=(0.30, 0, 0.0))
    draw_arrow(ax, (17.25, 52.6), (17.25, 47.8), "Cập nhật chuỗi", color="#B45309", label_pos=(0.5, 0, 0.0))

    # Right main engine: Recommendation Service
    draw_container(
        ax, 35.0, 6.0, 62.0, 65.5,
        "Phân hệ Gợi ý Sản phẩm (Recommendation Service)",
        fc="#F8FAFC", ec="#2563EB", title_color="#1E3A8A", ls="-",
    )

    draw_container(
        ax, 37.5, 34.0, 57.0, 32.0,
        "Chiến lược Gợi ý Cá nhân hóa 3 Tầng",
        fc="#FFFFFF", ec="#60A5FA", title_color="#1D4ED8",
    )
    draw_node(
        ax, 49.0, 54.5, 19.8, 11.5,
        "Tầng 1: SASRec (PyTorch)",
        "Mạng Transformer tự chú ý\ndự đoán ý định tuần tự",
        fc="#EFF6FF", ec="#2563EB", title_color="#1E3A8A", title_size=9.7, sub_size=8.3,
    )
    draw_node(
        ax, 72.5, 54.5, 20.5, 11.5,
        "Tầng 2 & 3: Dự phòng",
        "Recency (vừa xem gần đây)\n& Popularity (thịnh hành)",
        fc="#F5F3FF", ec="#7C3AED", title_color="#4C1D95", title_size=9.7, sub_size=8.3,
    )
    draw_node(
        ax, 66.0, 39.8, 51.0, 8.8,
        "Tầng Hậu xử lý Ngữ cảnh (Re-ranking)",
        "Lọc sản phẩm còn bán • Cân bằng phân khúc giá • Đa dạng hóa danh mục",
        fc="#F0FDF4", ec="#16A34A", title_color="#14532D", title_size=9.8, sub_size=8.3,
    )

    draw_container(
        ax, 37.5, 8.5, 57.0, 22.0,
        "Nhánh Gợi ý Mua kèm Giỏ hàng (Cross-sell)",
        fc="#FFFFFF", ec="#059669", title_color="#065F46",
    )
    draw_node(
        ax, 52.0, 17.5, 24.5, 11.5,
        "Tín hiệu Đồng mua & Phụ kiện",
        "Sản phẩm hay mua cùng đơn hàng\nvà nhóm phụ kiện tương thích",
        fc="#ECFDF5", ec="#059669", title_color="#065F46", title_size=9.6, sub_size=8.3,
    )
    draw_node(
        ax, 80.5, 17.5, 24.0, 11.5,
        "Ràng buộc Giỏ hàng",
        "Lọc ngưỡng giá theo giỏ hàng\nvà xen kẽ đa dạng danh mục",
        fc="#EFF6FF", ec="#0284C7", title_color="#0C4A6E", title_size=9.6, sub_size=8.3,
    )

    draw_arrow(ax, (74.0, 78.6), (74.0, 71.8), "Phục vụ REST API", color="#2563EB", label_pos=(0.5, 0, 0.0))
    draw_arrow(ax, (29.8, 41.2), (38.8, 53.5), "Chuỗi hành vi", color="#DC2626", rad=-0.08, label_pos=(0.45, -0.5, 4.8))
    draw_arrow(ax, (29.8, 22.8), (39.3, 18.2), "Dữ liệu danh mục", color="#059669", label_pos=(0.5, 0.0, 3.0))
    draw_arrow(ax, (59.2, 54.5), (61.9, 54.5), "", color="#64748B")
    draw_arrow(ax, (49.0, 48.3), (57.0, 44.5), "", color="#2563EB")
    draw_arrow(ax, (72.5, 48.3), (69.0, 44.5), "", color="#7C3AED")
    draw_arrow(ax, (64.6, 17.5), (68.1, 17.5), "", color="#059669")

    out_path = os.path.join(OUT_DIR, "hinh_1_4_recommendation_architecture.png")
    plt.tight_layout(pad=0.35)
    plt.savefig(out_path, dpi=220, bbox_inches="tight", facecolor="#FFFFFF")
    plt.close(fig)
    print("Saved:", out_path)


def make_churn_diagram():
    fig, ax = setup_canvas(
        13.5, 7.6,
        "KIẾN TRÚC TỔNG QUAN PHÂN HỆ DỰ BÁO NGUY CƠ RỜI BỎ KHÁCH HÀNG",
    )

    # Top Band: Data Ingestion & Unified Features
    draw_container(
        ax, 3.0, 65.0, 94.0, 25.5,
        "1. Thu thập Dữ liệu Đa nguồn & Tổng hợp Đặc trưng Hành vi",
        fc="#F8FAFC", ec="#2563EB", title_color="#1E3A8A", ls="-",
    )
    draw_node(
        ax, 15.5, 76.2, 21.0, 12.8,
        "Lịch sử Giao dịch (RFM)",
        "Tần suất mua, chi tiêu,\nđộ gần đây và tỷ lệ hủy đơn",
        fc="#EFF6FF", ec="#2563EB", title_color="#1E3A8A", title_size=9.7, sub_size=8.2,
    )
    draw_node(
        ax, 42.0, 76.2, 22.0, 12.8,
        "Clickstream qua Kafka",
        "Ghi nhận hành vi xem sản phẩm\nvà bỏ giỏ hàng gần đây",
        fc="#FFFBEB", ec="#D97706", title_color="#92400E", title_size=9.7, sub_size=8.2,
    )
    draw_node(
        ax, 74.8, 76.2, 36.5, 12.8,
        "Kho Đặc trưng Hợp nhất (Feature Store)",
        "Không gian 11 đặc trưng chuẩn hóa (6 RFM mở rộng + 5 vi hành vi 30 ngày)\ndùng đồng nhất cho cả pha huấn luyện và pha suy luận",
        fc="#ECFDF5", ec="#059669", title_color="#065F46", title_size=9.7, sub_size=8.2,
    )
    draw_arrow(ax, (26.3, 76.2), (30.7, 76.2), "", color="#64748B")
    draw_arrow(ax, (53.3, 76.2), (56.2, 76.2), "", color="#059669")

    # Middle Band: Offline Training & 4-Tier Inference Pipeline
    draw_container(
        ax, 3.0, 29.0, 29.5, 32.0,
        "2a. Huấn luyện Mô hình Định kỳ",
        fc="#F5F3FF", ec="#7C3AED", title_color="#4C1D95",
    )
    draw_node(
        ax, 17.75, 49.5, 25.0, 10.8,
        "Phân cụm & Phân loại Rời bỏ",
        "K-Means (4 phân khúc) + Logistic\nRegression hiệu chỉnh xác suất",
        fc="#FFFFFF", ec="#7C3AED", title_color="#4C1D95", title_size=9.5, sub_size=8.2,
    )
    draw_node(
        ax, 17.75, 35.5, 25.0, 10.2,
        "Lưu trữ Mô hình & Ngưỡng",
        "Đóng gói mô hình cố định kèm\nngưỡng quyết định tối ưu",
        fc="#EDE9FE", ec="#6D28D9", title_color="#4C1D95", title_size=9.5, sub_size=8.2,
    )
    draw_arrow(ax, (17.75, 43.7), (17.75, 41.0), "", color="#7C3AED")

    draw_container(
        ax, 35.0, 29.0, 62.0, 32.0,
        "2b. Sàng lọc & Ra quyết định 4 Tầng (Pha Suy luận)",
        fc="#FEF2F2", ec="#DC2626", title_color="#7F1D1D", ls="-",
    )
    draw_node(
        ax, 43.2, 44.2, 12.8, 17.2,
        "Tầng 0\nDân số Hợp lệ",
        "Khách hàng đã có\nlịch sử đơn hàng\nđủ điều kiện",
        fc="#FFFFFF", ec="#64748B", title_color="#1E293B", title_size=9.2, sub_size=8.0,
    )
    draw_node(
        ax, 59.0, 44.2, 13.0, 17.2,
        "Tầng 1\nĐánh giá AI",
        "Nhóm At Risk\n& xác suất vượt\nngưỡng hiệu chỉnh",
        fc="#FEE2E2", ec="#DC2626", title_color="#7F1D1D", title_size=9.2, sub_size=8.0,
    )
    draw_node(
        ax, 74.8, 44.2, 12.8, 17.2,
        "Tầng 2\nNgữ cảnh Mua",
        "Phát sinh hành vi\nbỏ giỏ hàng\ngần đây",
        fc="#FEF3C7", ec="#D97706", title_color="#92400E", title_size=9.2, sub_size=8.0,
    )
    draw_node(
        ax, 89.8, 44.2, 11.6, 17.2,
        "Tầng 3\nƯu tiên Giá trị",
        "Xếp hạng theo\nTổn thất kỳ vọng\n& cắt ngân sách",
        fc="#DCFCE7", ec="#16A34A", title_color="#14532D", title_size=9.1, sub_size=7.9,
    )
    draw_arrow(ax, (49.9, 44.2), (52.2, 44.2), "", color="#475569")
    draw_arrow(ax, (65.8, 44.2), (68.1, 44.2), "", color="#DC2626")
    draw_arrow(ax, (81.5, 44.2), (83.7, 44.2), "", color="#16A34A")

    draw_arrow(ax, (67.5, 69.5), (59.0, 61.4), "Cấp dữ liệu chấm điểm", color="#059669", label_pos=(0.5, -5.8, 0.2))
    draw_arrow(ax, (30.6, 35.5), (52.2, 35.5), "Nạp mô hình cố định", color="#7C3AED", rad=0.14, label_pos=(0.45, -1.0, -3.2))

    # Bottom Band: Event-Driven Camunda Retention Action
    draw_container(
        ax, 3.0, 4.5, 94.0, 18.8,
        "3. Tự động hóa Chiến dịch Giữ chân Khách hàng",
        fc="#ECFDF5", ec="#059669", title_color="#065F46", ls="-",
    )
    draw_node(
        ax, 19.5, 12.2, 28.0, 10.6,
        "Kafka Topic Sự kiện Rủi ro",
        "Phát danh sách khách hàng mục tiêu\nkèm xác suất và tổn thất kỳ vọng",
        fc="#FFFBEB", ec="#D97706", title_color="#92400E", title_size=9.5, sub_size=8.1,
    )
    draw_node(
        ax, 52.0, 12.2, 30.0, 10.6,
        "Quy trình Camunda 7 BPMN",
        "Kiểm tra điều kiện & hạn mức chiến dịch\nTự động phát hành voucher giữ chân",
        fc="#FFFFFF", ec="#059669", title_color="#065F46", title_size=9.5, sub_size=8.1,
    )
    draw_node(
        ax, 83.0, 12.2, 24.0, 10.6,
        "Dịch vụ Thông báo",
        "Gửi Email và Push Notification\nchăm sóc khách hàng kịp thời",
        fc="#EFF6FF", ec="#2563EB", title_color="#1E3A8A", title_size=9.5, sub_size=8.1,
    )
    draw_arrow(ax, (89.8, 35.2), (34.0, 17.0), "Kích hoạt theo Expected Loss", color="#16A34A", rad=0.04, label_pos=(0.50, 1.5, 0.2))
    draw_arrow(ax, (33.8, 12.2), (36.8, 12.2), "", color="#059669")
    draw_arrow(ax, (67.3, 12.2), (70.7, 12.2), "", color="#2563EB")

    out_path = os.path.join(OUT_DIR, "hinh_1_5_churn_risk_architecture.png")
    plt.tight_layout(pad=0.35)
    plt.savefig(out_path, dpi=220, bbox_inches="tight", facecolor="#FFFFFF")
    plt.close(fig)
    print("Saved:", out_path)


if __name__ == "__main__":
    make_recs_diagram()
    make_churn_diagram()
