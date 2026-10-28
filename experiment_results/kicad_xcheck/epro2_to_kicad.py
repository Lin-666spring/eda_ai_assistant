# -*- coding: utf-8 -*-
"""epro2 → .kicad_pcb 机械转换器（KiCad DRC 交叉对检用，R4批）。

用途：把 78 板立创专业版工程转换为 KiCad 9 可打开的板文件，让
kicad-cli pcb drc 作为第二个外部 DRC 参照与立创/本项目三方对检。
只转换 DRC 相关的铜几何域：板框(Edge.Cuts)/走线(含弧)/过孔/焊盘
(全形状+钻孔)/覆铜(静态填充)。丝印/阻焊/文本不转换。

坐标语义：立创 .epru 数值为 mil 系（_resolve_scale 判定，同生产解析器）、
Y 轴向下——与 .kicad_pcb 文件坐标同向，数值直拷不做翻转。焊盘绝对坐标
复用生产解析器的已验证变换（含底层元件 Y 镜像，P1-16）。

近似台账（stats['approx']）：每一类几何近似都逐板计数，保真度报告的依据：
- poly_pad_bbox      POLYGON 焊盘退化成外接矩形
- rect_hole_oval     RECT 孔退化为长圆孔
- slot_angle_unres   长圆孔相对角无法独立表达（未做 90° 换轴兜底之外的情形）
- arc_chord          弧离散化为弦（含最大弦差记录）
- bezier_chord       贝塞尔取弦线
- zone_hole_stitch   覆铜挖孔用零宽钥匙孔缝合
- text_copper_skip   铜层文本不转换
- orphan_pad_net     PAD_NET 指向封装里不存在的焊盘（与生产解析器同丢弃）

用法：
  python epro2_to_kicad.py x01              # 单板（kicad_boards/x01.kicad_pcb）
  python epro2_to_kicad.py                  # 78 板全量
"""
from __future__ import annotations

import json
import math
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path

ROOT = Path(r"C:\Users\ASUS\Desktop\eda_ai_assistant")
sys.path.insert(0, str(ROOT))

from src.pcb.epro2_parser import (  # noqa: E402
    _arc_center_angle, _iter_atoms, _last_pcb_doc_uuid, _mm_points, _num,
    _rect_corners, _resolve_scale,
)

SRC_DIR = ROOT / "test_data" / "_incoming_epro2" / "78"
HERE = Path(__file__).parent
OUT_DIR = HERE / "kicad_boards"
MANIFEST = ROOT / "experiment_results" / "lceda_xcheck" / "manifest.json"

#: 立创 layerId → KiCad 铜层名（内层按 ID 升序 → In1..InN，确定性映射；
#: 层的物理顺序只影响命名不影响层间隔离语义）
INNER_COPPER_ORDER = [15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28]

MIL = 0.0254


# ─────────────────────────── 扫描 ───────────────────────────

def scan(path: Path) -> dict:
    """全字段扫描最后一个含铜 PCB 快照 + 全部 FOOTPRINT 文档。"""
    zf = zipfile.ZipFile(path)
    epru = next(n for n in zf.namelist() if n.endswith(".epru"))
    target = _last_pcb_doc_uuid(zf, epru)
    raw = {
        "target": target,
        "layers": {},            # lid → name
        "nets": [],              # NET 定义
        "lines": [], "arcs": [], "vias": [],
        "board_pads": [],        # 板级 PAD（全字段）
        "pad_nets": [],          # (cid, pad_num, net, pad_elem)
        "pours": [],             # POUR 原子
        "poured": {},            # pour元素id → pourFill
        "net_fills": [], "net_polys": [],
        "outlines": [],          # BOARD_OUTLINE path
        "components": {},        # cid → 位置
        "comp_attrs": {},        # cid → attrs
        "fp_pads": {},           # (fp_uuid, elem_id) → PAD 原子
        "copper_text": 0,
    }
    cur_doc = cur_uuid = None
    with zf.open(epru) as fh:
        for meta, atom in _iter_atoms(fh):
            t = meta.get("type") or ""
            if t == "DOCHEAD":
                cur_doc, cur_uuid = atom.get("docType"), atom.get("uuid")
                continue
            if cur_doc == "FOOTPRINT":
                if t == "PAD" and meta.get("id") and cur_uuid:
                    raw["fp_pads"][(cur_uuid, str(meta["id"]))] = atom
                continue
            if cur_doc != "PCB" or cur_uuid != target:
                continue
            if t == "LAYER":
                m = re.match(r'^\["LAYER",(\d+)', meta.get("id") or "")
                if m:
                    raw["layers"][int(m.group(1))] = atom.get("layerName") or ""
            elif t == "NET":
                m = re.match(r'^\["NET","(.*)"\]$', meta.get("id") or "")
                if m and m.group(1):
                    raw["nets"].append(m.group(1))
            elif t == "LINE" and atom.get("netName"):
                raw["lines"].append(atom)
            elif t == "ARC" and atom.get("netName"):
                raw["arcs"].append(atom)
            elif t == "VIA":
                raw["vias"].append(atom)
            elif t == "PAD":
                raw["board_pads"].append(atom)
            elif t == "PAD_NET":
                m = re.match(r'^\["PAD_NET","([^"]*)","([^"]*)","([^"]*)"\]$',
                             meta.get("id") or "")
                if m:
                    raw["pad_nets"].append((m.group(1), m.group(2),
                                            atom.get("padNet") or "", m.group(3)))
            elif t == "POUR":
                raw["pours"].append((str(meta.get("id") or ""), atom))
            elif t == "POURED":
                m = re.match(r'^\["POURED","([^"]*)"\]$', meta.get("id") or "")
                if m:
                    raw["poured"][m.group(1)] = atom.get("pourFill") or []
            elif t == "POLY":
                if atom.get("polyType") == "BOARD_OUTLINE":
                    raw["outlines"].append(atom.get("path") or [])
                elif atom.get("netName"):
                    raw["net_polys"].append(atom)
            elif t == "FILL" and atom.get("netName"):
                raw["net_fills"].append(atom)
            elif t == "TEXT" and atom.get("layerId") in (1, 2, 15, 16, 17, 18):
                raw["copper_text"] += 1
            elif t == "COMPONENT":
                raw["components"][meta.get("id")] = atom
            elif t == "ATTR" and atom.get("parentId"):
                raw["comp_attrs"].setdefault(atom["parentId"], {})[
                    atom.get("key")] = atom.get("value")
    return raw


