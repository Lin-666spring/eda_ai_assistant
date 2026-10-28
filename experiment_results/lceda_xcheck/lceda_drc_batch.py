# -*- coding: utf-8 -*-
"""经 lceda-pro CLI 批量对 78 个转换工程（x01..x78）跑立创EDA专业版 DRC。

每板流程: open --headless → getCurrentProjectInfo 提取 PCB uuid →
openDocument(uuid) + 等待10s(拓扑计算) → pcb_Drc.check(true,false,true)
→ 落盘 raw JSON → session close --destroy。可断点续跑（已有产物即跳过）。

用法:
  python lceda_drc_batch.py x01 x02 x03     # 指定板
  python lceda_drc_batch.py --range 1 6     # x01..x06
产物: lceda_drc_raw/xNN.json + 追加 run.log
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

LC = r"D:\lceda-pro\lceda-pro.exe"
HERE = Path(__file__).parent
PROJ_ROOT = Path(r"C:\Users\ASUS\Documents\LCEDA-Pro\projects\xcheck_eprj3")
RAW = HERE / "lceda_drc_raw"
LOG = HERE / "run.log"


def log(msg: str) -> None:
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def run_cli(args: list[str], timeout: int) -> dict:
    r = subprocess.run([LC, *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout)
    txt = (r.stdout or "").strip()
    try:
        return json.loads(txt.split("\n")[0])
    except (json.JSONDecodeError, IndexError):
        return {"ok": False, "error": f"CLI输出非JSON: {txt[:200]} {r.stderr[:200]}"}


JS_PROBE = """
const info = await eda.dmt_Project.getCurrentProjectInfo();
return info ? JSON.parse(JSON.stringify(info)) : null;
"""


def js_drc(pcb_uuid: str) -> str:
    return f"""
const pcbUuid = '{pcb_uuid}';
await eda.dmt_EditorControl.openDocument(pcbUuid);
await new Promise(r => setTimeout(r, 10000));
let vs = null, err = null;
try {{ vs = await eda.pcb_Drc.check(true, false, true); }} catch (e) {{ err = String((e && e.message) || e); }}
const items = Array.isArray(vs) ? vs : (vs == null ? [] : [vs]);
return {{ err, n: items.length, items: items.map(d => typeof d === 'string' ? d.slice(0, 400) : JSON.stringify(d).slice(0, 400)) }};
"""


def process_board(short: str) -> None:
    out_file = RAW / f"{short}.json"
    if out_file.exists():
        log(f"{short} 已有产物，跳过")
        return
    eprj3 = PROJ_ROOT / short / f"{short}.eprj3"
    if not eprj3.exists():
        out_file.write_text(json.dumps({"ok": False, "error": "eprj3 missing"}), encoding="utf-8")
        log(f"{short} FAIL eprj3 missing")
        return

    o = run_cli(["open", "--path", str(eprj3), "--headless", "true"], 120)
    if not o.get("ok"):
        out_file.write_text(json.dumps({"ok": False, "stage": "open", "error": o.get("error")}, ensure_ascii=False), encoding="utf-8")
        log(f"{short} FAIL open: {str(o.get('error'))[:120]}")
        return
    sid = o["value"]["sessionId"]
    try:
        jf = HERE / "js" / f"_probe_{short}.js"
        jf.write_text(JS_PROBE, encoding="utf-8")
        pcb = None
        for _attempt in range(6):  # 轮询等工程树加载：固定3s在大板/客户端高负载下竞态必输
            time.sleep(5)
            p = run_cli(["invoke", "--session", sid, "--ext-uuid", "eda",
                         "--timeout", "120000", "--code-file", str(jf)], 180)
            if not p.get("ok"):
                raise RuntimeError(f"probe: {str(p.get('error'))[:160]}")
            info = p.get("value") or {}
            for it in (info.get("data") or []):
                if isinstance(it, dict) and it.get("pcb") and it["pcb"].get("uuid"):
                    pcb = it["pcb"]
                    break
                if isinstance(it, dict) and it.get("itemType") == "PCB" and it.get("uuid"):
                    pcb = it  # 部分工程无 Board 包装层，PCB 文档直接挂在 data（x20/x31/x37/x38）
                    break
            if pcb:
                break
        if not pcb:
            raise RuntimeError("projectInfo 中未找到 PCB 文档")

        jf2 = HERE / "js" / f"_drc_{short}.js"
        jf2.write_text(js_drc(pcb["uuid"]), encoding="utf-8")
        t0 = time.time()
        d = run_cli(["invoke", "--session", sid, "--ext-uuid", "eda",
                     "--timeout", "300000", "--code-file", str(jf2)], 360)
        dt = time.time() - t0
        if not d.get("ok"):
            raise RuntimeError(f"drc: {str(d.get('error'))[:200]}")
        val = d.get("value") or {}
        rec = {"ok": True, "source": short, "pcb_name": pcb.get("name"),
               "n": val.get("n"), "items": val.get("items", []),
               "drc_err": val.get("err"), "drc_seconds": round(dt, 1)}
        out_file.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        log(f"{short} OK n={rec['n']} pcb={str(rec['pcb_name'])[:24]} {dt:.0f}s")
    except Exception as e:  # noqa: BLE001
        out_file.write_text(json.dumps({"ok": False, "stage": "run", "error": str(e)[:300]}, ensure_ascii=False), encoding="utf-8")
        log(f"{short} FAIL {str(e)[:160]}")
    finally:
        run_cli(["session", "close", "--session", sid, "--destroy"], 60)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("boards", nargs="*", help="x01 x02 ...")
    ap.add_argument("--range", nargs=2, type=int, metavar=("FROM", "TO"))
    args = ap.parse_args()
    if args.range:
        args.boards = [f"x{i:02d}" for i in range(args.range[0], args.range[1] + 1)]
    RAW.mkdir(exist_ok=True)
    (HERE / "js").mkdir(exist_ok=True)
    for b in args.boards:
        process_board(b)
    done = sorted(p.stem for p in RAW.glob("x*.json"))
    ok = sum(1 for p in RAW.glob("x*.json") if json.loads(p.read_text(encoding="utf-8")).get("ok"))
    log(f"progress: {ok} ok / {len(done)} produced")


if __name__ == "__main__":
    main()
