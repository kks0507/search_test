# -*- coding: utf-8 -*-
"""셀 높이 vs 실제 내용 높이 비교 — 넘침(overflow) 탐지"""
import sys, zipfile, math
sys.path.insert(0, '/Users/ks.kim/Documents/airlab/search_test/scripts')
from hwpxlib import *  # noqa
import xml.etree.ElementTree as ET

LINE = 1980
z = zipfile.ZipFile(sys.argv[1])
sec = ET.fromstring(z.read('Contents/section0.xml'))


def content_height(tc):
    """셀 안 내용의 대략 높이 : 텍스트 줄 수 × LINE + 중첩표 sz.height"""
    sl = tc.find(qp('subList'))
    h = 0
    for p in kids(sl, 'p'):
        inner = [t for t in p.iter() if L(t) == 'tbl']
        if inner:
            sz = inner[0].find(qp('sz'))
            h += int(sz.get('height')) if sz is not None else 0
        lsa = p.find(qp('linesegarray'))
        nseg = len(kids(lsa, 'lineseg')) if lsa is not None else 1
        h += nseg * LINE
    return h


items = []
for tbl in sec.iter():
    if L(tbl) != 'tbl':
        continue
    trs = rows_of(tbl)
    if not trs or not cells_of(trs[0]):
        continue
    labels = [cell_text(cells_of(t)[0]).strip() for t in trs if cells_of(t)]
    if len(labels) > 2 and labels[0] == '구분' and labels[1].replace(' ', '') == '시험항목명':
        items.append(tbl)

print("%-4s %-14s %10s %10s %8s" % ("항목", "행", "셀높이", "내용높이", "판정"))
print("-" * 56)
bad = 0
for i, tbl in enumerate(items, 1):
    for tr in rows_of(tbl):
        tcs = cells_of(tr)
        if len(tcs) < 2:
            continue
        lbl = cell_text(tcs[0]).strip()[:12]
        if lbl == '구분':
            continue
        sz = tcs[1].find(qp('cellSz'))
        hh = int(sz.get('height')) if sz is not None else 0
        ch = content_height(tcs[1])
        over = ch > hh * 1.05
        if over:
            bad += 1
        print("%-4d %-14s %10d %10d %8s" % (i, lbl, hh, ch, "넘침!!" if over else "ok"))
print("-" * 56)
print("넘치는 칸 %d 개" % bad)
