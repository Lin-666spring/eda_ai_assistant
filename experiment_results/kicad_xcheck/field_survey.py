# -*- coding: utf-8 -*-
"""78 板 epro2 字段普查：为 epro2→KiCad 转换器确定需支持的形态域。

统计（只看最后一个 PCB 文档快照 + 其引用的 FOOTPRINT 文档）：
- 铜元素出现的 layerId 集合（走线/过孔/焊盘/覆铜）
- VIA viaType 取值
- FOOTPRINT PAD: defaultPad.padType / hole.holeType / specialPad 非空 /
  padOffset 非零 / plated=false 计数
- PCB 直接 PAD（板级焊盘）同上
- BOARD_OUTLINE 路径里的指令 token（L/ARC/C/R/CIRCLE）
- POUR path 指令 token
"""
import json
import re
import zipfile
from collections import Counter
from pathlib import Path

import sys
sys.path.insert(0, r"C:\Users\ASUS\Desktop\eda_ai_assistant")
from src.pcb.epro2_parser import _iter_atoms, _last_pcb_doc_uuid  # noqa: E402

ROOT = Path(r"C:\Users\ASUS\Desktop\eda_ai_assistant")
FILES = sorted((ROOT / "test_data" / "_incoming_epro2" / "78").glob("*.epro2"))

COPPER_LAYERS = Counter()
VIA_TYPE = Counter()
PAD_SHAPE = Counter()
HOLE_TYPE = Counter()
SPECIAL_PAD = 0
PAD_OFFSET = 0
UNPLATED = 0
OUTLINE_CMD = Counter()
POUR_CMD = Counter()
POURED_SEEN = 0
ARC_TRACKS = 0
boards_with_inner = set()

for k, f in enumerate(FILES, 1):
    try:
        zf = zipfile.ZipFile(f)
        epru = next(n for n in zf.namelist() if n.endswith(".epru"))
        target = _last_pcb_doc_uuid(zf, epru)
        cur_doc = cur_uuid = None
        footprint_pads = {}   # (uuid, elem_id) -> atom（全字段）
        pad_net = {}          # (comp_id, pad_elem) -> net
        comp_fp = {}          # comp_id -> footprint uuid
        with zf.open(epru) as fh:
            for meta, atom in _iter_atoms(fh):
                t = meta.get("type") or ""
                if t == "DOCHEAD":
                    cur_doc, cur_uuid = atom.get("docType"), atom.get("uuid")
                    continue
                if cur_doc == "FOOTPRINT":
                    if t == "PAD":
                        fp = footprint_pads.setdefault((cur_uuid, meta.get("id")), atom)
                        dp = atom.get("defaultPad") or {}
                        PAD_SHAPE[str(dp.get("padType"))] += 1
                        h = atom.get("hole")
                        if h:
                            HOLE_TYPE[str(h.get("holeType"))] += 1
                        if atom.get("specialPad"):
                            global_count = 1
                        if (atom.get("padOffsetX") or atom.get("padOffsetY")):
                            PAD_OFFSET += 1
                        if atom.get("plated") is False:
                            UNPLATED += 1
                    continue
                if cur_doc != "PCB" or cur_uuid != target:
                    continue
                lid = atom.get("layerId")
                if t == "LINE" and atom.get("netName"):
                    COPPER_LAYERS[("LINE", lid)] += 1
                elif t == "ARC" and atom.get("netName"):
                    ARC_TRACKS += 1
                    COPPER_LAYERS[("ARC", lid)] += 1
                elif t == "VIA":
                    VIA_TYPE[str(atom.get("viaType"))] += 1
                elif t == "POUR":
                    for v in atom.get("path") or []:
                        if isinstance(v, str):
                            POUR_CMD[v] += 1
                elif t == "POURED":
                    POURED_SEEN += 1
                elif t == "POLY" and atom.get("polyType") == "BOARD_OUTLINE":
                    for v in atom.get("path") or []:
                        if isinstance(v, str):
                            OUTLINE_CMD[v] += 1
                elif t == "COMPONENT":
                    pass
        inner = {lid for (kind, lid) in COPPER_LAYERS} - {1, 2}
        if inner:
            boards_with_inner.add((f.name[:30], tuple(sorted(inner))))
    except Exception as e:  # noqa: BLE001
        print(f"[{k}] {f.name[:40]}: {type(e).__name__}: {e}")

print("铜元素 layer 分布:", dict(COPPER_LAYERS))
print("VIA viaType:", dict(VIA_TYPE))
print("PAD defaultPad.padType:", dict(PAD_SHAPE))
print("hole.holeType:", dict(HOLE_TYPE))
print("specialPad 非空:", SPECIAL_PAD, "| padOffset 非零:", PAD_OFFSET, "| plated=false:", UNPLATED)
print("板框指令:", dict(OUTLINE_CMD), "| 覆铜指令:", dict(POUR_CMD))
print("POURED 元素总数:", POURED_SEEN, "| 铜 ARC 走线总数:", ARC_TRACKS)
print("含内层板:", boards_with_inner)
