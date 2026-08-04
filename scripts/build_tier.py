# -*- coding: utf-8 -*-
"""계층형 버전 생성 — 0731(2차 초안) 사본에 최소 수정만 가한다.

정책 (2026-08-04 확정)
  · 기준 문서 = 0731 2차 초안. 6장 계층형 구조를 그대로 둔다.
  · 0728 KGcT 회신본에서 **1장 시험구성 · 3장 신청제품 구성** 만 가져온다.
  · 그 밖에는 아래 '정리 대상'만 손댄다.

정리 대상
  A. 심사 메모 7건 제거 — 0731 에 KGcT 리뷰 코멘트가 그대로 박혀 있다(제출 불가)
  B. 6.1 상위표 `1-1 ~ 1-5` → `1-1 ~ 1-4`  (실제 세부항목은 4개)
  C. 측정항목 혼재 — `관련도서 발견 과업의 기능 적절성`(8.2.3) 이 기능 정확성(8.2.2)
     롤업 `X = 1 − A/B` 에 섞여 있다 → `관련도서 발견 기능의 정확성` 으로 통일
  D. 예상결과 `X = 1.0` → `X ≥ 0.75`  (B=4 라 X 는 1.0/0.75/0.5/0.25/0 만 가능.
     0.65·0.7 은 나올 수 없는 값이고, 1건 실패 허용선이 곧 0.75 다)
  E. 제품명 통일 — 표지·6.2 에 구 제품명 `BIBLO 도서검색 v1.0` 잔존
  F. 5.1·5.3 제목의 구성요소명 — 3장 교체와 정합
  G. 6.2 시험도구 `해당 사항 없음` → `시험도구 1` (반환시간 측정에 4장 도구를 쓴다)

  평면 버전은 build_v2.py 가 만든다.
"""
import copy, os, sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hwpxlib import *          # noqa
import content_v2 as C
from build_v2 import put, put_para, text_line, grow, fit, table_layout

BASE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(BASE)
SRC = os.path.join(REPO, "산출물", "_원본", "0731_2차초안.hwpx")
FIG = os.path.join(REPO, "assets", "시험구성도_v3.png")
OUT = os.path.join(REPO, "산출물", "[텐소프트웍스] 의뢰자 제시 기준 규격서_0804_계층형.hwpx")

OLD_NAME = "BIBLO 도서검색 v1.0"
NEW_NAME = C.PRODUCT


def strip_memos(root):
    """심사 메모 필드(fieldBegin type=MEMO / fieldEnd) 제거.

    0731 에는 KGcT 리뷰 코멘트 7건이 그대로 박혀 있다 — 제출본에 남으면 안 된다."""
    n = 0
    parents = {c: p for p in root.iter() for c in p}
    kill = [e for e in root.iter()
            if (L(e) == 'fieldBegin' and e.get('type') == 'MEMO') or L(e) == 'fieldEnd']
    for el in kill:
        p = parents.get(el)
        if p is None:
            continue
        p.remove(el)
        n += 1
        gp = parents.get(p)
        if L(p) == 'ctrl' and len(list(p)) == 0 and gp is not None:
            gp.remove(p)
    return n


def repl(el, mapping):
    n = 0
    for t in el.iter():
        if L(t) == 't' and t.text:
            s = t.text
            for a, b in mapping.items():
                if a in s:
                    n += s.count(a)
                    s = s.replace(a, b)
            t.text = s
    return n


def cell_by_label(tbl, label):
    key = ''.join(label.split())
    for tr in rows_of(tbl):
        tcs = cells_of(tr)
        if len(tcs) >= 2 and ''.join(cell_text(tcs[0]).split()) == key:
            return tcs[1]
    return None


