import os
import re
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

def set_cell_background(cell, hex_color):
    shading_elm = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading_elm)

def set_cell_margins(cell, top=100, bottom=100, left=150, right=150):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement('w:tcMar')
    for m, val in [('top', top), ('bottom', bottom), ('left', left), ('right', right)]:
        node = OxmlElement(f'w:{m}')
        node.set(qn('w:w'), str(val))
        node.set(qn('w:type'), 'dxa')
        tcMar.append(node)
    tcPr.append(tcMar)

def set_table_borders(table):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>\n'
        f'  <w:top w:val="single" w:sz="6" w:space="0" w:color="000000"/>\n'
        f'  <w:left w:val="none"/>\n'
        f'  <w:bottom w:val="single" w:sz="6" w:space="0" w:color="000000"/>\n'
        f'  <w:right w:val="none"/>\n'
        f'  <w:insideH w:val="single" w:sz="4" w:space="0" w:color="CCCCCC"/>\n'
        f'  <w:insideV w:val="none"/>\n'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)

def format_run(run, font_name="Times New Roman", size_pt=13, bold=False, italic=False, color_rgb=(0,0,0)):
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    run.font.color.rgb = RGBColor(*color_rgb)

def add_formatted_text(paragraph, text, font_name="Times New Roman", size_pt=13, default_bold=False, default_italic=False):
    # Regex to split markdown bold **text**, italic *text*, inline code `code`
    tokens = re.split(r'(\*\*.*?\*\*|\*.*?\*|`.*?`)', text)
    for token in tokens:
        if not token:
            continue
        if token.startswith('**') and token.endswith('**') and len(token) >= 4:
            run = paragraph.add_run(token[2:-2])
            format_run(run, font_name, size_pt, bold=True, italic=default_italic)
        elif token.startswith('*') and token.endswith('*') and len(token) >= 2:
            run = paragraph.add_run(token[1:-1])
            format_run(run, font_name, size_pt, bold=default_bold, italic=True)
        elif token.startswith('`') and token.endswith('`') and len(token) >= 2:
            run = paragraph.add_run(token[1:-1])
            format_run(run, "Consolas", size_pt - 1.5, bold=False, italic=False, color_rgb=(30, 41, 59))
        else:
            run = paragraph.add_run(token)
            format_run(run, font_name, size_pt, bold=default_bold, italic=default_italic)

