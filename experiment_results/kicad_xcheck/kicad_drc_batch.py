# -*- coding: utf-8 -*-
"""KiCad DRC 批跑（R4 三方对检）。

每板两遍：
  pass default —— 无 .kicad_pro，KiCad 9 原生默认口径（铜-铜 0.2mm、
                  板边 0.5mm、最小线宽 0.2mm 等）
  pass 10mil  —— 写同名 .kicad_pro 注入自定义规则：板边间距阈值压到
                  0.254mm 对齐立创 1oz 铜厚默认口径（copperThickness1oz）

产物: kicad_drc/xNN.json + kicad_drc/xNN_10mil.json + drc_run.log
可断点续跑。用法: python kicad_drc_batch.py [板号...]（默认全部）
"""
import json
import subprocess
import sys
import time
from pathlib import Path

KC = r"D:\KiCad\9.0\bin\kicad-cli.exe"
HERE = Path(__file__).parent
BOARDS = HERE / "kicad_boards"
OUT = HERE / "kicad_drc"
LOG = HERE / "drc_run.log"

PRO_TMPL = json.dumps({
    "board": {"design_settings": {"rules": {
        # 板边铜间距阈值对齐立创 1oz 铜厚口径（copperThickness1oz ≈ 0.254mm）
        "min_copper_edge_clearance": 0.254,
    }}},
    "meta": {"filename": "x", "version": 1},
}, ensure_ascii=False, indent=1)


def log(msg):
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def run_drc(board: Path, out: Path) -> dict:
    r = subprocess.run([KC, "pcb", "drc", "--format", "json", "--severity-all",
                        "-o", str(out), str(board)],
                       capture_output=True, text=True, timeout=600, encoding="utf-8")
    try:
        return json.loads(out.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {"error": (r.stdout + r.stderr)[:300]}


def process(short: str):
    board = BOARDS / f"{short}.kicad_pcb"
    if not board.exists():
        log(f"{short} SKIP no board file")
        return
    o1, o2 = OUT / f"{short}.json", OUT / f"{short}_10mil.json"
    pro = BOARDS / f"{short}.kicad_pro"
    if not o1.exists():
        d = run_drc(board, o1)
        n = len(d.get("violations", [])) if "violations" in d else -1
        log(f"{short} default: n={n}")
    if not o2.exists():
        pro.write_text(PRO_TMPL, encoding="utf-8")
        try:
            d = run_drc(board, o2)
            n = len(d.get("violations", [])) if "violations" in d else -1
            log(f"{short} 10mil: n={n}")
        finally:
            pro.unlink(missing_ok=True)


def main():
    OUT.mkdir(exist_ok=True)
    shorts = sys.argv[1:] or sorted(
        p.stem for p in BOARDS.glob("x*.kicad_pcb"))
    for s in shorts:
        try:
            process(s)
        except Exception as e:  # noqa: BLE001
            log(f"{s} FAIL {type(e).__name__}: {e}")
    ok1 = sum(1 for p in OUT.glob("x*.json") if "_" not in p.stem and
              "violations" in json.loads(p.read_text(encoding="utf-8")))
    ok2 = sum(1 for p in OUT.glob("x*_10mil.json") if
              "violations" in json.loads(p.read_text(encoding="utf-8")))
    log(f"progress: default {ok1} / 10mil {ok2}")


if __name__ == "__main__":
    main()
