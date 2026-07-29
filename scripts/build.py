# -*- coding: utf-8 -*-
import copy, os, sys, shutil
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hwpxlib import *          # noqa
import content as C

BASE = os.path.dirname(os.path.abspath(__file__))
DESK = "/Users/ks.kim/Desktop"
OUT = "/Users/ks.kim/Documents/kks/search_test/산출물"
ASSET = "/Users/ks.kim/Documents/kks/search_test/assets"
os.makedirs(OUT, exist_ok=True)

SRC_SPEC = os.path.join(DESK, "[샘플2] 의뢰자 제시 기준 규격서(공인_평균반환시간).hwpx")
SRC_REQ = os.path.join(DESK, "KGcT-QPF-08-02(03) 시험의뢰서(접수증)_250218.hwpx")


def replace_runs(el, mapping):
    for t in el.iter():
        if L(t) == 't' and t.text:
            s = t.text
            for k, v in mapping.items():
                s = s.replace(k, v)
            t.text = s


# ══════════════════════════════════════════ 1. 의뢰자 제시 기준/규격서
def build_spec(SRC=SRC_SPEC):
    work = os.path.join(BASE, "w_spec")
    order = unpack(SRC, work)
    secp = os.path.join(work, "Contents", "section0.xml")
    decl, roottag = root_start_tag(secp)
    tree = ET.parse(secp)
    root = tree.getroot()
    ch = list(root)

    # ---- 표지 ------------------------------------------------------
    tbls = find_tbls(ch[0])
    hdr, cover = tbls[0], tbls[1]
    # 페이지 셀은 자동 페이지번호 필드(autoNum PAGE)를 품고 있으므로 총 쪽수 문구만 치환
    replace_runs(hdr, {")/( 총 8 )": ")/( 총     )"})
    r = rows_of(cover)
    set_cell(cells_of(r[1])[2], [C.COVER["담당자"]])
    set_cell(cells_of(r[1])[4], [C.COVER["전화"]])
    set_cell(cells_of(r[2])[1], [C.COVER["휴대폰"]])
    set_cell(cells_of(r[3])[1], [C.COVER["업체명"]])
    set_cell(cells_of(r[3])[3], [C.COVER["팩스"]])
    set_cell(cells_of(r[4])[1], [C.COVER["메일주소"]])
    set_cell(cells_of(r[5])[1], [C.COVER["제품명"]])
    set_cell(cells_of(r[5])[3], [C.COVER["항목수"]])
    set_cell(cells_of(r[6])[1], [C.COVER["시험장소"]])
    set_cell(cells_of(r[6])[3], [C.COVER["소재지"]])

    # ---- 1. 시험구성 : 그림 교체 + 설명 -----------------------------
    png = os.path.join(ASSET, "시험구성도.png")
    bmp = os.path.join(work, "BinData", "image1.bmp")
    pw, ph = png_to_bmp(png, bmp, max_w=1440)
    pics = [x for x in ch[5].iter() if L(x) == 'pic']
    replace_picture(pics[0], pw, ph, disp_w=45300, name="시험구성도.bmp")
    cfg = find_tbls(ch[5])[0]
    set_cell(cells_of(rows_of(cfg)[1])[0], C.CONFIG_DESC)

    # ---- 2·3·4 -----------------------------------------------------
    fill_grid(find_tbls(ch[9])[0], C.PRODUCT_INFO)
    set_ptext(ch[12], C.COMPOSITION_LEAD)
    fill_grid(find_tbls(ch[13])[0], C.COMPOSITION)
    fill_grid(find_tbls(ch[16])[0], C.TOOLS)

    # ---- 5. 시험환경 -----------------------------------------------
    rebuild_2col(find_tbls(ch[28])[0], C.ENV_OVERVIEW)
    set_ptext(ch[30], "  5.1 서버 (%s, %s)" % (C.COMP_FE, C.COMP_API))
    rebuild_2col(find_tbls(ch[31])[0], C.ENV_SERVER)
    set_ptext(ch[33], "  5.2 시험용 PC  ※ 제품의 구성요소가 설치되지 않으나 시험을 위해 필요한 PC")
    rebuild_2col(find_tbls(ch[34])[0], C.ENV_PC)

    p_blank, p_head, p_tbl = ch[35], ch[33], ch[34]

    def new_blank():
        return copy.deepcopy(p_blank)

    def new_head(text):
        p = copy.deepcopy(p_head)
        set_ptext(p, text)
        return p

    p53_head = new_head("  5.3 데이터베이스 서버 (%s)" % C.COMP_DB)
    p53_tbl = copy.deepcopy(p_tbl)
    reid(p53_tbl)
    rebuild_2col(find_tbls(p53_tbl)[0], C.ENV_CLOUD)

    # ---- 6. 시험항목 ------------------------------------------------
    tmpl_item9 = ch[58]          # 데이터 9행 (시험데이터 행 포함) — 세부항목·항목2·3용
    tmpl_item8 = ch[61]          # 데이터 8행 (시험데이터 행 없음) — 항목1 상위표용
    tmpl_h6 = ch[60]             # "  6.3 시험항목 3"

    def item_para(rows):
        p = copy.deepcopy(tmpl_item9 if len(rows) >= 9 else tmpl_item8)
        reid(p)
        rebuild_2col(find_tbls(p)[0], rows)
        return p

    def h6(text):
        p = copy.deepcopy(tmpl_h6)
        set_ptext(p, text)
        return p

    six = [ch[37]]
    six += [h6("  6.1 시험항목 1"), item_para(C.ITEM1_HEAD)]
    for i, sub in enumerate(C.ITEM1_SUBS, start=1):
        six += [h6("  6.1.%d 시험항목 1-%d" % (i, i)), item_para(sub)]
    six += [h6("  6.2 시험항목 2"), item_para(C.ITEM2)]
    six += [h6("  6.3 시험항목 3"), item_para(C.ITEM3)]

    # ---- 말미 -------------------------------------------------------
    tail = ch[62]
    replace_runs(tail, {"2024": "20  ", "03": "    ", "15": "    ", "홍길동": "          "})

    # ---- 재조립 -----------------------------------------------------
    new = ch[0:5] + [ch[5]] + ch[6:17] + ch[17:20] + ch[27:35]
    new += [new_blank(), p53_head, p53_tbl, new_blank()]
    new += six
    new += [tail, ch[63]]

    for x in list(root):
        root.remove(x)
    for x in new:
        root.append(x)

    write_section(tree, secp, decl, roottag)
    out = os.path.join(OUT, "의뢰자 제시 기준_규격서(BIBLO 도서검색 v1.0).hwpx")
    reset_caret(work)
    pack(work, out, order)
    patch_zip_headers(out, zip_header_meta(SRC))
    return out


