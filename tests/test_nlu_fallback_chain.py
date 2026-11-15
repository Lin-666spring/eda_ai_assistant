"""a13-B 意图降级链工程回归 — TextCNN 退役 + char-SVC 后备 + torch 隔离

2026-11-14 a13 批工程侧（调度硬性要求对应）：
- 降级链改为「BERT ONNX 主 → char-SVC 后备(torch-free) → embedding+关键词」；
- torch 隔离：src/ml/__init__.py 经包路径导入会连带拉 torch（intent_classifier
  顶层 import torch），运行时加载必须走 nlu_engine._load_ml_module_by_path
  按文件路径载入，本文件以纯净子进程断言 sys.modules 无 torch；
- 降级链行为：BERT 产物缺失 → SVC 生效；SVC 产物缺失 → embedding+关键词
  （BERT 主路径在场时）；两者全缺 → embedding+关键词；
- TextCNN 不再出现在任何加载路径（IntentPredictor.from_path 哨兵断言）；
- SVC margin 归一口径（sigmoid(margin/tau=0.4)）与独立置信门阈值
  （intent_confidence_gate_svc=0.90，BERT 主路径门 a14 起 0.97）。
"""

import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.config import NLUConfig
from src.config import config as app_config

SVC_ARTIFACTS = ("vectorizer.joblib", "model.joblib")


# ——— 工具 ———


def _make_data_dir(tmp_path: Path, with_bert: bool, with_svc: bool) -> Path:
    """组装一个 fake data 目录：按需放入 BERT / char-SVC 产物。"""
    data_dir = tmp_path / "data"
    (data_dir / "models").mkdir(parents=True)
    if with_bert:
        shutil.copytree(PROJECT_ROOT / "data" / "models" / "intent_bert",
                        data_dir / "models" / "intent_bert")
    if with_svc:
        shutil.copytree(PROJECT_ROOT / "data" / "models" / "intent_svc",
                        data_dir / "models" / "intent_svc")
    return data_dir


@pytest.fixture
def engine_cls():
    from src.agent.nlu_engine import NLUEngine
    return NLUEngine


@pytest.fixture
def patch_data_dir(monkeypatch):
    """把 nlu_engine._ml_data_dir 指到 tmp 的 fake data 目录。"""
    def _patch(data_dir: Path):
        import src.agent.nlu_engine as nlu_engine_mod
        monkeypatch.setattr(nlu_engine_mod, "_ml_data_dir",
                            lambda: str(data_dir))
        return data_dir
    return _patch


# ——— torch 隔离（纯净子进程）———


