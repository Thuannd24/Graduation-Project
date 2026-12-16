"""Sinh file XML Visual Paradigm (Project > Import > XML) cho biểu đồ gói từ file .puml.

Đầu vào:
  argv[1] = file .puml (nguồn: gói, class, thuộc tính, phương thức, quan hệ)
  argv[2] = file .svg do PlantUML render từ cùng nguồn (lấy tọa độ gói/class/đường nối)
  argv[3] = file XML export thật của Visual Paradigm (lấy khuôn ProjectInfo, Class, quan hệ, shape)
  argv[4] = file XML đầu ra

Cách chạy (từ thư mục diagrams/):
  1. Tạo bản bố cục cỡ chữ 12 (gần cỡ Dialog 11 của VP) rồi render SVG:
       grep -v '^!include' package_dat_hang_thanh_toan.puml | sed -e 's/defaultFontSize 16/defaultFontSize 12/' \
         -e 's/^  FontSize 18/  FontSize 12/' -e 's/^  FontSize 16/  FontSize 12/' \
         -e 's/AttributeFontSize 15/AttributeFontSize 12/' -e 's/StereotypeFontSize 14/StereotypeFontSize 11/' > layout.puml
       java -jar plantuml.jar -charset UTF-8 -tsvg layout.puml
  2. python tools/gen_vp_xml.py package_dat_hang_thanh_toan.puml layout.svg \
       ../../tong-quat/uc-tong-quan-sua-tren-ban-goc.xml package_dat_hang_thanh_toan.visual-paradigm.xml

Phần dựng theo suy luận (chưa có mẫu export thật): tên thuộc tính của Attribute/Operation/Parameter
(visibility, type, returnType, scope), Package, Dependency/Realization và chiều from/to của Realization.
"""
import copy
import hashlib
import base64
import re
import sys
import time
import xml.etree.ElementTree as ET

NS = 'http://www.visual-paradigm.com/product/vpuml/modelexporter'
N = '{%s}' % NS
ET.register_namespace('', NS)

PUML, SVG, SAMPLE, OUT = sys.argv[1:5]
NOW = str(int(time.time() * 1000))


# ---------------------------------------------------------------- id
def vid(key):
    """Id 16 ký tự kiểu VP, cố định theo key để import lại thì VP gộp theo id thay vì nhân đôi."""
    h = base64.b64encode(hashlib.md5(key.encode('utf-8')).digest()).decode()
    return h.replace('+', '.').replace('/', '_')[:16]


# ---------------------------------------------------------------- 1. đọc puml
def split_top(s):
    """Tách theo dấu phẩy ở mức ngoài cùng (bỏ qua dấu phẩy trong <...>)."""
    out, depth, cur = [], 0, ''
    for ch in s:
        if ch == '<':
            depth += 1
        elif ch == '>':
            depth -= 1
        if ch == ',' and depth == 0:
            out.append(cur.strip())
            cur = ''
        else:
            cur += ch
    if cur.strip():
        out.append(cur.strip())
    return out


VIS = {'+': 'public', '-': 'private', '#': 'protected', '~': 'package'}


def parse_member(line):
    vis = VIS.get(line[0], 'public')
    body = line[1:].strip() if line[0] in VIS else line
    static = False
    if body.startswith('{static}'):
        static = True
        body = body[len('{static}'):].strip()
    m = re.match(r'^(\w+)\((.*)\)\s*:\s*(.+)$', body)
    if m:
        params = []
        for p in split_top(m.group(2)):
            pn, pt = [x.strip() for x in p.split(':', 1)]
            params.append((pn, pt))
        return {'kind': 'op', 'name': m.group(1), 'vis': vis, 'static': static,
                'params': params, 'ret': m.group(3).strip()}
    n, t = [x.strip() for x in body.split(':', 1)]
    return {'kind': 'attr', 'name': n, 'vis': vis, 'static': static, 'type': t}


packages = {}   # alias -> dict(name, parent, children[], classes[])
classes = {}    # alias -> dict(name, pkg, interface, members[])
relations = []  # dict(kind, src, dst, label, line_l, line_r)
pkg_stack, cur_cls, top_pkgs = [], None, []
in_skin = False

