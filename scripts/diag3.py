# -*- coding: utf-8 -*-
"""진단7 을 4개 단일 연산으로 분해 — 원본 + 딱 한 가지 조작만."""
import os, sys, xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hwpxlib import *
import content as C

SRC = "/Users/ks.kim/Desktop/[샘플2] 의뢰자 제시 기준 규격서(공인_평균반환시간).hwpx"
OUT = "/Users/ks.kim/Documents/kks/search_test/산출물/_진단"
META = zip_header_meta(SRC)
BASE = os.path.dirname(os.path.abspath(__file__))


def make(tag, fn):
    work = os.path.join(BASE, "wd3")
    order = unpack(SRC, work)
    secp = os.path.join(work, "Contents", "section0.xml")
    decl, rt = root_start_tag(secp)
    tree = ET.parse(secp)
    fn(list(tree.getroot()))
    write_section(tree, secp, decl, rt)
    out = os.path.join(OUT, tag + ".hwpx")
    pack(work, out, order)
    patch_zip_headers(out, META)
    print("  ", tag, os.path.getsize(out))


# 7a : 2. 신청제품 정보 (4열, 행 수 그대로 1행)
make("진단7a_2장표", lambda ch: fill_grid(find_tbls(ch[9])[0], C.PRODUCT_INFO))
# 7b : 3. 구성 (2열, 행 수 그대로 3행)
make("진단7b_3장표", lambda ch: fill_grid(find_tbls(ch[13])[0], C.COMPOSITION))
# 7c : 4. 시험도구 (3열, 2행 → 1행 = 행 삭제 발생)
make("진단7c_4장표_행삭제", lambda ch: fill_grid(find_tbls(ch[16])[0], C.TOOLS))
# 7d : 본문 문단 텍스트 교체 (표 아님)
make("진단7d_문단텍스트", lambda ch: set_ptext(ch[12], C.COMPOSITION_LEAD))
# 7e : 표 셀만 교체하고 행 구조·높이·rowCnt 는 절대 건드리지 않음
def _cellonly(ch):
    t = find_tbls(ch[13])[0]
    rs = rows_of(t)
    for i, (name, use) in enumerate(C.COMPOSITION, start=1):
        set_cell(cells_of(rs[i])[0], name)
        set_cell(cells_of(rs[i])[1], use)
make("진단7e_셀만교체_행유지", _cellonly)
