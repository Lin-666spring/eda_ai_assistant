# -*- coding: utf-8 -*-
import re
import subprocess
from pathlib import Path

src = Path('kicad_boards/x01.kicad_pcb').read_text(encoding='utf-8')
head = src[:src.index('\t(nets')]
names = re.findall(r'\(net \d+ "((?:[^"\\]|\\.)*)"\)', re.search(r'\(nets.*?\)\n', src).group(0))[1:]


def try_names(sub, tag):
    blk = '\t(nets (net 0 "") ' + ' '.join(f'(net {i+1} "{n}")' for i, n in enumerate(sub)) + ')\n'
    p = Path(f'output/hn_{tag}.kicad_pcb')
    p.write_text(head + blk + ')\n', encoding='utf-8', newline='\n')
    r = subprocess.run([r'D:\KiCad\9.0\bin\python.exe', 'output/loadtest.py', str(p.resolve())],
                       capture_output=True, text=True)
    return (r.stdout + r.stderr).strip().splitlines()[-1] == 'OK'


lo, hi = 0, len(names)
while lo < hi:
    mid = (lo + hi) // 2
    if try_names(names[:mid + 1], f'b{mid}'):
        lo = mid + 1
    else:
        hi = mid
print('临界: 前', lo, '个名 OK，加入第', lo + 1, '个失败:', repr(names[lo]) if lo < len(names) else None)
if lo < len(names):
    print('单测该名:', try_names([names[lo]], 'solo'))
    print('前缀不带它:', try_names(names[:lo], 'pfx'))