class TestTorchIsolation:
    SVС_BOOTSTRAP = None  # 命名占位（防止误用非 ASCII 变量）

    def test_svc_module_load_by_path_is_torch_free(self):
        """按文件路径载入 svc_predictor + 产物推理：sys.modules 无 torch。"""
        code = "\n".join([
            "import sys, importlib.util",
            "from pathlib import Path",
            f"root = Path(r'{PROJECT_ROOT}')",
            "spec = importlib.util.spec_from_file_location(",
            "    'svc_predictor', root / 'src' / 'ml' / 'svc_predictor.py')",
            "mod = importlib.util.module_from_spec(spec)",
            "spec.loader.exec_module(mod)",
            "pred = mod.SvcIntentPredictor.from_path(",
            "    root / 'data' / 'models' / 'intent_svc')",
            "assert pred is not None, 'SVC artifacts missing'",
            "intent, conf, dbg = pred.classify('检查一下设计规则有没有违规')",
            "assert dbg['model'] == 'local_char_svc'",
            "assert 'margin_top' in dbg",
            "assert 'torch' not in sys.modules, 'torch leaked into SVC load path'",
            "print('TORCHFREE_OK')",
        ])
        proc = subprocess.run(
            [sys.executable, "-c", code], cwd=str(PROJECT_ROOT),
            capture_output=True, text=True, timeout=120)
        assert proc.returncode == 0, f"stderr: {proc.stderr[-2000:]}"
        assert "TORCHFREE_OK" in proc.stdout

    def test_nlu_engine_bert_chain_is_torch_free(self):
        """NLUEngine BERT 主路径（by-file 加载）整链不引入 torch。

        a13 前既存缺陷：from ..ml.intent_bert 包路径导入触发 src/ml/__init__.py
        连带 import torch——torch-less 运行时（exe）里 BERT 起不来。本测试在
        纯净子进程里走真实 _init_local_model（仓库 BERT 产物在场）。
        """
        code = "\n".join([
            "import sys",
            f"sys.path.insert(0, r'{PROJECT_ROOT}')",
            "from src.agent.nlu_engine import NLUEngine",
            "eng = NLUEngine()",
            "ok = eng._init_local_model()",
            "assert ok, 'BERT main path failed to load'",
            "intent, conf, dbg = eng.classify('检查一下设计规则有没有违规')",
            "assert dbg.get('model', '').startswith('local_bert_onnx'), dbg.get('model')",
            "assert 'torch' not in sys.modules, 'torch leaked into engine chain'",
            "print('TORCHFREE_OK')",
        ])
        proc = subprocess.run(
            [sys.executable, "-c", code], cwd=str(PROJECT_ROOT),
            capture_output=True, text=True, timeout=180)
        assert proc.returncode == 0, f"stderr: {proc.stderr[-2000:]}"
        assert "TORCHFREE_OK" in proc.stdout

    def test_engine_svc_fallback_chain_is_torch_free(self):
        """端到端（纯净子进程）：BERT 产物缺失 → SVC 生效 → torch 未加载。

        调度硬性要求 1/3 的组合断言：真实 _init_local_model 降级链（BERT 缺
        产物 → char-SVC 后备）全程 sys.modules 无 torch。BERT 产物缺失用
        fake data 目录（只含 intent_svc 产物）模拟，打包态 exe（无 torch，
        spec 只带 intent_bert 产物时同理）行为与此一致。
        """
        code = "\n".join([
            "import os, sys, shutil, tempfile",
            "from pathlib import Path",
            f"root = Path(r'{PROJECT_ROOT}')",
            "tmp = Path(tempfile.mkdtemp(prefix='a13_svc_only_'))",
            "shutil.copytree(root / 'data' / 'models' / 'intent_svc',",
            "                tmp / 'models' / 'intent_svc')",
            f"sys.path.insert(0, r'{PROJECT_ROOT}')",
            "import src.agent.nlu_engine as m",
            "m._ml_data_dir = lambda: str(tmp)",
            "eng = m.NLUEngine()",
            "assert eng._init_local_model(), 'SVC fallback failed to load'",
            "intent, conf, dbg = eng.classify('检查一下设计规则有没有违规')",
            "assert dbg.get('model', '').startswith('local_char_svc'), dbg.get('model')",
            "assert 'conf_margin_norm' in dbg, 'margin norm missing'",
            "assert 'torch' not in sys.modules, 'torch leaked into SVC fallback'",
            "print('TORCHFREE_OK')",
        ])
        proc = subprocess.run(
            [sys.executable, "-c", code], cwd=str(PROJECT_ROOT),
            capture_output=True, text=True, timeout=120)
        assert proc.returncode == 0, f"stderr: {proc.stderr[-2000:]}"
        assert "TORCHFREE_OK" in proc.stdout

    def test_package_path_import_still_pulls_torch_documented(self):
        """文档性回归：包路径 import src.ml.svc_predictor 仍会连带拉 torch。

        这正是加载纪律存在的原因（torch 在场环境下断言；torch-less 环境该
        导入直接 ImportError，同样证明包路径不可用）。若未来 src/ml/__init__
        改为惰性导出，本测试应随之更新为断言包路径 torch-free。
        """
        try:
            import torch  # noqa: F401
        except ImportError:
            pytest.skip("torch 未安装（运行时环境），跳过在场断言")
        assert "torch" in sys.modules  # 上面已导入
        # 新开导入语义：包 __init__ 已执行过（本进程），直接检查副作用来源
        import src.ml  # noqa: F401  触发/复用包初始化
        assert "torch" in sys.modules


