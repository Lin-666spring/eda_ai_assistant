# -*- coding: utf-8 -*-
import re
from pathlib import Path

line = re.search(r'\(nets.*?\)\n', Path('kicad_boards/x01.kicad_pcb').read_text(encoding='utf-8')).group(0)
pat = re.compile(r'\(net (\d+) "((?:[^"\\]|\\.)*)"\)')
nets = pat.findall(line)
print('net 声明数:', len(nets))
nums = [int(n) for n, _ in nets]
names = [nm for _, nm in nets]
print('序号连续 0..N:', nums == list(range(0, len(nums))))
dups = sorted({n for n in names if names.count(n) > 1})
print('重名数:', len(dups), dups[:5])
weird = [(i, repr(n)) for i, n in enumerate(names) if any(ord(c) > 0x7e or ord(c) < 0x20 for c in n)]
print('含非ASCII/控制符:', len(weird), weird[:6])
back = [(i, repr(n)) for i, n in enumerate(names) if '\\' in n]
print('含反斜杠:', len(back), back[:5])
# 声明之间是否有杂散 token
frags = pat.split(line)
stray = [s for s in frags if s.strip() not in ('', '(nets ', ')', ')', '\n')]
print('杂散片段:', stray[:5] if stray else '无')
