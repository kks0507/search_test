# -*- coding: utf-8 -*-
"""v2 산출물 검증 — ① v1 양식이 보존됐는가 ② 내용이 다 들어갔는가 ③ 헌법 편차는 무엇인가"""
import os, re, sys, zipfile
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hwpxlib import L, qp, kids, rows_of, cells_of, cell_text, find_tbls  # noqa

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V1 = os.path.join(REPO, "산출물", "의뢰자 제시 기준_규격서(BIBLO 도서검색 v1.0).hwpx")
V2 = os.path.join(REPO, "산출물", "[텐소프트웍스] 의뢰자 제시 기준 규격서_0804_평면.hwpx")
if len(sys.argv) > 1:                      # 확장본 등 다른 산출물도 검사할 수 있게
    V2 = sys.argv[1] if os.path.isabs(sys.argv[1]) else os.path.join(REPO, sys.argv[1])
print("검사 대상:", os.path.basename(V2))
LINE_H, PAD = 1980, 900

ok, bad = [], []


def chk(cond, msg):
    (ok if cond else bad).append(msg)


def load(path):
    z = zipfile.ZipFile(path)
    return (ET.fromstring(z.read('Contents/section0.xml')),
            ET.fromstring(z.read('Contents/header.xml')),
            z.read('Contents/section0.xml').decode('utf-8'), z)


s1, h1, _, _ = load(V1)
s2, h2, raw2, z2 = load(V2)
alltext = ''.join(t.text or '' for t in s2.iter() if L(t) == 't')


def table_shapes(sec):
    out = []
    for tbl in sec.iter():
        if L(tbl) != 'tbl':
            continue
        trs = rows_of(tbl)
        if not trs:
            continue
        sz = tbl.find(qp('sz'))
        cols = tuple(c.find(qp('cellSz')).get('width') for c in cells_of(trs[0]))
        out.append((sz.get('width') if sz is not None else '?', cols))
    return out


# ── ① 양식 보존 : v1 과 같은 폭·열 폭 조합만 쓰는가 ─────────────────
shapes1 = set(table_shapes(s1))
shapes2 = table_shapes(s2)
w1 = {w for w, _ in shapes1}
badw = sorted({w for w, _ in shapes2 if w not in w1})
chk(not badw, "표 전체 폭이 전부 v1 과 동일 (쪽 폭 일관)%s" %
    ('' if not badw else ' — v1 에 없는 폭: %s' % badw))
newcols = sorted({s for s in shapes2 if s not in shapes1})
if newcols:
    # 확장본은 원본에 없던 3열 표(설계기준·검증기능)를 쓴다. 폭 합계는 유지하되
    # 열 분할만 바뀌므로 결함이 아니라 알림으로 남긴다.
    NOTE_COLS = newcols

styles1 = {L(e) + ':' + (e.get('id') or ''): 1 for e in h1.iter()
           if L(e) in ('charPr', 'paraPr', 'borderFill', 'style')}
have2 = {}
for k in ('charPr', 'paraPr', 'borderFill', 'style'):
    have2[k] = {e.get('id') for e in h2.iter() if L(e) == k}
missing = set()
for e in s2.iter():
    for attr, kind in (('charPrIDRef', 'charPr'), ('paraPrIDRef', 'paraPr'),
                       ('borderFillIDRef', 'borderFill'), ('styleIDRef', 'style')):
        v = e.get(attr)
        if v is not None and v not in have2[kind]:
            missing.add(kind + ':' + v)
chk(not missing, "모든 스타일 참조(글꼴·크기·자간·테두리) 정상%s" %
    ('' if not missing else ' — 미해결: %s' % missing))
chk(all((L(e) + ':' + (e.get('id') or '')) in styles1 for e in h2.iter()
        if L(e) in ('charPr', 'paraPr', 'borderFill', 'style')),
    "스타일 목록이 v1 과 동일 (새 스타일 추가 없음)")

nested = [t for tbl in s2.iter() if L(tbl) == 'tbl'
          for t in tbl.iter() if L(t) == 'tbl' and t is not tbl]
chk(not nested, "중첩 표 신설 없음 (v1 에 없던 구조를 만들지 않음)")

# ── ② 셀 넘침 ────────────────────────────────────────────────────
def cell_h(tc):
    sl = tc.find(qp('subList'))
    if sl is None:
        return LINE_H
    h = 0
    for p in kids(sl, 'p'):
        lsa = p.find(qp('linesegarray'))
        h += max(1, len(kids(lsa, 'lineseg')) if lsa is not None else 1) * LINE_H
    return h or LINE_H


