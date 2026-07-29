# -*- coding: utf-8 -*-
"""기준본(분기 기준) 관리 — 동결·무결성 확인·비교.

    산출물/_기준본/규격서v2_기준본.hwpx      ← 동결. 절대 덮어쓰지 않는다 (읽기 전용 444)
    산출물/…(BIBLO Search Engine v1.0).hwpx  ← 작업본. build_v2.py 가 매번 새로 만든다

사용법
    python3 scripts/baseline.py check     기준본이 그대로인지 해시 확인
    python3 scripts/baseline.py diff      기준본 대비 작업본이 뭐가 달라졌는지
    python3 scripts/baseline.py freeze    현 작업본을 새 기준본으로 승격 (명시 요청 시에만)
"""
import hashlib, os, sys, difflib, zipfile
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hwpxlib import L, qp, rows_of, cells_of, cell_text  # noqa

BASE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(BASE)
OUTDIR = os.path.join(REPO, "산출물")
BDIR = os.path.join(OUTDIR, "_기준본")

WORK = os.path.join(OUTDIR, "의뢰자 제시 기준_규격서(BIBLO Search Engine v1.0).hwpx")
WORK_TXT = os.path.join(OUTDIR, "검수용_규격서v2_텍스트추출본.txt")
BASE_HWPX = os.path.join(BDIR, "규격서v2_기준본.hwpx")
BASE_TXT = os.path.join(BDIR, "규격서v2_기준본_텍스트추출본.txt")
SUMS = os.path.join(BDIR, "기준본.sha256")


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 16), b''):
            h.update(b)
    return h.hexdigest()


def check(verbose=True):
    """기준본이 동결 시점 그대로인지 확인. 빌드 전에 호출해 사고를 막는다."""
    if not os.path.exists(SUMS):
        raise SystemExit("기준본 해시 파일이 없다: %s" % SUMS)
    ok = True
    for line in open(SUMS, encoding='utf-8'):
        want, name = line.strip().split(None, 1)
        p = os.path.join(BDIR, name)
        if not os.path.exists(p):
            print("  ✗ 없음  %s" % name)
            ok = False
            continue
        got = sha(p)
        if got != want:
            print("  ✗ 변경됨 %s\n      기준 %s\n      현재 %s" % (name, want, got))
            ok = False
        elif verbose:
            print("  ✓ 그대로 %s" % name)
    if not ok:
        raise SystemExit("기준본이 훼손됐다. git 에서 되돌릴 것.")
    return True


def tables(path):
    z = zipfile.ZipFile(path)
    sec = ET.fromstring(z.read('Contents/section0.xml'))
    out = []
    for tbl in sec.iter():
        if L(tbl) != 'tbl':
            continue
        trs = rows_of(tbl)
        sz = tbl.find(qp('sz'))
        pos = tbl.find(qp('pos'))
        out.append({
            'rows': len(trs),
            'cols': len(cells_of(trs[0])) if trs else 0,
            'w': sz.get('width') if sz is not None else '?',
            'h': int(sz.get('height')) if sz is not None else 0,
            'tac': pos.get('treatAsChar') if pos is not None else '?',
            'pb': tbl.get('pageBreak'),
            'hdr': (cell_text(cells_of(trs[0])[0])[:18].replace('\n', '/') if trs else ''),
        })
    return out


def diff():
    check(verbose=False)
    if not os.path.exists(WORK):
        raise SystemExit("작업본이 없다. python3 scripts/build_v2.py 먼저.")

    if sha(WORK) == sha(BASE_HWPX):
        print("작업본이 기준본과 바이트 단위로 동일하다 — 변경 없음.")
        return

    print("=" * 74)
    print("표 구조")
    print("=" * 74)
    a, b = tables(BASE_HWPX), tables(WORK)
    if len(a) != len(b):
        print("  표 개수 %d → %d" % (len(a), len(b)))
    for i in range(max(len(a), len(b))):
        x = a[i] if i < len(a) else None
        y = b[i] if i < len(b) else None
        if x == y:
            continue
        if x is None:
            print("  + 표%-3d %s" % (i, y))
        elif y is None:
            print("  - 표%-3d %s" % (i, x))
        else:
            d = [k for k in x if x[k] != y[k]]
            print("  ~ 표%-3d %s" % (i, ' · '.join("%s %s→%s" % (k, x[k], y[k]) for k in d)))

    print()
    print("=" * 74)
    print("본문 텍스트")
    print("=" * 74)
    if not os.path.exists(WORK_TXT):
        print("  (검수용 텍스트추출본이 없어 건너뜀 — extract.py 로 생성)")
        return
    old = open(BASE_TXT, encoding='utf-8').read().splitlines()
    new = open(WORK_TXT, encoding='utf-8').read().splitlines()
    n = 0
    for line in difflib.unified_diff(old, new, '기준본', '작업본', lineterm='', n=1):
        if line.startswith(('---', '+++', '@@')) or line.startswith(('+', '-')):
            print("  " + line[:200])
            n += 1
    if n == 0:
        print("  텍스트 변화 없음 (표 구조만 달라짐)")


def freeze():
    """작업본을 새 기준본으로 승격. 되돌릴 수 없으니 명시 요청 시에만."""
    for src, dst in ((WORK, BASE_HWPX), (WORK_TXT, BASE_TXT)):
        if os.path.exists(dst):
            os.chmod(dst, 0o644)
        with open(src, 'rb') as f, open(dst, 'wb') as g:
            g.write(f.read())
    lines = []
    for p in (BASE_HWPX, BASE_TXT):
        lines.append("%s  %s\n" % (sha(p), os.path.basename(p)))
        os.chmod(p, 0o444)
    open(SUMS, 'w', encoding='utf-8').writelines(lines)
    print("새 기준본으로 동결했다:")
    print(''.join("  " + x for x in lines), end='')


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    {"check": check, "diff": diff, "freeze": freeze}.get(cmd, check)()
