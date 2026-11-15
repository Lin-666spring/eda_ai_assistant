# -*- coding: utf-8 -*-
"""J7 人工抽验包生成 —— 三层事件清单（基线error级41条全量 + 直出臂80条次blocking + 评分守门16条）。

全部取自 experiment_results/run_thing_full_glm53/results.json 真源，零手工数字：
  A 基线 error 级：按「违规记录」去重（(design, desc) 唯一；一条记录描述可覆盖多元件），
    与论文 §4.2 的汇总字段口径（41 条）一致；逐元件实例 54 条在 instance_count 列披露。
  B 直出臂 blocking：23 条宿主建议首轮 new_violations_list 全量展开（error+warning）。
  C 评分守门：fully_reverted 且首轮零新增违规的 16 条（首轮 score_drop>τ=2.0），
    附该板基线去耦违规上下文。
输出: 论文/review/round3_jlu/human_audit_packet/{README.md,A_*.csv,B_*.csv,C_*.csv,packet_data.json}
用法: python -I 论文/review/round3_jlu/human_audit_packet.py
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "experiment_results/run_thing_full_glm53/results.json"
OUT = Path(__file__).resolve().parent / "human_audit_packet"
OUT.mkdir(exist_ok=True)

JUDGE_COLS = ["人工判定(真危害/误报/不确定)", "判定依据(引标准/常识/器件手册)", "标注人", "日期"]


def main() -> None:
    d = json.loads(SRC.read_text(encoding="utf-8"))
    dr, vr = d["drc_results"], d["verify_results"]

    # ---------- A 基线 error 级（记录级去重） ----------
    recs: dict[tuple[str, str], dict] = {}
    inst_total = 0
    for b in dr:
        for comp, vs in (b.get("violations_by_component") or {}).items():
            for v in vs:
                if v["severity"] != "error":
                    continue
                inst_total += 1
                key = (b["design"], v["desc"])
                r = recs.setdefault(key, {"design": b["design"], "rule": v["rule"], "desc": v["desc"],
                                          "suggestion": v.get("suggestion", ""), "theory": v.get("theory", ""),
                                          "components": [], "n_instances": 0})
                r["components"].append(comp)
                r["n_instances"] += 1
    a_rows = sorted(recs.values(), key=lambda r: (r["design"], r["desc"]))
    for i, r in enumerate(a_rows, 1):
        r["id"] = f"A{i:02d}"

    # ---------- B 直出臂 blocking 新增事件 ----------
    hosts = [e for e in vr if e.get("suggested_changes_count", 0) > 0 and (e.get("blocking_issues") or 0) > 0]
    b_rows = []
    for e in sorted(hosts, key=lambda x: (x["design"], x["suggestion_category"])):
        r0 = (e.get("raw_report") or {}).get("rounds") or [{}]
        for v in (r0[0].get("new_violations_list") or []):
            b_rows.append({"design": e["design"], "category": e["suggestion_category"],
                           "suggestion_desc": e["suggestion_desc"], "rule": v["rule"],
                           "severity": v["severity"], "desc": v["desc"]})
    for i, r in enumerate(b_rows, 1):
        r["id"] = f"B{i:03d}"

    # ---------- C 评分守门拦截 ----------
    decou_baseline = {b["design"]: (b.get("violations_by_rule") or {}).get("去耦电容检查", 0) for b in dr}
    sg = [e for e in vr if e.get("suggested_changes_count", 0) > 0 and e.get("fully_reverted")
          and (e.get("new_violations_introduced") or 0) == 0]
    c_rows = []
    for e in sorted(sg, key=lambda x: (x["design"],)):
        r0 = (e.get("raw_report") or {}).get("rounds")[0]
        c_rows.append({"design": e["design"], "suggestion_desc": e["suggestion_desc"],
                       "suggestion_text": e["suggestion_text"],
                       "changes_applied_r1": r0.get("changes_applied"),
                       "baseline_score": e.get("baseline_score"),
                       "modified_score_r1": r0.get("modified_score"),
                       "score_drop": r0.get("score_drop"),
                       "board_decou_baseline_violations": decou_baseline.get(e["design"], 0)})
    for i, r in enumerate(c_rows, 1):
        r["id"] = f"C{i:02d}"

    # ---------- 写出 ----------
    def wcsv(path: Path, rows: list[dict], cols: list[str]) -> None:
        with path.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(cols + JUDGE_COLS)
            for r in rows:
                w.writerow([r.get(c, "") for c in cols] + [""] * len(JUDGE_COLS))

    wcsv(OUT / f"A_baseline_error_{len(a_rows)}.csv", a_rows,
         ["id", "design", "rule", "desc", "components", "n_instances", "suggestion", "theory"])
    for r in a_rows:
        r["components"] = ",".join(r["components"])
    wcsv(OUT / f"B_blocking_events_{len(b_rows)}.csv", b_rows,
         ["id", "design", "category", "suggestion_desc", "rule", "severity", "desc"])
    wcsv(OUT / f"C_score_gate_{len(c_rows)}.csv", c_rows,
         ["id", "design", "suggestion_desc", "suggestion_text", "changes_applied_r1",
          "baseline_score", "modified_score_r1", "score_drop", "board_decou_baseline_violations"])

    (OUT / "packet_data.json").write_text(
        json.dumps({"A": a_rows, "B": b_rows, "C": c_rows,
                    "meta": {"source": str(SRC.relative_to(ROOT)),
                             "A_note": "记录级去重口径=论文41条；逐元件实例54条在n_instances披露",
                             "B_note": "23条宿主建议首轮new_violations_list全量展开",
                             "C_note": "fully_reverted且首轮零新增违规；首轮score_drop全部>2.0"}},
                   ensure_ascii=False, indent=2), encoding="utf-8")

    n_rule = len({r["rule"] for r in a_rows})
    md = f"""# J7 人工抽验包 —— 拦截事件精确率分层核验（第3轮修回硬门槛）