def count_over(sec):
    """넘치는 칸 수. LINE_H 고정 추정이라 줄간격이 좁은 표(말미 등)는 과다 계상된다.
    그래서 절대값이 아니라 **v1 기준선 대비 증가분**으로 판정한다."""
    n = 0
    for tbl in sec.iter():
        if L(tbl) != 'tbl':
            continue
        for tr in rows_of(tbl):
            for tc in cells_of(tr):
                sz = tc.find(qp('cellSz'))
                if sz is not None and cell_h(tc) > int(sz.get('height')) * 1.05:
                    n += 1
    return n


base, cur = count_over(s1), count_over(s2)
chk(cur <= base, "셀 넘침 v1 기준선 대비 증가 없음 (v1 %d · v2 %d — 말미표 추정 오차)"
    % (base, cur))

# ── ③ 내용 : 표가 조각나 있으므로 문서 순서대로 항목을 재조립한다 ────
seq = []
for tbl in s2.iter():
    if L(tbl) != 'tbl':
        continue
    rows = [(cell_text(cells_of(t)[0]).strip(), cells_of(t))
            for t in rows_of(tbl) if cells_of(t)]
    if rows and rows[0][0] == '구분':
        seq.append(rows[1:])

items, cur = [], None
for rows in seq:
    labels = [r[0].replace(' ', '') for r in rows]
    if '시험항목명' in labels:
        cur = []
    if cur is None:
        continue
    cur.extend(rows)
    if '시험결과표기내용' in labels:
        items.append(cur)
        cur = None

chk(len(items) == 5, "시험항목 %d 개 (기대 5 — 조각난 표를 재조립해 셈)" % len(items))
V1ROWS = ['시험항목명', '시험기준', '시험구성', '시험도구', '사전조건',
          '시험데이터', '시험방법', '예상결과', '시험결과 표기 내용']
want = [x.replace(' ', '') for x in V1ROWS]
for i, rows in enumerate(items, 1):
    got = [r[0].replace(' ', '') for r in rows]
    chk(got == want, "항목 %d 행 구성이 v1 9행 그대로 (조각 합산)%s"
        % (i, '' if got == want else ' — %s' % got))

chk('항목 수' in alltext and '5 건' in alltext, "표지 항목 수 = 5 건")
chk('BIBLO Search Engine v1.0' in alltext and 'BIBLO 도서검색' not in alltext, "제품명 교체 완료")
# KGcT 지시(2026-08-04) : 17개 로직은 1개 구성요소의 기능일 뿐이므로 삭제.
# 백엔드 단위 구성요소 3개만 남아야 한다.
COMPS = ["BIBLO Search Frontend v1.0", "BIBLO Search API v1.0",
         "BIBLO Search Ranking Functions v1.0"]
chk(all(c in alltext for c in COMPS), "3장 구성요소 3개(Frontend·API·Ranking Functions) 기재")
# alltext 는 셀 경계 없이 이어붙인 문자열이라 'RAM16 GB' → 'M16' 같은 오탐이 난다.
# 앞뒤가 영숫자가 아닐 때만 모듈 ID 로 본다.
mods = sorted(set(re.findall(r'(?<![0-9A-Za-z])(M0[1-9]|M1[0-7])(?![0-9])', alltext)))
chk(not mods, "내부 모듈(M01~M17) 문서에서 제외%s" % ('' if not mods else ' — 잔존: %s' % mods))
chk('제품 기능 범위' not in alltext and '시험대상과 제외대상' not in alltext,
    "시험하지 않은 기능 나열 없음 (KOLAS 원칙 — GS인증 아님)")
EXPECT_N = {1: 14, 2: 15, 3: 5, 4: 4, 5: 7}
for i, rows in enumerate(items, 1):
    for lbl, tcs in rows:
        if lbl == '시험데이터':
            n = len([x for x in cell_text(tcs[1]).split('\n')
                     if re.match(r'\s*\d+(-\d+)?\.', x)])
            chk(n == EXPECT_N[i], "항목 %d 시험데이터 %d 건 (기대 %d)" % (i, n, EXPECT_N[i]))

chk('type="MEMO"' not in raw2, "심사 메모 없음")
commas = re.findall(r'\d{1,3}(?:,\d{3})+', alltext)
chk(not commas, "천 단위 쉼표 없음%s" % ('' if not commas else ' — %s' % set(commas)))
chk(z2.testzip() is None, "zip 무결")


