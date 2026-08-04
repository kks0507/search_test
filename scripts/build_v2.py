# -*- coding: utf-8 -*-
"""규격서 v2 = v1 제출본 복제본에 텍스트만 채워 넣는다.

원칙 — 문서를 다시 짓지 않는다.
  · 표·프레임·열 폭·글자 크기·자간·정렬은 v1 그대로 둔다. 셀 안 글자만 바꾼다.
  · 표를 새로 만들지 않는다. 중첩 표도 만들지 않는다. (시험데이터는 v1 처럼 텍스트 줄)
  · 행 수가 그대로인 표(표지·1·2·4·5장)는 순수 텍스트 교체다.
  · 행 수가 달라지는 곳만 원본 행을 복제해 늘린다 — 3장(3→17행), 6장 항목 수(10→5개 표).
  · 행 높이는 내용에 맞춰 다시 계산한다. 안 하면 글이 셀 밖으로 흘러 아래를 덮는다.

  셀 텍스트 → content_v2.py       검증 → verify_v2.py / geom.py
"""
import copy, os, re, sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hwpxlib import *          # noqa
import content_v2 as C
import content_ext as E

BASE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(BASE)
SRC = os.path.join(REPO, "산출물", "의뢰자 제시 기준_규격서(BIBLO 도서검색 v1.0).hwpx")
FIG = os.path.join(REPO, "assets", "시험구성도_v3.png")   # KGcT 지시(08-04) : v1 형식 복귀
OUT = os.path.join(REPO, "산출물", "[텐소프트웍스] 의뢰자 제시 기준 규격서_0804_평면.hwpx")
BASELINE = os.path.join(REPO, "산출물", "_기준본", "규격서v2_기준본.hwpx")
OUT_EXT = os.path.join(REPO, "산출물", "_폐기_확장본.hwpx")

LINE_H = 1980
PAD = 900


# ─────────────────────────────────────────── 행 높이 (내용에 맞춰 재계산)
def cell_h(tc):
    sl = tc.find(qp('subList'))
    if sl is None:
        return LINE_H
    h = 0
    for p in kids(sl, 'p'):
        lsa = p.find(qp('linesegarray'))
        n = len(kids(lsa, 'lineseg')) if lsa is not None else 1
        h += max(1, n) * LINE_H
    return h or LINE_H


def fit(tbl):
    total = 0
    for i, tr in enumerate(rows_of(tbl)):
        tcs = cells_of(tr)
        if not tcs:
            continue
        h = PAD + max(cell_h(tc) for tc in tcs)
        for tc in tcs:
            a = tc.find(qp('cellAddr'))
            if a is not None:
                a.set('rowAddr', str(i))
            sz = tc.find(qp('cellSz'))
            if sz is not None:
                sz.set('height', str(h))
        total += h
    sz = tbl.find(qp('sz'))
    if sz is not None:
        sz.set('height', str(total))


# ─────────────────────────────────────────── 셀 채우기
def scrub(el):
    """<hp:t> 안의 자식 요소를 지운다.

    v1 템플릿은 <hp:t>○ 새 글<hp:markpenBegin/>· v1 원문<hp:markpenEnd/></hp:t> 처럼
    자식 요소의 '꼬리 텍스트'로 원문을 품고 있다. set_cell 은 t.text 만 바꾸므로
    지우지 않으면 v1 원문이 유령처럼 같이 찍힌다."""
    for t in el.iter():
        if L(t) == 't':
            for c in list(t):
                t.remove(c)              # 자식 제거 = 그 tail 텍스트도 함께 사라짐


def put(tc, lines):
    """셀 텍스트 교체. 문단 서식(정렬·글자 크기·자간)은 원본 첫 문단을 그대로 복제해 유지."""
    set_cell(tc, lines if isinstance(lines, list) else [lines])
    scrub(tc)


def put_para(p, text):
    set_ptext(p, text)
    scrub(p)


def text_line(tmpl, text):
    """빈/본문 문단을 복제해 한 줄짜리 텍스트 문단을 만든다."""
    p = copy.deepcopy(tmpl)
    runs = kids(p, 'run')
    if runs and not [x for x in runs[0] if L(x) == 't']:
        ET.SubElement(runs[0], qp('t'))
    put_para(p, text)
    return p


