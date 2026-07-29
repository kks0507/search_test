# -*- coding: utf-8 -*-
"""HWPX MEMO 필드(심사 코멘트) 추출 — 작성자·본문·앵커텍스트·주변문맥"""
import sys, zipfile
import xml.etree.ElementTree as ET

NS_P = "http://www.hancom.co.kr/hwpml/2011/paragraph"


def L(e):
    return e.tag.split('}')[-1]


def alltext(e):
    """요소 아래 모든 hp:t 텍스트 (MEMO subList 제외)"""
    out = []
    for c in e:
        if L(c) == 'fieldBegin' and c.get('type') == 'MEMO':
            continue
        if L(c) == 't':
            out.append(''.join(x for x in c.itertext()))
        else:
            out.append(alltext(c))
    return ''.join(out)


def memo_body(fb):
    sl = [c for c in fb if L(c) == 'subList']
    if not sl:
        return ''
    lines = []
    for p in sl[0].iter():
        if L(p) == 'p':
            t = ''.join(''.join(x.itertext()) for r in p for x in r if L(x) == 't')
            lines.append(t)
    return '\n'.join(l for l in lines if l.strip())


z = zipfile.ZipFile(sys.argv[1])
sec = ET.fromstring(z.read('Contents/section0.xml'))

# 부모 맵 (문맥 추적용)
parent = {c: p for p in sec.iter() for c in p}


def enclosing_para(node):
    while node is not None and L(node) != 'p':
        node = parent.get(node)
    return node


def enclosing_cellrow(node):
    """메모가 표 안에 있으면 그 행(tr) 전체 텍스트"""
    n = node
    while n is not None and L(n) != 'tr':
        n = parent.get(n)
    return n


memos = []
for fb in sec.iter():
    if L(fb) != 'fieldBegin' or fb.get('type') != 'MEMO':
        continue
    params = {}
    for ps in fb:
        if L(ps) == 'parameters':
            for pm in ps:
                params[pm.get('name')] = ''.join(pm.itertext())
    memos.append((fb, params))

memos.sort(key=lambda x: int(x[1].get('Number', '0')))

for fb, pm in memos:
    print('=' * 78)
    print(f"[메모 {pm.get('Number')}]  작성자: {pm.get('Author')}   {pm.get('CreateDateTime')}")
    p = enclosing_para(fb)
    anchor = alltext(p).strip() if p is not None else ''
    tr = enclosing_cellrow(fb)
    print(f"  ▸ 앵커 문단 : {anchor[:200]}")
    if tr is not None:
        cells = []
        for tc in tr:
            if L(tc) != 'tc':
                continue
            cells.append(alltext(tc).strip().replace('\n', ' '))
        print(f"  ▸ 표 행     : {' | '.join(cells)[:600]}")
    print("  ▸ 코멘트 내용:")
    for line in memo_body(fb).split('\n'):
        print(f"      {line}")
    print()
