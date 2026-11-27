import os
import subprocess
from PIL import Image, ImageChops

CHROME_PATHS = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
]
OUT_DIR = os.path.abspath("docs/bao-cao/chuong-1-tong-quan/images")
SCRATCH_DIR = os.path.abspath(
    "C:/Users/dongo/.gemini/antigravity/brain/1a6c8b9c-cb80-4feb-9c0c-702e15d084c7/scratch"
)
os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(SCRATCH_DIR, exist_ok=True)

COMMON_CSS = """
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: "Segoe UI", "Inter", Arial, sans-serif;
    background: #FFFFFF;
    color: #0F172A;
    width: 1460px;
    padding: 24px 28px 28px 28px;
  }
  .canvas {
    position: relative;
    width: 1404px;
    background: #FFFFFF;
  }
  svg#edges {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    pointer-events: none;
    z-index: 20;
    overflow: visible;
  }
  .main-title {
    text-align: center;
    font-size: 24px;
    font-weight: 800;
    letter-spacing: 0.4px;
    color: #0F172A;
    margin-bottom: 5px;
  }
  .sub-title {
    text-align: center;
    font-size: 14px;
    font-weight: 500;
    color: #475569;
    margin-bottom: 24px;
  }
  .zone {
    position: relative;
    border-radius: 14px;
    padding: 15px 16px 16px 16px;
    border: 2px solid #CBD5E1;
    background: #F8FAFC;
    z-index: 2;
  }
  .zone.dashed { border-style: dashed; }
  .zone-title {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 13.8px;
    font-weight: 800;
    text-transform: uppercase;
    letter-spacing: 0.35px;
    margin-bottom: 12px;
  }
  .card {
    position: relative;
    background: #FFFFFF;
    border-radius: 11px;
    border: 2px solid #94A3B8;
    padding: 11px 13px;
    box-shadow: 0 3px 10px rgba(15, 23, 42, 0.06);
    z-index: 5;
  }
  .card-hdr {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 14.2px;
    font-weight: 700;
    margin-bottom: 5px;
    line-height: 1.25;
  }
  .card-body {
    font-size: 12.6px;
    color: #334155;
    line-height: 1.42;
  }
  .card-body ul {
    padding-left: 16px;
    margin-top: 3px;
  }
  .card-body li { margin-bottom: 3px; }
  .step-badge {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 22px;
    height: 22px;
    border-radius: 50%;
    font-size: 12px;
    font-weight: 800;
    color: #FFFFFF;
    flex-shrink: 0;
  }
  .pill-row {
    display: flex;
    flex-wrap: wrap;
    gap: 5px;
    margin-top: 7px;
  }
  .pill {
    font-size: 11.2px;
    font-weight: 700;
    padding: 2px 8px;
    border-radius: 999px;
    border: 1px solid currentColor;
  }
  .t-blue   { border-color: #2563EB; background: #EFF6FF; }
  .t-blue   .card-hdr { color: #1E3A8A; }
  .b-blue   { background: #2563EB; }
  .p-blue   { color: #1D4ED8; background: #DBEAFE; border-color: #93C5FD; }

  .t-purple { border-color: #7C3AED; background: #F5F3FF; }
  .t-purple .card-hdr { color: #4C1D95; }
  .b-purple { background: #7C3AED; }
  .p-purple { color: #5B21B6; background: #EDE9FE; border-color: #C4B5FD; }

  .t-amber  { border-color: #D97706; background: #FFFBEB; }
  .t-amber  .card-hdr { color: #92400E; }
  .b-amber  { background: #D97706; }

  .t-red    { border-color: #DC2626; background: #FEF2F2; }
  .t-red    .card-hdr { color: #7F1D1D; }
  .b-red    { background: #DC2626; }

  .t-green  { border-color: #059669; background: #ECFDF5; }
  .t-green  .card-hdr { color: #065F46; }
  .b-green  { background: #059669; }

  .t-slate  { border-color: #475569; background: #F8FAFC; }
  .t-slate  .card-hdr { color: #0F172A; }
  .b-slate  { background: #475569; }
"""