def grow(tbl, data_rows, start=1):
    """헤더 아래 행을 data_rows 로 재구성. 원본 행 서식을 위치별로 재사용한다."""
    trs = rows_of(tbl)
    orig = trs[start:]
    if not orig:
        return
    last, mids = orig[-1], (orig[:-1] or orig)
    for t in orig:
        tbl.remove(t)
    n = len(data_rows)
    for k, row in enumerate(data_rows):
        tr = copy.deepcopy(last if k == n - 1 else mids[min(k, len(mids) - 1)])
        for j, tc in enumerate(cells_of(tr)):
            put(tc, row[j] if j < len(row) else '')
        if k == n - 1:
            for tc, ref in zip(cells_of(tr), cells_of(last)):
                b = ref.get('borderFillIDRef')
                if b is not None:
                    tc.set('borderFillIDRef', b)
        tbl.append(tr)
    tbl.set('rowCnt', str(n + start))



def clone_table(src_para, rows, head=None, widths=None):
    """v1 의 기존 표 문단을 복제해 새 표를 만든다. 새 서식을 만들지 않는다."""
    p = copy.deepcopy(src_para)
    reid(p)
    t = find_tbls(p)[0]
    if widths:
        rescale_cols(t, widths)
    if head:
        for j, hv in enumerate(cells_of(rows_of(t)[0])):
            if j < len(head):
                put(hv, head[j])
    grow(t, rows)
    fit(t)
    return p


def rescale_cols(tbl, widths):
    """열 폭 조정 — 표 전체 폭(=쪽 폭)은 유지한다."""
    for tr in rows_of(tbl):
        for j, tc in enumerate(cells_of(tr)):
            if j < len(widths):
                sz = tc.find(qp('cellSz'))
                if sz is not None:
                    sz.set('width', str(widths[j]))
    sz = tbl.find(qp('sz'))
    if sz is not None:
        sz.set('width', str(sum(widths)))


def label_rows(tbl):
    """2열 표의 (정규화 라벨 -> 행) 사전."""
    out = {}
    for tr in rows_of(tbl):
        tcs = cells_of(tr)
        if len(tcs) >= 2:
            out[''.join(cell_text(tcs[0]).split())] = tr
    return out


# ─────────────────────────────────────────── 6장 항목 텍스트 조립
def precond_lines(spec):
    """v1 의 9행 구성에 맞춘 사전조건 칸 — 네트워크 구성 + 색인 상태 + 초기화."""
    cond = [x for x in spec["cond"] if not x.lstrip().startswith("○ 질의어")]
    return list(C.NET_LINES) + cond


PAGE_BODY = 70014      # 84 188 − 위아래 여백 4 252×2 − 머리말·꼬리말 2 835×2
# 표 쪼개기는 기본 끄기. 표가 '부동 개체'였을 때 쪽 경계에서 잘리는 걸 막으려고 넣었는데,
# '글자처럼 취급'으로 바꿔 근본 원인이 사라진 뒤로는 해만 된다.
# 조각이 한 쪽 크기라 남은 공간에 못 들어가고 통째로 다음 쪽으로 점프 → 쪽마다 20~70% 공백.
# 한글이 pageBreak=TABLE 로 행·셀 경계에서 알아서 나누게 두는 편이 공간 효율이 훨씬 낫다.
CHUNK_LIMIT = None


