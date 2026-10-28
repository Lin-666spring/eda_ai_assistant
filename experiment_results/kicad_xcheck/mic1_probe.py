# -*- coding: utf-8 -*-
"""MIC1 pad2 custom 多边形自交检查。"""
import sys
import zipfile

sys.path.insert(0, r"C:\Users\ASUS\Desktop\eda_ai_assistant")
from pathlib import Path
from src.pcb.epro2_parser import _iter_atoms, _last_pcb_doc_uuid

f = Path(r"C:\Users\ASUS\Desktop\eda_ai_assistant\test_data\_incoming_epro2\78\ProPrj_ 基于ESP32的超级大杂烩_2026-09-14.epro2")
zf = zipfile.ZipFile(f)
epru = next(n for n in zf.namelist() if n.endswith(".epru"))
target = _last_pcb_doc_uuid(zf, epru)
cur_doc = cur_uuid = None
found = 0
with zf.open(epru) as fh:
    for meta, atom in _iter_atoms(fh):
        t = meta.get("type") or ""
        if t == "DOCHEAD":
            cur_doc, cur_uuid = atom.get("docType"), atom.get("uuid")
            continue
        if cur_doc == "FOOTPRINT" and t == "PAD":
            dp = atom.get("defaultPad") or {}
            if dp.get("padType") == "POLYGON" and found < 3:
                found += 1
                pth = dp.get("path")
                print("path[0]类型:", type(pth[0]).__name__ if pth else None,
                      "| 长度:", len(pth) if pth else 0)
                print("首 12 元素:", pth[:12])
                strs = [v for v in pth if isinstance(v, str)]
                print("指令 token:", sorted(set(strs)))
                print()
