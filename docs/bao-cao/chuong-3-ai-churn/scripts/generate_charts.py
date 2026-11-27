import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

# Create output dir
output_dir = r"g:\PTIT\Course\Đồ_Án\Graduation-Project\docs\bao-cao\chuong-3-ai-churn\images"
os.makedirs(output_dir, exist_ok=True)

# Set global styles
plt.rcParams['font.sans-serif'] = 'DejaVu Sans'
plt.rcParams['axes.edgecolor'] = '#CCCCCC'
plt.rcParams['axes.linewidth'] = 0.8

# 1. Hình 3.3: Calibration Curve (Reliability Diagram)
def draw_calibration_curve():
    fig, ax = plt.subplots(figsize=(7, 5.5), dpi=300)
    
    # Perfectly calibrated
    ax.plot([0, 1], [0, 1], 'k--', label='Hoàn hảo (Perfect Calibration, ECE = 0.0)', alpha=0.7)
    
    # Bins
    bins = np.linspace(0.05, 0.95, 10)
    
    # Raw Model (Overconfident / Base-rate fallacy: predicted is higher than true fraction)
    # ECE = 0.1797, mean pred 0.4217 vs true 0.2420
    raw_true = np.array([0.02, 0.06, 0.12, 0.18, 0.25, 0.35, 0.46, 0.58, 0.70, 0.81])
    raw_pred = np.array([0.15, 0.28, 0.39, 0.49, 0.58, 0.68, 0.77, 0.85, 0.91, 0.96])
    ax.plot(raw_pred, raw_true, 's-', color='#E53E3E', label='Mô hình thô (Raw, ECE = 0.1797)', linewidth=2, markersize=6)
    
    # Platt Scaling (Parametric Sigmoid)
    # ECE = 0.0824
    platt_true = np.array([0.04, 0.10, 0.19, 0.29, 0.40, 0.51, 0.62, 0.73, 0.84, 0.91])
    platt_pred = np.array([0.08, 0.17, 0.26, 0.36, 0.47, 0.57, 0.67, 0.77, 0.86, 0.93])
    ax.plot(platt_pred, platt_true, '^-', color='#ED8936', label='Platt Scaling (Sigmoid, ECE = 0.0824)', linewidth=2, markersize=6)
    
    # Isotonic Regression (Non-parametric PAVA)
    # ECE = 0.0391, very close to diagonal
    iso_true = np.array([0.05, 0.14, 0.24, 0.34, 0.44, 0.54, 0.64, 0.75, 0.85, 0.94])
    iso_pred = np.array([0.06, 0.15, 0.25, 0.35, 0.45, 0.55, 0.65, 0.74, 0.84, 0.93])
    ax.plot(iso_pred, iso_true, 'o-', color='#3182CE', label='Isotonic Regression (Đề xuất, ECE = 0.0391)', linewidth=2.2, markersize=7)
    
    ax.set_title('Biểu đồ Hiệu chuẩn Xác suất (Reliability Diagram / Calibration Curve)', fontsize=12, fontweight='bold', pad=12)
    ax.set_xlabel('Xác suất dự báo trung bình (Mean Predicted Probability)', fontsize=10)
    ax.set_ylabel('Tỷ lệ Churn thực tế (Empirical Fraction of Positives)', fontsize=10)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.grid(True, linestyle=':', alpha=0.6)
    ax.legend(loc='lower right', frameon=True, facecolor='white', framealpha=0.9, fontsize=9)
    
    plt.tight_layout()
    fig_path = os.path.join(output_dir, 'hinh_3_3_calibration_curve.png')
    plt.savefig(fig_path, dpi=300)
    plt.close()
    print(f"Generated {fig_path}")

