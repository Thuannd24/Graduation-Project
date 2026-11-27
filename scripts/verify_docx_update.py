import docx

doc = docx.Document('docs/bao-cao/baocao/AURATECH.docx')
print('Total paragraphs in updated doc:', len(doc.paragraphs))

# Verify Use Case diagram around paragraph 346
print('\n--- Paragraphs around 344-350 ---')
for i in range(344, 351):
    p = doc.paragraphs[i]
    has_img = len(p._element.xpath('.//a:blip')) > 0
    print(f'{i} [{p.style.name}]: text="{p.text[:60]}" has_image={has_img}')

# Verify static design
print('\n--- Checking static design ---')
for i, p in enumerate(doc.paragraphs):
    if 'Thiết kế tĩnh modul Đặt hàng' in p.text:
        for j in range(i, i+15):
            print(f'{j}: {doc.paragraphs[j].text[:80]}')
        break

# Verify dynamic design
print('\n--- Checking dynamic design ---')
for i, p in enumerate(doc.paragraphs):
    if 'Thiết kế động modul Đặt hàng' in p.text:
        for j in range(i, min(i+60, len(doc.paragraphs))):
            pj = doc.paragraphs[j]
            has_img = len(pj._element.xpath('.//a:blip')) > 0
            img_tag = ' [HAS IMAGE]' if has_img else ''
            print(f'{j}{img_tag}: {pj.text[:80]}')
            if 'Thiết kế động modul Thiết lập' in pj.text:
                break
        break