def split_tall_tables(children, limit=CHUNK_LIMIT):
    if not limit:                                     # 기본 : 쪼개지 않는다
        return list(children), []
    """한 쪽에 안 들어가는 표를 여러 표로 쪼갠다. 머리글 행은 조각마다 반복한다.

    쪽 사용 높이가 70 014 인데 3장 표 109 260, 6장 항목표 121 860~157 500 이라
    쪽 경계에 걸린다. 표를 쪼개 두면 한글이 표를 나누지 못해도 조각째로 다음 쪽에
    넘어갈 뿐 내용이 잘려 사라지지 않는다.

    가장 큰 단일 행이 54 360 이라 모든 행이 한 쪽에 들어간다 — 쪼개기가 성립한다.
    두 번째 조각부터는 바로 앞 절 제목을 복제해 '(계속)' 을 붙인다. 조각만 보면
    어느 시험항목의 연속인지 알 수 없어 시험원이 헷갈린다.
    """
    HEAD_RE = re.compile(r'^\s*\d+(\.\d+)*\.?\s')
    out, log = [], []
    last_head = None                                  # 가장 최근 절 제목 문단
    for node in children:
        tbls = [t for t in node.iter() if L(t) == 'tbl']
        if not tbls:
            txt = ''.join(x.text or '' for x in node.iter() if L(x) == 't').strip()
            if txt and HEAD_RE.match(txt) and len(txt) < 40:
                last_head = (node, txt)
            out.append(node)
            continue
        sz = tbls[0].find(qp('sz'))
        if sz is None or any(L(x) == 'pic' for x in tbls[0].iter()):
            out.append(node)
            continue
        h = int(sz.get('height'))
        if h <= limit:
            out.append(node)
            continue

        tbl = tbls[0]
        trs = rows_of(tbl)
        header, last = trs[0], trs[-1]
        hh = int(cells_of(header)[0].find(qp('cellSz')).get('height'))

        chunks, cur, acc = [], [], hh
        for tr in trs[1:]:
            rh = int(cells_of(tr)[0].find(qp('cellSz')).get('height'))
            if cur and acc + rh > limit:
                chunks.append(cur)
                cur, acc = [], hh
            cur.append(tr)
            acc += rh
        if cur:
            chunks.append(cur)

        label = cell_text(cells_of(trs[1])[1])[:20].replace('\n', ' ') if len(trs) > 1 else ''
        for ci, chunk in enumerate(chunks):
            if ci and last_head is not None:           # 2번째 조각부터 '(계속)' 제목
                hp = copy.deepcopy(last_head[0])
                put_para(hp, "  %s (계속)  " % last_head[1].strip())
                out.append(hp)
            p = copy.deepcopy(node)
            reid(p)
            t = find_tbls(p)[0]
            for tr in list(rows_of(t)):
                t.remove(tr)
            t.append(copy.deepcopy(header))
            for tr in chunk:
                t.append(copy.deepcopy(tr))
            t.set('rowCnt', str(len(chunk) + 1))
            for tc, ref in zip(cells_of(rows_of(t)[-1]), cells_of(last)):   # 아래 테두리
                b = ref.get('borderFillIDRef')
                if b is not None:
                    tc.set('borderFillIDRef', b)
            fit(t)
            out.append(p)
        log.append((h, len(chunks), label))
    return out, log


def table_layout(root):
    """본문 표: 글자처럼 취급 ON + 쪽 경계에서 '셀 단위로 나눔'.

    쪽 사용 높이는 70 014 (84 188 − 위아래 여백 4 252×2 − 머리말·꼬리말 2 835×2).
    v1 의 최대 표는 68 961 이라 **한 번도 쪽을 넘은 적이 없다** — v1 설정은 검증된 바가 없다.
    v2 는 3장 109 260, 6장 항목표 121 860~157 500 이라 반드시 나뉘어야 한다.

    글자처럼 취급을 해제(부동 개체)하면 표가 본문 흐름에서 빠져 **쪽 경계에서 잘리고
    남은 행이 사라진다** (2026-07-29 실측 확인). 부동 개체는 통째로 배치되기 때문이다.
    한 쪽을 넘는 표의 유일한 실제 사례인 KGcT 시험의뢰서 양식(70 917)도 글자처럼 취급이다.

    제외 : 머리말/꼬리말 안의 표(쪽마다 반복되므로 별도 규칙)
           그림이 든 표(1.1 시험구성도 — 43 380 으로 한 쪽에 들어감, v1 설정 유지)
    """
    parent = {c: p for p in root.iter() for c in p}
    changed = []
    for i, tbl in enumerate(x for x in root.iter() if L(x) == 'tbl'):
        chain, n = [], parent.get(tbl)
        while n is not None:
            chain.append(L(n))
            n = parent.get(n)
        if {'header', 'footer', 'masterPage'} & set(chain):
            continue
        pos = tbl.find(qp('pos'))
        if pos is None:
            continue
        # 그림 든 표도 본문 흐름에 넣는다. 부동 개체로 두면 53 280 짜리 강체가 되어
        # 남은 공간에 못 들어가고 통째로 점프한다. 다만 그림이 잘리면 안 되므로
        # 셀 경계까지만 나눈다(CELL) — 그림 행은 통째로, 설명 행은 이어서.
        has_pic = any(L(x) == 'pic' for x in tbl.iter())
        before = (pos.get('treatAsChar'), tbl.get('pageBreak'))
        pos.set('treatAsChar', '1')
        tbl.set('pageBreak', 'CELL' if has_pic else 'TABLE')
        if before != (pos.get('treatAsChar'), tbl.get('pageBreak')):
            changed.append((i, before))
    return changed


