# -*- coding: utf-8 -*-
import re
import subprocess
from pathlib import Path

src = Path('kicad_boards/x01.kicad_pcb').read_text(encoding='utf-8')
head = src[:src.index('\t(nets')]
probe = Path('probe_zone.kicad_pcb').read_text(encoding='utf-8')
phead = probe[:probe.index('\t(net 0')]
nets_blk = '\t(nets (net 0 "") (net 1 "A"))\n'


def try_text(text, tag):
    p = Path(f'output/hs_{tag}.kicad_pcb')
    p.write_text(text + ')\n', encoding='utf-8', newline='\n')
    r = subprocess.run([r'D:\KiCad\9.0\bin\python.exe', 'output/loadtest.py', str(p.resolve())],
                       capture_output=True, text=True)
    return (r.stdout + r.stderr).strip().splitlines()[-1] == 'OK'


# 1) probe 头 + x01 风格的 nets(带 (nets 包裹))
print('probe头 + (nets包裹):', try_text(phead + nets_blk, 'a'))
# 2) x01 头 + probe 风格 nets（无 (nets) 包裹、每行一个）
x01_nets_probe_style = head + '\t(net 0 "")\n\t(net 1 "A")\n'
print('x01头 + 无包裹nets:', try_text(x01_nets_probe_style, 'b'))
# 3) x01 头换 generator_version
print('x01头(gv9.0) + 包裹nets:', try_text(head.replace('(generator_version "1")', '(generator_version "9.0")') + nets_blk, 'c'))
# 4) x01 头 2 层版
layers2 = re.sub(r'\(layers[^)]*\)',
                 '(layers (0 "F.Cu" signal) (2 "B.Cu" signal) (13 "F.Paste" user) (15 "B.Paste" user) '
                 '(5 "F.SilkS" user "F.Silkscreen") (7 "B.SilkS" user "B.Silkscreen") (1 "F.Mask" user) '
                 '(3 "B.Mask" user) (17 "Dwgs.User" user "User.Drawings") (19 "Cmts.User" user "User.Comments") '
                 '(25 "Edge.Cuts" user) (27 "Margin" user) (35 "F.Fab" user) (33 "B.Fab" user))',
                 head)
print('x01头(2层) + 包裹nets:', try_text(layers2 + nets_blk, 'd'))