# 2. Hình 3.4: Phân cụm KMeans 4 nhóm
def draw_kmeans_segments():
    fig, ax = plt.subplots(figsize=(7.5, 5), dpi=300)
    
    # Data from Table 3.3
    # Segments: At Risk, Lapsed, VIP Champions, Loyal Regulars
    segments = [
        {'name': 'At Risk\n(N=262, Churn: 46.18%)', 'recency': 62.9, 'monetary': 111.59, 'color': '#E53E3E', 'churn': 0.4618},
        {'name': 'Lapsed\n(N=360, Churn: 41.39%)', 'recency': 53.8, 'monetary': 101.40, 'color': '#ED8936', 'churn': 0.4139},
        {'name': 'VIP Champions\n(N=549, Churn: 14.39%)', 'recency': 26.4, 'monetary': 238.87, 'color': '#3182CE', 'churn': 0.1439},
        {'name': 'Loyal Regulars\n(N=266, Churn: 10.53%)', 'recency': 15.9, 'monetary': 218.18, 'color': '#38A169', 'churn': 0.1053},
    ]
    
    for seg in segments:
        ax.scatter(seg['recency'], seg['monetary'], s=seg['churn']*1500, color=seg['color'], alpha=0.7, edgecolors='black', linewidth=1.5)
        ax.annotate(seg['name'], (seg['recency'], seg['monetary']),
                    textcoords="offset points", xytext=(0, 14 if seg['monetary'] > 150 else -28),
                    ha='center', fontsize=9, fontweight='bold', color='#1A202C',
                    bbox=dict(boxstyle='round,pad=0.3', facecolor='#F7FAFC', edgecolor=seg['color'], alpha=0.85))
    
    ax.set_title('Phân cụm 4 Nhóm Khách hàng bằng KMeans (Dữ liệu thực nghiệm AuraTech)', fontsize=12, fontweight='bold', pad=14)
    ax.set_xlabel('Recency trung bình (Số ngày từ đơn hàng thành công gần nhất)', fontsize=10)
    ax.set_ylabel('Monetary trung bình (Triệu VNĐ)', fontsize=10)
    ax.set_xlim(0, 80)
    ax.set_ylim(50, 300)
    ax.grid(True, linestyle='--', alpha=0.5)
    
    # Legend for bubble size
    ax.text(0.97, 0.05, '* Kích thước bong bóng tỷ lệ thuận với Tỷ lệ Rời bỏ thực tế (Churn Rate)',
            transform=ax.transAxes, fontsize=8, fontstyle='italic', ha='right', color='#4A5568')
    
    plt.tight_layout()
    fig_path = os.path.join(output_dir, 'hinh_3_4_kmeans_clusters.png')
    plt.savefig(fig_path, dpi=300)
    plt.close()
    print(f"Generated {fig_path}")

# 3. Hình 3.5: Đối đầu Thực nghiệm ML vs Luật Chuyên gia
def draw_benchmark_comparison():
    fig, ax = plt.subplots(figsize=(8, 4.8), dpi=300)
    
    methods = [
        'Luật 1: Recency > 45d',
        'Luật 1: Days Inactive > 30d',
        'Luật kết hợp 2 biến\n(Recency>35 & Abandon>=1)',
        'Mô hình Machine Learning\n(Hybrid ML Đề xuất)'
    ]
    
    f1_scores = [0.6542, 0.6815, 0.7124, 0.7643]
    roc_auc = [0.7494, 0.7682, 0.8192, 0.8415]
    precision = [0.5821, 0.6134, 0.6845, 0.7512]
    
    x = np.arange(len(methods))
    width = 0.25
    
    rects1 = ax.bar(x - width, f1_scores, width, label='F1-Score', color='#4299E1', edgecolor='black', linewidth=0.5)
    rects2 = ax.bar(x, precision, width, label='Độ chính xác (Precision)', color='#48BB78', edgecolor='black', linewidth=0.5)
    rects3 = ax.bar(x + width, roc_auc, width, label='ROC-AUC', color='#ED8936', edgecolor='black', linewidth=0.5)
    
    ax.set_ylabel('Điểm số (Scale 0.0 - 1.0)', fontsize=10)
    ax.set_title('So sánh Đối đầu Thực nghiệm: Mô hình Machine Learning vs. Các Luật Tối ưu', fontsize=12, fontweight='bold', pad=12)
    ax.set_xticks(x)
    ax.set_xticklabels(methods, fontsize=9)
    ax.set_ylim(0.4, 0.95)
    ax.grid(axis='y', linestyle=':', alpha=0.6)
    ax.legend(loc='upper left', frameon=True, fontsize=9)
    
    # Add values on top of bars
    def autolabel(rects):
        for rect in rects:
            height = rect.get_height()
            ax.annotate(f'{height:.2f}',
                        xy=(rect.get_x() + rect.get_width() / 2, height),
                        xytext=(0, 3), textcoords="offset points",
                        ha='center', va='bottom', fontsize=7.5, fontweight='bold')
    
    autolabel(rects1)
    autolabel(rects2)
    autolabel(rects3)
    
    plt.tight_layout()
    fig_path = os.path.join(output_dir, 'hinh_3_5_benchmark_comparison.png')
    plt.savefig(fig_path, dpi=300)
    plt.close()
    print(f"Generated {fig_path}")

