# -*- coding: utf-8 -*-
"""本项目引擎在78板上的干净基线（立创DRC交叉对检用）。

与 scripts/paper_module_injection.py 同口径：Epro2Parser 取最后一个
PCB 文档快照，DesignRuleChecker.check_all 输出全量违规明细。
产物: experiment_results/lceda_xcheck/ours_baseline.json
"""
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(r"C:\Users\ASUS\Desktop\eda_ai_assistant")
sys.path.insert(0, str(ROOT))

from src.pcb.epro2_parser import Epro2Parser, bom_rows_to_items  # noqa: E402
from src.rules.checker import DesignRuleChecker  # noqa: E402

OUT = ROOT / "experiment_results" / "lceda_xcheck" / "ours_baseline.json"


def main() -> None:
    files = sorted((ROOT / "test_data" / "_incoming_epro2" / "78").glob("*.epro2"))
    out = {"generated": datetime.now().isoformat(), "engine": "DesignRuleChecker(68 rules)", "boards": {}}
    for i, f in enumerate(files, 1):
        rec = {}
        try:
            pcb = Epro2Parser().parse(str(f))
            bom = bom_rows_to_items(pcb.bom_items)
            ck = DesignRuleChecker()
            vs = ck.check_all(bom, pcb.component_positions, pcb_data=pcb)
            rec = {
                "ok": True,
                "n": len(vs),
                "rule_errors": ck.rule_errors,
                "violations": [
                    {"rule": v.rule_name, "sev": getattr(v.severity, "value", str(v.severity)),
                     "desc": v.description, "loc": v.location}
                    for v in vs
                ],
            }
        except Exception as e:  # noqa: BLE001
            rec = {"ok": False, "error": f"{type(e).__name__}: {e}"}
        out["boards"][f.name] = rec
        print(f"[{i:2d}/{len(files)}] {f.stem[:44]} n={rec.get('n', 'ERR')}")
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    n_ok = sum(1 for r in out["boards"].values() if r.get("ok"))
    total_v = sum(r.get("n", 0) for r in out["boards"].values() if r.get("ok"))
    print(f"[DONE] ok={n_ok}/{len(files)} total_violations={total_v} -> {OUT}")


if __name__ == "__main__":
    main()