# ═══════════════════════════════════════════════ 빌드
def build(variant=False):
    """variant=True 면 확장본 — KGcT 양식에 없는 2.1·2.2 절을 추가한다."""
    out_path = OUT_EXT if variant else OUT
    work = os.path.join(BASE, "w_v2_ext" if variant else "w_v2")
    order = unpack(SRC, work)
    secp = os.path.join(work, "Contents", "section0.xml")
    decl, roottag = root_start_tag(secp)
    tree = ET.parse(secp)
    root = tree.getroot()
    ch = list(root)

    # ---- 표지 : 행 수 그대로, 글자만 -------------------------------
    tb = find_tbls(ch[0])
    for t in tb[0].iter():
        if L(t) == 't' and t.text:
            t.text = t.text.replace(")/( 총 8 )", ")/( 총     )")
    r = rows_of(tb[1])
    for (ri, ci), key in (((1, 2), "담당자"), ((1, 4), "전화"), ((2, 1), "휴대폰"),
                          ((3, 1), "업체명"), ((3, 3), "팩스"), ((4, 1), "메일주소"),
                          ((5, 1), "제품명"), ((5, 3), "항목수"),
                          ((6, 1), "시험장소"), ((6, 3), "소재지")):
        put(cells_of(r[ri])[ci], C.COVER[key])
    fit(tb[1])

    # ---- 1. 시험구성 : 그림 + 설명 ---------------------------------
    if os.path.exists(FIG):
        bmp = os.path.join(work, "BinData", "image1.bmp")
        pw, ph = png_to_bmp(FIG, bmp, max_w=1440)
        pics = [x for x in ch[5].iter() if L(x) == 'pic']
        replace_picture(pics[0], pw, ph, disp_w=45300, name="시험구성도.bmp")
    cfg = find_tbls(ch[5])[0]
    put(cells_of(rows_of(cfg)[1])[0], C.CONFIG_DESC + (E.FIG_CAPTION if variant else []))
    fit(cfg)

    ext1 = []
    if variant:
        h12 = copy.deepcopy(ch[19]); put_para(h12, E.HEAD_12); ext1.append(h12)
        ext1.append(clone_table(ch[17], E.EQUIP))          # 5장 개요 표(구분|내용) 서식
        ext1.append(copy.deepcopy(ch[18]))

    # ---- 2. 신청제품 정보 : 1행 그대로 ------------------------------
    t2 = find_tbls(ch[7])[0]
    grow(t2, C.PRODUCT_INFO)
    fit(t2)

    # ---- 2.1 · 2.2 (확장본 전용) -----------------------------------
    #      KGcT 양식에는 없는 절이다. 표를 새로 만들지 않고 v1 의 기존 서식만 빌린다.
    #      2.1 은 불릿 문단(3장 선행문장 서식), 2.2 는 5장 개요 표(구분|내용) 서식.
    ext = []
    if variant:
        h21 = copy.deepcopy(ch[19]); put_para(h21, E.HEAD_21); ext.append(h21)
        ext.append(clone_table(ch[23], E.PRODUCT_DETAIL))   # 5.2 표(구분|사양) 서식
        ext.append(copy.deepcopy(ch[18]))
        h22 = copy.deepcopy(ch[19]); put_para(h22, E.HEAD_22); ext.append(h22)
        ext += [text_line(ch[10], x) for x in E.SCOPE_FUNC]
        ext.append(copy.deepcopy(ch[18]))
        h23 = copy.deepcopy(ch[19]); put_para(h23, E.HEAD_23); ext.append(h23)
        ext.append(clone_table(ch[17], E.SCOPE_TARGET))
        ext.append(copy.deepcopy(ch[18]))

    # ---- 3. 신청제품 구성 : 선행문장 + 3행 → 17행 -------------------
    lead = [text_line(ch[10], x) for x in C.COMPOSITION_LEAD]
    if variant:
        lead += [text_line(ch[10], x) for x in E.COMPOSITION_NOTE]
    t3 = find_tbls(ch[11])[0]
    grow(t3, [[a, b] for a, b in C.COMPOSITION])
    fit(t3)

    ext3 = []
    if variant:
        ext3.append(copy.deepcopy(ch[18]))
        h32 = copy.deepcopy(ch[19]); put_para(h32, E.HEAD_32); ext3.append(h32)
        ext3 += [text_line(ch[10], x) for x in E.DATA_FLOW]
        ext3.append(copy.deepcopy(ch[18]))

    # ---- 4. 시험도구 · 5. 시험환경 : 행 수 그대로, 글자만 -----------
    t4 = find_tbls(ch[14])[0]
    grow(t4, C.TOOLS)
    fit(t4)
    t5 = find_tbls(ch[17])[0]
    grow(t5, C.ENV_OVERVIEW)
    fit(t5)
    for hi, ti, head, rows in ((19, 20, C.HEAD_51, C.ENV_51),
                               (22, 23, C.HEAD_52, C.ENV_52),
                               (25, 26, C.HEAD_53, C.ENV_53)):
        put_para(ch[hi], head)
        t = find_tbls(ch[ti])[0]
        grow(t, rows)
        fit(t)

    # ---- 6. 시험항목 : 6.1.1 표를 틀로 5개 --------------------------
    #      v1 의 9행 구성(사전조건·시험데이터 분리)을 그대로 쓴다.
    tpl_head, tpl_body, tpl_gap = ch[31], ch[32], ch[33]
    six = []
    if variant:
        six += [text_line(ch[10], x) for x in E.DESIGN_LEAD]
        six.append(clone_table(ch[14], E.DESIGN_ROWS, head=E.DESIGN_HEAD,
                               widths=[4600, 20500, 21019]))
        six += [text_line(ch[10], x) for x in E.EXCLUDED]
        six.append(copy.deepcopy(ch[33]))
    for spec in C.ITEMS:
        head = copy.deepcopy(tpl_head)
        put_para(head, "  %s  " % spec["title"])
        body = copy.deepcopy(tpl_body)
        reid(body)
        tbl = find_tbls(body)[0]
        by = label_rows(tbl)
        for label, lines in (("시험항목명", [spec["name"]]),
                             ("시험기준", spec["basis"]),
                             ("시험구성", ["○ 시험구성 1"]),
                             ("시험도구", spec["tool"]),
                             ("사전조건", precond_lines(spec)),
                             ("시험데이터", spec["data"]),
                             ("시험방법", spec["method"]),
                             ("예상결과", spec["expect"]),
                             ("시험결과 표기 내용", spec["report"])):
            tr = by.get(''.join(label.split()))
            if tr is None:
                print("  ! 행 없음:", label)
                continue
            put(cells_of(tr)[1], lines)
        fit(tbl)
        six += [head, body]
        if variant:                                  # 항목별 세부 검증기능 표
            n = C.ITEMS.index(spec) + 1
            six.append(text_line(ch[10], E.VERIFY_NOTE))
            six.append(clone_table(ch[14], E.VERIFY[n], head=E.VERIFY_HEAD,
                                   widths=[10500, 13500, 22119]))
        six.append(copy.deepcopy(tpl_gap))

    # ---- 말미 : 날짜만 공란 ----------------------------------------
    tail = ch[56]
    for t in tail.iter():
        if L(t) == 't' and t.text:
            t.text = t.text.replace("7월", "     월").replace("28일", "     일")

    # ---- 재조립 : 6장 여분 절(6.1 상위표·1-6·1-7·6.2·6.3) 제거 ------
    new = (ch[0:6] + ext1 + ch[6:8] + ext + ch[8:10] + lead
           + ch[11:12] + ext3 + ch[12:29] + six + [tail] + ch[57:])
    for x in list(root):
        root.remove(x)
    for x in new:
        root.append(x)

    kids_, log = split_tall_tables(list(root))
    for x in list(root):
        root.remove(x)
    for x in kids_:
        root.append(x)
    for h, n, lbl in log:
        print("  표 분할: %-22s %7d → %d 조각" % (lbl, h, n))

    chg = table_layout(root)
    print("  표 배치 정리: 글자처럼 취급 + 쪽 경계에서 나눔 — %d 개 변경 %s"
          % (len(chg), [c[0] for c in chg]))

    write_section(tree, secp, decl, roottag)
    reset_caret(work)
    pack(work, out_path, order)
    patch_zip_headers(out_path, zip_header_meta(SRC))
    return out_path


if __name__ == "__main__":
    # 기준본은 분기 기준이라 어떤 경우에도 덮어쓰지 않는다
    if os.path.abspath(OUT) == os.path.abspath(BASELINE):
        raise SystemExit("출력 경로가 기준본이다. 중단.")
    import baseline
    baseline.check(verbose=False)          # 기준본이 훼손됐으면 빌드 자체를 막는다
    # --확장본 은 2026-08-04 KGcT 피드백으로 폐기 (시험 안 한 기능 기재 불가 — KOLAS 원칙)
    variant = "--확장본" in sys.argv or "--ext" in sys.argv
    if variant:
        raise SystemExit("확장본은 폐기됨 — 11_KGcT_2차피드백_대응전략.md §1-③ 참조")
    out = build(variant)
    print("OK ->", out, os.path.getsize(out), "bytes")