SVG_EDGE_HELPER = """
<script>
function box(id) {
  const c = document.getElementById('canvas').getBoundingClientRect();
  const r = document.getElementById(id).getBoundingClientRect();
  return { left: r.left - c.left, top: r.top - c.top, right: r.right - c.left, bottom: r.bottom - c.top, width: r.width, height: r.height };
}
function anchor(el, side, offset = 0) {
  const canvas = document.getElementById('canvas').getBoundingClientRect();
  const r = el.getBoundingClientRect();
  const x0 = r.left - canvas.left, y0 = r.top - canvas.top;
  if (side === 'right')  return [x0 + r.width, y0 + r.height / 2 + offset];
  if (side === 'left')   return [x0,           y0 + r.height / 2 + offset];
  if (side === 'bottom') return [x0 + r.width / 2 + offset, y0 + r.height];
  if (side === 'top')    return [x0 + r.width / 2 + offset, y0];
  return [x0 + r.width / 2, y0 + r.height / 2];
}

function drawEdge(svg, spec) {
  const [x1, y1] = anchor(document.getElementById(spec.from), spec.fromSide, spec.fromOffset || 0);
  const [x2, y2] = anchor(document.getElementById(spec.to),   spec.toSide,   spec.toOffset || 0);
  let d = '';
  let lx = (x1 + x2) / 2, ly = (y1 + y2) / 2;

  if (spec.type === 'straight') {
    d = `M ${x1} ${y1} L ${x2} ${y2}`;
  } else if (spec.type === 'h-elbow') {
    const mx = spec.midX !== undefined ? spec.midX : (x1 + x2) / 2;
    d = `M ${x1} ${y1} L ${mx} ${y1} L ${mx} ${y2} L ${x2} ${y2}`;
    lx = mx; ly = (y1 + y2) / 2;
  } else if (spec.type === 'v-elbow') {
    const my = spec.midY !== undefined ? spec.midY : (y1 + y2) / 2;
    d = `M ${x1} ${y1} L ${x1} ${my} L ${x2} ${my} L ${x2} ${y2}`;
    lx = (x1 + x2) / 2; ly = my;
  } else if (spec.type === 'hv') {
    d = `M ${x1} ${y1} L ${x2} ${y1} L ${x2} ${y2}`;
    lx = x2; ly = y1;
  } else if (spec.type === 'vh') {
    d = `M ${x1} ${y1} L ${x1} ${y2} L ${x2} ${y2}`;
    lx = x1; ly = y2;
  }

  const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  path.setAttribute('d', d);
  path.setAttribute('fill', 'none');
  path.setAttribute('stroke', spec.color);
  path.setAttribute('stroke-width', spec.width || '2.6');
  path.setAttribute('stroke-linejoin', 'round');
  path.setAttribute('stroke-linecap', 'round');
  if (spec.dashed) path.setAttribute('stroke-dasharray', '7,4');
  path.setAttribute('marker-end', `url(#arr-${spec.marker})`);
  svg.appendChild(path);

  if (spec.label) {
    if (spec.lx !== undefined) lx = spec.lx;
    if (spec.ly !== undefined) ly = spec.ly;
    if (spec.lxOffset) lx += spec.lxOffset;
    if (spec.lyOffset) ly += spec.lyOffset;
    const g = document.createElementNS('http://www.w3.org/2000/svg', 'g');
    const txt = document.createElementNS('http://www.w3.org/2000/svg', 'text');
    txt.setAttribute('x', lx);
    txt.setAttribute('y', ly + 4);
    txt.setAttribute('text-anchor', 'middle');
    txt.setAttribute('font-family', 'Segoe UI, Inter, Arial, sans-serif');
    txt.setAttribute('font-size', '11.8');
    txt.setAttribute('font-weight', '700');
    txt.setAttribute('fill', spec.color);
    txt.textContent = spec.label;
    svg.appendChild(txt);
    const bb = txt.getBBox();
    const rect = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
    rect.setAttribute('x', bb.x - 8);
    rect.setAttribute('y', bb.y - 3);
    rect.setAttribute('width', bb.width + 16);
    rect.setAttribute('height', bb.height + 6);
    rect.setAttribute('rx', '6');
    rect.setAttribute('fill', '#FFFFFF');
    rect.setAttribute('stroke', spec.color);
    rect.setAttribute('stroke-width', '1.3');
    g.appendChild(rect);
    svg.removeChild(txt);
    g.appendChild(txt);
    svg.appendChild(g);
  }
}

function addMarkers(svg) {
  const defs = document.createElementNS('http://www.w3.org/2000/svg', 'defs');
  const colors = {
    blue: '#2563EB', amber: '#D97706', red: '#DC2626',
    green: '#059669', purple: '#7C3AED', slate: '#475569'
  };
  for (const [k, col] of Object.entries(colors)) {
    const m = document.createElementNS('http://www.w3.org/2000/svg', 'marker');
    m.setAttribute('id', `arr-${k}`);
    m.setAttribute('viewBox', '0 0 10 10');
    m.setAttribute('refX', '8.5');
    m.setAttribute('refY', '5');
    m.setAttribute('markerWidth', '6.5');
    m.setAttribute('markerHeight', '6.5');
    m.setAttribute('orient', 'auto');
    const p = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    p.setAttribute('d', 'M 0 1.2 L 9 5 L 0 8.8 z');
    p.setAttribute('fill', col);
    m.appendChild(p);
    defs.appendChild(m);
  }
  svg.appendChild(defs);
}
</script>
"""