def build():
    work = os.path.join(BASE, "w_tier")
    order = unpack(SRC, work)
    secp = os.path.join(work, "Contents", "section0.xml")
    decl, roottag = root_start_tag(secp)
    tree = ET.parse(secp)
    root = tree.getroot()

    # ── A. 심사 메모 제거 ─────────────────────────────────────────
    nm = strip_memos(root)
    ch = list(root)

    # ── 1장 : 구성도 교체 + 설명 교체 (0728 KGcT 승인 문장) ────────
    bmp = os.path.join(work, "BinData", "image1.bmp")
    pw, ph = png_to_bmp(FIG, bmp, max_w=1440)
    pics = [x for x in ch[4].iter() if L(x) == 'pic']
    replace_picture(pics[0], pw, ph, disp_w=45300, name="시험구성도.bmp")
    cfg = find_tbls(ch[4])[0]
    put(cells_of(rows_of(cfg)[1])[0], C.CONFIG_DESC)
    fit(cfg)

    # ── 3장 : 선행문장 4줄 → 1줄, 17행 표 → 구성요소 3행 ──────────
    lead = [text_line(ch[9], x) for x in C.COMPOSITION_LEAD]
    t3 = find_tbls(ch[13])[0]
    grow(t3, [[a, b] for a, b in C.COMPOSITION])
    fit(t3)

    # ── B·C·D. 6.1 상위표 ────────────────────────────────────────
    t61 = find_tbls(ch[31])[0]
    fixed = repl(t61, {
        "1-1 ~ 1-5": "1-1 ~ 1-4",
        "관련도서 발견 과업의 기능 적절성": "관련도서 발견 기능의 정확성",
    })
    exp = cell_by_label(t61, "예상결과")
    if exp is not None:
        put(exp, ["○ 기능 정확성(X) ≥ 0.75",
                  "  - 고려 대상 기능 4 개 중 3 개 이상이 정확하게 동작하면 합격",
                  "  - X 는 1.0 / 0.75 / 0.5 / 0.25 / 0 중 하나로만 산출됨 (B = 4)"])
    fit(t61)

    # ── C. 6.1.4 시험항목명 ──────────────────────────────────────
    t614 = find_tbls(ch[42])[0]
    nm614 = cell_by_label(t614, "시험항목명")
    if nm614 is not None:
        put(nm614, ["관련도서 발견 기능의 정확성"])
    fit(t614)

    # ── G. 6.2 시험도구 ──────────────────────────────────────────
    t62 = find_tbls(ch[45])[0]
    tool = cell_by_label(t62, "시험도구")
    if tool is not None:
        put(tool, ["○ 시험도구 1"])
    fit(t62)

    # ── E·F. 제품명·5.x 제목 ─────────────────────────────────────
    ntxt = repl(root, {
        OLD_NAME: NEW_NAME,
        "5.3 Supabase PostgreSQL(검색 데이터 저장소)":
            "5.3 Supabase PostgreSQL (BIBLO Search Ranking Functions v1.0)",
    })
    # 5.1 제목은 텍스트가 여러 run 으로 쪼개져 있어 문자열 치환이 안 걸린다.
    # 표가 없는 단독 문단이므로 문단째 다시 쓴다.
    for p in root.iter():
        if L(p) != 'p' or find_tbls(p):
            continue
        t = ''.join(x.text or '' for x in p.iter() if L(x) == 't').strip()
        if t.startswith('5.1 EC2'):
            put_para(p, "  5.1 EC2 인스턴스 (BIBLO Search Frontend v1.0, BIBLO Search API v1.0)  ")
            ntxt += 1
            break

    # ── 재조립 : 3장 선행문장 4줄(ch9~12) → lead 로 교체 ──────────
    new = ch[0:9] + lead + ch[13:]
    for x in list(root):
        root.remove(x)
    for x in new:
        root.append(x)

    chg = table_layout(root)
    print("  메모 제거 %d · 6.1 문구 %d · 제품명·제목 %d · 표 배치 %d"
          % (nm, fixed, ntxt, len(chg)))

    write_section(tree, secp, decl, roottag)
    reset_caret(work)
    pack(work, OUT, order)
    patch_zip_headers(OUT, zip_header_meta(SRC))
    return OUT


if __name__ == "__main__":
    out = build()
    print("OK ->", out, os.path.getsize(out), "bytes")
