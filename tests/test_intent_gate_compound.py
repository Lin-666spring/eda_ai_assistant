"""a12 批意图侧工程改进回归测试 — OOD 置信门 + 复合句分句兜底

背景：a11 压力实验（experiment_results/a11_intent_2026_11_13）发现
- OOD 错误更自信（conf≥0.9 错误 TextCNN 10 / BERT 7），NLUEngine 内置
  OOD 门对 conf≥0.9 无关键词佐证输入硬编码放行；
- G1 复合指令严格 acc 仅 0.50，尾句偏置 40-45%。

工程侧修复（a12-B）：
- src/config.py:NLUConfig — 可配置置信门（默认 0.97，a14 重定，依据见注释
  与 experiment_results/a14_intent_2026_11_15/DECISION_gate_2026-11-15.md）
- src/agent/router.py — confidence_gate_intercept / keyword_has_evidence /
  split_compound_input / format_compound_reply
- src/core/controller.py — _try_ai 接线（分句前置 + 执行带内门拦截降级）
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import pytest

from src.agent.router import (
    LLMRouter,
    TaskIntent,
    format_compound_reply,
    split_compound_input,
)
from src.config import NLUConfig
from src.config import config as app_config
from src.core.controller import AppController


# ——— fixtures ———


@pytest.fixture
def controller():
    """无 AI 的 controller"""
    return AppController(api_key="")


class _FakeNLU:
    """脚本化 NLU 引擎替身 — classify 结果按序弹出"""

    def __init__(self, results):
        self.results = list(results)
        self.calls = []

    def classify(self, text):
        self.calls.append(text)
        return self.results.pop(0)

    def get_clarification_question(self, text):
        return "CLARIFY_MARKER: " + text


@pytest.fixture
def gate_on():
    """默认开启的置信门（evidence-only，阈值 0.97，a14 重定）"""
    saved = app_config.nlu
    app_config.nlu = NLUConfig()
    yield app_config.nlu
    app_config.nlu = saved


# ——— NLUConfig 配置项 ———


class TestNLUConfig:
    def test_defaults(self):
        cfg = NLUConfig()
        assert cfg.intent_confidence_gate_enabled is True
        assert cfg.intent_confidence_gate == pytest.approx(0.97)
        assert cfg.intent_confidence_gate_evidence_only is True
        assert cfg.compound_split_enabled is True

    def test_env_override(self, monkeypatch):
        monkeypatch.setenv("NLU_INTENT_CONFIDENCE_GATE", "0")
        monkeypatch.setenv("NLU_CONFIDENCE_GATE_THRESHOLD", "0.93")
        monkeypatch.setenv("NLU_CONFIDENCE_GATE_EVIDENCE_ONLY", "0")
        monkeypatch.setenv("NLU_COMPOUND_SPLIT", "0")
        cfg = NLUConfig()
        assert cfg.intent_confidence_gate_enabled is False
        assert cfg.intent_confidence_gate == pytest.approx(0.93)
        assert cfg.intent_confidence_gate_evidence_only is False
        assert cfg.compound_split_enabled is False

    def test_app_config_has_nlu(self):
        assert isinstance(app_config.nlu, NLUConfig)


# ——— keyword_has_evidence（与 NLUEngine OOD 门同口径）———


class TestKeywordEvidence:
    def test_bom_keywords(self):
        assert LLMRouter.keyword_has_evidence("帮我合并BOM中的元件") is True

    def test_rule_keywords(self):
        assert LLMRouter.keyword_has_evidence("检查设计规则") is True

    def test_gibberish_no_evidence(self):
        assert LLMRouter.keyword_has_evidence("xyzabc 乱码输入") is False

    def test_pinyin_no_evidence(self):
        """a11 G2 拼音混排句 — 无中文关键词直击"""
        assert LLMRouter.keyword_has_evidence("现在ruan件开的是哪个wenjian哦") is False


# ——— 置信门判定 ———


class TestConfidenceGateIntercept:
    def test_no_evidence_below_gate_intercepted(self, gate_on):
        assert LLMRouter.confidence_gate_intercept(
            "现在ruan件开的是哪个wenjian哦", "LOCAL_ONLY", 0.95,
        ) is True

    def test_conf_at_gate_passes(self, gate_on):
        assert LLMRouter.confidence_gate_intercept(
            "现在ruan件开的是哪个wenjian哦", "LOCAL_ONLY", 0.97,
        ) is False

    def test_conf_above_gate_passes(self, gate_on):
        assert LLMRouter.confidence_gate_intercept(
            "现在ruan件开的是哪个wenjian哦", "LOCAL_ONLY", 0.99,
        ) is False

    def test_evidence_present_passes_in_evidence_only_mode(self, gate_on):
        """evidence-only 口径：有关键词佐证的输入不被置信门拦截"""
        assert LLMRouter.confidence_gate_intercept(
            "帮我合并BOM中的元件", "BOM_ANALYSIS", 0.95,
        ) is False

    def test_evidence_intercepted_when_evidence_only_off(self):
        saved = app_config.nlu
        app_config.nlu = NLUConfig(intent_confidence_gate_evidence_only=False)
        try:
            assert LLMRouter.confidence_gate_intercept(
                "帮我合并BOM中的元件", "BOM_ANALYSIS", 0.95,
            ) is True
        finally:
            app_config.nlu = saved

    def test_below_execute_band_not_intercepted(self, gate_on):
        """执行带以下由 controller 既有分层接管，门不重复拦截"""
        assert LLMRouter.confidence_gate_intercept(
            "现在ruan件开的是哪个wenjian哦", "LOCAL_ONLY", 0.69,
        ) is False

    def test_text_chat_never_intercepted(self, gate_on):
        assert LLMRouter.confidence_gate_intercept(
            "现在ruan件开的是哪个wenjian哦", "TEXT_CHAT", 0.95,
        ) is False

    def test_task_intent_enum_name_accepted(self, gate_on):
        assert LLMRouter.confidence_gate_intercept(
            "现在ruan件开的是哪个wenjian哦", TaskIntent.LOCAL_ONLY.name, 0.95,
        ) is True

    def test_gate_disabled(self):
        saved = app_config.nlu
        app_config.nlu = NLUConfig(intent_confidence_gate_enabled=False)
        try:
            assert LLMRouter.confidence_gate_intercept(
                "现在ruan件开的是哪个wenjian哦", "LOCAL_ONLY", 0.95,
            ) is False
        finally:
            app_config.nlu = saved

    def test_custom_threshold_boundary(self):
        saved = app_config.nlu
        app_config.nlu = NLUConfig(intent_confidence_gate=0.90)
        try:
            below = LLMRouter.confidence_gate_intercept(
                "现在ruan件开的是哪个wenjian哦", "LOCAL_ONLY", 0.8999,
            )
            at = LLMRouter.confidence_gate_intercept(
                "现在ruan件开的是哪个wenjian哦", "LOCAL_ONLY", 0.90,
            )
            assert below is True and at is False
        finally:
            app_config.nlu = saved


# ——— 复合句分句 ———


class TestSplitCompoundInput:
    def test_xian_then(self):
        assert split_compound_input(
            "先跑一遍全板的规则检查，跑完之后把违规项导出成一份清单",
        ) == ["跑一遍全板的规则检查", "把违规项导出成一份清单"]

    def test_shunbian(self):
        clauses = split_compound_input(
            "帮我把这次的检查结果整理成PDF报告，顺便再看看BOM里哪些料有停产风险",
        )
        assert clauses == [
            "帮我把这次的检查结果整理成PDF报告",
            "看看BOM里哪些料有停产风险",
        ]

    def test_completion_haohou(self):
        clauses = split_compound_input(
            "帮我写一个检查过孔密度的Python脚本，写好后直接用它跑一遍全板检查",
        )
        assert clauses == [
            "帮我写一个检查过孔密度的Python脚本",
            "用它跑一遍全板检查",
        ]

    def test_lingwai_after_question(self):
        clauses = split_compound_input(
            "什么是Tg值？另外帮我看一眼这张板材截图上的标识对不对",
        )
        assert clauses == [
            "什么是Tg值",
            "帮我看一眼这张板材截图上的标识对不对",
        ]

    def test_zai_leading(self):
        clauses = split_compound_input(
            "查一下TPS5430的典型应用电路，再给我讲讲Buck拓扑的工作原理",
        )
        assert clauses == [
            "查一下TPS5430的典型应用电路",
            "给我讲讲Buck拓扑的工作原理",
        ]

    def test_three_clauses(self):
        clauses = split_compound_input("合并BOM，然后校验封装，最后导出报告")
        assert clauses == ["合并BOM", "校验封装", "导出报告"]

    def test_generationhou_shunbian(self):
        clauses = split_compound_input(
            "写一段自动统计BOM元件数量的代码，生成后顺便用它检查一下位号有没有重复",
        )
        assert clauses == [
            "写一段自动统计BOM元件数量的代码",
            "用它检查一下位号有没有重复",
        ]

    # ——— 非复合输入不触发 ———

    def test_no_signal_enumeration(self):
        """纯标点枚举无复合信号，不切分"""
        assert split_compound_input("查询STM32F103C8T6的规格参数，包括封装尺寸和温度范围") == []

    def test_single_clause_xian(self):
        """句首「先」但无第二子句 → 非复合"""
        assert split_compound_input("先合并BOM") == []

    def test_plain_single_action(self):
        assert split_compound_input("帮我合并BOM") == []
        assert split_compound_input("看看电源线的载流是否达标") == []

    def test_empty_input(self):
        assert split_compound_input("") == []
        assert split_compound_input("   ") == []

    def test_no_connective_compound_miss(self):
        """无连接词的真复合句（a11 G1 #2）— 已知不触发，如实记录"""
        assert split_compound_input(
            "把这版设计的评估结论写成一份正式报告，报告里把没过的规则也列出来",
        ) == []

    def test_max_clauses_cap(self):
        text = "合并BOM，然后校验封装，然后导出报告，然后检查规则，然后分析布局，然后生成脚本"
        clauses = split_compound_input(text)
        assert len(clauses) <= 5

    def test_statistics_wancheng_not_mangled(self):
        """「统计完成后…」不被完成式前缀剥成残句"""
        clauses = split_compound_input("统计一下BOM，统计完成后把结果导出成报表")
        assert any("统计" in c for c in clauses)


