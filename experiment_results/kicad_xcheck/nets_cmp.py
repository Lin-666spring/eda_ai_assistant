# -*- coding: utf-8 -*-
import re
from pathlib import Path

line = re.search(r'\(nets.*?\)\n', Path('kicad_boards/x01.kicad_pcb').read_text(encoding='utf-8')).group(0)
names = re.findall(r'\(net \d+ "((?:[^"\\]|\\.)*)"\)', line)[1:]
recon = '(nets ' + ' '.join([f'(net 0 "")'] + [f'(net {i+1} "{n}")' for i, n in enumerate(names)]) + ')\n'
raw = line
print('raw == recon:', raw == recon)
if raw != recon:
    for i, (a, b) in enumerate(zip(raw, recon)):
        if a != b:
            print('首个差异 @', i)
            print('raw  :', repr(raw[max(0, i-40):i+40]))
            print('recon:', repr(recon[max(0, i-40):i+40]))
            break
    print('len raw/recon:', len(raw), len(recon))