for raw in open(PUML, encoding='utf-8').read().splitlines():
    line = raw.strip()
    if in_skin:                       # bỏ nội dung khối "skinparam xxx { ... }"
        in_skin = line != '}'
        continue
    if line.startswith('skinparam') and line.endswith('{'):
        in_skin = True
        continue
    if not line or line.startswith("'") or line.startswith('@') or line.startswith('!') \
            or line.startswith('skinparam') or line.startswith('set ') or line.startswith('hide '):
        continue
    if cur_cls is not None:
        if line == '}':
            cur_cls = None
        else:
            classes[cur_cls]['members'].append(parse_member(line))
        continue
    m = re.match(r'^package\s+"([^"]+)"\s+as\s+(\w+)\s*\{$', line)
    if m:
        name, alias = m.groups()
        parent = pkg_stack[-1] if pkg_stack else None
        packages[alias] = {'name': name, 'parent': parent, 'children': [], 'classes': []}
        if parent:
            packages[parent]['children'].append(alias)
        else:
            top_pkgs.append(alias)
        pkg_stack.append(alias)
        continue
    m = re.match(r'^class\s+(?:"([^"]+)"\s+as\s+)?(\w+)\s*(<<Interface>>)?\s*\{$', line)
    if m:
        disp, alias, itf = m.groups()
        classes[alias] = {'name': disp or alias, 'pkg': pkg_stack[-1], 'interface': bool(itf), 'members': []}
        packages[pkg_stack[-1]]['classes'].append(alias)
        cur_cls = alias
        continue
    if line == '}':
        pkg_stack.pop()
        continue
    if '[hidden]' in line:
        continue
    m = re.match(r'^(\w+)\s+(\S+)\s+(\w+)(?:\s*:\s*(.+))?$', line)
    if not m:
        raise SystemExit('Không hiểu dòng: ' + line)
    l, op, r, label = m.groups()
    if op.endswith('|>'):                                   # X ..|> Y : X hiện thực Y
        relations.append({'kind': 'Realization', 'src': l, 'dst': r, 'label': label, 'l': l, 'r': r})
    elif op.startswith('*'):                                # Order *-- OrderItem : hợp thành
        relations.append({'kind': 'Composition', 'src': l, 'dst': r, 'label': label, 'l': l, 'r': r})
    elif op.startswith('<'):                                # Y <.. X : X phụ thuộc Y
        relations.append({'kind': 'Dependency', 'src': r, 'dst': l, 'label': label, 'l': l, 'r': r})
    elif op.endswith('>'):                                  # X ..> Y : X phụ thuộc Y
        relations.append({'kind': 'Dependency', 'src': l, 'dst': r, 'label': label, 'l': l, 'r': r})
    else:
        raise SystemExit('Không hiểu quan hệ: ' + line)


for rel in relations:
    # quy ước VP (đối chiếu Generalization/Include trong file export thật):
    #   Dependency : from = bên phụ thuộc, to = bên được dùng (giống Include)
    #   Realization: from = interface, to = class hiện thực (giống Generalization: from = cha)
    #   Association: from = Order (bên toàn thể), to = OrderItem
    if rel['kind'] == 'Realization':
        rel['vp_from'], rel['vp_to'] = rel['dst'], rel['src']
    else:
        rel['vp_from'], rel['vp_to'] = rel['src'], rel['dst']


# ---------------------------------------------------------------- 2. đọc tọa độ SVG
svg = open(SVG, encoding='ascii').read()
NUM = r'-?\d+(?:\.\d+)?'


def group(gid):
    i = svg.find('<g id="%s">' % gid)
    if i < 0:
        return None
    return svg[i:svg.find('</g>', i)]


OFF = 20
bbox = {}
for a in packages:
    g = group('cluster_' + a)
    d = re.search(r'<path d="([^"]+)"', g).group(1)
    nums = [float(x) for x in re.findall(NUM, d)]
    # lệnh A (cung tròn) có tham số bán kính/cờ; chỉ lấy cặp tọa độ đứng sau M/L/A-endpoint
    pts = re.findall(r'[ML]\s*(%s),(%s)' % (NUM, NUM), d) + re.findall(r'0 0 1 (%s),(%s)' % (NUM, NUM), d)
    xs = [float(p[0]) for p in pts]
    ys = [float(p[1]) for p in pts]
    bbox[a] = (min(xs) + OFF, min(ys) + OFF, max(xs) - min(xs), max(ys) - min(ys))