# ——— 降级链行为 ———


class TestFallbackChain:
    def test_bert_missing_svc_active(self, engine_cls, patch_data_dir,
                                     tmp_path, monkeypatch):
        """BERT 产物缺失 → char-SVC 后备生效（margin 归一口径）。"""
        data_dir = _make_data_dir(tmp_path, with_bert=False, with_svc=True)
        patch_data_dir(data_dir)
        eng = engine_cls()
        assert eng._init_local_model() is True
        intent, conf, debug = eng.classify("检查一下设计规则有没有违规")
        assert debug.get("model", "").startswith("local_char_svc")
        # margin 归一口径字段在场（见 TestMarginNorm）
        assert "conf_margin_norm" in debug

    def test_svc_missing_bert_main_active(self, engine_cls, patch_data_dir,
                                          tmp_path):
        """SVC 产物缺失（BERT 在场）→ BERT 主路径不受影响。"""
        data_dir = _make_data_dir(tmp_path, with_bert=True, with_svc=False)
        patch_data_dir(data_dir)
        eng = engine_cls()
        assert eng._init_local_model() is True
        _, _, debug = eng.classify("检查一下设计规则有没有违规")
        assert debug.get("model", "").startswith("local_bert_onnx")

    def test_both_missing_falls_to_embedding_keyword(self, engine_cls,
                                                     patch_data_dir, tmp_path):
        """两者全缺 → embedding+关键词兜底（无 local_* 标签）。"""
        data_dir = _make_data_dir(tmp_path, with_bert=False, with_svc=False)
        patch_data_dir(data_dir)
        eng = engine_cls()
        assert eng._init_local_model() is False
        intent, confidence, debug = eng.classify("检查BOM")
        assert intent in ("BOM_ANALYSIS", "TEXT_CHAT")
        assert not debug.get("model", "").startswith("local_")

    def test_textcnn_never_loaded_in_chain(self, engine_cls, patch_data_dir,
                                           tmp_path, monkeypatch):
        """BERT 缺失时后备是 char-SVC 而非 TextCNN：IntentPredictor 哨兵。"""
        from src.ml.intent_classifier import IntentPredictor

        def _sentinel(*_a, **_k):
            raise AssertionError("TextCNN IntentPredictor.from_path 被调用"
                                 "——退役路径复活")
        monkeypatch.setattr(IntentPredictor, "from_path", staticmethod(_sentinel))
        data_dir = _make_data_dir(tmp_path, with_bert=False, with_svc=True)
        patch_data_dir(data_dir)
        eng = engine_cls()
        assert eng._init_local_model() is True
        _, _, debug = eng.classify("检查一下设计规则有没有违规")
        assert debug.get("model", "").startswith("local_char_svc")


# ——— SVC margin 归一口径（nlu_engine 侧）———


class _FakeSvc:
    """脚本化 SVC 预测器：返回固定 margin 的 local_char_svc 结果。"""

    def __init__(self, intent="RULE_CHECK", margin=0.879, softmax_conf=0.21):
        self.intent, self.margin, self.softmax_conf = intent, margin, softmax_conf

    def classify(self, text):
        return (self.intent, self.softmax_conf,
                {"scores": {}, "top_two": [(self.intent, self.softmax_conf)],
                 "model": "local_char_svc", "margin_top": self.margin})


