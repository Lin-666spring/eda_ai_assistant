# -*- coding: utf-8 -*-
"""J15 重复实验批自管理编排器 v2 —— 幂等可断点续跑版。

断电/额度受限场景：
  - 每个配置（Qwen×3 / DeepSeek×3 / GLM A_full×3 / GLM C_norevert×3）按「今日已有
    有效轮数」补足到 3，已完成轮自动跳过（幂等，可任意次重启）；
  - GLM 轮前用最小 API 探针判断额度（HTTP 200 放行 / 1308 等待 10 分钟重探），
    不再依赖固定重置时刻；
  - 在跑中的存量轮（results.json 增长中）等待其完成后再计数；
  - 进度日志：j15_orchestrate.log；完成标记：j15_orchestrate_done.txt。
用法（后台）：.venv/Scripts/python.exe -I 论文/review/round3_jlu/j15_orchestrate.py
"""

from __future__ import annotations

import json
import subprocess
import time
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
EXP = ROOT / "experiment_results"
LOG = Path(__file__).resolve().parent / "j15_orchestrate.log"
DONE = Path(__file__).resolve().parent / "j15_orchestrate_done.txt"
PY = ROOT / ".venv/Scripts/python.exe"
TODAY = datetime.now().strftime("%Y%m%d")

CONFIGS = [
    # (名称, 命令参数, 输出目录前缀)
    ("Qwen", ["scripts/paper_multimodel_subset.py", "--provider", "qwen"], "mm20_qwen_"),
    ("DeepSeek", ["scripts/paper_multimodel_subset.py", "--provider", "deepseek"], "mm20_deepseek_"),
    ("GLM-A_full", ["scripts/paper_ablation_subset.py", "--arms", "A_full"], "ablation2x2_A_full_"),
    ("GLM-C_norevert", ["scripts/paper_ablation_subset.py", "--arms", "C_norevert"], "ablation2x2_C_norevert_"),
]
NEED = 3
J15_START = "20261115"  # J15 批启动日：仅计此后目录，避免混入 10 月原始实验轮（口径不同）


def batch_dirs(prefix: str) -> list[Path]:
    """该前缀且目录名日期 >= J15_START 的目录（跨日累计）。"""
    out = []
    for d in EXP.glob(prefix + "*"):
        stamp = d.name[len(prefix):len(prefix) + 8]
        if stamp >= J15_START:
            out.append(d)
    return sorted(out)


