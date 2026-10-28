# -*- coding: utf-8 -*-
"""提取 x01 板里 custom 焊盘多边形做自交/闭合/锚点检查。"""
import re

t = open('kicad_boards/x01.kicad_pcb', encoding='utf-8').read()
i = t.find('MIC1')
seg = t[t.rfind('(footprint', 0, i):t.find('\n\t)', i)]
pads = re.findall(r'\(pad "2"[^)]*custom.*?\(pts (.*?)\)\)', seg, re.S)
if not pads:
    print('未找到 MIC1 pad2 custom')
    raise SystemExit
pts = re.findall(r'\(xy ([-\d.]+) ([-\d.]+)\)', pads[0])
pts = [(float(a), float(b)) for a, b in pts]
print('顶点数:', len(pts), '闭合:', pts[0] == pts[-1])
xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
print('bbox:', min(xs), max(xs), min(ys), max(ys))
print('中心在多边形内?')

def seg_int(p1, p2, p3, p4):
    d1 = (p2[0]-p1[0])*(p3[1]-p1[1]) - (p2[1]-p1[1])*(p3[0]-p1[0])
    d2 = (p2[0]-p1[0])*(p4[1]-p1[1]) - (p2[1]-p1[1])*(p4[0]-p1[0])
    d3 = (p4[0]-p3[0])*(p1[1]-p3[1]) - (p4[1]-p3[1])*(p1[0]-p3[0])
    d4 = (p4[0]-p3[0])*(p2[1]-p3[1]) - (p4[1]-p3[1])*(p2[0]-p3[0])
    return ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0))

n_int = 0
ring = pts[:-1] if pts[0] == pts[-1] else pts
for a in range(len(ring)):
    for b in range(a + 2, len(ring)):
        if a == 0 and b == len(ring) - 1:
            continue
        if seg_int(ring[a], ring[(a+1) % len(ring)], ring[b], ring[(b+1) % len(ring)]):
            n_int += 1
            if n_int < 4:
                print('相交:', a, b, ring[a], ring[b])
print('自交对数:', n_int)