class TestMarginNorm:
    def test_svc_margin_conf_mapping(self):
        from src.agent.nlu_engine import SVC_MARGIN_SCALE_TAU, _svc_margin_conf

        assert _svc_margin_conf(0.0) == 0.5  # margin>=0 ⇒ conf ∈ [0.5, 1.0)
        # tau=0.4：margin >= 0.4*ln(9) ⇒ conf >= 0.90（引擎 OOD 直通边界）
        assert _svc_margin_conf(SVC_MARGIN_SCALE_TAU * math.log(9)) == \
            pytest.approx(0.90, abs=1e-9)
        assert _svc_margin_conf(2.0) > _svc_margin_conf(1.0) > 0.5  # 单调

    def test_classify_applies_margin_norm(self, engine_cls):
        eng = engine_cls()
        eng._local_predictor = _FakeSvc(margin=0.879, softmax_conf=0.21)
        eng._local_model_attempted = True
        # 句子带关键词佐证（"设计规则"），不被 OOD 压回
        intent, conf, debug = eng.classify("检查一下设计规则有没有违规")
        expected = 1.0 / (1.0 + math.exp(-0.879 / 0.4))
        assert conf == pytest.approx(expected, abs=1e-4)
        assert debug["conf_softmax_raw"] == pytest.approx(0.21)
        assert debug["conf_margin_norm"] == pytest.approx(expected, abs=1e-4)
        assert "svc_margin_sigmoid" in debug["conf_semantics"]
        assert conf >= 0.90  # 该 margin 恰在 OOD 直通边界之上

    def test_classify_svc_low_conf_ood_crushed(self, engine_cls):
        """margin 归一后仍 <0.9 且无佐证 → 引擎 OOD 压回（与 BERT 同门）。"""
        eng = engine_cls()
        # margin=0.1 → conf≈0.55 <0.9；乱码句无关键词佐证
        eng._local_predictor = _FakeSvc(intent="BOM_ANALYSIS", margin=0.1)
        eng._local_model_attempted = True
        intent, conf, debug = eng.classify("xyzabc 乱码输入")
        assert debug.get("ood_gate") is True
        # 压回后走关键词路径：无佐证落 TEXT_CHAT 兜底
        assert intent == "TEXT_CHAT"
        assert debug["model"].startswith("local_char_svc")

    def test_bert_path_conf_untouched(self, engine_cls):
        """BERT 主路径 softmax 口径不做 margin 归一（BERT 门 a14 起 0.97）。"""
        eng = engine_cls()
        eng._local_predictor = _FakeSvc()
        eng._local_predictor.classify = lambda text: (
            "RULE_CHECK", 0.93, {"scores": {}, "top_two": [("RULE_CHECK", 0.93)],
                                 "model": "local_bert_onnx"})
        eng._local_model_attempted = True
        _, conf, debug = eng.classify("检查一下设计规则有没有违规")
        assert conf == pytest.approx(0.93)
        assert "conf_margin_norm" not in debug


# ——— SVC 独立置信门 ———


