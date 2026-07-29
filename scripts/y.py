import sys, xml.etree.ElementTree as ET
def L(e): return e.tag.split('}')[-1]

def render(e, depth=0):
    """return list of text lines"""
    t = L(e)
    if t == 'tbl':
        rows=[]
        for tr in e:
            if L(tr)!='tr': continue
            cells=[]
            for tc in tr:
                if L(tc)!='tc': continue
                inner=[]
                for ch in tc:
                    inner += render(ch, depth+1)
                cells.append(' ⏎ '.join(x for x in inner if x.strip()))
            rows.append(' ┃ '.join(cells))
        pad='  '*depth
        return [pad+'┌─table─'] + [pad+'│ '+r for r in rows] + [pad+'└───────']
    if t == 'p':
        # paragraph: collect runs; nested tbl appear inside run
        out=[]; cur=''
        for r in e.iter():
            pass
        def walkp(node):
            nonlocal cur, out
            for ch in node:
                lt=L(ch)
                if lt=='t':
                    cur += ''.join(ch.itertext())
                elif lt=='tbl':
                    if cur.strip(): out.append(cur); cur=''
                    out += render(ch, depth+1)
                else:
                    walkp(ch)
        walkp(e)
        if cur.strip() or not out: out.append(cur)
        return out
    out=[]
    for ch in e: out += render(ch, depth)
    return out

root = ET.parse(sys.argv[1]).getroot()
lines=[]
for ch in root: lines += render(ch)
print('\n'.join(l for l in lines))
