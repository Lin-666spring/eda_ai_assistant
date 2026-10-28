# -*- coding: utf-8 -*-
import re
import subprocess
from pathlib import Path

src = Path('kicad_boards/x08.kicad_pcb').read_text(encoding='utf-8')
head = src[:src.index('\t(net 0')]
nets_blk = '\n'.join(re.findall(r'\n\t\(net [^\n]*', src))
layers = re.search(r"	(layers.*)
", src).group(0)
print('x08 layers:', layers.strip()[:180])


def t(text, tag):
    p = Path(f'output/x8_{tag}.kicad_pcb')
    p.write_text(text, encoding='utf-8', newline='\n')
    r = subprocess.run([r'D:\KiCad\9.0\bin\python.exe', 'output/loadtest.py', str(p.resolve())],
                       capture_output=True, text=True)
    return (r.stdout + r.stderr).strip().splitlines()[-1]


print('head+nets      :', t(head + nets_blk + '\n)', 'hn'))
print('head only      :', t(head + '\n)', 'h'))
two = re.sub(r'\t\(layers[^)]*\)\n',
             '\t(layers (0 "F.Cu" signal) (2 "B.Cu" signal) (13 "F.Paste" user) (15 "B.Paste" user) '
             '(5 "F.SilkS" user "F.Silkscreen") (7 "B.SilkS" user "B.Silkscreen") (1 "F.Mask" user) '
             '(3 "B.Mask" user) (17 "Dwgs.User" user "User.Drawings") (19 "Cmts.User" user "User.Comments") '
             '(25 "Edge.Cuts" user) (27 "Margin" user) (35 "F.Fab" user) (33 "B.Fab" user))\n', head)
print('2层头+nets     :', t(two + nets_blk + '\n)', 'l2'))
# net 名单打印（找非 ASCII/特殊字符）
names = re.findall(r'\(net \d+ "([^"]*)"\)', nets_blk)
print('net 数:', len(names))
print('含特殊字符:', [repr(n) for n in names if any(ord(c) > 0x7e or c in '{}()[]' for c in n)][:8])
