# -*- coding: utf-8 -*-
"""逐 footprint 二分定位坏块；输出首个坏 footprint 的完整文本。"""
import re
import subprocess
from pathlib import Path

src = Path('kicad_boards/x01.kicad_pcb').read_text(encoding='utf-8')
fps = re.findall(r'\n\t\(footprint\b.*?\n\t\)', src, flags=re.S)
rest = re.sub(r'\n\t\(footprint\b.*?\n\t\)', '', src, flags=re.S)


def try_fps(sub, tag):
    # rest 自带根收尾 ')'，必须去掉后拼接再补回——否则 footprint 落在根外
    # 会被 KiCad 静默忽略（假阳性）
    assert rest.rstrip().endswith(')')
    body = rest.rstrip()[:-1]
    p = Path(f'output/fb_{tag}.kicad_pcb')
    p.write_text(body + ''.join(sub) + '\n)\n', encoding='utf-8', newline='\n')
    r = subprocess.run([r'D:\KiCad\9.0\bin\python.exe', 'output/loadtest.py', str(p.resolve())],
                       capture_output=True, text=True)
    return (r.stdout + r.stderr).strip().splitlines()[-1] == 'OK'


lo, hi = 0, len(fps)
while lo < hi:
    mid = (lo + hi) // 2
    if try_fps(fps[:mid + 1], f'f{mid}'):
        lo = mid + 1
    else:
        hi = mid
print('坏 footprint 序号(0基):', lo, '共', len(fps))
if lo < len(fps):
    print(fps[lo][:800])
