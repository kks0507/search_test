# -*- coding: utf-8 -*-
"""HWPX -> 표 구조 보존 텍스트 추출"""
import sys, zipfile, io
import xml.etree.ElementTree as ET

NS_P = "http://www.hancom.co.kr/hwpml/2011/paragraph"


def L(e):
    return e.tag.split('}')[-1]


def para_text(p):
    """문단 하나의 텍스트 (표는 제외 - 별도 처리)"""
    out = []
    for run in p:
        if L(run) != 'run':
            continue
        for c in run:
            n = L(c)
            if n == 't':
                out.append(''.join(c.itertext()))
            elif n == 'tab':
                out.append('\t')
            elif n == 'pic':
                out.append('[그림]')
    return ''.join(out)


def walk(el, depth, lines):
    """문단/표 순서대로 순회"""
    for child in el:
        n = L(child)
        if n == 'p':
            # 이 문단 안의 표/컨트롤 먼저 확인
            txt = para_text(child)
            tbls = child.findall('.//{%s}tbl' % NS_P)
            if txt.strip():
                lines.append('  ' * depth + txt.strip())
            for t in tbls:
                # 중첩된 표만 (직계 아닌 것 포함, 순서 유지 위해 여기서 처리)
                pass
            # 표 처리
            for run in child:
                if L(run) != 'run':
                    continue
                for c in run:
                    if L(c) == 'tbl':
                        emit_table(c, depth, lines)
        elif n == 'tbl':
            emit_table(child, depth, lines)
        else:
            walk(child, depth, lines)


def cell_text(tc):
    sub = []
    for sl in tc:
        if L(sl) == 'subList':
            walk(sl, 0, sub)
    return ' / '.join(x.strip() for x in sub if x.strip())


def emit_table(tbl, depth, lines):
    ind = '  ' * depth
    lines.append(ind + '┌─── 표 시작 ' + '─' * 40)
    for tr in tbl:
        if L(tr) != 'tr':
            continue
        cells = []
        for tc in tr:
            if L(tc) != 'tc':
                continue
            cells.append(cell_text(tc))
        lines.append(ind + '│ ' + ' | '.join(cells))
    lines.append(ind + '└─── 표 끝 ' + '─' * 42)


def main(path):
    z = zipfile.ZipFile(path)
    names = [n for n in z.namelist() if n.startswith('Contents/section')]
    names.sort()
    lines = []
    for n in names:
        root = ET.fromstring(z.read(n))
        walk(root, 0, lines)
    return '\n'.join(lines)


if __name__ == '__main__':
    sys.stdout.write(main(sys.argv[1]))