RECS_HTML = f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8">
<style>
{COMMON_CSS}
  .layout-grid {{
    display: grid;
    grid-template-columns: 320px 80px 1fr;
    gap: 0;
    align-items: stretch;
  }}
  .col-left {{
    display: flex;
    flex-direction: column;
    gap: 42px;
  }}
  .col-right {{
    display: flex;
    flex-direction: column;
    gap: 42px;
  }}
  .top-right-row {{
    display: grid;
    grid-template-columns: 1.05fr 36px 1fr;
    align-items: stretch;
  }}
  .recs-core {{
    background: #F8FAFC;
    border: 2.2px solid #2563EB;
    padding: 16px 18px 18px 18px;
  }}
  .pers-flow {{
    display: grid;
    grid-template-columns: 225px 38px 1fr 38px 235px;
    align-items: center;
    margin-top: 6px;
  }}
  .tier-stack {{
    display: flex;
    flex-direction: column;
    gap: 14px;
  }}
  .cross-row {{
    display: grid;
    grid-template-columns: 1fr 44px 1fr;
    align-items: stretch;
    margin-top: 6px;
  }}
</style>
</head>
<body>
<div class="canvas" id="canvas">
  <svg id="edges"></svg>

  <div class="main-title">KIẾN TRÚC TỔNG QUAN PHÂN HỆ GỢI Ý SẢN PHẨM CÁ NHÂN HÓA</div>
  <div class="sub-title">Kết hợp luồng vi hành vi thời gian thực, mô hình học sâu tuần tự SASRec đa tầng và nhánh gợi ý mua kèm giỏ hàng</div>

  <div class="layout-grid">
    <!-- LEFT COLUMN -->
    <div class="col-left">
      <div class="card t-purple" id="client">
        <div class="card-hdr">
          <span class="step-badge b-purple">1</span>
          <span>Khách hàng (Web Storefront)</span>
        </div>
        <div class="card-body">
          Tương tác xem sản phẩm, thêm giỏ hàng và tiếp nhận gợi ý theo từng ngữ cảnh hiển thị.
          <div class="pill-row">
            <span class="pill p-purple">Dành cho bạn</span>
            <span class="pill p-purple">Vừa xem</span>
            <span class="pill p-purple">Thịnh hành</span>
            <span class="pill p-purple">Mua kèm</span>
          </div>
        </div>
      </div>

      <div class="zone t-amber dashed" id="zone-stream" style="flex:1; display:flex; flex-direction:column; justify-content:space-between;">
        <div class="zone-title" style="color:#92400E;">Luồng Vi hành vi &amp; Danh mục</div>
        <div class="card t-amber" id="kafka">
          <div class="card-hdr">
            <span class="step-badge b-amber">2</span>
            <span>Hàng đợi Apache Kafka</span>
          </div>
          <div class="card-body">
            Thu nhận bất đồng bộ sự kiện xem sản phẩm và thao tác giỏ hàng từ người dùng.
          </div>
        </div>

        <div class="card t-red" id="redis">
          <div class="card-hdr">
            <span class="step-badge b-red">3</span>
            <span>Bộ đệm Redis (In-Memory)</span>
          </div>
          <div class="card-body">
            Lưu trữ cửa sổ trượt chuỗi hành vi gần nhất theo tài khoản hoặc phiên truy cập.
          </div>
        </div>

        <div class="card t-green" id="catalog">
          <div class="card-hdr">
            <span class="step-badge b-green">4</span>
            <span>Cơ sở dữ liệu Sản phẩm &amp; Đơn</span>
          </div>
          <div class="card-body">
            Cung cấp trạng thái kinh doanh, tồn kho khả dụng, cây danh mục và lịch sử đồng mua.
          </div>
        </div>
      </div>
    </div>

    <div></div>

    <!-- RIGHT COLUMN -->
    <div class="col-right">
      <!-- TOP ROW: API GATEWAY + OFFLINE SASREC TRAINING -->
      <div class="top-right-row">
        <div class="card t-blue" id="gateway">
          <div class="card-hdr">
            <span class="step-badge b-blue">G</span>
            <span>API Gateway &amp; Định danh (OIDC/JWT)</span>
          </div>
          <div class="card-body">
            Định tuyến truy vấn gợi ý cá nhân hóa và mua kèm giỏ hàng; xác định danh tính hoặc giữ ngữ cảnh phiên ẩn danh.
          </div>
        </div>

        <div></div>

        <div class="zone t-purple dashed" id="offline-zone" style="padding:11px 14px;">
          <div class="zone-title" style="color:#5B21B6; font-size:12.6px; margin-bottom:7px;">Huấn luyện Ngoại tuyến &amp; Kiểm định (Offline)</div>
          <div class="card t-purple" id="offline-box" style="padding:9px 12px;">
            <div class="card-hdr" style="font-size:13.5px; margin-bottom:3px;">Huấn luyện SASRec &amp; Cổng Eval Gate</div>
            <div class="card-body">
              Học biểu diễn tuần tự từ lịch sử tương tác, đánh giá chất lượng và đóng gói trọng số chuẩn hóa cho Tầng 1.
            </div>
          </div>
        </div>
      </div>

      <!-- MAIN RECOMMENDATION SERVICE -->
      <div class="zone recs-core" id="recs-service">
        <div class="zone-title" style="color:#1E3A8A; width:fit-content;">Phân hệ Gợi ý Sản phẩm (Recommendation Service)</div>

        <!-- Branch 1: Left -> Right 3 Stages -->
        <div class="zone dashed" id="branch-pers" style="background:#FFFFFF; border-color:#60A5FA; margin-bottom:18px;">
          <div class="zone-title" style="color:#1D4ED8; font-size:12.6px; margin-bottom:10px; width:fit-content;">Nhánh 1: Gợi ý Cá nhân hóa Theo Chuỗi Hành vi</div>
          <div class="pers-flow">
            <div class="card t-blue" id="clean-router" style="height:100%; display:flex; flex-direction:column; justify-content:center;">
              <div class="card-hdr" style="font-size:13.6px;">Tiền xử lý &amp; Điều phối Nguồn</div>
              <div class="card-body">
                Loại bỏ sản phẩm ngừng kinh doanh khỏi lịch sử; chọn chiến lược phục vụ theo từng khối hiển thị và độ dài chuỗi tương tác.
              </div>
            </div>

            <div></div>

            <div class="tier-stack">
              <div class="card t-blue" id="tier1">
                <div class="card-hdr" style="font-size:13.5px;">Tầng 1: SASRec (PyTorch Transformer)</div>
                <div class="card-body">Mạng tự chú ý nhân quả dự đoán sản phẩm mục tiêu tiếp theo theo chuyển dịch ý định.</div>
              </div>
              <div class="card t-purple" id="tier2">
                <div class="card-hdr" style="font-size:13.5px;">Tầng 2: Recency Fallback</div>
                <div class="card-body">Gợi ý dựa trên các sản phẩm tương đồng người dùng vừa quan tâm gần đây nhất.</div>
              </div>
              <div class="card t-slate" id="tier3">
                <div class="card-hdr" style="font-size:13.5px;">Tầng 3: Popularity (Cold-Start)</div>
                <div class="card-body">Chuyển sang nhóm sản phẩm thịnh hành toàn sàn cho người dùng mới chưa có lịch sử.</div>
              </div>
            </div>

            <div></div>

            <div class="card t-green" id="rerank" style="height:100%; display:flex; flex-direction:column; justify-content:center;">
              <div class="card-hdr" style="font-size:13.6px;">
                <span class="step-badge b-green">5</span>
                <span>Hậu xử lý Ngữ cảnh</span>
              </div>
              <div class="card-body">
                <ul>
                  <li>Lọc sản phẩm còn bán và còn tồn kho.</li>
                  <li>Cân bằng phân khúc giá theo lịch sử xem.</li>
                  <li>Đa dạng hóa danh mục hiển thị.</li>
                </ul>
              </div>
            </div>
          </div>
        </div>

        <!-- Branch 2: Cross-sell -->
        <div class="zone dashed" id="branch-cs" style="background:#FFFFFF; border-color:#10B981;">
          <div class="zone-title" style="color:#065F46; font-size:12.8px; margin-bottom:10px;">Nhánh 2: Gợi ý Mua kèm Phụ thuộc Giỏ hàng (Cross-sell Engine)</div>
          <div class="cross-row">
            <div class="card t-green" id="cs-signal">
              <div class="card-hdr" style="font-size:13.5px;">Tổng hợp Tín hiệu Đồng mua &amp; Phụ kiện</div>
              <div class="card-body">
                Kết hợp dữ liệu các sản phẩm hay được mua cùng đơn hàng với luật tương thích phụ kiện theo cây danh mục.
              </div>
            </div>

            <div></div>

            <div class="card t-blue" id="cs-filter">
              <div class="card-hdr" style="font-size:13.5px;">Lọc Nghiệp vụ &amp; Ngưỡng giá Giỏ hàng</div>
              <div class="card-body">
                Loại bỏ sản phẩm đã có trong giỏ, giới hạn giá phù hợp sản phẩm chính và xen kẽ đa dạng nhóm phụ kiện.
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</div>