for a in classes:
    g = group('elem_' + a)
    rm = re.search(r'<rect[^>]*height="(%s)"[^>]*width="(%s)" x="(%s)" y="(%s)"' % (NUM, NUM, NUM, NUM), g)
    h, w, x, y = [float(v) for v in rm.groups()]
    bbox[a] = (x + OFF, y + OFF, w, h)

label_pos = {}


def link_points(rel):
    g = group('link_%s_%s' % (rel['l'], rel['r'])) or group('link_%s_%s' % (rel['r'], rel['l']))
    if g is None:
        raise SystemExit('Không thấy đường nối trong SVG: %s - %s' % (rel['l'], rel['r']))
    d = re.search(r'<path[^>]* d="([^"]+)"', g).group(1)
    toks = re.findall(r'[MC]|%s,%s' % (NUM, NUM), d)
    pts, cmd, buf = [], None, []
    for t in toks:
        if t in ('M', 'C'):
            cmd, buf = t, []
            continue
        x, y = [float(v) for v in t.split(',')]
        if cmd == 'M':
            pts.append((x, y))
        else:
            buf.append((x, y))
            if len(buf) == 3:
                pts.append(buf[2])
                buf = []
    tm = re.search(r'<text[^>]* x="(%s)" y="(%s)">' % (NUM, NUM), g)
    if tm:
        label_pos[id(rel)] = (float(tm.group(1)) + OFF, float(tm.group(2)) + OFF)
    pts = [(x + OFF, y + OFF) for x, y in pts]
    # bỏ điểm trùng / thẳng hàng
    clean = []
    for p in pts:
        if clean and abs(p[0] - clean[-1][0]) < 0.5 and abs(p[1] - clean[-1][1]) < 0.5:
            continue
        clean.append(p)
    simp = [clean[0]]
    for i in range(1, len(clean) - 1):
        a, b, c = simp[-1], clean[i], clean[i + 1]
        if (abs(a[0] - b[0]) < 0.5 and abs(b[0] - c[0]) < 0.5) or (abs(a[1] - b[1]) < 0.5 and abs(b[1] - c[1]) < 0.5):
            continue
        simp.append(b)
    simp.append(clean[-1])
    return simp


def dist_box(p, b):
    x, y, w, h = b
    dx = max(x - p[0], 0, p[0] - (x + w))
    dy = max(y - p[1], 0, p[1] - (y + h))
    return (dx * dx + dy * dy) ** 0.5


def snap(p, q, b):
    """Kéo điểm đầu mút p (đoạn p-q) chạm đúng mép hình b."""
    x, y, w, h = b
    if abs(p[0] - q[0]) < 0.5:          # đoạn dọc
        ny = y if abs(p[1] - y) < abs(p[1] - (y + h)) else y + h
        return (min(max(p[0], x + 1), x + w - 1), ny)
    if abs(p[1] - q[1]) < 0.5:          # đoạn ngang
        nx = x if abs(p[0] - x) < abs(p[0] - (x + w)) else x + w
        return (nx, min(max(p[1], y + 1), y + h - 1))
    return p


for rel in relations:
    pts = link_points(rel)
    bs, bd = bbox[rel['src']], bbox[rel['dst']]
    if dist_box(pts[0], bs) + dist_box(pts[-1], bd) > dist_box(pts[0], bd) + dist_box(pts[-1], bs):
        pts.reverse()
    if len(pts) >= 2:
        pts[0] = snap(pts[0], pts[1], bs)
        pts[-1] = snap(pts[-1], pts[-2], bd)
    rel['points'] = [(int(round(x)), int(round(y))) for x, y in pts]


# ---------------------------------------------------------------- 3. khuôn từ file export thật
sroot = ET.parse(SAMPLE).getroot()
T = {}
for m in sroot.find(N + 'Models'):
    if m.get('modelType') == 'Class' and 'class' not in T:
        T['class'] = m
    if m.get('modelType') == 'Stereotype' and m.get('name') == 'Include':
        T['stereo'] = m
for m in sroot.iter(N + 'Model'):
    for mt in ('Generalization', 'Association'):
        if m.get('modelType') == mt and mt not in T:
            T[mt] = m
for d in sroot.iter(N + 'Diagram'):
    if d.get('diagramType') == 'ClassDiagram' and 'diag' not in T:
        T['diag'] = d
        T['classShape'] = d.find(N + 'Shapes').find(N + 'Shape')