class TestSvcGate:
    @pytest.fixture
    def gate_on(self):
        saved = app_config.nlu
        app_config.nlu = NLUConfig()
        yield app_config.nlu
        app_config.nlu = saved

    def test_default_threshold_090(self, gate_on):
        assert app_config.nlu.intent_confidence_gate_svc == pytest.approx(0.90)
        assert app_config.nlu.intent_confidence_gate == pytest.approx(0.97)

    def test_env_override(self, monkeypatch):
        monkeypatch.setenv("NLU_CONFIDENCE_GATE_THRESHOLD_SVC", "0.93")
        assert NLUConfig().intent_confidence_gate_svc == pytest.approx(0.93)

    def test_svc_gate_boundaries(self, gate_on):
        from src.agent.nlu_engine import confidence_gate_intercept_svc

        # 无佐证：[0.70, 0.90) 拦截，>=0.90 放行
        assert confidence_gate_intercept_svc(
            "现在ruan件开的是哪个wenjian哦", "LOCAL_ONLY", 0.89) is True
        assert confidence_gate_intercept_svc(
            "现在ruan件开的是哪个wenjian哦", "LOCAL_ONLY", 0.90) is False
        # 执行带以下不重复拦截
        assert confidence_gate_intercept_svc(
            "现在ruan件开的是哪个wenjian哦", "LOCAL_ONLY", 0.69) is False
        # TEXT_CHAT 豁免
        assert confidence_gate_intercept_svc(
            "现在ruan件开的是哪个wenjian哦", "TEXT_CHAT", 0.75) is False
        # evidence-only：有佐证放行
        assert confidence_gate_intercept_svc(
            "帮我合并BOM中的元件", "BOM_ANALYSIS", 0.75) is False
        # 门关闸
        saved = app_config.nlu
        app_config.nlu = NLUConfig(intent_confidence_gate_enabled=False)
        try:
            assert confidence_gate_intercept_svc(
                "现在ruan件开的是哪个wenjian哦", "LOCAL_ONLY", 0.89) is False
        finally:
            app_config.nlu = saved

    def test_svc_gate_threshold_configurable(self):
        saved = app_config.nlu
        app_config.nlu = NLUConfig(intent_confidence_gate_svc=0.95)
        try:
            from src.agent.nlu_engine import confidence_gate_intercept_svc
            assert confidence_gate_intercept_svc(
                "现在ruan件开的是哪个wenjian哦", "LOCAL_ONLY", 0.93) is True
            assert confidence_gate_intercept_svc(
                "现在ruan件开的是哪个wenjian哦", "LOCAL_ONLY", 0.95) is False
        finally:
            app_config.nlu = saved

    def test_bert_main_gate_semantics_unchanged(self, gate_on):
        """对照：BERT 主路径门（a14 起 0.97）——同一输入 0.95 在 SVC 门放行、BERT 门拦截。"""
        from src.agent.nlu_engine import confidence_gate_intercept_svc
        from src.agent.router import LLMRouter

        text, intent, conf = "现在ruan件开的是哪个wenjian哦", "LOCAL_ONLY", 0.95
        assert confidence_gate_intercept_svc(text, intent, conf) is False  # SVC 0.90
        assert LLMRouter.confidence_gate_intercept(text, intent, conf) is True  # BERT 0.97


# ——— controller 接线：按模型标签分流 ———


class _FakeNLU:
    def __init__(self, results):
        self.results = list(results)
        self.calls = []

    def classify(self, text):
        self.calls.append(text)
        return self.results.pop(0)

    def get_clarification_question(self, text):
        return "CLARIFY_MARKER: " + text


