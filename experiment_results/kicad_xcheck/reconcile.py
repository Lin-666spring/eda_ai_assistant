# -*- coding: utf-8 -*-
"""机械对账：转换器统计 vs 生产解析器 Epro2Parser 同板计数。

- segments: 解析器 trace 段数（按 net/layer 聚合前的原始 LINE 数）与
  转换器 segments 对齐（解析器把同 net+layer 聚成折线，段总数=Σsegments）
- vias: 两边都数 VIA 元素
- pads: 解析器 pcb.pads（有网络的元件焊盘）；转换器 emit 的焊盘含无网络
  的（orphan 之外按 PAD_NET 对齐）——差值应≈0
"""
import json
import sys
from pathlib import Path

ROOT = Path(r"C:\Users\ASUS\Desktop\eda_ai_assistant")
sys.path.insert(0, str(ROOT))
from src.pcb.epro2_parser import Epro2Parser  # noqa: E402

cs = json.loads(Path(__file__).parent.joinpath('convert_stats.json').read_text(encoding='utf-8'))
man = json.loads(ROOT.joinpath('experiment_results/lceda_xcheck/manifest.json').read_text(encoding='utf-8'))
src_by_short = {v['source']: k for k, v in man.items() if v.get('ok')}

print(f"{'板':6s} {'seg_c':>6s} {'seg_p':>6s} {'via_c':>5s} {'via_p':>5s} {'pad_c':>5s} {'pad_p':>5s} {'弧':>4s} {'孤岛':>4s}")
tot_diff = 0
for short in sorted(cs):
    v = cs[short]
    if not v.get('ok'):
        print(short, 'CONVERT FAIL', v.get('error'))
        continue
    f = ROOT / 'test_data/_incoming_epro2/78' / v['source']
    pcb = Epro2Parser().parse(str(f))
    seg_p = sum(len(t.segments) for t in pcb.traces)
    st = v['stats']
    d = st.get('segments', 0) - seg_p + st.get('vias', 0) - pcb.via_count
    tot_diff += abs(d)
    flag = ' <<<' if d else ''
    print(f"{short:6s} {st.get('segments',0):6d} {seg_p:6d} {st.get('vias',0):5d} {pcb.via_count:5d}"
          f" {st.get('pads',0):5d} {len(pcb.pads):5d} {st.get('arcs',0):4d} {st.get('poured_islands',0):4d}{flag}")
print('seg+via 总差:', tot_diff)