for c in sroot.iter(N + 'Connector'):
    st = c.get('shapeType')
    if st in ('Generalization', 'Association') and 'conn' + st not in T:
        T['conn' + st] = c


def props(el):
    return el.find(N + 'ModelProperties')


def prop(el, name):
    for p in props(el):
        if p.get('name') == name:
            return p
    return None


def set_str(el, name, value):
    p = prop(el, name)
    p.set('value', value)


def set_ref(p, ref_id):
    for c in list(p):
        p.remove(c)
    ET.SubElement(p, N + 'ModelRef', {'id': ref_id})


def text_type(name, value, display='Type'):
    p = ET.Element(N + 'TextModelProperty', {'displayName': display, 'name': name})
    ET.SubElement(p, N + 'StringValue', {'value': value})
    return p


GENERIC = None


def generic_props():
    """Các thuộc tính chung mọi model VP (lấy từ khuôn Generalization thật)."""
    global GENERIC
    if GENERIC is None:
        skip = {'from', 'to', 'generalizationSet', 'substitutable', 'dotnetCodeDetail',
                'templateTypeBindInfo', 'visibility', 'connectToCodeModel', 'masterView'}
        GENERIC = [copy.deepcopy(p) for p in props(T['Generalization']) if p.get('name') not in skip]
    out = [copy.deepcopy(p) for p in GENERIC]
    for p in out:
        if p.get('name') == 'pmAuthor':
            p.set('value', '')
        if p.get('name') in ('pmCreateDateTime', 'pmLastModified'):
            p.set('value', NOW)
    return out


def new_model(model_type, mid, name, display=None, extra=()):
    m = ET.Element(N + 'Model', {'composite': 'false', 'considerDefaultProperties': 'false',
                                 'displayModelType': display or model_type, 'id': mid,
                                 'modelType': model_type, 'name': name})
    mp = ET.SubElement(m, N + 'ModelProperties')
    for p in generic_props():
        if p.get('name') == 'name':
            p.set('value', name)
        if p.get('name') == 'modelType':
            p.set('value', model_type)
        mp.append(p)
    for p in extra:
        mp.append(p)
    return m


def str_prop(name, value, display):
    return ET.Element(N + 'StringProperty', {'displayName': display, 'name': name, 'value': value})


def bool_prop(name, value, display):
    return ET.Element(N + 'BooleanProperty', {'displayName': display, 'name': name, 'value': value})


def master_view(shape_id, model_id, shape_type, name=None):
    p = ET.Element(N + 'DiagramElementRefProperty', {'displayName': 'Master View', 'name': 'masterView'})
    a = {'displayShapeType': shape_type, 'id': shape_id, 'model': model_id, 'shapeType': shape_type}
    if name:
        a['name'] = name
    ET.SubElement(p, N + 'DiagramElementRef', a)
    return p


def reid(el, prefix):
    """Đổi toàn bộ id model trong cây con chép từ khuôn, cập nhật ModelRef nội bộ."""
    mapping = {}
    for i, m in enumerate(el.iter(N + 'Model')):
        new = vid(prefix + '#' + str(i))
        mapping[m.get('id')] = new
        m.set('id', new)
    for r in el.iter(N + 'ModelRef'):
        if r.get('id') in mapping:
            r.set('id', mapping[r.get('id')])
    for p in el.iter(N + 'StringProperty'):
        if p.get('name') in ('pmCreateDateTime', 'pmLastModified'):
            p.set('value', NOW)
        if p.get('name') == 'pmAuthor':
            p.set('value', '')
    return mapping


# ---------------------------------------------------------------- 4. id cho mọi phần tử
MID = {a: vid('model:' + a) for a in list(packages) + list(classes)}
SID = {a: vid('shape:' + a) for a in list(packages) + list(classes)}
for i, rel in enumerate(relations):
    key = '%s:%s->%s' % (rel['kind'], rel['src'], rel['dst'])
    rel['mid'] = vid('model:' + key)
    rel['sid'] = vid('shape:' + key)
STEREO_ID = vid('stereotype:Interface')

# ---------------------------------------------------------------- 5. Models
models_el = ET.Element(N + 'Models')

