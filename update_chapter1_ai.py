import copy
import os
import sys
import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt


def main():
    doc_path = "docs/bao-cao/baocao/AURATECH.docx"
    img_recs = "docs/bao-cao/chuong-1-tong-quan/images/hinh_1_4_recommendation_architecture.png"
    img_churn = "docs/bao-cao/chuong-1-tong-quan/images/hinh_1_5_churn_risk_architecture.png"

    for p in (doc_path, img_recs, img_churn):
        if not os.path.exists(p):
            print(f"Error: {p} not found!")
            sys.exit(1)

    doc = docx.Document(doc_path)

    def find_p(prefix, start=0, end=400):
        for i in range(start, min(end, len(doc.paragraphs))):
            if doc.paragraphs[i].text.strip().startswith(prefix):
                return i, doc.paragraphs[i]
        return None, None

    def set_ppr_from(target_p, ref_p):
        if target_p._element.pPr is not None:
            target_p._element.remove(target_p._element.pPr)
        if ref_p._element.pPr is not None:
            target_p._element.insert(0, copy.deepcopy(ref_p._element.pPr))

    def insert_p_before(
        before_el,
        ref_ppr_source,
        bold_prefix="",
        text="",
        italic_prefix=False,
        bold_all=False,
        font_size=12,
        font_name=None,
        align=None,
    ):
        p = doc.add_paragraph()
        set_ppr_from(p, ref_ppr_source)
        if align is not None:
            p.alignment = align
        if bold_prefix:
            r1 = p.add_run(bold_prefix)
            r1.font.size = Pt(font_size)
            if font_name:
                r1.font.name = font_name
            if italic_prefix:
                r1.italic = True
            else:
                r1.bold = True
        if text:
            r2 = p.add_run(text)
            r2.font.size = Pt(font_size)
            if font_name:
                r2.font.name = font_name
            if bold_all:
                r2.bold = True
        before_el.addprevious(p._element)
        return p

    def insert_image_before(before_el, ref_img_p, img_path, caption_text, ref_caption_p):
        p_img = doc.add_paragraph()
        set_ppr_from(p_img, ref_img_p)
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r_img = p_img.add_run()
        r_img.add_picture(img_path, width=Inches(6.2))
        before_el.addprevious(p_img._element)

        insert_p_before(
            before_el,
            ref_caption_p,
            bold_prefix=caption_text,
            font_size=12,
            align=WD_ALIGN_PARAGRAPH.CENTER,
        )

    def remove_range_between(start_p, end_p, inclusive_start=False):
        els = [p._element for p in doc.paragraphs]
        idx_s = els.index(start_p._element)
        idx_e = els.index(end_p._element)
        begin = idx_s if inclusive_start else idx_s + 1
        targets = [doc.paragraphs[k] for k in range(begin, idx_e)]
        for t in targets:
            t._element.getparent().remove(t._element)

    # =========================================================================
    # 1. Streamline AI objectives in 1.2.2 (keep high-level goals only)
    # =========================================================================
    _, p_122_aura_start = find_p("Phát triển Trợ lý ảo AI Aura", 155, 190)
    if p_122_aura_start is None:
        _, p_122_aura_start = find_p("Tích hợp hệ sinh thái Trí tuệ nhân tạo gồm 03 phân hệ", 155, 190)
    _, p_122_ui_start = find_p("Xây dựng giao diện ứng dụng Web", 160, 200)
    _, p_122_main_bul = find_p("Xây dựng hệ sinh thái Microservices", 155, 180)
    _, p_122_sub_bul = find_p("Triển khai kiến trúc Event-Driven", 155, 180)
    if p_122_aura_start is None or p_122_ui_start is None or p_122_sub_bul is None:
        print("ERROR: missing 1.2.2 anchors")
        sys.exit(1)

    # Replace the verbose 18 AI paragraphs in 1.2.2 with 1 concise header + 3 clear bullets
    ui_el = p_122_ui_start._element
    remove_range_between(p_122_aura_start, p_122_ui_start, inclusive_start=True)

    insert_p_before(
        ui_el,
        p_122_main_bul,
        text="Tích hợp hệ sinh thái Trí tuệ nhân tạo gồm 03 phân hệ chuyên biệt:",
    )
    insert_p_before(
        ui_el,
        p_122_sub_bul,
        bold_prefix="Trợ lý ảo AI Aura (Chatbot): ",
        text="Kết hợp mô hình ngôn ngữ lớn (LLM) với kỹ thuật RAG đa nguồn, kiểm soát độ tin cậy tri thức chống ảo giác và định tuyến an toàn cho truy vấn giao dịch.",
    )
    insert_p_before(
        ui_el,
        p_122_sub_bul,
        bold_prefix="Gợi ý sản phẩm cá nhân hóa (Recommendation): ",
        text="Đề xuất sản phẩm theo chuỗi hành vi thời gian thực bằng mô hình tuần tự SASRec kết hợp cơ chế dự phòng đa tầng, cân bằng ngữ cảnh và gợi ý mua kèm giỏ hàng.",
    )
    insert_p_before(
        ui_el,
        p_122_sub_bul,
        bold_prefix="Dự báo nguy cơ rời bỏ khách hàng (Churn Risk): ",
        text="Nhận diện khách hàng có nguy cơ rời bỏ từ lịch sử giao dịch và vi hành vi, ưu tiên theo giá trị kinh tế kỳ vọng để kích hoạt tự động chiến dịch giữ chân.",
    )

    # =========================================================================
    # 2. Keep 1.2.3.3 AI bullets concise and free of internal code names
    # =========================================================================
    _, p_scope_rec = find_p("Phân hệ Gợi ý sản phẩm cá nhân hóa", 170, 235)
    _, p_scope_churn = find_p("Phân hệ Dự báo nguy cơ rời bỏ khách hàng", 170, 235)
    if p_scope_rec is not None and len(p_scope_rec.runs) >= 2:
        p_scope_rec.runs[1].text = (
            " Ghi nhận chuỗi vi hành vi thời gian thực qua Kafka/Redis, đề xuất sản phẩm theo mô hình SASRec kết hợp chiến lược dự phòng 3 tầng, tối ưu ngữ cảnh và gợi ý mua kèm giỏ hàng."
        )
    if p_scope_churn is not None and len(p_scope_churn.runs) >= 2:
        p_scope_churn.runs[1].text = (
            " Hợp nhất dữ liệu giao dịch và vi hành vi clickstream để phân nhóm rủi ro, ước lượng xác suất rời bỏ và kích hoạt tự động quy trình phát voucher giữ chân qua Camunda BPMN."
        )

    # =========================================================================
    # 3. Streamline 1.4 (AI Overview & Theory) into introductory style + 3 figures
    # =========================================================================
    _, p_14 = find_p("1.4. Cơ sở lý thuyết về Trí tuệ nhân tạo", 230, 350)
    _, p_141 = find_p("1.4.1. Phân hệ Trợ lý ảo", 230, 350)
    _, p_142 = find_p("1.4.2. Phân hệ Gợi ý", 230, 350)
    _, p_143 = find_p("1.4.3. Phân hệ Phân tích", 230, 350)
    _, p_15 = find_p("1.5. Phương pháp tiếp cận", 230, 350)

    _, p_body_tpl = find_p("Nhằm nâng cao trải nghiệm mua sắm", 230, 350)
    _, p_bullet_intro = find_p("Phân hệ Trợ lý ảo tư vấn thông minh", 230, 350)
    _, p_bullet_sub = find_p("Tra cứu văn bản chính sách", 230, 350)
    if p_bullet_sub is None:
        _, p_bullet_sub = find_p("Mô hình ngôn ngữ lớn (LLM)", 230, 350)

    p_img_13 = None
    for idx in range(230, 310):
        if "blip" in doc.paragraphs[idx]._element.xml:
            p_img_13 = doc.paragraphs[idx]
            break
    _, p_cap_13 = find_p("Hình 1.3:", 230, 350)

    for name, obj in [
        ("1.4", p_14),
        ("1.4.1", p_141),
        ("1.4.2", p_142),
        ("1.4.3", p_143),
        ("1.5", p_15),
        ("body_tpl", p_body_tpl),
        ("bullet_intro", p_bullet_intro),
        ("bullet_sub", p_bullet_sub),
        ("img_13", p_img_13),
        ("cap_13", p_cap_13),
    ]:
        if obj is None:
            print(f"ERROR: missing 1.4 anchor {name}")
            sys.exit(1)

    # Clean up 1.4 intro lines slightly
    _, p_intro_rec = find_p("Phân hệ Gợi ý sản phẩm cá nhân hóa", 245, 285)
    _, p_intro_churn = find_p("Phân hệ Dự báo nguy cơ rời bỏ", 245, 285)
    if p_intro_rec is not None and len(p_intro_rec.runs) >= 2:
        p_intro_rec.runs[1].text = " Đề xuất sản phẩm theo chuỗi hành vi thời gian thực kết hợp dự phòng đa tầng và gợi ý mua kèm giỏ hàng."
    if p_intro_churn is not None and len(p_intro_churn.runs) >= 2:
        p_intro_churn.runs[1].text = " Phân tích hành vi và lịch sử giao dịch nhằm phát hiện sớm khách hàng có nguy cơ rời bỏ để tự động giữ chân."

    # --- Rebuild 1.4.1 concisely while preserving Hình 1.3 ---
    # Remove text after p_141 except keep p_img_13 + p_cap_13 in place by deleting above & below them
    remove_range_between(p_141, p_img_13)
    remove_range_between(p_cap_13, p_142)

    img13_el = p_img_13._element
    insert_p_before(
        img13_el,
        p_body_tpl,
        text=(
            "Phân hệ Trợ lý ảo AI Aura đóng vai trò kênh tư vấn tự động 24/7, giúp khách hàng hỏi đáp chính sách bán hàng, tìm hiểu thông số sản phẩm và "
            "tra cứu thông tin đơn hàng bằng ngôn ngữ tự nhiên. Để bảo đảm độ chính xác trong bối cảnh thương mại điện tử, hệ thống sử dụng kiến trúc "
            "tăng cường truy xuất đa nguồn như minh họa ở Hình 1.3:"
        ),
    )

    el_142 = p_142._element
    insert_p_before(
        el_142,
        p_bullet_sub,
        bold_prefix="Mô hình ngôn ngữ lớn (LLM) và Hiểu ngôn ngữ tự nhiên (NLU): ",
        text=(
            "Ứng dụng mô hình ngôn ngữ lớn (DeepSeek) kết hợp phân loại ý định – cảm xúc – thực thể trong một lượt suy luận có cấu trúc [17], [18], "
            "rút ngắn thời gian phản hồi hội thoại tiếng Việt."
        ),
    )
    insert_p_before(
        el_142,
        p_bullet_sub,
        bold_prefix="Tăng cường tri thức đa nguồn (Dual-Pipeline RAG): ",
        text=(
            "Kết hợp truy xuất ngữ nghĩa văn bản chính sách từ cơ sở dữ liệu vector FAISS [12], [15], [16] với truy vấn trực tiếp thông số, "
            "giá bán từ dịch vụ sản phẩm theo thời gian thực."
        ),
    )
    insert_p_before(
        el_142,
        p_bullet_sub,
        bold_prefix="Kiểm soát ảo giác và Định tuyến an toàn: ",
        text=(
            "Áp dụng cổng kiểm tra độ tương đồng ngữ nghĩa để từ chối sinh câu trả lời khi thiếu căn cứ, đồng thời định tuyến các yêu cầu tra cứu "
            "đơn hàng, voucher hoặc điểm thưởng thẳng qua API nghiệp vụ thay vì đi qua LLM nhằm bảo mật dữ liệu."
        ),
    )

    # --- Rebuild 1.4.2 concisely with Hình 1.4 ---
    remove_range_between(p_142, p_143)
    el_143 = p_143._element
    insert_p_before(
        el_143,
        p_body_tpl,
        text=(
            "Phân hệ gợi ý sản phẩm cá nhân hóa giúp rút ngắn hành trình khám phá sản phẩm và nâng cao tỷ lệ chuyển đổi mua sắm dựa trên chuỗi tương tác gần nhất "
            "của từng người dùng. Kiến trúc tổng quan của phân hệ được trình bày ở Hình 1.4, gồm các thành phần lý thuyết cốt lõi:"
        ),
    )
    insert_image_before(
        el_143,
        p_img_13,
        img_recs,
        "Hình 1.4: Sơ đồ Kiến trúc Tổng quan Phân hệ Gợi ý Sản phẩm Cá nhân hóa",
        p_cap_13,
    )
    insert_p_before(
        el_143,
        p_bullet_sub,
        bold_prefix="Khai thác vi hành vi thời gian thực: ",
        text=(
            "Thu nhận sự kiện xem sản phẩm và thao tác giỏ hàng qua Apache Kafka về bộ nhớ đệm Redis theo tài khoản hoặc phiên duyệt web ẩn danh, "
            "tách bạch rõ nhu cầu khám phá sản phẩm mới, xem lại và xu hướng phổ biến."
        ),
    )
    insert_p_before(
        el_143,
        p_bullet_sub,
        bold_prefix="Mô hình tuần tự SASRec và Phục vụ đa tầng: ",
        text=(
            "Ứng dụng mạng Transformer tự chú ý nhân quả (Self-Attentive Sequential Recommendation) để nắm bắt sự chuyển dịch ý định mua sắm theo chuỗi [14], [33], [35], "
            "kết hợp cơ chế dự phòng theo độ gần đây và độ phổ biến để xử lý trọn vẹn người dùng mới (Cold-Start)."
        ),
    )
    insert_p_before(
        el_143,
        p_bullet_sub,
        bold_prefix="Hậu xử lý ngữ cảnh và Gợi ý mua kèm (Cross-sell): ",
        text=(
            "Tái xếp hạng kết quả nhằm giữ sự phù hợp về phân khúc giá, đa dạng hóa danh mục hiển thị, đồng thời kết hợp dữ liệu đồng mua và luật phụ kiện "
            "để đề xuất sản phẩm mua kèm hợp lý ngay tại giỏ hàng [1]."
        ),
    )

    # --- Rebuild 1.4.3 concisely with Hình 1.5 ---
    remove_range_between(p_143, p_15)
    el_15 = p_15._element
    insert_p_before(
        el_15,
        p_body_tpl,
        text=(
            "Phân hệ dự báo nguy cơ rời bỏ khách hàng hướng tới bài toán giữ chân chủ động, chuyển từ phát ưu đãi đại trà sang tiếp cận đúng đối tượng có rủi ro cao "
            "và mang lại giá trị kinh tế rõ rệt. Sơ đồ kiến trúc tổng quan ở Hình 1.5 khái quát chuỗi xử lý khép kín từ thu thập dữ liệu đến tự động hóa hành động:"
        ),
    )
    insert_image_before(
        el_15,
        p_img_13,
        img_churn,
        "Hình 1.5: Sơ đồ Kiến trúc Tổng quan Phân hệ Dự báo Nguy cơ Rời bỏ Khách hàng",
        p_cap_13,
    )
    insert_p_before(
        el_15,
        p_bullet_sub,
        bold_prefix="Không gian đặc trưng hợp nhất RFM và Hành vi: ",
        text=(
            "Kết hợp dữ liệu lịch sử đơn hàng (độ gần đây, tần suất, giá trị chi tiêu, hủy đơn, phụ thuộc ưu đãi) với vi hành vi clickstream gần đây "
            "được đồng bộ qua Apache Kafka [1], [24], giúp nhận diện cả dấu hiệu sụt giảm tương tác trước khi khách hàng ngừng mua hẳn."
        ),
    )
    insert_p_before(
        el_15,
        p_bullet_sub,
        bold_prefix="Phân cụm khách hàng kết hợp Dự báo hiệu chỉnh xác suất: ",
        text=(
            "Phân khúc tập khách hàng bằng thuật toán K-Means [38] để định danh nhóm rủi ro cao theo tỷ lệ rời bỏ thực đo, kết hợp mô hình Logistic Regression "
            "hiệu chỉnh xác suất (Probability Calibration) [36], [37] với quy trình tách biệt pha huấn luyện định kỳ và pha suy luận ổn định."
        ),
    )
    insert_p_before(
        el_15,
        p_bullet_sub,
        bold_prefix="Ưu tiên theo Tổn thất kỳ vọng và Tự động hóa giữ chân: ",
        text=(
            "Kết hợp điều kiện bỏ giỏ hàng gần đây và xếp hạng theo Tổn thất kỳ vọng (Expected Loss = Xác suất rời bỏ × Giá trị chi tiêu) trong giới hạn ngân sách, "
            "từ đó phát sự kiện sang Camunda BPMN để tự động phát hành voucher chăm sóc khách hàng kịp thời."
        ),
    )

    print(f"Saving streamlined Chapter 1 to {doc_path}...")
    doc.save(doc_path)
    print("STREAMLINE COMPLETED!")


if __name__ == "__main__":
    main()
