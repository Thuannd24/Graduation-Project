"""Vẽ khung ngang cho swimlane PlantUML: viền trên, đường dưới tiêu đề làn, viền đáy.

PlantUML chỉ vẽ vạch dọc giữa các làn. Script tìm các vạch dọc đó, chèn thêm một khoảng trống
dưới tiêu đề làn, rồi kẻ 3 đường ngang cùng độ dày với vạch dọc.
Dùng: python swimlane_frame.py <vào.png> <ra.png> [khoảng_chèn_px]
"""
import sys
from PIL import Image, ImageDraw

src, dst = sys.argv[1], sys.argv[2]
gap = int(sys.argv[3]) if len(sys.argv) > 3 else 24
im = Image.open(src).convert('RGB')
W, H = im.size
px = im.load()


def dark(x, y):
    r, g, b = px[x, y]
    return r < 90 and g < 90 and b < 90


# 1. Vạch dọc = cột có điểm tối chạy dài >= 70% chiều cao ảnh
cols = [x for x in range(W) if sum(dark(x, y) for y in range(0, H, 2)) * 2 > 0.7 * H]
lines = []
for x in cols:
    if lines and x == lines[-1][1] + 1:
        lines[-1][1] = x
    else:
        lines.append([x, x])
if len(lines) < 2:
    raise SystemExit('Không tìm thấy vạch dọc swimlane')
thick = max(b - a + 1 for a, b in lines)
xl, xr = lines[0][0], lines[-1][1]
probe = lines[0][0]
y0 = next(y for y in range(H) if dark(probe, y))
y1 = max(y for y in range(H) if dark(probe, y))
on_line = set(x for a, b in lines for x in range(a, b + 1))


def row_has_ink(y):
    return any(dark(x, y) for x in range(xl, xr + 1) if x not in on_line)


# 2. Tiêu đề làn = khối hàng có mực đầu tiên dưới y0; điểm cắt = hàng trắng ngay sau nó
y = y0
while not row_has_ink(y):
    y += 1
while row_has_ink(y):
    y += 1
y_cut = y + 1

# 3. Chèn khoảng trống (chép lại hàng y_cut chỉ có vạch dọc để vạch dọc liền mạch)
out = Image.new('RGB', (W, H + gap), 'white')
out.paste(im.crop((0, 0, W, y_cut)), (0, 0))
row = im.crop((0, y_cut, W, y_cut + 1))
for i in range(gap):
    out.paste(row, (0, y_cut + i))
out.paste(im.crop((0, y_cut, W, H)), (0, y_cut + gap))

# 4. Đệm đáy: chèn thêm hàng trắng (chỉ có vạch dọc) giữa phần tử cuối và viền đáy
y1o = y1 + gap
im2, px = out, out.load()
y_last = max(y for y in range(y_cut + gap, y1o) if any(
    px[x, y][0] < 90 and px[x, y][1] < 90 and px[x, y][2] < 90 for x in range(xl, xr + 1) if x not in on_line))
pad = gap
out = Image.new('RGB', (W, im2.height + pad), 'white')
out.paste(im2.crop((0, 0, W, y_last + 2)), (0, 0))
row = im2.crop((0, y_last + 2, W, y_last + 3))
for i in range(pad):
    out.paste(row, (0, y_last + 2 + i))
out.paste(im2.crop((0, y_last + 2, W, im2.height)), (0, y_last + 2 + pad))

# 5. Kẻ 3 đường ngang
d = ImageDraw.Draw(out)
for yy in (y0, y_cut + gap // 2 - thick // 2, y1o + pad - thick + 1):
    d.rectangle([xl, yy, xr, yy + thick - 1], fill=(0, 0, 0))
out.save(dst, dpi=(200, 200))
print('lanes', len(lines), 'thick', thick, 'top', y0, 'title_cut', y_cut, 'bottom', y1, '->', out.size)