# ——— format_compound_reply ———


class TestFormatCompoundReply:
    def _results(self):
        return [
            {"text": "跑一遍全板的规则检查", "intent": "RULE_CHECK",
             "confidence": 0.97, "gated": False},
            {"text": "把违规项导出成一份清单", "intent": "REPORT_GEN",
             "confidence": 0.91, "gated": True},
        ]

    def test_contains_both_intents_in_order(self):
        reply = format_compound_reply(self._results())
        assert "2 个子任务" in reply
        assert reply.index("RULE_CHECK") < reply.index("REPORT_GEN")

    def test_contains_clauses(self):
        reply = format_compound_reply(self._results())
        assert "跑一遍全板的规则检查" in reply
        assert "把违规项导出成一份清单" in reply

    def test_gated_marked_uncertain(self):
        reply = format_compound_reply(self._results())
        assert "不确定" in reply

    def test_confidence_formatted(self):
        reply = format_compound_reply(self._results())
        assert "0.97" in reply and "0.91" in reply


# ——— controller 接线 ———


class TestControllerCompoundFallback:
    def test_multi_intent_returns_compound_reply(self, controller, gate_on):
        fake = _FakeNLU([
            ("BOM_ANALYSIS", 0.95, {}),
            ("REPORT_GEN", 0.93, {}),
        ])
        controller._nlu_engine, controller._nlu_ready = fake, True
        out = controller._try_ai("合并BOM，然后把结果导出成报告")
        assert "复合指令" in out
        assert "BOM_ANALYSIS" in out and "REPORT_GEN" in out
        # 逐句分类，非整句
        assert fake.calls == ["合并BOM", "把结果导出成报告"]

    def test_same_intent_falls_through(self, controller, gate_on):
        fake = _FakeNLU([
            ("BOM_ANALYSIS", 0.95, {}),
            ("BOM_ANALYSIS", 0.94, {}),
            ("BOM_ANALYSIS", 0.96, {}),
        ])
        controller._nlu_engine, controller._nlu_ready = fake, True
        controller._execute_with_intent = lambda *a, **k: "EXECUTED_MARKER"
        out = controller._try_ai("合并BOM，然后校验封装")
        assert out == "EXECUTED_MARKER"
        # 前两句分句分类 + 整句一次
        assert fake.calls[-1] == "合并BOM，然后校验封装"

    def test_compound_disabled(self, controller):
        saved = app_config.nlu
        app_config.nlu = NLUConfig(compound_split_enabled=False)
        try:
            fake = _FakeNLU([
                ("BOM_ANALYSIS", 0.95, {}),
                ("REPORT_GEN", 0.93, {}),
                ("BOM_ANALYSIS", 0.96, {}),
            ])
            controller._nlu_engine, controller._nlu_ready = fake, True
            controller._execute_with_intent = lambda *a, **k: "EXECUTED_MARKER"
            out = controller._try_ai("合并BOM，然后把结果导出成报告")
            assert out == "EXECUTED_MARKER"
            assert fake.calls == ["合并BOM，然后把结果导出成报告"]
        finally:
            app_config.nlu = saved

    def test_low_confidence_clause_gated_marked(self, controller, gate_on):
        """分句路径里低于置信门且无佐证的子任务标注不确定"""
        fake = _FakeNLU([
            ("BOM_ANALYSIS", 0.96, {}),
            ("LOCAL_ONLY", 0.80, {}),
        ])
        controller._nlu_engine, controller._nlu_ready = fake, True
        out = controller._try_ai("统计一下BOM，顺便把当前模式换一下哦")
        assert "复合指令" in out
        assert "不确定" in out