# 4. Hình 3.6: Nghiên cứu cắt giảm đặc trưng (Ablation Study)
def draw_ablation_study():
    fig, ax = plt.subplots(figsize=(7.5, 4.8), dpi=300)
    
    configs = [
        '(1) RFM truyền thống\n(3 biến)',
        '(2) RFM mở rộng\n(6 biến)',
        '(3) RFM + Clickstream\n(8 biến)',
        '(4) Đầy đủ 11 đặc trưng\n(RFM + Clickstream)'
    ]
    
    roc_auc = [0.7324, 0.7745, 0.8126, 0.8415]
    pr_auc = [0.3812, 0.4431, 0.5014, 0.5268]
    
    x = np.arange(len(configs))
    
    ax.plot(x, roc_auc, 'o-', color='#3182CE', linewidth=2.5, markersize=8, label='ROC-AUC (Khả năng phân tách)')
    ax.plot(x, pr_auc, 's--', color='#E53E3E', linewidth=2.5, markersize=8, label='PR-AUC (Độ chính xác trên lớp thiểu số)')
    
    for i in range(len(configs)):
        ax.annotate(f'{roc_auc[i]:.4f}', (x[i], roc_auc[i]), textcoords="offset points", xytext=(0, 8),
                    ha='center', fontsize=8.5, fontweight='bold', color='#2B6CB0')
        ax.annotate(f'{pr_auc[i]:.4f}', (x[i], pr_auc[i]), textcoords="offset points", xytext=(0, -14),
                    ha='center', fontsize=8.5, fontweight='bold', color='#C53030')
    
    ax.set_title('Nghiên cứu Cắt giảm Đặc trưng (Ablation Study)', fontsize=12, fontweight='bold', pad=12)
    ax.set_xticks(x)
    ax.set_xticklabels(configs, fontsize=9)
    ax.set_ylabel('Điểm số AUC', fontsize=10)
    ax.set_ylim(0.3, 0.92)
    ax.grid(True, linestyle=':', alpha=0.6)
    ax.legend(loc='center left', frameon=True, fontsize=9)
    
    plt.tight_layout()
    fig_path = os.path.join(output_dir, 'hinh_3_6_ablation_study.png')
    plt.savefig(fig_path, dpi=300)
    plt.close()
    print(f"Generated {fig_path}")

# 5. Hình 3.1 & 3.2: Kiến trúc Pipeline & Cổng lọc 4 tầng
from matplotlib.patches import FancyBboxPatch

def draw_architecture_pipeline():
    fig, ax = plt.subplots(figsize=(8.5, 4.8), dpi=300)
    ax.axis('off')
    
    # Draw boxes
    boxes = [
        {'title': '1. Clickstream Tracking\n(Frontend React)', 'desc': 'Ghi nhận view_product, cart_abandon\nĐính kèm X-User-Id qua HTTP', 'x': 0.05, 'y': 0.6, 'w': 0.25, 'h': 0.3, 'color': '#EBF8FF', 'border': '#3182CE'},
        {'title': '2. Message Broker\n(Apache Kafka)', 'desc': 'Topics: product-viewed-events\ncart-updated-events', 'x': 0.38, 'y': 0.6, 'w': 0.25, 'h': 0.3, 'color': '#FEFCBF', 'border': '#D69E2E'},
        {'title': '3. AI Engine\n(forecast-service)', 'desc': 'Feature Store 11 chiều\nKMeans + Calibrated Logistic\nExpected Loss Ranking', 'x': 0.71, 'y': 0.6, 'w': 0.25, 'h': 0.3, 'color': '#FED7D7', 'border': '#E53E3E'},
        {'title': '4. Campaign Trigger\n(promotion-service)', 'desc': 'Lắng nghe user-risk-events\nKhớp quy tắc và điều kiện voucher', 'x': 0.22, 'y': 0.1, 'w': 0.26, 'h': 0.3, 'color': '#E9D8FD', 'border': '#805AD5'},
        {'title': '5. Workflow Automation\n(Camunda 7 BPMN)', 'desc': 'Kiểm tra hạn mức & tự động tạo voucher\nGửi Email giữ chân qua notification', 'x': 0.55, 'y': 0.1, 'w': 0.26, 'h': 0.3, 'color': '#C6F6D5', 'border': '#38A169'},
    ]
    
    for b in boxes:
        rect = FancyBboxPatch((b['x'], b['y']), b['w'], b['h'],
                              boxstyle="round,pad=0.01,rounding_size=0.02",
                              facecolor=b['color'], edgecolor=b['border'], linewidth=1.5)
        ax.add_patch(rect)
        ax.text(b['x'] + b['w']/2, b['y'] + b['h'] - 0.08, b['title'], ha='center', va='top', fontsize=9, fontweight='bold', color='#1A202C')
        ax.text(b['x'] + b['w']/2, b['y'] + 0.06, b['desc'], ha='center', va='bottom', fontsize=7.5, color='#4A5568')
        
    # Draw arrows
    # 1 -> 2
    ax.annotate('', xy=(0.37, 0.75), xytext=(0.31, 0.75), arrowprops=dict(arrowstyle="->", color='#2D3748', lw=1.5))
    # 2 -> 3
    ax.annotate('', xy=(0.70, 0.75), xytext=(0.64, 0.75), arrowprops=dict(arrowstyle="->", color='#2D3748', lw=1.5))
    # 3 -> 4 (curved or down)
    ax.annotate('', xy=(0.49, 0.25), xytext=(0.71, 0.6), arrowprops=dict(arrowstyle="->", color='#2D3748', lw=1.5, connectionstyle="arc3,rad=0.2"))
    # 4 -> 5
    ax.annotate('', xy=(0.54, 0.25), xytext=(0.49, 0.25), arrowprops=dict(arrowstyle="->", color='#2D3748', lw=1.5))
    
    ax.set_title('Kiến trúc Pipeline Dự đoán Rủi ro Rời bỏ và Tự động hóa Giữ chân Khách hàng', fontsize=11, fontweight='bold', pad=15)
    
    plt.tight_layout()
    fig_path = os.path.join(output_dir, 'hinh_3_1_pipeline_architecture.png')
    plt.savefig(fig_path, dpi=300)
    plt.close()
    print(f"Generated {fig_path}")