{SVG_EDGE_HELPER}
<script>
window.addEventListener('DOMContentLoaded', () => {{
  const svg = document.getElementById('edges');
  addMarkers(svg);
  const bClient = box('client'), bZoneSt = box('zone-stream');
  const bGw = box('gateway'), bRecs = box('recs-service');
  const midGapTop = (bGw.bottom + bRecs.top) / 2;
  const midGapLeft = (bClient.bottom + bZoneSt.top) / 2;

  const edges = [
    // Client -> Gateway
    {{ from:'client', to:'gateway', fromSide:'right', toSide:'left', type:'straight', color:'#2563EB', marker:'blue', label:'Truy vấn gợi ý' }},
    // Client -> Kafka cleanly via gap
    {{ from:'client', to:'kafka', fromSide:'bottom', toSide:'top', type:'v-elbow', midY: midGapLeft, color:'#D97706', marker:'amber', label:'Clickstream', ly: midGapLeft }},
    // Kafka -> Redis
    {{ from:'kafka', to:'redis', fromSide:'bottom', toSide:'top', type:'straight', color:'#DC2626', marker:'red', label:'Cập nhật chuỗi' }},
    // Gateway -> Recs Service cleanly into top of recs-service / branch
    {{ from:'gateway', to:'recs-service', fromSide:'bottom', toSide:'top', fromOffset:-80, toOffset:-320, type:'v-elbow', midY: midGapTop, color:'#2563EB', marker:'blue', label:'Định tuyến REST API', ly: midGapTop }},
    // Offline -> Tier 1 cleanly straight down into empty right half of Tier 1 header/top
    {{ from:'offline-box', to:'tier1', fromSide:'bottom', toSide:'top', fromOffset:-60, toOffset:115, type:'v-elbow', midY: midGapTop, dashed:true, color:'#7C3AED', marker:'purple', label:'Nạp trọng số chuẩn hóa', ly: midGapTop }},
    // Redis -> Clean Router
    {{ from:'redis', to:'clean-router', fromSide:'right', toSide:'left', type:'h-elbow', midX: 360, color:'#DC2626', marker:'red', label:'Chuỗi hành vi' }},
    // Catalog -> CS Signal
    {{ from:'catalog', to:'cs-signal', fromSide:'right', toSide:'left', type:'h-elbow', midX: 360, color:'#059669', marker:'green', label:'Dữ liệu SP & đơn' }},
    // Clean Router -> Tier 1/2/3
    {{ from:'clean-router', to:'tier1', fromSide:'right', toSide:'left', type:'h-elbow', color:'#2563EB', marker:'blue' }},
    {{ from:'clean-router', to:'tier2', fromSide:'right', toSide:'left', type:'straight', color:'#7C3AED', marker:'purple' }},
    {{ from:'clean-router', to:'tier3', fromSide:'right', toSide:'left', type:'h-elbow', color:'#475569', marker:'slate' }},
    // Tier 1/2/3 -> Rerank
    {{ from:'tier1', to:'rerank', fromSide:'right', toSide:'left', type:'h-elbow', color:'#2563EB', marker:'blue' }},
    {{ from:'tier2', to:'rerank', fromSide:'right', toSide:'left', type:'straight', color:'#7C3AED', marker:'purple' }},
    {{ from:'tier3', to:'rerank', fromSide:'right', toSide:'left', type:'h-elbow', color:'#475569', marker:'slate' }},
    // Cross-sell internal
    {{ from:'cs-signal', to:'cs-filter', fromSide:'right', toSide:'left', type:'straight', color:'#059669', marker:'green' }}
  ];
  edges.forEach(e => drawEdge(svg, e));
}});
</script>
</body>
</html>
"""

CHURN_HTML = f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8">
<style>
{COMMON_CSS}
  .stack {{
    display: flex;
    flex-direction: column;
    gap: 46px;
  }}
  .top-row {{
    display: grid;
    grid-template-columns: 1fr 1fr 1.25fr;
    gap: 32px;
    margin-top: 4px;
  }}
  .mid-row {{
    display: grid;
    grid-template-columns: 350px 1fr;
    gap: 28px;
    align-items: stretch;
  }}
  .tier-grid {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 22px;
    margin-top: 6px;
  }}
  .bot-row {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 28px;
    margin-top: 4px;
  }}
  .formula-pill {{
    display: inline-block;
    margin-top: 6px;
    font-size: 11.4px;
    font-weight: 700;
    padding: 3px 8px;
    border-radius: 6px;
    background: #DCFCE7;
    color: #14532D;
    border: 1px solid #86EFAC;
  }}
</style>
</head>
<body>
<div class="canvas" id="canvas">
  <svg id="edges"></svg>

  <div class="main-title">KIẾN TRÚC TỔNG QUAN PHÂN HỆ DỰ BÁO NGUY CƠ RỜI BỎ KHÁCH HÀNG</div>
  <div class="sub-title">Hợp nhất đặc trưng RFM và vi hành vi clickstream, phân loại hiệu chỉnh xác suất 4 tầng và tự động kích hoạt giữ chân qua Camunda BPMN</div>

  <div class="stack">
    <!-- BAND 1 -->
    <div class="zone t-blue" id="band1" style="border-width:2px;">
      <div class="zone-title" style="color:#1E3A8A;">Giai đoạn 1 — Thu thập Đa nguồn &amp; Kho Đặc trưng Hợp nhất (Unified Feature Pipeline)</div>
      <div class="top-row">
        <div class="card t-blue" id="orders-db">
          <div class="card-hdr">
            <span class="step-badge b-blue">1</span>
            <span>Dữ liệu Lịch sử Giao dịch</span>
          </div>
          <div class="card-body">
            Tổng hợp đơn hàng giao thành công, giá trị chi tiêu, độ gần đây, tỷ lệ hủy đơn và mức phụ thuộc voucher.
          </div>
        </div>

        <div class="card t-amber" id="kafka-events">
          <div class="card-hdr">
            <span class="step-badge b-amber">2</span>
            <span>Luồng Clickstream qua Kafka</span>
          </div>
          <div class="card-body">
            Tiếp nhận bất đồng bộ sự kiện xem sản phẩm và thao tác bỏ giỏ hàng gần đây từ Storefront theo từng tài khoản.
          </div>
        </div>

        <div class="card t-green" id="feature-store">
          <div class="card-hdr">
            <span class="step-badge b-green">3</span>
            <span>Kho Đặc trưng Hợp nhất (Feature Store)</span>
          </div>
          <div class="card-body">
            Chuẩn hóa <strong>11 đặc trưng</strong> dùng chung giữa pha huấn luyện và suy luận: <strong>6 chỉ số RFM mở rộng</strong> + <strong>5 vi hành vi 30 ngày gần nhất</strong>.
          </div>
        </div>
      </div>
    </div>

    <!-- BAND 2 -->
    <div class="mid-row" id="band2">
      <div class="zone t-purple dashed" id="zone-train" style="display:flex; flex-direction:column; gap:18px; justify-content:space-between;">
        <div class="zone-title" style="color:#5B21B6; margin-bottom:2px;">Giai đoạn 2a — Huấn luyện Định kỳ</div>
        <div class="card t-purple" id="train-models">
          <div class="card-hdr" style="font-size:13.8px;">Mô hình Lai Phân cụm &amp; Phân loại</div>
          <div class="card-body">
            <ul>
              <li><strong>K-Means (4 phân khúc):</strong> Gán nhãn cụm <em>At Risk</em> theo tỷ lệ rời bỏ thực đo.</li>
              <li><strong>Logistic Regression + Calibration:</strong> Hiệu chỉnh xác suất rời bỏ tiệm cận thực tế.</li>
            </ul>
          </div>
        </div>
        <div class="card t-purple" id="model-reg">
          <div class="card-hdr" style="font-size:13.8px;">Lưu trữ Mô hình &amp; Ngưỡng Tối ưu</div>
          <div class="card-body">
            Đóng gói mô hình cố định kèm ngưỡng quyết định tối ưu theo từng phiên bản để tránh lệch tâm cụm khi quét định kỳ.
          </div>
        </div>
      </div>

      <div class="zone t-red" id="zone-funnel" style="border-width:2px; display:flex; flex-direction:column; justify-content:space-between;">
        <div class="zone-title" style="color:#7F1D1D;">Giai đoạn 2b — Sàng lọc &amp; Quyết định 4 Tầng (Risk Scoring Funnel)</div>
        <div class="tier-grid">
          <div class="card t-slate" id="t0">
            <div class="card-hdr" style="font-size:13.5px;">
              <span class="step-badge b-slate">T0</span>
              <span>Dân số Hợp lệ</span>
            </div>
            <div class="card-body">
              Chỉ xét nhóm khách hàng đã có lịch sử giao dịch đạt ngưỡng, tránh ngoại suy trên khách mới.
            </div>
          </div>

          <div class="card t-red" id="t1">
            <div class="card-hdr" style="font-size:13.5px;">
              <span class="step-badge b-red">T1</span>
              <span>Đánh giá AI</span>
            </div>
            <div class="card-body">
              Lọc khách hàng thuộc phân khúc <strong>At Risk</strong> và xác suất rời bỏ hiệu chỉnh vượt ngưỡng tối ưu.
            </div>
          </div>

          <div class="card t-amber" id="t2">
            <div class="card-hdr" style="font-size:13.5px;">
              <span class="step-badge b-amber">T2</span>
              <span>Ngữ cảnh Mua</span>
            </div>
            <div class="card-body">
              Kiểm tra tín hiệu vừa phát sinh hành vi bỏ giỏ hàng gần đây để can thiệp đúng thời điểm.
            </div>
          </div>

          <div class="card t-green" id="t3">
            <div class="card-hdr" style="font-size:13.5px;">
              <span class="step-badge b-green">T3</span>
              <span>Ưu tiên Giá trị</span>
            </div>
            <div class="card-body">
              Xếp hạng ứng viên giảm dần theo giá trị rủi ro và giới hạn theo ngân sách từng đợt quét.
              <div class="formula-pill">EL = P(churn) × Chi tiêu</div>
            </div>
          </div>
        </div>
        <div style="font-size:12.2px; color:#7F1D1D; font-weight:600; margin-top:12px; background:#FFFFFF; padding:7px 11px; border-radius:7px; border:1px solid #FCA5A5;">
          Bộ lập lịch định kỳ chạy tách luồng nền (không nghẽn Kafka), nạp mô hình cố định và tập trung ngân sách cho nhóm có tổn thất kỳ vọng cao nhất.
        </div>
      </div>
    </div>

    <!-- BAND 3 -->
    <div class="zone t-green" id="band3" style="border-width:2px;">
      <div class="zone-title" style="color:#065F46;">Giai đoạn 3 — Tự động hóa Chiến dịch Giữ chân Hướng sự kiện (Retention Automation Loop)</div>
      <div class="bot-row">
        <div class="card t-amber" id="risk-topic">
          <div class="card-hdr" style="font-size:13.8px;">
            <span class="step-badge b-amber">4</span>
            <span>Kafka Topic Sự kiện Rủi ro</span>
          </div>
          <div class="card-body">
            Phát sự kiện danh sách khách hàng mục tiêu kèm phân khúc, xác suất và mức tổn thất kỳ vọng.
          </div>
        </div>

        <div class="card t-green" id="camunda">
          <div class="card-hdr" style="font-size:13.8px;">
            <span class="step-badge b-green">5</span>
            <span>Động cơ Camunda 7 BPMN</span>
          </div>
          <div class="card-body">
            Điều phối quy trình khuyến mãi: kiểm tra điều kiện áp dụng, hạn mức ngân sách và tạo voucher giữ chân.
          </div>
        </div>

        <div class="card t-blue" id="notify">
          <div class="card-hdr" style="font-size:13.8px;">
            <span class="step-badge b-blue">6</span>
            <span>Dịch vụ Thông báo</span>
          </div>
          <div class="card-body">
            Gửi tự động Email cá nhân hóa và Push Notification nhắc khách hàng quay lại hoàn tất đơn hàng.
          </div>
        </div>

        <div class="card t-purple" id="cust-loop">
          <div class="card-hdr" style="font-size:13.8px;">
            <span class="step-badge b-purple">7</span>
            <span>Khách hàng Tương tác lại</span>
          </div>
          <div class="card-body">
            Khách hàng tiếp nhận ưu đãi phù hợp phân khúc, quay lại thanh toán và cải thiện tỷ lệ giữ chân.
          </div>
        </div>
      </div>
    </div>
  </div>
</div>

{SVG_EDGE_HELPER}
<script>
window.addEventListener('DOMContentLoaded', () => {{
  const svg = document.getElementById('edges');
  addMarkers(svg);
  const b1 = box('band1'), b2 = box('band2'), b3 = box('band3');
  const mid12 = (b1.bottom + b2.top) / 2;
  const mid23 = (b2.bottom + b3.top) / 2;

  const edges = [
    {{ from:'orders-db', to:'kafka-events', fromSide:'right', toSide:'left', type:'straight', color:'#475569', marker:'slate' }},
    {{ from:'kafka-events', to:'feature-store', fromSide:'right', toSide:'left', type:'straight', color:'#059669', marker:'green' }},
    // Feature Store -> Band 2 (pills centered cleanly in mid12 corridor!)
    {{ from:'feature-store', to:'zone-train', fromSide:'bottom', toSide:'top', fromOffset:-130, toOffset:40, type:'v-elbow', midY: mid12, color:'#7C3AED', marker:'purple', label:'Dữ liệu huấn luyện', ly: mid12 }},
    {{ from:'feature-store', to:'zone-funnel', fromSide:'bottom', toSide:'top', fromOffset:60, toOffset:100, type:'v-elbow', midY: mid12, color:'#059669', marker:'green', label:'Ma trận 11 đặc trưng', ly: mid12 }},
    // Offline train -> reg
    {{ from:'train-models', to:'model-reg', fromSide:'bottom', toSide:'top', type:'straight', color:'#7C3AED', marker:'purple' }},
    // Registry -> T1 cleanly between cards & footer bar
    {{ from:'model-reg', to:'t1', fromSide:'right', toSide:'bottom', type:'hv', dashed:true, color:'#7C3AED', marker:'purple', label:'Nạp mô hình cố định', lxOffset:-115, lyOffset:0 }},
    // 4-Tier funnel progression
    {{ from:'t0', to:'t1', fromSide:'right', toSide:'left', type:'straight', color:'#475569', marker:'slate' }},
    {{ from:'t1', to:'t2', fromSide:'right', toSide:'left', type:'straight', color:'#DC2626', marker:'red' }},
    {{ from:'t2', to:'t3', fromSide:'right', toSide:'left', type:'straight', color:'#D97706', marker:'amber' }},
    // T3 -> Band 3 cleanly centered in mid23 corridor!
    {{ from:'zone-funnel', to:'band3', fromSide:'bottom', toSide:'top', fromOffset:280, toOffset:-280, type:'v-elbow', midY: mid23, color:'#059669', marker:'green', label:'Phát danh sách ưu tiên theo Expected Loss', ly: mid23 }},
    // Band 3
    {{ from:'risk-topic', to:'camunda',   fromSide:'right', toSide:'left', type:'straight', color:'#059669', marker:'green' }},
    {{ from:'camunda',    to:'notify',    fromSide:'right', toSide:'left', type:'straight', color:'#2563EB', marker:'blue' }},
    {{ from:'notify',     to:'cust-loop', fromSide:'right', toSide:'left', type:'straight', color:'#7C3AED', marker:'purple' }}
  ];
  edges.forEach(e => drawEdge(svg, e));
}});
</script>
</body>
</html>
"""


