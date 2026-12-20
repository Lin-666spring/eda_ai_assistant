"""B5（v4 前端轮）：关于页真实计数端点 get_app_info。

关于页的「71条设计规则 · 3个自研ML模型 · 5个专业审查Agent」此前是前端
写死的宣传行。本组测试锁住端点的三条契约：

- 正常路径：身份四键来自 src/constants，四个计数与各自注册表/运行时口径
  一致（不许写死常数）；
- 故障注入：任一计数抛错 → 该项 None、整体仍 ok: True、其余计数不受牵连；
- 整体兜底语义：全部计数同时炸 → 仍 ok: True 且四项全 None（每个计数独立
  try/except；最外层 {"ok": False} 兜底只护身份取值这类基础炸点，
  常规计数注入打不穿 —— 按实现的实际语义断言）。
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import main


# ── 故障桩 ──


def _boom(*args, **kwargs):
    raise RuntimeError("exploded")


class _BoomChecker:
    """实例化即炸的 DesignRuleChecker 替身。"""

    def __init__(self):
        raise RuntimeError("checker exploded")


class _BoomLen:
    """len() 即炸的 AGENT_DEFINITIONS 替身。"""

    def __len__(self):
        raise RuntimeError("agents exploded")


# ── 正常路径 ──


class TestGetAppInfoRealCounts:
    def test_identity_keys_from_constants(self):
        from src import constants

        info = main.get_app_info()
        assert info["ok"] is True
        assert info["name"] == constants.APP_NAME
        assert info["name"] == "TraceWise"
        assert info["tagline"] == constants.APP_TAGLINE
        assert info["version"] == constants.APP_VERSION

    def test_tool_count_matches_registry(self):
        from src.agent.tools import ToolRegistry

        info = main.get_app_info()
        assert info["tool_count"] == len(ToolRegistry.get_all())
        assert isinstance(info["tool_count"], int)

    def test_rule_count_matches_checker_registry(self):
        from src.rules.checker import DesignRuleChecker

        info = main.get_app_info()
        assert info["rule_count"] == len(DesignRuleChecker()._rules)
        assert isinstance(info["rule_count"], int)

    def test_agent_count_matches_definitions(self):
        from src.agent.review_agents import AGENT_DEFINITIONS

        info = main.get_app_info()
        assert info["agent_count"] == len(AGENT_DEFINITIONS)
        assert isinstance(info["agent_count"], int)

    def test_ml_model_count_is_int_or_none(self):
        # 口径依赖磁盘产物在场与否，环境差异合法 → int 或 None 都算通过
        info = main.get_app_info()
        assert info["ml_model_count"] is None or isinstance(
            info["ml_model_count"], int)

    def test_ml_model_count_follows_artifacts_on_disk(self, monkeypatch, tmp_path):
        # 口径锁：计数由产物文件是否在场决定（而非写死）。
        # 空目录 → 0；只放意图主产物 → 1；再放元件校准产物 → 2（校准优先）；
        # 只放 SVC 备产物（vectorizer+model 齐全）→ 1（同一条降级链，仍按
        # 1 个组件计）。
        monkeypatch.setattr("src.agent.nlu_engine._ml_data_dir",
                            lambda: str(tmp_path))
        assert main.get_app_info()["ml_model_count"] == 0

        (tmp_path / "models" / "intent_bert").mkdir(parents=True)
        (tmp_path / "models" / "intent_bert" / "model.onnx").write_bytes(b"x")
        assert main.get_app_info()["ml_model_count"] == 1

        (tmp_path / "component_model_calibrated.pt").write_bytes(b"x")
        assert main.get_app_info()["ml_model_count"] == 2

        svc_only = tmp_path / "svc_only"
        (svc_only / "models" / "intent_svc").mkdir(parents=True)
        (svc_only / "models" / "intent_svc" / "vectorizer.joblib").write_bytes(b"x")
        (svc_only / "models" / "intent_svc" / "model.joblib").write_bytes(b"x")
        monkeypatch.setattr("src.agent.nlu_engine._ml_data_dir",
                            lambda: str(svc_only))
        assert main.get_app_info()["ml_model_count"] == 1


# ── 故障注入 ──


class TestGetAppInfoFaultInjection:
    def test_tool_count_explodes(self, monkeypatch):
        from src.agent.tools import ToolRegistry
        from src.rules.checker import DesignRuleChecker

        monkeypatch.setattr(ToolRegistry, "get_all",
                            classmethod(lambda cls: _boom()))
        info = main.get_app_info()
        assert info["ok"] is True
        assert info["tool_count"] is None
        # 其余计数不受牵连
        assert info["rule_count"] == len(DesignRuleChecker()._rules)
        assert isinstance(info["agent_count"], int)

    def test_rule_count_explodes(self, monkeypatch):
        import src.rules.checker as checker_mod
        from src.agent.tools import ToolRegistry

        monkeypatch.setattr(checker_mod, "DesignRuleChecker", _BoomChecker)
        info = main.get_app_info()
        assert info["ok"] is True
        assert info["rule_count"] is None
        assert info["tool_count"] == len(ToolRegistry.get_all())
        assert isinstance(info["agent_count"], int)

    def test_agent_count_explodes(self, monkeypatch):
        from src.agent import review_agents as ra_mod
        from src.agent.tools import ToolRegistry
        from src.rules.checker import DesignRuleChecker

        monkeypatch.setattr(ra_mod, "AGENT_DEFINITIONS", _BoomLen())
        info = main.get_app_info()
        assert info["ok"] is True
        assert info["agent_count"] is None
        assert info["tool_count"] == len(ToolRegistry.get_all())
        assert info["rule_count"] == len(DesignRuleChecker()._rules)

    def test_ml_model_count_explodes(self, monkeypatch):
        monkeypatch.setattr("src.agent.nlu_engine._ml_data_dir", _boom)
        info = main.get_app_info()
        assert info["ok"] is True
        assert info["ml_model_count"] is None
        assert isinstance(info["agent_count"], int)

    def test_all_counts_explode_still_ok(self, monkeypatch):
        # 全部计数同时炸 → 每个独立兜底，整体仍 ok: True 且四项全 None，
        # 身份四键不受影响（最外层 {"ok": False} 兜底护的是身份取值炸点）
        from src.agent import review_agents as ra_mod
        from src.agent.tools import ToolRegistry
        import src.rules.checker as checker_mod

        monkeypatch.setattr(ToolRegistry, "get_all",
                            classmethod(lambda cls: _boom()))
        monkeypatch.setattr(checker_mod, "DesignRuleChecker", _BoomChecker)
        monkeypatch.setattr(ra_mod, "AGENT_DEFINITIONS", _BoomLen())
        monkeypatch.setattr("src.agent.nlu_engine._ml_data_dir", _boom)
        info = main.get_app_info()
        assert info["ok"] is True
        for key in ("tool_count", "rule_count", "ml_model_count", "agent_count"):
            assert info[key] is None
        assert info["name"] == "TraceWise"
        assert info["tagline"]
        assert info["version"]