# ══════════════════════════════════════════ 2. 시험의뢰서
def build_req(SRC=SRC_REQ):
    work = os.path.join(BASE, "w_req")
    order = unpack(SRC, work)
    secp = os.path.join(work, "Contents", "section0.xml")
    decl, roottag = root_start_tag(secp)
    tree = ET.parse(secp)
    root = tree.getroot()
    tb = find_tbls(list(root)[0])[0]
    r = rows_of(tb)
    R = C.REQ
    plan = {
        3: {2: R["회사명"], 4: R["사업자등록번호"]},
        4: {1: R["대표자명"], 3: R["회사메일"]},
        5: {1: R["본사주소"]},
        6: {2: R["성명"], 4: R["휴대폰"]},
        7: {1: R["부서직급"], 3: R["메일"]},
        8: {2: R["제품명"]},
        9: {1: R["용도"]},
        10: {1: R["제조회사"]},
        11: {2: R["시험규격"]},
        12: {1: R["항목수"]},
        13: {1: R["제품제출"]},
        14: {1: R["현장주소"]},
        15: {2: R["성적서종류"]},
        16: {1: R["성적서용도"]},
        17: {1: R["사업명"]},
        18: {1: R["발급희망일"]},
        19: {1: R["일반사유"]},
        20: {1: R["적합성진술"]},
    }
    for ri, cols in plan.items():
        cs = cells_of(r[ri])
        for ci, val in cols.items():
            set_cell(cs[ci], [val])

    write_section(tree, secp, decl, roottag)
    out = os.path.join(OUT, "시험의뢰서(접수증)(BIBLO 도서검색 v1.0).hwpx")
    reset_caret(work)
    pack(work, out, order)
    patch_zip_headers(out, zip_header_meta(SRC))
    return out


if __name__ == "__main__":
    a = build_spec()
    b = build_req()
    print("OK")
    for f in (a, b):
        print("  ", f, os.path.getsize(f), "bytes")