class TestControllerGateDegradation:
    def test_gate_intercept_clarifies(self, controller, gate_on):
        """执行带内无佐证低阈输入 → 澄清，不执行"""
        fake = _FakeNLU([("LOCAL_ONLY", 0.95, {})])
        controller._nlu_engine, controller._nlu_ready = fake, True
        controller._execute_with_intent = lambda *a, **k: "EXECUTED_MARKER"
        out = controller._try_ai("现在ruan件开的是哪个wenjian哦")
        assert "CLARIFY_MARKER" in out
        assert out != "EXECUTED_MARKER"

    def test_gate_disabled_executes(self, controller):
        saved = app_config.nlu
        app_config.nlu = NLUConfig(intent_confidence_gate_enabled=False)
        try:
            fake = _FakeNLU([("LOCAL_ONLY", 0.95, {})])
            controller._nlu_engine, controller._nlu_ready = fake, True
            controller._execute_with_intent = lambda *a, **k: "EXECUTED_MARKER"
            out = controller._try_ai("现在ruan件开的是哪个wenjian哦")
            assert out == "EXECUTED_MARKER"
        finally:
            app_config.nlu = saved

    def test_evidence_input_executes_in_evidence_only_mode(self, controller, gate_on):
        """有佐证输入在 evidence-only 口径下不受门影响"""
        fake = _FakeNLU([("BOM_ANALYSIS", 0.95, {})])
        controller._nlu_engine, controller._nlu_ready = fake, True
        controller._execute_with_intent = lambda *a, **k: "EXECUTED_MARKER"
        out = controller._try_ai("帮我合并BOM中的元件")
        assert out == "EXECUTED_MARKER"

    def test_degrade_without_nlu_text_chat_fallback(self, controller):
        """NLU 不可用时落 TEXT_CHAT 兜底并提示不确定"""
        out = controller._degrade_by_confidence_gate(
            "随便什么输入", TaskIntent.LOCAL_ONLY, 0.95, nlu=None,
        )
        assert "不太确定" in out
        assert "LOCAL_ONLY" in out

    def test_degrade_with_nlu_clarifies(self, controller, gate_on):
        fake = _FakeNLU([])
        out = controller._degrade_by_confidence_gate(
            "随便什么输入", TaskIntent.VISUAL, 0.95, nlu=fake,
        )
        assert "CLARIFY_MARKER" in out
