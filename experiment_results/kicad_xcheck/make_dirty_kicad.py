# -*- coding: utf-8 -*-
"""KiCad 对检管线阳性对照（在 epro2 源上注入确定性缺陷）。

xd01k —— 线宽注入：把最宽带网络走线宽度改成 2mil(0.0508mm)，
         KiCad 默认最小线宽 0.2mm → 必须报 track_width（且只在那段）。
xd02k —— 板边注入：把某带网络走线端点移到板框最小 X 侧 +4mil
         (0.1016mm) 处，10mil(0.254mm) 口径必须报 copper_edge_clearance，
         0.5mm 默认口径也必须报——正是板边口径统一对检的验证锚点。

产物: dirty/xdNNk.epro2
"""
import re
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(r"C:\Users\ASUS\Desktop\eda_ai_assistant")
HERE = Path(__file__).parent
DIRTY = HERE / "dirty"
SRC = ROOT / "test_data" / "_incoming_epro2" / "78" / "ProPrj_ 基于ESP32的超级大杂烩_2026-09-14.epro2"


def read_epru(path: Path):
    zf = zipfile.ZipFile(path)
    epru = next(n for n in zf.namelist() if n.endswith(".epru"))
    return epru, zf.read(epru).decode("utf-8", "replace"), zf.namelist()


def write_epro2(src: Path, dst: Path, epru_name: str, text: str, names: list):
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zout:
        for n in names:
            data = text.encode("utf-8") if n == epru_name else zin.read(n)
            zout.writestr(n, data)


def outline_min_x(text: str) -> float:
    mx = None
    for m in re.finditer(r'\{"type":"POLY"[^|]*\|\|(\{[^\n]*?\})\|', text):
        atom_s = m.group(1)
        if '"BOARD_OUTLINE"' not in atom_s:
            continue
        pm = re.search(r'"path":\[(.*?)\]', atom_s)
        if not pm:
            continue
        nums = [float(v) for v in re.findall(r'-?\d+\.?\d*', pm.group(1))]
        # 点列模式：前两个数是首点；数值流里 xy 交替（含 L/ARC token 已被滤掉）
        xs = nums[0::2]
        if xs and (mx is None or min(xs) < mx):
            mx = min(xs)
    return mx if mx is not None else 0.0


def target_doc_range(text: str):
    """最后一个含铜 PCB 快照在 .epru 文本里的行区间（与生产解析器同口径）。"""
    import sys
    sys.path.insert(0, r"C:\Users\ASUS\Desktop\eda_ai_assistant")
    import io, zipfile as zf2
    from src.pcb.epro2_parser import _last_pcb_doc_uuid

    class _Z:  # 只需支持 open() 逐行迭代
        def __init__(self, data):
            self.data = data

        def open(self, name):
            return io.BytesIO(self.data.encode("utf-8"))

    epru_name = "x.epru"
    target = _last_pcb_doc_uuid(_Z(text), epru_name)
    lines = text.split("\n")
    cur_uuid = None
    copper_ids = set()
    lo, hi, cur_lo = 0, len(lines), 0
    import re as _re
    type_re = _re.compile(r'^\{"type":"([A-Za-z0-9_]+)"')
    last_pcb = None
    ranges = []
    for i, l in enumerate(lines):
        if '"DOCHEAD"' in l[:80]:
            m = _re.search(r'"uuid":"([^"]*)"', l)
            dt = _re.search(r'"docType":"([^"]*)"', l)
            if dt and dt.group(1) == "PCB":
                ranges.append([i, len(lines), m.group(1) if m else None])
                if ranges.__len__() > 1:
                    ranges[-2][1] = i
    if not ranges:
        return 0, len(lines), None
    for r in ranges:
        if r[2] == target:
            return r[0], r[1], target
    return ranges[-1][0], ranges[-1][1], ranges[-1][2]


def make_width_dirty(src: Path, dst: Path):
    epru, text, names = read_epru(src)
    lines = text.split("\n")
    lo, hi, tgt = target_doc_range(text)
    best_i, best_w = -1, -1.0
    for i in range(lo, hi):
        l = lines[i]
        if '"type":"LINE"' not in l or '"netName":""' in l:
            continue
        m = re.search(r'"width":([0-9.]+)', l)
        if m and float(m.group(1)) > best_w:
            best_w, best_i = float(m.group(1)), i
    assert best_i >= 0, "目标快照内无带网络的 LINE 走线"
    lines[best_i] = re.sub(r'"width":[0-9.]+', '"width":2', lines[best_i], count=1)
    write_epro2(src, dst, epru, "\n".join(lines), names)
    return best_i, best_w, tgt


def make_edge_dirty(src: Path, dst: Path):
    import json as _json
    epru, text, names = read_epru(src)
    lines = text.split("\n")
    lo, hi, tgt = target_doc_range(text)
    mx = None
    for i in range(lo, hi):
        l = lines[i]
        if '"type":"POLY"' not in l or '"BOARD_OUTLINE"' not in l:
            continue
        try:
            atom = _json.loads(l.split("||", 1)[1].rstrip("|"))
        except Exception:  # noqa: BLE001
            continue
        pts = []
        for tok in (atom.get("path") or []):
            if isinstance(tok, (int, float)):
                pts.append(float(tok))
        xs = pts[0::2] if pts else []
        if xs and (mx is None or min(xs) < mx):
            mx = min(xs)
    assert mx is not None, "目标快照内无板框"
    best_i, best_d = -1, 1e18
    for i in range(lo, hi):
        l = lines[i]
        if '"type":"LINE"' not in l or '"netName":""' in l:
            continue
        m = re.search(r'"endX":(-?[0-9.]+)', l)
        if not m:
            continue
        d = abs(float(m.group(1)) - mx)
        if d < best_d:
            best_d, best_i = d, i
    assert best_i >= 0
    lines[best_i] = re.sub(r'"endX":-?[0-9.]+', f'"endX":{mx + 4:.4f}',
                           lines[best_i], count=1)
    write_epro2(src, dst, epru, "\n".join(lines), names)
    return best_i, mx, mx + 4, tgt


def main():
    DIRTY.mkdir(exist_ok=True)
    i, w, tgt = make_width_dirty(SRC, DIRTY / "xd01k.epro2")
    print(f"[xd01k] target={str(tgt)[:8]} LINE #{i} width {w} -> 2 mil (0.0508mm)")
    i, mx, newx, tgt = make_edge_dirty(SRC, DIRTY / "xd02k.epro2")
    print(f"[xd02k] target={str(tgt)[:8]} LINE #{i} endX -> {newx:.4f} (板框 min-x={mx:.4f}, 距边 4mil=0.1016mm)")


if __name__ == "__main__":
    main()
