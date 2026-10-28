# -*- coding: utf-8 -*-
"""阳性对照：把一个转换工程的最宽铜走线缩窄到 ~0.05mm，
用于验证立创DRC管线确实会报错（排除"全零=管线坏"假阴性）。

用法: python make_dirty.py x01   →  生成 xcheck_eprj3/xd01/（索引名 xd01）
"""
import json
import re
import shutil
import sys
from pathlib import Path

PROJ_ROOT = Path(r"C:\Users\ASUS\Documents\LCEDA-Pro\projects\xcheck_eprj3")


def main() -> None:
    src = sys.argv[1] if len(sys.argv) > 1 else "x01"
    dst = "xd" + src.lstrip("x")
    sdir = PROJ_ROOT / src
    ddir = PROJ_ROOT / dst
    if ddir.exists():
        shutil.rmtree(ddir)
    shutil.copytree(sdir, ddir)
    # 重命名索引文件与内部 name 字段
    old_idx = ddir / f"{src}.eprj3"
    new_idx = ddir / f"{dst}.eprj3"
    idx = json.loads(old_idx.read_text(encoding="utf-8"))
    idx["name"] = dst
    new_idx.write_text(json.dumps(idx, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
    old_idx.unlink()

    epcb = next((ddir / "pcb").glob("*.epcb2"))
    lines = epcb.read_text(encoding="utf-8").split("\n")
    best_i, best_w = -1, -1.0
    for i, l in enumerate(lines):
        if '"type":"LINE"' not in l or '"netName":""' in l:
            continue
        m = re.search(r'"width":([0-9.]+)', l)
        if m and float(m.group(1)) > best_w:
            best_w, best_i = float(m.group(1)), i
    if best_i < 0:
        print("FAIL: 无带网络的 LINE 走线")
        return
    old_line = lines[best_i]
    # 单位 mil：2mil ≈ 0.0508mm，低于立创默认最小线宽 0.102mm
    lines[best_i] = re.sub(r'"width":[0-9.]+', '"width":2', old_line, count=1)
    epcb.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"[OK] {dst} <- {src}: LINE #{best_i} width {best_w} -> 2 (mil)")
    print("old:", old_line[:160])
    print("new:", lines[best_i][:160])


if __name__ == "__main__":
    main()
