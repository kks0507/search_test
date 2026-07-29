# -*- coding: utf-8 -*-
"""HWPX 편집 공용 라이브러리 — 샘플 양식을 그대로 두고 텍스트/행만 교체한다."""
import copy, os, re, shutil, subprocess, zipfile
import xml.etree.ElementTree as ET

NS_P = "http://www.hancom.co.kr/hwpml/2011/paragraph"
NS_S = "http://www.hancom.co.kr/hwpml/2011/section"
NS_C = "http://www.hancom.co.kr/hwpml/2011/core"

for pfx, uri in (("hp", NS_P), ("hs", NS_S), ("hc", NS_C)):
    ET.register_namespace(pfx, uri)


def L(e):
    return e.tag.split('}')[-1]


def qp(tag):
    return "{%s}%s" % (NS_P, tag)


def qc(tag):
    return "{%s}%s" % (NS_C, tag)


def kids(e, tag):
    return [x for x in e if L(x) == tag]


# ---------------------------------------------------------------- 셀 텍스트
DROP_LINESEG = False          # True 로 두면 linesegarray 를 통째로 제거(대안 방식)


def rebuild_linesegs(p, text):
    """문단의 줄 정보(linesegarray)를 새 텍스트 길이에 맞춰 다시 만든다.

    한글은 저장된 lineseg 를 그대로 믿고 그린다. 그래서
      · lineseg 의 textpos 가 새 글자 수를 넘으면  → '문서 변조' 로 판정
      · 긴 텍스트를 lineseg 1개에 담으면          → 한 줄로 보고 장평을 눌러 겹쳐 그림
    둘 다 피하려면 줄 수를 새로 계산해 lineseg 를 그만큼 만들어야 한다.
    한 줄에 들어가는 글자 수는 horzsize / vertsize (한글 전각 기준)로 잡는다.
    반환값은 표시 줄 수 — 셀 높이 계산에 쓴다."""
    lsa = p.find(qp('linesegarray'))
    if lsa is None:
        return 1
    segs = kids(lsa, 'lineseg')
    if not segs:
        return 1
    base = segs[0]
    for s in segs[1:]:
        lsa.remove(s)
    if DROP_LINESEG:
        p.remove(lsa)
        return 1
    base.set('textpos', '0')
    base.set('vertpos', '0')
    try:
        hs = int(base.get('horzsize') or 0)
        vs = int(base.get('vertsize') or 1000)
        sp = int(base.get('spacing') or 0)
    except ValueError:
        return 1
    if hs <= 0 or vs <= 0:
        return 1
    cap = hs / float(vs)                         # 한 줄 용량(전각 글자 환산)
    # 글자별 폭 : 한글·한자·전각기호 1.0, 그 외 0.5
    w = [1.0 if (0x1100 <= ord(c) <= 0x11FF or 0x2E80 <= ord(c) <= 0xA4CF
                 or 0xAC00 <= ord(c) <= 0xD7A3 or 0xF900 <= ord(c) <= 0xFAFF
                 or 0xFF00 <= ord(c) <= 0xFF60) else 0.5 for c in text]
    breaks, acc = [0], 0.0
    for i, ww in enumerate(w):
        if acc + ww > cap:
            breaks.append(i)
            acc = ww
        else:
            acc += ww
    for i, tp in enumerate(breaks[1:], start=1):
        s = copy.deepcopy(base)
        s.set('textpos', str(tp))
        s.set('vertpos', str(i * (vs + sp)))
        lsa.append(s)
    return len(breaks)


def set_cell(tc, lines):
    """셀의 subList 를 lines(문자열 리스트)로 재작성. 문단 서식은 원본 첫 문단을 복제해 유지."""
    sl = tc.find(qp('subList'))
    ps = kids(sl, 'p')
    if not ps:
        return
    tmpl = copy.deepcopy(ps[0])
    runs = kids(tmpl, 'run')
    if not runs:
        return
    keep = runs[0]
    for r in runs[1:]:
        tmpl.remove(r)
    seen_t = False
    for ch in list(keep):
        if L(ch) == 't' and not seen_t:
            seen_t = True
            continue
        keep.remove(ch)          # 두 번째 이후 <hp:t> 및 ctrl/필드 제거
    if not seen_t:
        ET.SubElement(keep, qp('t'))
    for p in ps:
        sl.remove(p)
    shown = 0
    for line in (lines if lines else ['']):
        p = copy.deepcopy(tmpl)
        p.find(qp('run')).find(qp('t')).text = line
        shown += rebuild_linesegs(p, line)
        sl.append(p)
    return shown


