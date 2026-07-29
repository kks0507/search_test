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
import copy, os, sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hwpxlib import *          # noqa
import content_v2 as C

BASE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(BASE)
SRC = os.path.join(REPO, "산출물", "의뢰자 제시 기준_규격서(BIBLO 도서검색 v1.0).hwpx")
FIG = os.path.join(REPO, "assets", "시험구성도_v2.png")
OUT = os.path.join(REPO, "산출물", "의뢰자 제시 기준_규격서(BIBLO Search Engine v1.0).hwpx")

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


# ═══════════════════════════════════════════════ 빌드
def build():
    work = os.path.join(BASE, "w_v2")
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
    put(cells_of(rows_of(cfg)[1])[0], C.CONFIG_DESC)
    fit(cfg)

    # ---- 2. 신청제품 정보 : 1행 그대로 ------------------------------
    t2 = find_tbls(ch[7])[0]
    grow(t2, C.PRODUCT_INFO)
    fit(t2)

    # ---- 3. 신청제품 구성 : 선행문장 + 3행 → 17행 -------------------
    lead = []
    for line in C.COMPOSITION_LEAD:
        p = copy.deepcopy(ch[10])
        put_para(p, line)
        lead.append(p)
    t3 = find_tbls(ch[11])[0]
    grow(t3, [[a, b] for a, b in C.COMPOSITION])
    fit(t3)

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
        six += [head, body, copy.deepcopy(tpl_gap)]

    # ---- 말미 : 날짜만 공란 ----------------------------------------
    tail = ch[56]
    for t in tail.iter():
        if L(t) == 't' and t.text:
            t.text = t.text.replace("7월", "     월").replace("28일", "     일")

    # ---- 재조립 : 6장 여분 절(6.1 상위표·1-6·1-7·6.2·6.3) 제거 ------
    new = ch[0:10] + lead + ch[11:29] + six + [tail] + ch[57:]
    for x in list(root):
        root.remove(x)
    for x in new:
        root.append(x)

    write_section(tree, secp, decl, roottag)
    reset_caret(work)
    pack(work, OUT, order)
    patch_zip_headers(OUT, zip_header_meta(SRC))
    return OUT


if __name__ == "__main__":
    out = build()
    print("OK ->", out, os.path.getsize(out), "bytes")