# ——— a14 回归锚：0.97 门重定的档间差异锁 ———


class TestGate097MarginalAnchor:
    """a14 批回归锚（experiment_results/a14_intent_2026_11_15/
    DECISION_gate_2026-11-15.md）

    a13 模型上「查一下这颗电容的容值和精度」BERT conf=0.9756、无关键词
    佐证（a13 gate_eval_records.json bert_main，evidence=false）：0.97 门
    放行执行，0.98 门拦截转澄清——这句是 0.98→0.97 重定唯一的行为差异句
    （0.98 档多拦的唯一 eval 正确句）。参数化锁住档间差异，防止回漂。
    """

    MARGINAL_TEXT = "查一下这颗电容的容值和精度"
    MARGINAL_CONF = 0.9756
    MARGINAL_INTENT = "COMPONENT_LOOKUP"

    @pytest.mark.parametrize(
        ("gate", "expect_intercept"),
        [(0.97, False), (0.98, True)],
        ids=["gate097_marginal_executes", "gate098_marginal_intercepts"],
    )
    def test_gate_097_marginal_sentence_executes(
        self, controller, gate, expect_intercept,
    ):
        saved = app_config.nlu
        app_config.nlu = NLUConfig(intent_confidence_gate=gate)
        try:
            # 前置：该句确无关键词佐证（门走 evidence-only 拦截口径）
            assert LLMRouter.keyword_has_evidence(self.MARGINAL_TEXT) is False
            assert LLMRouter.confidence_gate_intercept(
                self.MARGINAL_TEXT, self.MARGINAL_INTENT, self.MARGINAL_CONF,
            ) is expect_intercept
            fake = _FakeNLU([(self.MARGINAL_INTENT, self.MARGINAL_CONF, {})])
            controller._nlu_engine, controller._nlu_ready = fake, True
            controller._execute_with_intent = lambda *a, **k: "EXECUTED_MARKER"
            out = controller._try_ai(self.MARGINAL_TEXT)
            if expect_intercept:
                assert out != "EXECUTED_MARKER"
                assert "CLARIFY_MARKER" in out
            else:
                assert out == "EXECUTED_MARKER"
        finally:
            app_config.nlu = saved