def parse_markdown_to_docx(md_path, target_doc, insert_before_p):
    with open(md_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    temp_doc = docx.Document()
    
    i = 0
    in_code_block = False
    code_lines = []
    
    while i < len(lines):
        line = lines[i].rstrip('\r\n')
        
        # Code block
        if line.startswith('```'):
            if in_code_block:
                code_text = '\n'.join(code_lines)
                p = temp_doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                p.paragraph_format.space_after = Pt(6)
                p.paragraph_format.left_indent = Inches(0.2)
                run = p.add_run(code_text)
                format_run(run, "Consolas", 9.0, color_rgb=(30, 41, 59))
                code_lines = []
                in_code_block = False
            else:
                in_code_block = True
                code_lines = []
            i += 1
            continue

        if in_code_block:
            code_lines.append(line)
            i += 1
            continue

        # Skip horizontal rules
        if line.strip() in ['---', '***', '___']:
            i += 1
            continue

        # Headings
        if line.startswith('# '):
            p = temp_doc.add_paragraph(style='Heading 1')
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(14)
            p.paragraph_format.space_after = Pt(8)
            run = p.add_run(line[2:].strip())
            format_run(run, "Times New Roman", 16, bold=True, color_rgb=(0, 0, 0))
            i += 1
            continue
        elif line.startswith('## '):
            p = temp_doc.add_paragraph(style='Heading 2')
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(12)
            p.paragraph_format.space_after = Pt(6)
            run = p.add_run(line[3:].strip())
            format_run(run, "Times New Roman", 14, bold=True, color_rgb=(0, 0, 0))
            i += 1
            continue
        elif line.startswith('### '):
            p = temp_doc.add_paragraph(style='Heading 3')
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(8)
            p.paragraph_format.space_after = Pt(4)
            run = p.add_run(line[4:].strip())
            format_run(run, "Times New Roman", 13, bold=True, color_rgb=(0, 0, 0))
            i += 1
            continue
        elif line.startswith('#### '):
            p = temp_doc.add_paragraph(style='Heading 4')
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(6)
            p.paragraph_format.space_after = Pt(4)
            run = p.add_run(line[5:].strip())
            format_run(run, "Times New Roman", 13, bold=True, italic=True, color_rgb=(0, 0, 0))
            i += 1
            continue

        # Images: ![caption](path)
        img_match = re.match(r'!\[(.*?)\]\((.*?)\)', line.strip())
        if img_match:
            caption = img_match.group(1)
            raw_path = img_match.group(2)
            img_path = raw_path.replace('file:///', '').replace('file://', '')
            if not os.path.isabs(img_path):
                img_path = os.path.abspath(img_path)
            
            if os.path.isfile(img_path):
                try:
                    p_img = temp_doc.add_paragraph()
                    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    p_img.paragraph_format.space_before = Pt(6)
                    p_img.paragraph_format.space_after = Pt(4)
                    run_img = p_img.add_run()
                    run_img.add_picture(img_path, width=Inches(5.8))
                except Exception as e:
                    print(f"Error adding picture {img_path}: {e}")
            else:
                print(f"Image not found: {img_path}")
            i += 1
            continue

        # Image Caption: *Hình 2.x: ...*
        if line.strip().startswith('*Hình 2.') and line.strip().endswith('*'):
            p_cap = temp_doc.add_paragraph()
            p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_cap.paragraph_format.space_before = Pt(2)
            p_cap.paragraph_format.space_after = Pt(10)
            run_cap = p_cap.add_run(line.strip()[1:-1])
            format_run(run_cap, "Times New Roman", 11, italic=True, bold=True, color_rgb=(50, 50, 50))
            i += 1
            continue

        # Tables: line starts with |
        if line.strip().startswith('|') and '|' in line.strip()[1:]:
            table_lines = []
            while i < len(lines) and lines[i].strip().startswith('|'):
                table_lines.append(lines[i].strip())
                i += 1
            
            if len(table_lines) >= 2:
                parsed_rows = []
                for tline in table_lines:
                    if re.match(r'^\|[\s\-:]+(\|[\s\-:]+)+\|$', tline):
                        continue
                    cells = [c.strip() for c in tline.split('|')[1:-1]]
                    parsed_rows.append(cells)
                
                if parsed_rows:
                    num_cols = max(len(r) for r in parsed_rows)
                    norm_rows = []
                    for r in parsed_rows:
                        if len(r) < num_cols:
                            r.extend([''] * (num_cols - len(r)))
                        norm_rows.append(r)
                    
                    table = temp_doc.add_table(rows=len(norm_rows), cols=num_cols)
                    table.alignment = WD_TABLE_ALIGNMENT.CENTER
                    set_table_borders(table)

                    for row_idx, rdata in enumerate(norm_rows):
                        row = table.rows[row_idx]
                        is_header = (row_idx == 0)
                        for col_idx, cell_text in enumerate(rdata):
                            cell = row.cells[col_idx]
                            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                            set_cell_margins(cell, top=100, bottom=100, left=120, right=120)
                            if is_header:
                                set_cell_background(cell, "F1F5F9")
                            
                            p_cell = cell.paragraphs[0]
                            p_cell.paragraph_format.space_after = Pt(2)
                            p_cell.paragraph_format.line_spacing = 1.15
                            p_cell.alignment = WD_ALIGN_PARAGRAPH.CENTER if (is_header or col_idx == 0) else WD_ALIGN_PARAGRAPH.LEFT
                            
                            cleaned_text = cell_text.replace('<br>', '\n').replace('<br/>', '\n')
                            add_formatted_text(p_cell, cleaned_text, font_name="Times New Roman", size_pt=10.5, default_bold=is_header)

                    p_spacer = temp_doc.add_paragraph()
                    p_spacer.paragraph_format.space_after = Pt(6)
            continue

        # Bullet lists (* or -)
        if re.match(r'^\s*[\*\-]\s+(.*)', line):
            m = re.match(r'^\s*[\*\-]\s+(.*)', line)
            content = m.group(1)
            p = temp_doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.line_spacing = 1.25
            p.paragraph_format.left_indent = Inches(0.25)
            run_b = p.add_run("• ")
            format_run(run_b, "Times New Roman", 13, bold=True)
            add_formatted_text(p, content, font_name="Times New Roman", size_pt=13)
            i += 1
            continue

        # Numbered lists (1. 2.)
        if re.match(r'^\s*(\d+)\.\s+(.*)', line):
            m = re.match(r'^\s*(\d+)\.\s+(.*)', line)
            num = m.group(1)
            content = m.group(2)
            p = temp_doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.line_spacing = 1.25
            p.paragraph_format.left_indent = Inches(0.25)
            run_num = p.add_run(f"{num}. ")
            format_run(run_num, "Times New Roman", 13, bold=True)
            add_formatted_text(p, content, font_name="Times New Roman", size_pt=13)
            i += 1
            continue

        # Normal text paragraph
        if line.strip():
            p = temp_doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.space_after = Pt(6)
            p.paragraph_format.line_spacing = 1.3
            add_formatted_text(p, line.strip(), font_name="Times New Roman", size_pt=13)

        i += 1

    print(f"Generated {len(temp_doc.paragraphs)} paragraphs and {len(temp_doc.tables)} tables.")
    
    # Insert all elements before insert_before_p
    target_body = target_doc._element.body
    ref_element = insert_before_p._element
    
    new_elements = list(temp_doc._element.body)
    print(f"Transferring {len(new_elements)} oxml elements into target document...")
    for elem in new_elements:
        if elem.tag.endswith('sectPr'):
            continue
        ref_element.addprevious(elem)

def main():
    docx_path = 'docs/bao-cao/baocao/AURATECH.docx'
    md_path = 'docs/bao-cao/chuong-2-dat-hang-thanh-toan/CHUONG_2_HOAN_CHINH.md'

    print(f"Loading {docx_path}...")
    doc = docx.Document(docx_path)
    body = doc._element.body
    elements = list(body)

    p260_idx = None
    p629_idx = None

    for i, el in enumerate(elements):
        text = ''.join([t.text for t in el.iter() if t.text]).strip()
        if 'CHƯƠNG 2: PHÂN TÍCH VÀ THIẾT KẾ HỆ THỐNG' in text and p260_idx is None:
            p260_idx = i
        elif p260_idx is not None and 'CHƯƠNG 3' in text.upper() and p629_idx is None:
            p629_idx = i

    print(f"Found Ch2 from element {p260_idx} to {p629_idx}")
    
    # Element at p629 is the pivot before which we will insert
    pivot_element = elements[p629_idx]
    
    # Remove existing elements from p260_idx up to p629_idx
    to_remove = elements[p260_idx:p629_idx]
    print(f"Removing {len(to_remove)} outdated elements from Chapter 2...")
    for el in to_remove:
        body.remove(el)

    # Convert the pivot element to paragraph wrapper or find the corresponding paragraph
    # Actually, pivot_element.addprevious() works directly on oxml elements!
    class PivotWrapper:
        def __init__(self, el):
            self._element = el

    print("Parsing CHUONG_2_HOAN_CHINH.md and inserting styled elements...")
    parse_markdown_to_docx(md_path, doc, PivotWrapper(pivot_element))

    print(f"Saving updated {docx_path}...")
    doc.save(docx_path)
    print("SUCCESS: Chapter 2 has been completely updated in AURATECH.docx!")

if __name__ == '__main__':
    main()