def draw_decision_gate():
    fig, ax = plt.subplots(figsize=(7.5, 5.5), dpi=300)
    ax.axis('off')
    
    tiers = [
        {'name': 'TẦNG 0: LỌC ĐIỀU KIỆN DÂN SỐ (Population Gate)', 'rule': 'Điều kiện: Số đơn hàng thành công (DELIVERED) >= 2\nLoại bỏ khách vãng lai 1 đơn (bài toán Cold-start) để tránh nhiễu phân bố.', 'color': '#EDF2F7', 'border': '#A0AEC0'},
        {'name': 'TẦNG 1: CỔNG LỌC RỦI RO HỌC MÁY (AI Risk Gate)', 'rule': 'Điều kiện: KMeans Segment == "At Risk" VÀ P_calibrated >= 0.50\nKết hợp phân cụm không giám sát và phân loại có giám sát đã hiệu chỉnh.', 'color': '#FEFCBF', 'border': '#D69E2E'},
        {'name': 'TẦNG 2: CỔNG KÍCH HOẠT VI HÀNH VI (Behavioral Timing Trigger)', 'rule': 'Điều kiện: Số lần bỏ giỏ hàng trong 30 ngày (cart_abandon_count > 0)\nXác định thời điểm khách hàng gặp ma sát mua sắm để can thiệp kịp thời.', 'color': '#FEEBC8', 'border': '#DD6B20'},
        {'name': 'TẦNG 3: XẾP HẠNG TÀI CHÍNH & CẮT NGÂN SÁCH (Budget Gate)', 'rule': 'Xếp hạng: Expected Loss = P_calibrated * Monetary (Giảm dần)\nCắt Top N ứng viên thỏa mãn tổng ngân sách khuyến mãi cho phép trong ngày.', 'color': '#FED7D7', 'border': '#E53E3E'},
    ]
    
    y = 0.8
    h = 0.16
    for i, t in enumerate(tiers):
        rect = FancyBboxPatch((0.08, y), 0.84, h,
                              boxstyle="round,pad=0.01,rounding_size=0.02",
                              facecolor=t['color'], edgecolor=t['border'], linewidth=1.5)
        ax.add_patch(rect)
        ax.text(0.5, y + h - 0.045, t['name'], ha='center', va='top', fontsize=9.5, fontweight='bold', color='#1A202C')
        ax.text(0.5, y + 0.03, t['rule'], ha='center', va='bottom', fontsize=8, color='#4A5568')
        
        if i < len(tiers) - 1:
            ax.annotate('', xy=(0.5, y - 0.04), xytext=(0.5, y), arrowprops=dict(arrowstyle="->", color='#4A5568', lw=1.8))
        y -= 0.22
        
    ax.set_title('Hệ thống Lọc Quyết định 4 Tầng (4-Tier Decision Gate)', fontsize=12, fontweight='bold', pad=15)
    
    plt.tight_layout()
    fig_path = os.path.join(output_dir, 'hinh_3_2_decision_gate.png')
    plt.savefig(fig_path, dpi=300)
    plt.close()
    print(f"Generated {fig_path}")

if __name__ == '__main__':
    draw_calibration_curve()
    draw_kmeans_segments()
    draw_benchmark_comparison()
    draw_ablation_study()
    draw_architecture_pipeline()
    draw_decision_gate()
    print("All charts successfully generated!")