def log(msg: str) -> None:
    line = f"[{datetime.now():%m-%d %H:%M:%S}] {msg}"
    try:
        print(line, flush=True)
    except UnicodeEncodeError:
        print(line.encode("ascii", "replace").decode(), flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def load(d: Path) -> dict | None:
    try:
        return json.loads((d / "results.json").read_text(encoding="utf-8"))
    except Exception:
        return None


def is_valid(d: Path) -> bool:
    """有效轮 = 结构完整(105条/21板) + 质量：parse_error ≤12 且 llm calls ≥40。

    J15 教训：网络废轮（DNS 解析失败/401/402 key 失效被 parse_error 路径吞掉）
    结构完整但零 API 调用，旧口径把它们当有效轮放行，5/7 轮被污染。
    门槛从 5 放宽到 12（2026-11-16 夜）：dashscope 慢响应实测天花板 pe≈9-11
    （连接重试 1.5s/4s 两档后仍失败），pe 条目按口径"不计入通过"且在
    j15_repeat_runs.md 每轮如实披露；402/401 致命错误轮 pe≥48 仍被挡住。
    """
    j = load(d)
    if not j:
        return False
    vr = j.get("verify_results", [])
    if not (len(vr) == 105 and len({e["design"] for e in vr}) == 21):
        return False
    pe = sum(1 for e in vr if (e.get("raw_report") or {}).get("parse_error"))
    calls = (j.get("llm_usage") or {}).get("calls", 0)
    return pe <= 12 and calls >= 40


def is_alive(d: Path, stale_min: float = 20.0) -> bool:
    """results.json 存在且 mtime 近 stale_min 分钟内有更新 → 仍在写入。"""
    f = d / "results.json"
    if not f.exists():
        return False
    return (time.time() - f.stat().st_mtime) / 60 < stale_min


def rounds_of(prefix: str) -> tuple[list[Path], Path | None]:
    """该配置自 J15 批起的全部目录（跨日累计，幂等重启不丢已完成轮）；返回 (有效轮列表, 在跑轮或None)。"""
    dirs = batch_dirs(prefix)
    valid = [d for d in dirs if is_valid(d)]
    running = None
    for d in reversed(dirs):
        if d not in valid and is_alive(d):
            running = d
            break
    return valid, running


def wait_round(d: Path) -> bool:
    log(f"等待在跑轮完成：{d.name}")
    while True:
        if is_valid(d):
            log(f"  {d.name} 完成且有效")
            return True
        if not is_alive(d):
            log(f"  {d.name} 已停滞/死亡（entries={len(load(d) or {}).get('verify_results', [])}）")
            return False
        time.sleep(120)


def run_one(name: str, args: list[str], prefix: str) -> Path | None:
    before = set(EXP.glob(prefix + "*"))
    log(f"{name} 启动: {' '.join(args)}")
    t0 = time.time()
    try:
        subprocess.run([str(PY), *args], cwd=str(ROOT), timeout=4 * 3600,
                       stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    except subprocess.TimeoutExpired:
        log(f"{name} 超时（4h）")
    new = [d for d in set(EXP.glob(prefix + "*")) - before]
    cand = max(new, key=lambda p: p.stat().st_mtime) if new else None
    ok = bool(cand and is_valid(cand))
    info = f"{len(load(cand).get('verify_results', [])) if cand else 0}条" if cand else "无目录"
    log(f"{name} 结束 耗时{(time.time()-t0)/60:.0f}min -> {cand.name if cand else '-'} [{info}] {'OK' if ok else 'INVALID'}")
    return cand if ok else None


def glm_quota_ok() -> bool:
    """最小探针：8 tokens 调用，HTTP 200 即有额度；1308 则无。"""
    import os
    key = ""
    env = ROOT / ".env"
    if env.exists():
        for ln in env.read_text(encoding="utf-8").splitlines():
            if ln.startswith("LLM_API_KEY="):
                key = ln.split("=", 1)[1].strip()
    req = urllib.request.Request(
        "https://open.bigmodel.cn/api/coding/paas/v4/chat/completions",
        data=json.dumps({"model": "glm-5.3-flash",
                         "messages": [{"role": "user", "content": "ok"}],
                         "max_tokens": 4}).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status == 200
    except urllib.error.HTTPError as e:
        body = e.read()[:200]
        log(f"GLM 探针 {e.code}: {body.decode('utf-8', 'replace')[:120]}")
        return False
    except Exception as e:
        log(f"GLM 探针异常: {e}")
        return False


def main() -> None:
    log(f"=== J15 编排器 v2 启动（幂等；目标：每配置{NEED}有效轮）===")
    summary: list[str] = []
    for name, args, prefix in CONFIGS:
        while True:
            valid, running = rounds_of(prefix)
            have = len(valid)
            log(f"{name}: 已有有效轮 {have}/{NEED}" + (f"，在跑 {running.name}" if running else ""))
            if running is not None:
                wait_round(running)
                continue
            if have >= NEED:
                summary.append(f"{name}: {have}轮 OK（含存量）")
                break
            if name.startswith("GLM"):
                while not glm_quota_ok():
                    log("GLM 额度未恢复（1308），10分钟后重探")
                    time.sleep(600)
                log("GLM 探针通过，额度可用")
            d = run_one(f"{name}#{have + 1}", args, prefix)
            if d is None:
                log(f"{name} 本轮无效，重试一次")
                d = run_one(f"{name}#{have + 1}(重试)", args, prefix)
                if d is None:
                    summary.append(f"{name}: 轮次失败，当前有效 {len(rounds_of(prefix)[0])}/{NEED}")
                    break
        valid, _ = rounds_of(prefix)
        for d in valid:
            j = load(d)
            vr = [e for e in j["verify_results"] if e.get("suggested_changes_count", 0) > 0]
            conv = sum(1 for e in vr if e.get("converged"))
            calls = (j.get("llm_usage") or {}).get("calls", "?")
            summary.append(f"  {d.name}: 收敛{conv}/{len(vr)} calls={calls}")
    log("=== 全部配置处理结束 ===")
    DONE.write_text("\n".join(summary) + f"\n[完成于 {datetime.now():%m-%d %H:%M}]", encoding="utf-8")
    log("完成标记 j15_orchestrate_done.txt 已写入")


if __name__ == "__main__":
    main()
