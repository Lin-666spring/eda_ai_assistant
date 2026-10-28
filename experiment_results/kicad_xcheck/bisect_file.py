# -*- coding: utf-8 -*-
"""对 kicad_boards/x01.kicad_pcb 做顶层分区剥离定位载入失败。"""
import re
import subprocess
import sys
from pathlib import Path

SRC = Path(sys.argv[1] if len(sys.argv) > 1 else 'kicad_boards/x01.kicad_pcb')
src = SRC.read_text(encoding='utf-8')


def try_load(text: str, tag: str) -> str:
    p = Path(f'output/bx_{tag}.kicad_pcb')
    p.write_text(text, encoding='utf-8', newline='\n')
    r = subprocess.run([r'D:\KiCad\9.0\bin\python.exe', 'output/loadtest.py', str(p.resolve())],
                       capture_output=True, text=True)
    return (r.stdout + r.stderr).strip().splitlines()[-1]


# 顶层元素切分：以 \n\t( 开头，配对到缩进 \t) 或单行
def split_top(text):
    head = text[:text.index('\n\t(')]
    tail = text.rstrip()
    assert tail.endswith(')')
    items = re.findall(r'\n\t\((footprint|segment|arc|via|zone|gr_line|gr_arc|gr_circle|gr_rect)\b[^\n]*(?:\n(?!\t\()[^\n]*)*', text)
    return head, tail


# 简化：逐类剥离（multiline 的 zone/footprint 用括号配对近似——zone 收尾是 \n\t)，footprint 收尾是 \n\t)）
variants = {}
variants['full'] = src
variants['no-zone'] = re.sub(r'\n\t\(zone\b.*?\n\t\)', '', src, flags=re.S)
variants['no-fp'] = re.sub(r'\n\t\(footprint\b.*?\n\t\)', '', src, flags=re.S)
variants['no-gr'] = re.sub(r'\n\t\(gr_(?:line|arc|circle|rect)\b[^\n]*', '', src)
variants['no-track'] = re.sub(r'\n\t\((?:segment|arc|via)\b[^\n]*', '', src)
both = re.sub(r'\n\t\(zone\b.*?\n\t\)', '', src, flags=re.S)
variants['only-fp'] = re.sub(r'\n\t\(gr_(?:line|arc|circle|rect)\b[^\n]*', '',
                             re.sub(r'\n\t\((?:segment|arc|via)\b[^\n]*', '', both))
variants['no-fp-no-zone'] = re.sub(r'\n\t\(footprint\b.*?\n\t\)', '',
                                   re.sub(r'\n\t\(zone\b.*?\n\t\)', '', src, flags=re.S), flags=re.S)

for tag, t in variants.items():
    print(f'{tag:14s} ->', try_load(t, tag))