def cell_text(tc):
    out = []
    for sl in kids(tc, 'subList'):
        for p in kids(sl, 'p'):
            out.append(''.join(t.text or '' for t in p.iter() if L(t) == 't'))
    return '\n'.join(out)


def set_ptext(p, text):
    ts = [x for x in p.iter() if L(x) == 't']
    if not ts:
        return
    ts[0].text = text
    for t in ts[1:]:
        t.text = ''
    rebuild_linesegs(p, text)


# ---------------------------------------------------------------- 표
def rows_of(tbl):
    return kids(tbl, 'tr')


def cells_of(tr):
    return kids(tr, 'tc')


def find_tbls(el):
    return [x for x in el.iter() if L(x) == 'tbl']


LINE_H = 1980            # vertsize(1100) + spacing(880) — 원본 실측값


def _row_height(nlines):
    return 900 + LINE_H * max(1, nlines)


def _set_row(tr, idx, height):
    for tc in cells_of(tr):
        a = tc.find(qp('cellAddr'))
        if a is not None:
            a.set('rowAddr', str(idx))
        sz = tc.find(qp('cellSz'))
        if sz is not None and height is not None:
            sz.set('height', str(height))


def _apply_borderfill(tr, ref_tr):
    for tc, ref in zip(cells_of(tr), cells_of(ref_tr)):
        b = ref.get('borderFillIDRef')
        if b is not None:
            tc.set('borderFillIDRef', b)


def rebuild_2col(tbl, rows, keep_header=True, fallback='시험절차 및 방법'):
    """2열 표(구분|내용)를 rows=[(라벨, [줄...]), ...] 로 재구성.

    원본은 행마다 정렬(CENTER/JUSTIFY/LEFT)과 테두리가 다르다. 한 행을 복제해
    전체에 쓰면 정렬이 뭉개지므로, **같은 라벨의 원본 행을 찾아 그 행을 재사용**한다.
    라벨이 원본에 없으면 fallback 행(보통 긴 서술용 JUSTIFY 행)을 쓴다.
    표의 마지막 행은 아래 테두리가 다르므로 원본 마지막 행의 테두리를 입힌다."""
    trs = rows_of(tbl)
    start = 1 if keep_header else 0
    orig = trs[start:]
    if not orig:
        return
    def key(x):
        return ''.join(x.split())          # '시험항목 명' 과 '시험항목명' 을 같게 본다
    by_label = {}
    for t in orig:
        by_label.setdefault(key(cell_text(cells_of(t)[0])), t)
    last = orig[-1]
    total = 0
    if keep_header:
        hsz = cells_of(trs[0])[0].find(qp('cellSz'))
        total += int(hsz.get('height')) if hsz is not None else 2361
    for t in orig:
        tbl.remove(t)
    n = len(rows)
    for k, (label, lines) in enumerate(rows):
        i = start + k
        src = by_label.get(key(label))
        if src is None:
            src = by_label.get(key(fallback)) or orig[min(k, len(orig) - 1)]
        tr = copy.deepcopy(src)
        tcs = cells_of(tr)
        a = set_cell(tcs[0], [label])
        b = set_cell(tcs[1], lines)
        if k == n - 1:
            _apply_borderfill(tr, last)
        h = _row_height(max(a or 1, b or 1))
        _set_row(tr, i, h)
        tbl.append(tr)
        total += h
    tbl.set('rowCnt', str(n + start))
    sz = tbl.find(qp('sz'))
    if sz is not None:
        sz.set('height', str(total))