def find_browser():
    for p in CHROME_PATHS:
        if os.path.exists(p):
            return p
    raise FileNotFoundError("Chrome/Edge not found")


def trim_whitespace(img_path, pad=20):
    im = Image.open(img_path).convert("RGB")
    bg = Image.new("RGB", im.size, (255, 255, 255))
    diff = ImageChops.difference(im, bg)
    bbox = diff.getbbox()
    if bbox:
        l, t, r, b = bbox
        l = max(0, l - pad)
        t = max(0, t - pad)
        r = min(im.width, r + pad)
        b = min(im.height, b + pad)
        im.crop((l, t, r, b)).save(img_path, optimize=True)


def render_html_to_png(html_str, html_name, out_png_name, height_px=1120):
    browser = find_browser()
    html_path = os.path.join(SCRATCH_DIR, html_name)
    out_png = os.path.join(OUT_DIR, out_png_name)
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_str)

    file_url = "file:///" + html_path.replace("\\", "/")
    cmd = [
        browser,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--hide-scrollbars",
        f"--window-size=1500,{height_px}",
        "--force-device-scale-factor=2",
        f"--screenshot={out_png}",
        file_url,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 or not os.path.exists(out_png):
        raise RuntimeError(f"Browser screenshot failed: {res.stderr}")
    trim_whitespace(out_png, pad=18)
    im = Image.open(out_png)
    print(f"Rendered {out_png} -> {im.size[0]}x{im.size[1]}px")


if __name__ == "__main__":
    render_html_to_png(RECS_HTML, "recs_arch.html", "hinh_1_4_recommendation_architecture.png", height_px=1140)
    render_html_to_png(CHURN_HTML, "churn_arch.html", "hinh_1_5_churn_risk_architecture.png", height_px=1120)