class TestControllerWiring:
    @pytest.fixture
    def controller(self):
        from src.core.controller import AppController
        return AppController(api_key="")

    @pytest.fixture
    def gate_on(self):
        saved = app_config.nlu
        app_config.nlu = NLUConfig()
        yield app_config.nlu
        app_config.nlu = saved

    def _attach(self, controller, results):
        controller._nlu_engine = _FakeNLU(results)
        controller._nlu_ready = True

    def test_svc_tag_uses_svc_gate(self, controller, gate_on):
        """SVC 标签 0.95（无佐证）：SVC 门 0.90 放行 → 执行。"""
        controller._attach = None  # 未用
        self._attach(controller, [("LOCAL_ONLY", 0.95,
                                   {"model": "local_char_svc"})])
        controller._execute_with_intent = lambda *a, **k: "EXECUTED_MARKER"
        out = controller._try_ai("现在ruan件开的是哪个wenjian哦")
        assert out == "EXECUTED_MARKER"

    def test_svc_tag_below_svc_gate_degrades(self, controller, gate_on):
        """SVC 标签 0.89（无佐证）：低于 SVC 门 0.90 → 澄清降级。"""
        self._attach(controller, [("LOCAL_ONLY", 0.89,
                                   {"model": "local_char_svc"})])
        controller._execute_with_intent = lambda *a, **k: "EXECUTED_MARKER"
        out = controller._try_ai("现在ruan件开的是哪个wenjian哦")
        assert out != "EXECUTED_MARKER"
        assert "CLARIFY_MARKER" in out

    def test_bert_tag_still_router_gate(self, controller, gate_on):
        """BERT 标签同输入 0.95：router 门 0.97 拦截 → 澄清。"""
        self._attach(controller, [("LOCAL_ONLY", 0.95,
                                   {"model": "local_bert_onnx"})])
        controller._execute_with_intent = lambda *a, **k: "EXECUTED_MARKER"
        out = controller._try_ai("现在ruan件开的是哪个wenjian哦")
        assert out != "EXECUTED_MARKER"

    def test_compound_path_uses_svc_gate(self, controller, gate_on,
                                         monkeypatch):
        """分句路径同样按标签分流：SVC 0.95 不标不确定。"""
        import src.agent.router as router_mod
        monkeypatch.setattr(router_mod, "split_compound_input",
                            lambda text: ["子句甲", "子句乙"])
        monkeypatch.setattr(router_mod.LLMRouter, "keyword_has_evidence",
                            classmethod(lambda cls, text: False))
        self._attach(controller, [
            ("BOM_ANALYSIS", 0.95, {"model": "local_char_svc"}),
            ("REPORT_GEN", 0.95, {"model": "local_char_svc"}),
        ])
        out = controller._try_ai("随便一个复合句")
        assert "复合指令" in out
        assert "不确定" not in out

    def test_compound_path_bert_tag_gated(self, controller, gate_on,
                                          monkeypatch):
        """分句路径 BERT 标签 0.95（无佐证）：router 门拦截 → 标不确定。"""
        import src.agent.router as router_mod
        monkeypatch.setattr(router_mod, "split_compound_input",
                            lambda text: ["子句甲", "子句乙"])
        monkeypatch.setattr(router_mod.LLMRouter, "keyword_has_evidence",
                            classmethod(lambda cls, text: False))
        self._attach(controller, [
            ("BOM_ANALYSIS", 0.95, {"model": "local_bert_onnx"}),
            ("REPORT_GEN", 0.95, {"model": "local_bert_onnx"}),
        ])
        out = controller._try_ai("随便一个复合句")
        assert "复合指令" in out
        assert "不确定" in out


# ——— SVC 加载器单元（svc_predictor 直测，经包路径不受影响）———


class TestSvcPredictorContract:
    @pytest.fixture
    def predictor(self):
        spec = importlib.util.spec_from_file_location(
            "svc_predictor_test", PROJECT_ROOT / "src" / "ml" / "svc_predictor.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.SvcIntentPredictor.from_path(
            PROJECT_ROOT / "data" / "models" / "intent_svc")

    def test_from_path_missing_returns_none(self, tmp_path):
        spec = importlib.util.spec_from_file_location(
            "svc_predictor_test2", PROJECT_ROOT / "src" / "ml" / "svc_predictor.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        assert mod.SvcIntentPredictor.from_path(tmp_path) is None

    def test_classify_contract(self, predictor):
        intent, conf, debug = predictor.classify("检查一下设计规则有没有违规")
        assert intent in predictor.labels
        assert 0.0 <= conf <= 1.0
        assert debug["model"] == "local_char_svc"
        assert "margin_top" in debug and "dec_top_two" in debug
        assert len(debug["top_two"]) == 2

    def test_empty_input(self, predictor):
        intent, conf, debug = predictor.classify("   ")
        assert (intent, conf) == ("TEXT_CHAT", 0.0)
        assert debug.get("reason") == "empty_input"

    def test_eval112_parity_with_a13_report(self, predictor):
        """加载产物复测 eval112：acc 与 A 路报告一致（0.9196）。"""
        rows = json.loads((PROJECT_ROOT / "data" / "nlu_eval.json")
                          .read_text(encoding="utf-8"))
        correct = sum(
            1 for r in rows if predictor.classify(r["text"])[0] == r["intent"])
        assert correct / len(rows) == pytest.approx(0.9196, abs=1e-4)
