# -*- coding: utf-8 -*-
"""색상별 텍스트 런 분류 — 적색 표기 부분 식별"""
import sys, zipfile, collections
import xml.etree.ElementTree as ET


def L(e):
    return e.tag.split('}')[-1]


z = zipfile.ZipFile(sys.argv[1])
hdr = ET.fromstring(z.read('Contents/header.xml'))

color = {}
for cp in hdr.iter():
    if L(cp) != 'charPr':
        continue
    color[cp.get('id')] = cp.get('textColor')

cnt = collections.Counter(color.values())
print("### charPr textColor 분포:", dict(cnt))

nonblack = {k: v for k, v in color.items()
            if v and v.upper() not in ('#000000', 'NONE')}
print("### 비검정 charPr:", nonblack)

sec = ET.fromstring(z.read('Contents/section0.xml'))
parent = {c: p for p in sec.iter() for c in p}


def sec_label(node):
    return ''


print("\n### 비검정 색 텍스트")
seen = []
for run in sec.iter():
    if L(run) != 'run':
        continue
    c = color.get(run.get('charPrIDRef'))
    if not c or c.upper() in ('#000000', 'NONE'):
        continue
    t = ''.join(''.join(x.itertext()) for x in run if L(x) == 't')
    if t.strip():
        seen.append((c, t.strip()))

for c, t in seen:
    print(f"[{c}] {t[:400]}")
print(f"\n총 {len(seen)} 런")