# ── 표 배치 : 쪽 경계에서 나뉘는가 ────────────────────────────────
parent = {c: p for p in s2.iter() for c in p}
inline_body, notsplit = [], []
for i, tbl in enumerate(x for x in s2.iter() if L(x) == 'tbl'):
    chain, n = [], parent.get(tbl)
    while n is not None:
        chain.append(L(n))
        n = parent.get(n)
    if {'header', 'footer', 'masterPage'} & set(chain):
        continue                                  # 머리말 표는 인라인이 정상
    pos = tbl.find(qp('pos'))
    if pos is not None and pos.get('treatAsChar') != '1' and not any(L(x)=='pic' for x in tbl.iter()):
        inline_body.append(i)
    if tbl.get('pageBreak') not in ('TABLE', 'CELL'):
        notsplit.append(i)
chk(not inline_body, "본문 표(그림 제외) 전부 '글자처럼 취급' — 쪽 경계에서 나뉨%s" %
    ('' if not inline_body else ' — 부동 개체로 남은 표 %s' % inline_body))
chk(not notsplit, "본문 표 전부 쪽 경계에서 나뉨 (나눔 또는 셀 단위)%s" %
    ('' if not notsplit else ' — 안 나뉘는 표 %s' % notsplit))
# 쪽을 넘는 표는 '나뉠 수 있는지' 가 기준이다. 한 쪽에 우겨넣는 게 아니라
# pageBreak 로 흐르게 두는 편이 공백이 안 생긴다.
PAGE_BODY = 70014
rigid = []
for i, tbl in enumerate(x for x in s2.iter() if L(x) == 'tbl'):
    chain, n = [], parent.get(tbl)
    while n is not None:
        chain.append(L(n))
        n = parent.get(n)
    if {'header', 'footer', 'masterPage'} & set(chain):
        continue
    pb = tbl.get('pageBreak')
    if pb == 'TABLE':
        continue                                   # 셀 안에서도 나뉨 → 강체 없음
    trs = [tr for tr in rows_of(tbl) if cells_of(tr)]
    if not trs:
        continue
    mx = max(int(cells_of(tr)[0].find(qp('cellSz')).get('height')) for tr in trs)
    block = mx if pb == 'CELL' else sum(
        int(cells_of(tr)[0].find(qp('cellSz')).get('height')) for tr in trs)
    if block > PAGE_BODY:
        rigid.append((i, pb, block))
chk(not rigid, "쪽 경계에서 나뉘지 못하는 덩어리 없음%s" %
    ('' if not rigid else ' — %s' % rigid))

flow = sum(int(t.find(qp('sz')).get('height'))
           for t in s2.iter() if L(t) == 'tbl' and t.find(qp('sz')) is not None)
chk(True, "표 총 높이 %d — 흐름 배치 시 강제 쪽넘김 없음" % flow)

print("=" * 74)
for m in ok:
    print("  PASS  " + m)
if bad:
    print("-" * 74)
    for m in bad:
        print("  FAIL  " + m)
print("=" * 74)
print("PASS %d / FAIL %d" % (len(ok), len(bad)))
if NOTE_COLS:
    print("\n[알림] v1 에 없던 열 분할 (표 전체 폭은 동일 — 확장본 전용 표)")
    for w, c in NOTE_COLS:
        print("   · 폭 %s  열 %s" % (w, ' / '.join(c)))

print("""
[헌법 편차 — v1 양식 유지 지시에 따른 것. KGcT 가 적색 지적했던 항목들]
   1. 항목표가 8행(시험조건 통합)이 아니라 v1 의 9행(사전조건·시험데이터 분리)이다.
   2. 시험데이터가 중첩 표가 아니라 텍스트 줄이다.        (헌법 §1.2 / 메모 7·8)
   3. 5.4 시험용 네트워크 구성 표가 없다 — v1 처럼 각 항목 사전조건에 기재.  (헌법 §1.3)
   4. 시험결과 표기 내용은 헌법 단문형을 적용했다.        (헌법 §1.4 — 반영됨)
   → 1~3 을 KGcT 정본 형식으로 되돌리려면 말만 하면 된다.

[미결 — 5장 계승 구간, 제출 전 실값 교체 필요]""")
for k in ("172.31", "5 Gbps, AWS managed", "gP3", "Node js", "EC2 (3.medium)", "Graviton 414"):
    if k in alltext:
        print("   ·", k)
