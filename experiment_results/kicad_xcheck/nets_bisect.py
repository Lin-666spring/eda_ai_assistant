# -*- coding: utf-8 -*-
import subprocess
import re
from pathlib import Path

probe = Path('probe_zone.kicad_pcb').read_text(encoding='utf-8')
base = probe[:probe.index('\t(net 0')]
line = re.search(r'\(nets.*?\)\n', Path('kicad_boards/x01.kicad_pcb').read_text(encoding='utf-8')).group(0)
names = re.findall(r'\(net \d+ "((?:[^"\\]|\\.)*)"\)', line)[1:]  # 跳过 net 0


def try_names(sub, tag):
    blk = '\t(net 0 "") ' + ' '.join(f'(net {i+1} "{n}")' for i, n in enumerate(sub)) + '\n'
    text = base + blk + '\t(gr_rect (start 0 0) (end 10 10) (stroke (width 0.1) (type default)) (fill no) (layer "Edge.Cuts") (uuid "00000000-0000-0000-0000-000000000001"))\n)\n'
    p = Path(f'output/pr3_{tag}.kicad_pcb')
    p.write_text(text, encoding='utf-8', newline='\n')
    r = subprocess.run([r'D:\KiCad\9.0\bin\python.exe', 'output/loadtest.py', str(p.resolve())], capture_output=True, text=True)
    return (r.stdout + r.stderr).strip().splitlines()[-1] == 'OK'


lo, hi = 0, len(names)
while lo < hi:
    mid = (lo + hi) // 2
    if try_names(names[:mid + 1], f'm{mid}'):
        lo = mid + 1
    else:
        hi = mid
print('首个失败前缀长度:', lo + 1, 'net 名:', repr(names[lo]) if lo < len(names) else None)
# 再验证单独这个名字
if lo < len(names):
    print('单独测:', try_names([names[lo]], 'single'), repr(names[lo]))
