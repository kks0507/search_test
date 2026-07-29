# -*- coding: utf-8 -*-
"""실제 규격서 빌드를 6단계로 쪼개 누적 생성 — 어느 단계가 한글을 깨뜨리는지 가른다."""
import copy, os, sys, xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hwpxlib import *
import content as C

SRC = "/Users/ks.kim/Desktop/[샘플2] 의뢰자 제시 기준 규격서(공인_평균반환시간).hwpx"
OUT = "/Users/ks.kim/Documents/kks/search_test/산출물/_진단"
ASSET = "/Users/ks.kim/Documents/kks/search_test/assets"
os.makedirs(OUT, exist_ok=True)
META = zip_header_meta(SRC)
BASE = os.path.dirname(os.path.abspath(__file__))


def replace_runs(el, mapping):
    for t in el.iter():
        if L(t) == 't' and t.text:
            s = t.text
            for k, v in mapping.items():
                s = s.replace(k, v)
            t.text = s


def build(level, tag):
    work = os.path.join(BASE, "wd2")
    order = unpack(SRC, work)
    secp = os.path.join(work, "Contents", "section0.xml")
    decl, rt = root_start_tag(secp)
    tree = ET.parse(secp)
    root = tree.getroot()
    ch = list(root)

    if level >= 1:      # 표지 셀 10칸
        tbls = find_tbls(ch[0]); hdr, cover = tbls[0], tbls[1]
        replace_runs(hdr, {")/( 총 8 )": ")/( 총     )"})
        r = rows_of(cover)
        for (ri, ci, key) in ((1,2,"담당자"),(1,4,"전화"),(2,1,"휴대폰"),(3,1,"업체명"),
                              (3,3,"팩스"),(4,1,"메일주소"),(5,1,"제품명"),(5,3,"항목수"),
                              (6,1,"시험장소"),(6,3,"소재지")):
            set_cell(cells_of(r[ri])[ci], [C.COVER[key]])

    if level >= 2:      # 1장 : 그림 교체 + 설명
        pw, ph = png_to_bmp(os.path.join(ASSET, "시험구성도.png"),
                            os.path.join(work, "BinData", "image1.bmp"), max_w=1440)
        replace_picture([x for x in ch[5].iter() if L(x) == 'pic'][0], pw, ph,
                        disp_w=45300, name="시험구성도.bmp")
        set_cell(cells_of(rows_of(find_tbls(ch[5])[0])[1])[0], C.CONFIG_DESC)

    if level >= 3:      # 2·3·4장 : fill_grid (행 수 변경 포함)
        fill_grid(find_tbls(ch[9])[0], C.PRODUCT_INFO)
        set_ptext(ch[12], C.COMPOSITION_LEAD)
        fill_grid(find_tbls(ch[13])[0], C.COMPOSITION)
        fill_grid(find_tbls(ch[16])[0], C.TOOLS)

    if level >= 4:      # 5장 : rebuild_2col
        rebuild_2col(find_tbls(ch[28])[0], C.ENV_OVERVIEW)
        set_ptext(ch[30], "  5.1 서버 (%s, %s)" % (C.COMP_FE, C.COMP_API))
        rebuild_2col(find_tbls(ch[31])[0], C.ENV_SERVER)
        set_ptext(ch[33], "  5.2 시험용 PC  ※ 제품의 구성요소가 설치되지 않으나 시험을 위해 필요한 PC")
        rebuild_2col(find_tbls(ch[34])[0], C.ENV_PC)

    new = None
    if level >= 5:      # 5.3 복제 삽입 + 문단 재조립
        p_blank, p_head, p_tbl = ch[35], ch[33], ch[34]
        p53_head = copy.deepcopy(p_head); set_ptext(p53_head, "  5.3 데이터베이스 서버 (%s)" % C.COMP_DB)
        p53_tbl = copy.deepcopy(p_tbl); reid(p53_tbl)
        rebuild_2col(find_tbls(p53_tbl)[0], C.ENV_CLOUD)
        new = ch[0:17] + ch[17:20] + ch[27:35] + [copy.deepcopy(p_blank), p53_head, p53_tbl, copy.deepcopy(p_blank)]
        if level >= 6:  # 6장 전체 : 표 10개 복제
            tmpl_item, tmpl_h6 = ch[61], ch[60]
            def item_para(rows):
                p = copy.deepcopy(tmpl_item); reid(p)
                rebuild_2col(find_tbls(p)[0], rows); return p
            def h6(text):
                p = copy.deepcopy(tmpl_h6); set_ptext(p, text); return p
            six = [ch[37], h6("  6.1 시험항목 1"), item_para(C.ITEM1_HEAD)]
            for i, sub in enumerate(C.ITEM1_SUBS, start=1):
                six += [h6("  6.1.%d 시험항목 1-%d" % (i, i)), item_para(sub)]
            six += [h6("  6.2 시험항목 2"), item_para(C.ITEM2),
                    h6("  6.3 시험항목 3"), item_para(C.ITEM3)]
            tail = ch[62]
            replace_runs(tail, {"2024": "20  ", "03": "    ", "15": "    ", "홍길동": "          "})
            new += six + [tail, ch[63]]
        else:
            new += ch[35:64]
        for x in list(root): root.remove(x)
        for x in new: root.append(x)

    write_section(tree, secp, decl, rt)
    reset_caret(work)
    out = os.path.join(OUT, tag + ".hwpx")
    pack(work, out, order)
    patch_zip_headers(out, META)
    print("  ", tag, os.path.getsize(out))


build(1, "진단5_표지셀")
build(2, "진단6_그림교체")
build(3, "진단7_2·3·4장표")
build(4, "진단8_5장표재구성")
build(5, "진단9_5.3복제삽입")
build(6, "진단10_6장전체")