st = copy.deepcopy(T['stereo'])
st.set('id', STEREO_ID)
st.set('name', 'Interface')
set_str(st, 'name', 'Interface')
set_str(st, 'baseType', 'Class')
tvd = prop(st, 'taggedValueDefinitions')
for c in list(tvd):
    tvd.remove(c)
for p in props(st):
    if p.get('name') in ('pmCreateDateTime', 'pmLastModified'):
        p.set('value', NOW)
    if p.get('name') == 'pmAuthor':
        p.set('value', '')
models_el.append(st)

rel_refs = {}   # model alias -> list of (tag, from, id, to)
for rel in relations:
    end = 'End' if rel['kind'] == 'Composition' else 'Simple'
    rel_refs.setdefault(rel['vp_from'], []).append(('From%sRelationships' % end, rel))
    rel_refs.setdefault(rel['vp_to'], []).append(('To%sRelationships' % end, rel))


def add_rel_refs(m, alias):
    groups = {}
    for tag, rel in rel_refs.get(alias, []):
        groups.setdefault(tag, []).append(rel)
    for tag in ('FromSimpleRelationships', 'ToSimpleRelationships', 'FromEndRelationships', 'ToEndRelationships'):
        if tag in groups:
            g = ET.SubElement(m, N + tag)
            for rel in groups[tag]:
                ET.SubElement(g, N + 'RelationshipRef', {'from': MID[rel['vp_from']], 'id': rel['mid'], 'to': MID[rel['vp_to']]})


def build_class(alias):
    c = classes[alias]
    m = copy.deepcopy(T['class'])
    m.set('id', MID[alias])
    m.set('name', c['name'])
    set_str(m, 'name', c['name'])
    for p in props(m):
        if p.get('name') in ('pmCreateDateTime', 'pmLastModified'):
            p.set('value', NOW)
        if p.get('name') == 'pmAuthor':
            p.set('value', '')
    stp = prop(m, 'stereotypes')
    for x in list(stp):
        stp.remove(x)
    if c['interface']:
        ET.SubElement(stp, N + 'ModelRef', {'id': STEREO_ID})
    mv = prop(m, 'masterView')
    props(m).remove(mv)
    props(m).append(master_view(SID[alias], MID[alias], 'Class', c['name']))
    kids = ET.SubElement(m, N + 'ChildModels')
    for i, mem in enumerate(c['members']):
        key = '%s.%s#%d' % (alias, mem['name'], i)
        scope = 'classifier' if mem['static'] else 'instance'
        if mem['kind'] == 'attr':
            a = new_model('Attribute', vid('attr:' + key), mem['name'], extra=[
                str_prop('visibility', mem['vis'], 'Visibility'),
                text_type('type', mem['type']),
                str_prop('typeModifier', '', 'Type Modifier'),
                str_prop('scope', scope, 'Scope'),
            ])
            kids.append(a)
        else:
            o = new_model('Operation', vid('op:' + key), mem['name'], extra=[
                str_prop('visibility', mem['vis'], 'Visibility'),
                text_type('returnType', mem['ret'], 'Return Type'),
                str_prop('scope', scope, 'Scope'),
                bool_prop('abstract', 'false', 'Abstract'),
            ])
            if mem['params']:
                pk = ET.SubElement(o, N + 'ChildModels')
                for j, (pn, pt) in enumerate(mem['params']):
                    pk.append(new_model('Parameter', vid('param:%s#%d' % (key, j)), pn, extra=[
                        text_type('type', pt),
                    ]))
            kids.append(o)
    add_rel_refs(m, alias)
    return m


def build_package(alias):
    p = packages[alias]
    m = new_model('Package', MID[alias], p['name'], extra=[
        str_prop('visibility', 'public', 'Visibility'),
        master_view(SID[alias], MID[alias], 'Package', p['name']),
    ])
    kids = ET.SubElement(m, N + 'ChildModels')
    for ch in p['children']:
        kids.append(build_package(ch))
    for c in p['classes']:
        kids.append(build_class(c))
    add_rel_refs(m, alias)
    return m


for a in top_pkgs:
    models_el.append(build_package(a))


def container(name):
    return new_model('ModelRelationshipContainer', vid('container:' + name), name)


rc = container('relationships')
rc_kids = ET.SubElement(rc, N + 'ChildModels')
sub = {}
for kind in ('Dependency', 'Realization', 'Association'):
    if any((r['kind'] == kind) or (kind == 'Association' and r['kind'] == 'Composition') for r in relations):
        s = container(kind)
        sub[kind] = ET.SubElement(s, N + 'ChildModels')
        rc_kids.append(s)