def fill_grid(tbl, data_rows, start=1):
    """헤더는 두고 그 아래를 data_rows(각 셀은 줄 리스트)로 재구성.
    원본 행 서식을 위치별로 재사용하고, 마지막 행 테두리를 보존한다."""
    trs = rows_of(tbl)
    orig = trs[start:]
    if not orig:
        return
    last = orig[-1]
    mids = orig[:-1] if len(orig) > 1 else orig
    total = 0
    for k in range(start):
        c = cells_of(trs[k])[0].find(qp('cellSz'))
        total += int(c.get('height')) if c is not None else 2361
    for t in orig:
        tbl.remove(t)
    n = len(data_rows)
    for k, row in enumerate(data_rows):
        i = start + k
        src = last if (k == n - 1) else mids[min(k, len(mids) - 1)]
        tr = copy.deepcopy(src)
        tcs = cells_of(tr)
        mx = 1
        for j, tc in enumerate(tcs):
            lines = row[j] if j < len(row) else ['']
            if isinstance(lines, str):
                lines = [lines]
            mx = max(mx, set_cell(tc, lines) or 1)
        if k == n - 1:
            _apply_borderfill(tr, last)
        h = _row_height(mx)
        _set_row(tr, i, h)
        tbl.append(tr)
        total += h
    tbl.set('rowCnt', str(n + start))
    sz = tbl.find(qp('sz'))
    if sz is not None:
        sz.set('height', str(total))


_UID = [1500000000]


def reid(el):
    """복제한 개체(tbl/pic 등)의 id·instId를 새로 부여해 충돌을 막는다."""
    for x in el.iter():
        if L(x) in ('tbl', 'pic', 'container', 'rect', 'line'):
            _UID[0] += 7
            x.set('id', str(_UID[0]))
            if x.get('instid') is not None:
                x.set('instid', str(_UID[0] + 3))
            if x.get('zOrder') is not None:
                x.set('zOrder', str(30 + (_UID[0] % 200)))