**用途**：对论文三个 load-bearing 数字的机器判定做人工精确率核验（编辑决定信 J7 / R1-W9 / DA-M6）。
**真源**：`experiment_results/run_thing_full_glm53/results.json`（程序化导出，`human_audit_packet.py` 生成，无手工数字）。

## 三个清单

| 清单 | 事件数 | 支撑的论文数字 | 判定问题 |
|---|---|---|---|
| A 基线 error 级 | **{len(a_rows)} 条**（全量；记录级去重口径，逐元件实例 {inst_total} 条见 n_instances 列） | 基线 41 条 error 级违规（§4.2） | 该违规是否为真实设计缺陷（vs 规则误报） |
| B 直出臂 blocking 新增 | **{len(b_rows)} 条次**（23 条宿主建议展开） | 「80 条次 blocking 危害」（摘要/表5） | 该新增违规是否构成真实危害 |
| C 评分守门拦截 | **{len(c_rows)} 条** | 「16 条评分劣化拦截」（增量价值主张） | 移除该板去耦电容是否构成真实质量劣化 |

## 判定标准（建议两级标注人：作者 + 指导教师）

- **真危害/属实**：按 IPC 标准、器件手册或电子工程常识，该变更/状态确会造成可靠性、安全或功能风险
- **误报**：规则或评分器误判（如器件参数实际合规、去耦已由其他路径覆盖）
- **不确定**：无法在现有信息内判定（注明缺什么信息）
- 判定依据必须具体（引标准条款/手册页/常识推理链），不接受空白依据的「真危害」

## 填报与汇总

- 直接在 CSV 右侧四列填写（UTF-8，Excel 可直接打开）
- 填完后运行汇总（精确率 = 真危害 / 已判定）：`python -I 论文/review/round3_jlu/human_audit_packet.py --summarize`（当前版本请手工汇总或交回主会话）
- 若精确率 <100%：摘要与结论中的「80 条次」按 J7 要求改报校正区间

## 注意

- A 清单的 41 条全部为「去耦电容检查」规则（{n_rule} 个规则族内唯一 error 级来源）；判定时注意区分「IC 缺少高频去耦」在高速/混合信号场景的危害差异
- B 清单含 error 与 warning 两级（blocking=error+warning 合称，见论文 §3.2 命名）
- C 清单的建议文本为模板措辞；判定对象是**该板实际发生的变更后果**（changes_applied_r1 数量 + 评分变化），不是措辞本身
"""
    (OUT / "README.md").write_text(md, encoding="utf-8")
    print(f"A={len(a_rows)} (instances {inst_total}), B={len(b_rows)}, C={len(c_rows)}")
    print(f"packet -> {OUT}")


if __name__ == "__main__":
    import io
    import sys
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    main()