for rel in relations:
    if rel['kind'] in ('Dependency', 'Realization'):
        kind = rel['kind']
        f, t = rel['vp_from'], rel['vp_to']
        fr = ET.Element(N + 'ModelRefProperty', {'displayName': 'From', 'name': 'from'})
        set_ref(fr, MID[f])
        to = ET.Element(N + 'ModelRefProperty', {'displayName': 'To', 'name': 'to'})
        set_ref(to, MID[t])
        m = new_model(kind, rel['mid'], rel['label'] or '', extra=[
            fr, to,
            str_prop('visibility', 'Unspecified', 'Visibility'),
            master_view(rel['sid'], rel['mid'], kind),
        ])
        if not rel['label']:
            m.attrib.pop('name')
        sub[kind].append(m)
    else:
        m = copy.deepcopy(T['Association'])
        reid(m, 'assoc:' + rel['mid'])
        m.set('id', rel['mid'])
        set_ref(prop(m, 'endRelationshipFromMetaModelElement'), MID[rel['src']])
        set_ref(prop(m, 'endRelationshipToMetaModelElement'), MID[rel['dst']])
        mv = prop(m, 'masterView')
        props(m).remove(mv)
        props(m).append(master_view(rel['sid'], rel['mid'], 'Association'))
        for end_tag, alias, agg in (('FromEnd', rel['src'], 'Composited'), ('ToEnd', rel['dst'], 'None')):
            e = m.find(N + end_tag).find(N + 'Model')
            set_ref(prop(e, 'EndModelElement'), MID[alias])
            set_ref(prop(e, 'type'), MID[alias])
            set_str(e, 'aggregationKind', agg)
            set_str(e, 'navigable', 'Unspecified')
        sub['Association'].append(m)

models_el.append(rc)

# ---------------------------------------------------------------- 6. Diagram
diag = ET.Element(N + 'Diagram', dict(T['diag'].attrib))
diag.set('id', vid('diagram:package_dat_hang_thanh_toan'))
diag.set('name', 'Biểu đồ gói - Giỏ hàng, Đặt hàng và Thanh toán')
dp = copy.deepcopy(T['diag'].find(N + 'DiagramProperties'))
for p in dp:
    if p.get('name') == 'pmAuthor':
        p.set('value', '')
    if p.get('name') in ('pmCreateDateTime', 'pmLastModified'):
        p.set('value', NOW)
diag.append(dp)
shapes_el = ET.SubElement(diag, N + 'Shapes')
zorder = [0]
CLASS_ONLY_FROM = 'displayAsRobustnessAnalysisIcon'


def set_geom(sh, x, y, w, h):
    for k, v in (('x', x), ('y', y), ('width', w), ('height', h)):
        sh.set(k, str(v))
    for p in sh.find(N + 'DiagramElementProperties'):
        if p.get('name') in ('x', 'y', 'width', 'height'):
            p.set('value', str({'x': x, 'y': y, 'width': w, 'height': h}[p.get('name')]))


def shape_common(sh, sid, mid, name, shape_type):
    sh.set('id', sid)
    sh.set('model', mid)
    sh.set('name', name)
    sh.set('shapeType', shape_type)
    zorder[0] += 1
    sh.set('zorder', str(zorder[0]))
    for p in sh.find(N + 'DiagramElementProperties'):
        if p.get('name') == 'zOrder':
            p.set('value', str(zorder[0]))
        if p.get('name') == 'metaModelElement':
            set_ref(p, mid)


def class_shape(alias):
    c = classes[alias]
    sh = copy.deepcopy(T['classShape'])
    shape_common(sh, SID[alias], MID[alias], c['name'], 'Class')
    x, y, w, h = bbox[alias]
    set_geom(sh, int(round(x)), int(round(y)), int(round(w)), int(round(h)))
    cap = sh.find(N + 'Caption')
    cap.set('width', str(int(round(w))))
    return sh


