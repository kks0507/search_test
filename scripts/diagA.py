import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwpxlib
hwpxlib.DROP_LINESEG = True
import build
out = os.path.join("/Users/ks.kim/Documents/kks/search_test/산출물/_진단", "변형A_줄정보제거_규격서.hwpx")
import shutil
a = build.build_spec()
shutil.move(a, out)
print("  변형A:", out, os.path.getsize(out))