# ─────────────────────── 几何：弧/环/钥匙孔 ───────────────────────

def _ring_points(path_pts, scale, approx, sag_mm=0.02):
    """一条立创平铺路径 → mm 点列（闭合）。ARC 按弦差自适应离散。"""
    pts: list[tuple[float, float]] = []
    if not path_pts:
        return pts
    head = path_pts[0]
    if isinstance(head, str):
        cmd = head.upper()
        nums = [v for v in path_pts[1:] if isinstance(v, (int, float))]
        if cmd == "R" and len(nums) >= 4:
            pts = _rect_corners(*[float(v) for v in nums[:4]],
                                float(nums[4]) if len(nums) > 4 else 0.0)
            pts = [(x * scale, y * scale) for x, y in pts]
        elif cmd == "CIRCLE" and len(nums) >= 3:
            cx, cy, r = float(nums[0]) * scale, float(nums[1]) * scale, float(nums[2]) * scale
            # 圆 → 90 段多边形（弦差 ≈ r*(1-cos2°)，可忽略）
            n = 90
            pts = [(cx + r * math.cos(2 * math.pi * k / n),
                    cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]
            approx["arc_chord"] = approx.get("arc_chord", 0) + 1
        else:
            pts = []
        return pts
    # 点列模式
    n = len(path_pts)
    if n >= 2 and isinstance(path_pts[0], (int, float)) and isinstance(path_pts[1], (int, float)):
        pts.append((float(path_pts[0]) * scale, float(path_pts[1]) * scale))
        i = 2
    else:
        return pts
    while i < n:
        v = path_pts[i]
        if isinstance(v, str):
            cmd = v.upper()
            if cmd in ("ARC", "CARC"):
                seg = [q for q in path_pts[i + 1:i + 4] if isinstance(q, (int, float))]
                if len(seg) == 3 and pts:
                    ang, ex, ey = float(seg[0]), float(seg[1]) * scale, float(seg[2]) * scale
                    sol = _arc_center_angle(pts[-1], (ex, ey), ang)
                    if sol:
                        cx, cy, r, a0, a1 = sol
                        if r * scale > 1e-6:
                            step = min(math.radians(15),
                                       2 * math.acos(max(-1.0, min(1.0,
                                           1 - (sag_mm / (r * scale))))) if r * scale > sag_mm else math.radians(15))
                            sweep = ang
                            two = 2 * math.pi
                            if sweep > 0:
                                while a1 < a0:
                                    a1 += two
                            else:
                                while a1 > a0:
                                    a1 -= two
                            nseg = max(1, int(math.ceil(abs(a1 - a0) / step)))
                            pts += [(cx + r * math.cos(a0 + (a1 - a0) * k / nseg),
                                     cy + r * math.sin(a0 + (a1 - a0) * k / nseg))
                                    for k in range(1, nseg + 1)]
                            approx["arc_chord"] = approx.get("arc_chord", 0) + 1
                    pts.append((ex, ey))
                i += 4
            elif cmd == "C":
                seg = [q for q in path_pts[i + 1:i + 7] if isinstance(q, (int, float))]
                if len(seg) == 6 and pts:
                    pts.append((float(seg[4]) * scale, float(seg[5]) * scale))
                    approx["bezier_chord"] = approx.get("bezier_chord", 0) + 1
                i += 7
            else:
                i += 1
            continue
        if i + 1 < n and isinstance(path_pts[i + 1], (int, float)):
            pts.append((float(v) * scale, float(path_pts[i + 1]) * scale))
            i += 2
        else:
            i += 1
    return pts


def _stitch_holes(outer: list, holes: list, approx) -> list:
    """外环 + 孔环 → 单环钥匙孔多边形（零宽桥接）。"""
    poly = list(outer)
    for hole in holes:
        if len(hole) < 3:
            continue
        best = None
        for pi, p in enumerate(poly):
            for hi, h in enumerate(hole):
                d = (p[0] - h[0]) ** 2 + (p[1] - h[1]) ** 2
                if best is None or d < best[0]:
                    best = (d, pi, hi)
        if best is None:
            continue
        _, pi, hi = best
        ring = hole[hi:] + hole[:hi]        # 从 hi 出发绕一整圈
        poly = poly[:pi] + [poly[pi], *ring, hole[hi], poly[pi]] + poly[pi + 1:]
        approx["zone_hole_stitch"] = approx.get("zone_hole_stitch", 0) + 1
    return poly


# ─────────────────────── S 表达式输出 ───────────────────────

def _q(s: str) -> str:
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _f(v: float) -> str:
    s = f"{v:.6f}".rstrip("0").rstrip(".")
    return s if s not in ("", "-0") else "0"


def _xy(p) -> str:
    return f"(xy {_f(p[0])} {_f(p[1])})"


class SExp:
    def __init__(self, head, *children):
        self.head, self.kids = head, list(children)

    def add(self, *c):
        self.kids.extend(c)
        return self

    def render(self, indent=0) -> str:
        if not self.kids and not isinstance(self.head, str):
            return "(" + " ".join(str(self.head) if not isinstance(self.head, SExp) else self.head.render(0)) + ")"
        parts = []
        for k in self.kids:
            parts.append(k.render(0) if isinstance(k, SExp) else str(k))
        inner = " ".join([_q(self.head) if isinstance(self.head, str) and " " in str(self.head) else str(self.head)] + parts)
        return "(" + inner + ")"


def _uuid(i: int) -> str:
    return f"00000000-0000-0000-0000-{i:012d}"


# ─────────────────────── 板构建 ───────────────────────

def layer_map(raw) -> dict:
    """立创铜 layerId → KiCad 层名（含内层）。"""
    m = {1: "F.Cu", 2: "B.Cu"}
    inner = sorted({a.get("layerId") for a in raw["lines"] + raw["arcs"] + raw["net_fills"] + raw["net_polys"] + [p for _, p in raw["pours"]]}
                   | {v.get("layerId") for v in raw["vias"] if v.get("layerId")}
                   - {1, 2, None})
    inner = [i for i in INNER_COPPER_ORDER if i in inner] + [i for i in inner if i not in INNER_COPPER_ORDER]
    for k, lid in enumerate(inner, 1):
        m[lid] = f"In{k}.Cu"
    return m


def build(path: Path, short: str):
    raw = scan(path)
    approx: dict = {}
    stats: Counter = Counter()
    scale = _resolve_scale([{"hole": _num(v.get("holeDiameter"))} for v in raw["vias"]])
    lmap = layer_map(raw)
    inner_names = sorted({n for n in lmap.values() if n.startswith("In")})
    # KiCad 9.0.9 载入器缺陷：奇数铜层数的板无法加载（连 KiCad 自己保存的
    # 3/5 层空板都失败，2/4/6 层正常；2026-10-28 实测）。奇数层板补一层
    # 未使用的空内层凑偶——空层无任何图元，不影响 DRC 判定域。
    if len(inner_names) % 2 == 1:
        padded = f"In{len(inner_names) + 1}.Cu"
        inner_names = inner_names + [padded]
        approx["odd_cu_padded"] = 1

    # ---- 网络 ----
    names = set(raw["nets"])
    for a in raw["lines"] + raw["arcs"]:
        if a.get("netName"):
            names.add(a["netName"])
    for v in raw["vias"]:
        if v.get("netName"):
            names.add(v["netName"])
    for cid, pn, net, pe in raw["pad_nets"]:
        if net:
            names.add(net)
    for a in [p for _, p in raw["pours"]] + raw["net_fills"] + raw["net_polys"]:
        if a.get("netName"):
            names.add(a["netName"])
    net_ids = {n: i + 1 for i, n in enumerate(sorted(names))}

    # ---- 层表 ----
    n_cu = 2 + len(inner_names)
    layers = SExp("layers")
    layers.add("(0 \"F.Cu\" signal)")
    for k, nm in enumerate(inner_names, 1):
        layers.add(f"({2 * k + 2} {_q(nm)} signal)")
    layers.add("(2 \"B.Cu\" signal)")
    layers.add("(13 \"F.Paste\" user)")
    layers.add("(15 \"B.Paste\" user)")
    layers.add("(5 \"F.SilkS\" user \"F.Silkscreen\")")
    layers.add("(7 \"B.SilkS\" user \"B.Silkscreen\")")
    layers.add("(1 \"F.Mask\" user)")
    layers.add("(3 \"B.Mask\" user)")
    layers.add("(17 \"Dwgs.User\" user \"User.Drawings\")")
    layers.add("(19 \"Cmts.User\" user \"User.Comments\")")
    layers.add("(25 \"Edge.Cuts\" user)")
    layers.add("(27 \"Margin\" user)")
    layers.add("(35 \"F.Fab\" user)")
    layers.add("(33 \"B.Fab\" user)")

    net_lines = ['\t(net 0 "")']
    for n, i in sorted(net_ids.items(), key=lambda kv: kv[1]):
        net_lines.append(f"\t(net {i} {_q(n)})")

    items: list[str] = []      # 走线/过孔/zone/gr_* 文本
    uid = [0]

    def next_uuid() -> str:
        uid[0] += 1
        return _uuid(uid[0])

    # ---- 走线 ----
    for a in raw["lines"]:
        ln = lmap.get(a.get("layerId"), "F.Cu")
        items.append(
            f"(segment (start {_f(_num(a['startX']) * scale)} {_f(_num(a['startY']) * scale)})"
            f" (end {_f(_num(a['endX']) * scale)} {_f(_num(a['endY']) * scale)})"
            f" (width {_f(max(0.01, _num(a.get('width')) * scale))})"
            f" (layer {_q(ln)}) (net {net_ids.get(a['netName'], 0)})"
            f" (uuid {next_uuid()}))")
        stats["segments"] += 1
    for a in raw["arcs"]:
        ln = lmap.get(a.get("layerId"), "F.Cu")
        s = (_num(a["startX"]) * scale, _num(a["startY"]) * scale)
        e = (_num(a["endX"]) * scale, _num(a["endY"]) * scale)
        sol = _arc_center_angle(s, e, _num(a.get("angle")))
        if sol is None:
            items.append(
                f"(segment (start {_f(s[0])} {_f(s[1])}) (end {_f(e[0])} {_f(e[1])})"
                f" (width {_f(max(0.01, _num(a.get('width')) * scale))})"
                f" (layer {_q(ln)}) (net {net_ids.get(a['netName'], 0)})"
                f" (uuid {next_uuid()}))")
            stats["arc_degenerate_chord"] += 1
            continue
        cx, cy, r, a0, a1 = sol
        sweep = _num(a.get("angle"))
        two = 2 * math.pi
        if sweep > 0:
            while a1 < a0:
                a1 += two
        else:
            while a1 > a0:
                a1 -= two
        am = a0 + (a1 - a0) / 2
        mid = (cx + r * math.cos(am), cy + r * math.sin(am))
        items.append(
            f"(arc (start {_f(cx)} {_f(cy)}) (mid {_f(mid[0])} {_f(mid[1])})"
            f" (end {_f(e[0])} {_f(e[1])})"
            f" (width {_f(max(0.01, _num(a.get('width')) * scale))})"
            f" (layer {_q(ln)}) (net {net_ids.get(a['netName'], 0)})"
            f" (uuid {next_uuid()}))")
        stats["arcs"] += 1

    # ---- 过孔 ----
    for v in raw["vias"]:
        net = net_ids.get(v.get("netName"), 0)
        span = ("\"F.Cu\" \"B.Cu\"")
        items.append(
            f"(via (at {_f(_num(v['centerX']) * scale)} {_f(_num(v['centerY']) * scale)})"
            f" (size {_f(max(0.05, _num(v.get('viaDiameter')) * scale))})"
            f" (drill {_f(max(0.02, _num(v.get('holeDiameter')) * scale))})"
            f" (layers {span}) (net {net}) (uuid {next_uuid()}))")
        stats["vias"] += 1

    # ---- 焊盘 ----
    def emit_pad(fp, ref, comp, pad_atom, pad_net):
        dp = pad_atom.get("defaultPad") or {}
        hole = pad_atom.get("hole")
        shape = str(dp.get("padType") or "RECT")
        w = _num(dp.get("width")) * scale
        h = _num(dp.get("height")) * scale
        rad = _num(dp.get("radius")) * scale
        # 相对坐标 → 绝对（与生产解析器同一套已验证变换）
        rx, ry = _num(pad_atom.get("centerX")), _num(pad_atom.get("centerY"))
        ang_c = _num(comp.get("angle")) or 0.0
        cs, sn = math.cos(math.radians(ang_c)), math.sin(math.radians(ang_c))
        ry_eff = -ry if comp.get("layer_id") == 2 else ry
        x = (comp["x"] + rx * cs - ry_eff * sn) * scale
        y = (comp["y"] + rx * sn + ry_eff * cs) * scale
        ang_total = ang_c + (_num(pad_atom.get("padAngle")) or 0.0)
        kicad_ang = -ang_total          # 立创顺时针为正(视觉) → KiCad 逆时针为正
        thru = hole is not None
        pad_type = "thru_hole" if thru else "smd"
        if thru and pad_atom.get("plated") is False:
            pad_type = "np_thru_hole"
        if thru:
            pads_layers = '(layers "*.Cu" "*.Mask")'
        else:
            side = lmap.get(pad_atom.get("layer_id"), "F.Cu")
            if side in ("F.Cu", "B.Cu"):
                pre = side[0]                    # F / B
                pads_layers = f'(layers "{side}" "{pre}.Paste" "{pre}.Mask")'
            else:
                # 内层 SMD 焊盘：KiCad 不支持，退化为所在内层（无 Paste/Mask）
                pads_layers = f'(layers "{side}")'
        drill_s = ""
        if thru:
            ht = str((hole or {}).get("holeType") or "ROUND")
            hw = _num((hole or {}).get("width")) * scale
            hh = _num((hole or {}).get("height")) * scale
            rel = _num(pad_atom.get("relativeAngle")) or 0.0
            pad_a = _num(pad_atom.get("padAngle")) or 0.0
            if ht == "RECT":
                approx["rect_hole_oval"] = approx.get("rect_hole_oval", 0) + 1
            if abs(hw - hh) > 1e-6 and abs(((rel - pad_a) % 180.0) - 90.0) < 1.0:
                hw, hh = hh, hw          # 孔相对角 90° → 换轴兜底
            elif abs(hw - hh) > 1e-6 and ((rel % 180.0) not in (0.0, 90.0, 180.0)
                                          and abs((rel % 180) - 0) > 1 and abs((rel % 180) - 90) > 1):
                approx["slot_angle_unres"] = approx.get("slot_angle_unres", 0) + 1
            ox = _num(pad_atom.get("padOffsetX")) * scale
            oy = _num(pad_atom.get("padOffsetY")) * scale
            off_s = f"(offset {_f(ox)} {_f(oy)}) " if (abs(ox) > 1e-6 or abs(oy) > 1e-6) else ""
            if abs(hw - hh) > 1e-6:
                drill_s = f"(drill {off_s}oval {_f(hw)} {_f(hh)})"
            else:
                drill_s = f"(drill {off_s}{_f(max(hw, 0.05))})"
        # 形状
        if shape == "POLYGON" and dp.get("path"):
            pth = dp["path"]
            rings_src = pth if (pth and isinstance(pth[0], list)) else [pth]
            rings = [_ring_points(r, scale, approx) for r in rings_src]
            rings = [r for r in rings if len(r) >= 3]
            if len(rings) > 1:
                rings = [_stitch_holes(rings[0], rings[1:], approx)]
                approx["poly_pad_stitch"] = approx.get("poly_pad_stitch", 0) + 1
            if rings:
                pts = rings[0]
                # KiCad custom 焊盘要求单一闭合多边形：去连续重复点 + 显式闭合
                dedup = [pts[0]]
                for k in range(1, len(pts)):
                    if pts[k] != pts[k - 1]:
                        dedup.append(pts[k])
                if dedup[0] != dedup[-1]:
                    dedup.append(dedup[0])
                pts = dedup
                # 锚点必须落在多边形上（新月形等原点在外 → union 分裂成两块）。
                # 把焊盘原点平移到首顶点，顶点坐标相应偏移——绝对位置仍由
                # (at) 承载，几何不变。
                ax, ay = pts[0]
                pts = [(px - ax, py - ay) for px, py in pts]
                xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
                w2, h2 = max(xs) - min(xs), max(ys) - min(ys)
                prim = (f"(primitives (gr_poly (pts {' '.join(_xy(p) for p in pts)})"
                        f" (width 0) (fill yes)))")
                net_s = f" (net {net_ids.get(pad_net, 0)} {_q(pad_net)})" if pad_net and net_ids.get(pad_net) else ""
                # 锚点最小化（0.01mm 落在首顶点上），铜面积完全由多边形定义
                return (f'  (pad {_q(str(pad_atom.get("num") or "1"))} {pad_type} custom'
                        f' (at {_f(x + ax)} {_f(y + ay)} {_f(kicad_ang)}) (size 0.01 0.01)'
                        f' {drill_s} {pads_layers}{net_s}'
                        f' (options (clearance outline) (anchor rect)) {prim}'
                        f' (uuid {next_uuid()}))')
        if shape == "ELLIPSE":
            ki_shape = "circle" if abs(w - h) < 1e-6 else "oval"
        elif shape == "OVAL":
            ki_shape = "oval" if abs(w - h) > 1e-6 else "circle"
        elif shape == "RECT":
            if rad > 1e-6 and min(w, h) > 1e-6:
                ki_shape = "roundrect"
            else:
                ki_shape = "rect"
        else:
            if shape == "NGON":
                ki_shape = "circle"
            else:                       # POLYGON 无 path / 未知形态 → 外接矩形
                ki_shape = "rect"
                approx["poly_pad_bbox"] = approx.get("poly_pad_bbox", 0) + 1
        rr = f" (roundrect_rratio {_f(min(0.5, rad / min(w, h)))})" if ki_shape == "roundrect" else ""
        net_s = f" (net {net_ids.get(pad_net, 0)} {_q(pad_net)})" if pad_net and net_ids.get(pad_net) else ""
        return (f'  (pad {_q(str(pad_atom.get("num") or "1"))} {pad_type} {ki_shape}'
                f' (at {_f(x)} {_f(y)} {_f(kicad_ang)}) (size {_f(max(w, 0.05))} {_f(max(h, 0.05))})'
                f' {drill_s} {pads_layers}{net_s}{rr}'
                f' (uuid {next_uuid()}))')

    # 元件 → footprint（origin 放置、焊盘绝对坐标烘焙）
    fp_lines: list[str] = []
    comps = raw["components"]
    # PAD_NET 聚合：cid → {pad_elem: net}
    pn_by_comp: dict[str, dict[str, str]] = {}
    for cid, pn, net, pe in raw["pad_nets"]:
        if net:
            pn_by_comp.setdefault(cid, {})[pe] = net
    for cid, comp in comps.items():
        attrs = raw["comp_attrs"].get(cid) or {}
        ref = attrs.get("Designator") or f"C{cid}"
        fp_uuid = attrs.get("Footprint")
        side = "B.Cu" if comp.get("layer_id") == 2 else "F.Cu"
        thru_any = [1]
        pads_txt = []
        for pe, net in (pn_by_comp.get(cid) or {}).items():
            pad_atom = raw["fp_pads"].get((fp_uuid, pe))
            if pad_atom is None:
                approx["orphan_pad_net"] = approx.get("orphan_pad_net", 0) + 1
                continue
            txt = emit_pad(None, ref, comp, pad_atom, net)
            if txt:
                pads_txt.append(txt)
                stats["pads"] += 1
        if pads_txt:
            attrs_s = "(attr through_hole)" if any("thru_hole" in p for p in pads_txt) else "(attr smd)"
            fp_lines.append(
                f'\t(footprint "xconv:{re.sub(r"[^A-Za-z0-9_?.+-]", "_", ref)}"\n'
                f'\t\t(layer {_q(side)}) (uuid {next_uuid()}) (at 0 0)\n'
                f'\t\t(property "Reference" {_q(ref)} (at 0 0) (layer "F.SilkS") (hide yes) (uuid {next_uuid()})\n'
                f'\t\t\t(effects (font (size 1 1) (thickness 0.15))))\n'
                f'\t\t(property "Value" "x" (at 0 0) (layer "F.Fab") (hide yes) (uuid {next_uuid()})\n'
                f'\t\t\t(effects (font (size 1 1) (thickness 0.15))))\n'
                f'\t\t{attrs_s}\n' + "\n".join(pads_txt) + "\n\t)")
            stats["footprints"] += 1

    # 板级焊盘 → 一个特殊 footprint
    bp = []
    for a in raw["board_pads"]:
        comp0 = {"x": 0.0, "y": 0.0, "angle": 0.0, "layer_id": 1}
        a2 = dict(a)
        a2["centerX"] = _num(a.get("centerX"))
        a2["centerY"] = _num(a.get("centerY"))
        txt = emit_pad(None, "BP", comp0, a2, a.get("netName") or "")
        if txt:
            bp.append(txt)
            stats["board_pads"] += 1
    if bp:
        fp_lines.append(
            '\t(footprint "xconv:BOARD_PADS" (layer "F.Cu") (uuid %s) (at 0 0)\n'
            '\t\t(property "Reference" "BP" (at 0 0) (layer "F.SilkS") (hide yes) (uuid %s)\n'
            '\t\t\t(effects (font (size 1 1) (thickness 0.15))))\n'
            '\t\t(property "Value" "x" (at 0 0) (layer "F.Fab") (hide yes) (uuid %s)\n'
            '\t\t\t(effects (font (size 1 1) (thickness 0.15))))\n'
            '\t\t(attr smd)\n' % (next_uuid(), next_uuid(), next_uuid())
            + "\n".join(bp) + "\n\t)")
        stats["footprints"] += 1

    # ---- 覆铜（POUR：静态搬运 POURED 实际填充；FILL/POLY：实体铜形）----
    zone_lines: list[str] = []
    for pelem, p in raw["pours"]:
        # POURED 的 meta id = ["POURED", <POUR元素id>]，按元素 id 关联
        fills = raw["poured"].get(pelem) or []
        ln = lmap.get(p.get("layerId"), "F.Cu")
        net = p.get("netName") or ""
        ni = net_ids.get(net, 0)
        outer = _ring_points((p.get("path") or [[]])[0] if p.get("path") else [], scale, approx)
        if len(outer) < 3:
            stats["pour_no_outline"] += 1
            outer = None
        poly_s = f"(polygon (pts {' '.join(_xy(pt) for pt in outer)}))" if outer else ""
        fill_s = ""
        n_isl = 0
        for e in fills:
            rings = [_ring_points(r, scale, approx) for r in (e.get("path") or [])]
            rings = [r for r in rings if len(r) >= 3]
            if not rings:
                continue
            poly = _stitch_holes(rings[0], rings[1:], approx)
            fill_s += (f"\n\t\t(filled_polygon (layer {_q(ln)}) (island)"
                       f" (pts {' '.join(_xy(pt) for pt in poly)}))")
            n_isl += 1
        if fills and n_isl == 0:
            stats["pour_fill_unparsed"] += 1
        if not outer and n_isl == 0:
            continue
        zone_lines.append(
            f"\t(zone (net {ni}) (net_name {_q(net)}) (layer {_q(ln)}) (hatch edge 0.5)"
            f"\n\t\t(connect_pads (clearance 0.2))"
            f"\n\t\t(min_thickness 0.1)"
            f"\n\t\t(fill yes (thermal_gap 0.2) (thermal_bridge_width 0.2))"
            + (f"\n\t\t{poly_s}" if poly_s else "") + fill_s + "\n\t)")
        stats["pours"] += 1
        stats["poured_islands"] += n_isl

    for kind, rows in (("FILL", raw["net_fills"]), ("POLY", raw["net_polys"])):
        for a in rows:
            ln = lmap.get(a.get("layerId"), "F.Cu")
            net = a.get("netName") or ""
            ni = net_ids.get(net, 0)
            path = a.get("path") or []
            # FILL: path = [环, 环...]（嵌套）；POLY: path = 单环平铺（点列/R/CIRCLE 模式）
            rings_src = path if (path and isinstance(path[0], list)) else [path]
            rings = [_ring_points(r, scale, approx) for r in rings_src]
            rings = [r for r in rings if len(r) >= 3]
            if not rings:
                stats[f"{kind.lower()}_unparsed"] += 1
                continue
            poly = _stitch_holes(rings[0], rings[1:], approx)
            pts_s = " ".join(_xy(pt) for pt in poly)
            zone_lines.append(
                f"\t(zone (net {ni}) (net_name {_q(net)}) (layer {_q(ln)}) (hatch edge 0.5)"
                f"\n\t\t(connect_pads (clearance 0.2))"
                f"\n\t\t(min_thickness 0.1)"
                f"\n\t\t(fill yes (thermal_gap 0.2) (thermal_bridge_width 0.2))"
                f"\n\t\t(polygon (pts {pts_s}))"
                f"\n\t\t(filled_polygon (layer {_q(ln)}) (pts {pts_s}))"
                "\n\t)")
            stats[f"{kind.lower()}s"] += 1

    # ---- 板框 ----
    edge: list[str] = []
    for path in raw["outlines"]:
        if not path:
            continue
        if isinstance(path[0], str):
            cmd = path[0].upper()
            nums = [v for v in path[1:] if isinstance(v, (int, float))]
            if cmd == "R" and len(nums) >= 4:
                for p1, p2 in zip(_rect_corners(*[float(v) for v in nums[:4]],
                                                float(nums[4]) if len(nums) > 4 else 0.0),
                                  _rect_corners(*[float(v) for v in nums[:4]],
                                                float(nums[4]) if len(nums) > 4 else 0.0)[1:] +
                                  [_rect_corners(*[float(v) for v in nums[:4]],
                                                 float(nums[4]) if len(nums) > 4 else 0.0)[0]]):
                    edge.append(f"\t(gr_line (start {_f(p1[0] * scale)} {_f(p1[1] * scale)})"
                                f" (end {_f(p2[0] * scale)} {_f(p2[1] * scale)})"
                                f" (stroke (width 0.05) (type solid)) (layer \"Edge.Cuts\")"
                                f" (uuid {next_uuid()}))")
                stats["outline_R"] += 1
            elif cmd == "CIRCLE" and len(nums) >= 3:
                cx, cy, r = float(nums[0]) * scale, float(nums[1]) * scale, float(nums[2]) * scale
                edge.append(f"\t(gr_circle (center {_f(cx)} {_f(cy)}) (end {_f(cx + r)} {_f(cy)})"
                            f" (stroke (width 0.05) (type solid)) (layer \"Edge.Cuts\")"
                            f" (uuid {next_uuid()}))")
                stats["outline_circle"] += 1
            continue
        pts: list = []
        if len(path) >= 2 and isinstance(path[0], (int, float)):
            pts.append((float(path[0]) * scale, float(path[1]) * scale))
            i = 2
        else:
            continue
        segs: list[tuple] = []      # (p_start, p_end, arc_sol|None)
        while i < len(path):
            v = path[i]
            if isinstance(v, str):
                cmd = v.upper()
                if cmd in ("ARC", "CARC"):
                    seg = [q for q in path[i + 1:i + 4] if isinstance(q, (int, float))]
                    if len(seg) == 3:
                        e = (float(seg[1]) * scale, float(seg[2]) * scale)
                        segs.append((pts[-1], e, _arc_center_angle(pts[-1], e, float(seg[0]))))
                        pts.append(e)
                    i += 4
                elif cmd == "C":
                    seg = [q for q in path[i + 1:i + 7] if isinstance(q, (int, float))]
                    if len(seg) == 6:
                        e = (float(seg[4]) * scale, float(seg[5]) * scale)
                        segs.append((pts[-1], e, None))
                        pts.append(e)
                        approx["bezier_chord"] = approx.get("bezier_chord", 0) + 1
                    i += 7
                else:
                    i += 1
                continue
            if i + 1 < len(path) and isinstance(path[i + 1], (int, float)):
                e = (float(v) * scale, float(path[i + 1]) * scale)
                segs.append((pts[-1], e, None))
                pts.append(e)
                i += 2
            else:
                i += 1
        for s, e, sol in segs:
            if sol:
                cx, cy, r, a0, a1 = sol
                m = _arc_mid((cx, cy), r, a0, math.atan2(e[1] - cy, e[0] - cx))
                # gr_arc 的 start 是弧起点（track arc 的 start 才是圆心）
                edge.append(f"\t(gr_arc (start {_f(s[0])} {_f(s[1])}) (mid {_f(m[0])} {_f(m[1])})"
                            f" (end {_f(e[0])} {_f(e[1])})"
                            f" (stroke (width 0.05) (type solid)) (layer \"Edge.Cuts\")"
                            f" (uuid {next_uuid()}))")
                stats["outline_arc"] += 1
            else:
                edge.append(f"\t(gr_line (start {_f(s[0])} {_f(s[1])}) (end {_f(e[0])} {_f(e[1])})"
                            f" (stroke (width 0.05) (type solid)) (layer \"Edge.Cuts\")"
                            f" (uuid {next_uuid()}))")
                stats["outline_line"] += 1
    if raw["copper_text"]:
        approx["text_copper_skip"] = raw["copper_text"]

    board = (
        f"(kicad_pcb\n\t(version 20241229)\n\t(generator \"xconv\")\n\t(generator_version \"9.0\")\n"
        f"\t(general (thickness 1.6) (legacy_teardrops no))\n\t(paper \"A4\")\n"
        f"\t{layers.render()}\n"
        f"\t(setup (pad_to_mask_clearance 0))\n"
        + "\n".join(net_lines) + "\n"
        + "\n".join(items)
        + "\n" + "\n".join(zone_lines)
        + "\n" + "\n".join(edge)
        + "\n" + "\n".join(fp_lines)
        + "\n)\n"
    )
    stats["copper_layers"] = n_cu
    stats["nets"] = len(net_ids)
    return board, dict(stats), approx


def _arc_mid(c, r, a0, a1):
    two = 2 * math.pi
    if a1 < a0:
        a1 += two
    am = (a0 + a1) / 2
    return (c[0] + r * math.cos(am), c[1] + r * math.sin(am))


def main():
    OUT_DIR.mkdir(exist_ok=True)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {}
    src_by_short = {v.get("source"): k for k, v in manifest.items() if v.get("ok")}
    stats_path = HERE / "convert_stats.json"
    stats_all = {}
    if stats_path.exists():     # 单板重转时累积，不覆盖其他板的记录
        try:
            stats_all = json.loads(stats_path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            stats_all = {}
    boards = sys.argv[1:] or None
    for f in sorted(SRC_DIR.glob("*.epro2")):
        short = src_by_short.get(f.name) or f.stem[:20]
        if boards and short not in boards and not any(b in f.name for b in boards):
            continue
        try:
            text, stats, approx = build(f, short)
            out = OUT_DIR / f"{short}.kicad_pcb"
            out.write_text(text, encoding="utf-8", newline="\n")
            stats_all[short] = {"source": f.name, "ok": True, "stats": stats, "approx": approx}
            print(f"{short} OK seg={stats.get('segments', 0)} arc={stats.get('arcs', 0)} via={stats.get('vias', 0)}"
                  f" pad={stats.get('pads', 0)} fp={stats.get('footprints', 0)} pour={stats.get('pours', 0)}"
                  f" isl={stats.get('poured_islands', 0)} cu={stats.get('copper_layers', 0)}")
        except Exception as e:  # noqa: BLE001
            stats_all[short] = {"source": f.name, "ok": False, "error": f"{type(e).__name__}: {e}"}
            print(f"{short} FAIL {type(e).__name__}: {e}")
    stats_path.write_text(
        json.dumps(stats_all, ensure_ascii=False, indent=1), encoding="utf-8")
    n_ok = sum(1 for v in stats_all.values() if v.get("ok"))
    print(f"[DONE] {n_ok}/{len(stats_all)}")


if __name__ == "__main__":
    main()