# ---------------------------------------------------------------- 그림 교체
def replace_picture(pic, px_w, px_h, disp_w=45300, name='diagram.bmp'):
    """기존 <hp:pic>의 표시 크기를 새 이미지 비율에 맞춰 조정."""
    disp_h = int(round(disp_w * px_h / px_w))
    for tag, w, h in (('orgSz', disp_w, disp_h), ('curSz', disp_w, disp_h),
                      ('imgDim', None, None), ('sz', disp_w, disp_h)):
        el = pic.find(qp(tag))
        if el is None:
            continue
        if tag == 'imgDim':
            el.set('dimwidth', str(disp_w))
            el.set('dimheight', str(disp_h))
        else:
            el.set('width', str(w))
            el.set('height', str(h))
    ri = pic.find(qp('rotationInfo'))
    if ri is not None:
        ri.set('centerX', str(disp_w // 2))
        ri.set('centerY', str(disp_h // 2))
    rend = pic.find(qp('renderingInfo'))
    if rend is not None:
        sca = rend.find(qc('scaMatrix'))
        if sca is not None:
            sca.set('e1', '1')
            sca.set('e5', '1')
    rect = pic.find(qp('imgRect'))
    if rect is not None:
        pts = [(0, 0), (disp_w, 0), (disp_w, disp_h), (0, disp_h)]
        for i, (x, y) in enumerate(pts):
            pt = rect.find(qc('pt%d' % i))
            if pt is not None:
                pt.set('x', str(x))
                pt.set('y', str(y))
    clip = pic.find(qp('imgClip'))
    if clip is not None:
        clip.set('left', '0')
        clip.set('top', '0')
        clip.set('right', str(disp_w))
        clip.set('bottom', str(disp_h))
    cm = pic.find(qp('shapeComment'))
    if cm is not None:
        cm.text = ("그림입니다.\n원본 그림의 이름: %s\n원본 그림의 크기: 가로 %dpixel, 세로 %dpixel"
                   % (name, px_w, px_h))


# ---------------------------------------------------------------- 패키징
def unpack(src, dst):
    """압축을 풀면서 원본 zip 의 엔트리 순서·압축방식을 함께 돌려준다."""
    if os.path.isdir(dst):
        shutil.rmtree(dst)
    os.makedirs(dst)
    with zipfile.ZipFile(src) as z:
        order = [(i.filename, i.compress_type) for i in z.infolist()]
        z.extractall(dst)
    return order


def pack(srcdir, out, order=None):
    """원본과 동일한 엔트리 순서·압축방식으로 다시 묶는다.
    한글은 패키지 형태가 원본과 어긋나면 '손상되었거나 변조' 로 판정한다."""
    if os.path.exists(out):
        os.remove(out)
    present = []
    for root, _, files in os.walk(srcdir):
        for f in files:
            present.append(os.path.relpath(os.path.join(root, f), srcdir))
    seq = []
    seen = set()
    for name, ctype in (order or []):
        if name in present:
            seq.append((name, ctype))
            seen.add(name)
    for name in sorted(present):
        if name not in seen:
            seq.append((name, zipfile.ZIP_DEFLATED))
    with zipfile.ZipFile(out, 'w') as z:
        for name, ctype in seq:
            zi = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_STORED if name == 'mimetype' else ctype
            zi.external_attr = 0o600 << 16
            with open(os.path.join(srcdir, name), 'rb') as fh:
                z.writestr(zi, fh.read())
    return out



def reset_caret(work):
    """settings.xml 의 캐럿 위치를 문서 맨 앞으로 되돌린다.
    문단 수가 바뀌면 원본 paraIDRef 가 범위를 벗어나 한글이 로드에 실패한다."""
    sp = os.path.join(work, 'settings.xml')
    if not os.path.exists(sp):
        return
    with open(sp, encoding='utf-8') as f:
        s = f.read()
    s = re.sub(r'(<ha:CaretPosition\s+listIDRef=")[^"]*(".*?paraIDRef=")[^"]*(".*?pos=")[^"]*(")',
               r'\g<1>0\g<2>0\g<3>0\4', s)
    with open(sp, 'w', encoding='utf-8', newline='') as f:
        f.write(s)


def zip_header_meta(src):
    """원본 zip 의 엔트리별 헤더 필드(플래그·작성버전·시스템·외부속성)를 뜬다."""
    meta = {}
    with zipfile.ZipFile(src) as z:
        for i in z.infolist():
            meta[i.filename] = (i.flag_bits, i.create_version, i.create_system, i.external_attr)
    return meta


def patch_zip_headers(path, meta):
    """중앙 디렉터리와 로컬 헤더의 필드를 원본과 동일하게 되돌린다."""
    data = bytearray(open(path, 'rb').read())
    eo = data.rfind(b'PK\x05\x06')
    if eo < 0:
        return
    n = int.from_bytes(data[eo + 10:eo + 12], 'little')
    off = int.from_bytes(data[eo + 16:eo + 20], 'little')
    i = off
    for _ in range(n):
        if data[i:i + 4] != b'PK\x01\x02':
            break
        nlen = int.from_bytes(data[i + 28:i + 30], 'little')
        elen = int.from_bytes(data[i + 30:i + 32], 'little')
        clen = int.from_bytes(data[i + 32:i + 34], 'little')
        name = bytes(data[i + 46:i + 46 + nlen]).decode('utf-8', 'replace')
        if name in meta:
            fb, cv, cs, ea = meta[name]
            data[i + 4:i + 6] = ((cs << 8) | cv).to_bytes(2, 'little')
            data[i + 8:i + 10] = fb.to_bytes(2, 'little')
            data[i + 38:i + 42] = ea.to_bytes(4, 'little')
            lho = int.from_bytes(data[i + 42:i + 46], 'little')
            if data[lho:lho + 4] == b'PK\x03\x04':
                data[lho + 6:lho + 8] = fb.to_bytes(2, 'little')
        i += 46 + nlen + elen + clen
    open(path, 'wb').write(data)


def png_to_bmp(png, bmp, max_w=1440):
    subprocess.run(['sips', '-s', 'format', 'bmp', '-Z', str(max_w), png, '--out', bmp],
                   check=True, capture_output=True)
    out = subprocess.run(['sips', '-g', 'pixelWidth', '-g', 'pixelHeight', bmp],
                         check=True, capture_output=True, text=True).stdout
    w = h = 0
    for line in out.splitlines():
        if 'pixelWidth' in line:
            w = int(line.split(':')[1])
        if 'pixelHeight' in line:
            h = int(line.split(':')[1])
    return w, h


def root_start_tag(path):
    """원본 XML 의 선언부 + 루트 시작 태그(네임스페이스 선언 전량)를 그대로 떠 온다."""
    with open(path, 'rb') as f:
        head = f.read(4096).decode('utf-8', 'ignore')
    m = re.match(r'(<\?xml[^>]*\?>)\s*(<[^>]+>)', head)
    return m.group(1), m.group(2)


def write_section(tree, path, decl, roottag):
    """ElementTree 직렬화 결과를 원본 표기 규약에 맞춰 되돌린다.
       ① 루트의 네임스페이스 선언 15종 복원  ② '<x />' → '<x/>'  ③ 선언 뒤 개행 제거."""
    body = ET.tostring(tree.getroot(), encoding='unicode')
    body = body[body.index('>') + 1:]          # ET 가 만든 루트 시작 태그 제거
    body = body.replace(' />', '/>')
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(decl + roottag + body)