def package_shape(alias):
    p = packages[alias]
    sh = copy.deepcopy(T['classShape'])
    dep = sh.find(N + 'DiagramElementProperties')
    drop = False
    for q in list(dep):
        if q.get('name') == CLASS_ONLY_FROM:
            drop = True
        if drop:
            dep.remove(q)
    cf = sh.find(N + 'CompartmentFont')
    if cf is not None:
        sh.remove(cf)
    shape_common(sh, SID[alias], MID[alias], p['name'], 'Package')
    x, y, w, h = bbox[alias]
    set_geom(sh, int(round(x)), int(round(y)), int(round(w)), int(round(h)))
    for q in dep:
        if q.get('name') == 'requestResetCaption':
            q.set('value', 'true')
    cap = sh.find(N + 'Caption')
    cap.set('side', 'InsideNorth')
    cap.set('width', str(int(round(w))))
    kids = ET.Element(N + 'ChildShapes')
    for ch in p['children']:
        kids.append(package_shape(ch))
    for c in p['classes']:
        kids.append(class_shape(c))
    fill = sh.find(N + 'FillColor')
    idx = list(sh).index(fill)
    sh.insert(idx, kids)          # thứ tự giống export thật: ... Caption, ChildShapes, FillColor
    return sh


for a in top_pkgs:
    shapes_el.append(package_shape(a))

conns_el = ET.SubElement(diag, N + 'Connectors')
for rel in relations:
    if rel['kind'] == 'Composition':
        cn = copy.deepcopy(T['connAssociation'])
        stype = 'Association'
    else:
        cn = copy.deepcopy(T['connGeneralization'])
        stype = rel['kind']
    pts = rel['points']
    if rel['kind'] == 'Realization':
        pts = list(reversed(pts))       # nối từ shape "from" của VP (interface) sang class
    f, t = rel['vp_from'], rel['vp_to']
    cn.set('id', rel['sid'])
    cn.set('model', rel['mid'])
    cn.set('shapeType', stype)
    cn.set('from', SID[f])
    cn.set('to', SID[t])
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    bx, by, bw, bh = min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)
    zorder[0] += 1
    cn.set('zorder', str(zorder[0]))
    for k, v in (('x', bx), ('y', by), ('width', bw), ('height', bh)):
        cn.set(k, str(v))
    for p in cn.find(N + 'DiagramElementProperties'):
        n = p.get('name')
        if n == 'zOrder':
            p.set('value', str(zorder[0]))
        elif n == 'metaModelElement':
            set_ref(p, rel['mid'])
        elif n in ('x', 'y', 'width', 'height'):
            p.set('value', str({'x': bx, 'y': by, 'width': bw, 'height': bh}[n]))
        elif n == 'creatorDiagramType':
            p.set('value', 'ClassDiagram')
    cap = cn.find(N + 'Caption')
    if id(rel) in label_pos:
        lx, ly = label_pos[id(rel)]
        cap.set('x', str(int(lx)))
        cap.set('y', str(int(ly) - 12))
        cap.set('width', '110')
        cap.set('height', '15')
    else:
        mid_pt = pts[len(pts) // 2]
        cap.set('x', str(mid_pt[0]))
        cap.set('y', str(mid_pt[1]))
    pe = cn.find(N + 'Points')
    for c in list(pe):
        pe.remove(c)
    for x, y in pts:
        ET.SubElement(pe, N + 'Point', {'x': str(x), 'y': str(y)})
    conns_el.append(cn)

# ---------------------------------------------------------------- 7. ghép file
root = ET.Element(N + 'Project', dict(sroot.attrib))
root.set('name', 'Online Order & Checkout')
root.set('author', '')
root.append(copy.deepcopy(sroot.find(N + 'ProjectInfo')))
root.append(models_el)
diags = ET.SubElement(root, N + 'Diagrams')
diags.append(diag)
ET.indent(root, space='  ')
ET.ElementTree(root).write(OUT, encoding='utf-8', xml_declaration=True)

n_attr = sum(1 for c in classes.values() for m in c['members'] if m['kind'] == 'attr')
n_op = sum(1 for c in classes.values() for m in c['members'] if m['kind'] == 'op')
n_par = sum(len(m['params']) for c in classes.values() for m in c['members'] if m['kind'] == 'op')
print('packages', len(packages), 'classes', len(classes), 'interfaces',
      sum(c['interface'] for c in classes.values()), 'attrs', n_attr, 'ops', n_op, 'params', n_par)
print('relations', {k: sum(r['kind'] == k for r in relations) for k in ('Dependency', 'Realization', 'Composition')})
