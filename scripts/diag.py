# -*- coding: utf-8 -*-
"""한글이 파일을 거부할 때 어느 단계가 원인인지 가르는 진단용 파일 생성기."""
import os, sys, xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hwpxlib import *

SRC = "/Users/ks.kim/Desktop/[샘플2] 의뢰자 제시 기준 규격서(공인_평균반환시간).hwpx"
OUT = "/Users/ks.kim/Documents/kks/search_test/산출물/_진단"
ASSET = "/Users/ks.kim/Documents/kks/search_test/assets"
os.makedirs(OUT, exist_ok=True)
META = zip_header_meta(SRC)


def make(tag, fn):
    work = os.path.join(os.path.dirname(os.path.abspath(__file__)), "wd")
    order = unpack(SRC, work)
    secp = os.path.join(work, "Contents", "section0.xml")
    fn(work, secp)
    out = os.path.join(OUT, tag + ".hwpx")
    pack(work, out, order)
    patch_zip_headers(out, META)
    print("  ", tag, os.path.getsize(out))


make("진단1_재압축만", lambda w, s: None)


def _roundtrip(w, s):
    decl, rt = root_start_tag(s)
    write_section(ET.parse(s), s, decl, rt)


make("진단2_XML왕복", _roundtrip)


def _image(w, s):
    decl, rt = root_start_tag(s)
    tree = ET.parse(s)
    pw, ph = png_to_bmp(os.path.join(ASSET, "시험구성도.png"),
                        os.path.join(w, "BinData", "image1.bmp"), max_w=1440)
    pic = [x for x in tree.getroot().iter() if L(x) == 'pic'][0]
    replace_picture(pic, pw, ph, disp_w=45300, name="시험구성도.bmp")
    write_section(tree, s, decl, rt)


make("진단3_이미지교체", _image)


def _celltext(w, s):
    decl, rt = root_start_tag(s)
    tree = ET.parse(s)
    cover = find_tbls(list(tree.getroot())[0])[1]
    set_cell(cells_of(rows_of(cover)[5])[1], ["BIBLO 도서검색 v1.0"])
    write_section(tree, s, decl, rt)


make("진단4_셀텍스트교체", _celltext)
