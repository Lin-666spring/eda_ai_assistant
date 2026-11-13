"""多 LLM 协同路由网关

按任务类型自动分派到最优模型：
- 文本对话 → DeepSeek（快速、便宜）
- 视觉分析 → Kimi/Qwen-VL（多模态）
- 规则生成 → DeepSeek/Claude（推理强）
- 简单指令 → 本地关键词（零 API 调用）
"""

import logging
import re
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Callable, Optional

from .llm_client import LLMClient
from ..config import config as app_config

logger = logging.getLogger(__name__)



# ======================================================
#  复合句分句兜底（a12 批 2026-11-13）
#
#  a11 压力实验（experiment_results/a11_intent_2026_11_13/stress）G1 复合
#  指令组：严格 acc 双模型仅 0.50，40-45% 只跟句尾动作且错得自信。工程侧
#  兜底：识别含双动作连接词（先…然后/再/接着/之后/顺便/另外/…完/…好后）
#  的输入，先分句、逐句过意图分类，多意图时按序返回子任务识别结果，
#  由上层（Agent Loop / 用户）消化。
# ======================================================

# 子句一级切分：标点
_COMPOUND_FRAG_DELIMS = re.compile(r"[，,；;。！？!?\n\r]+")
# 强连接词：片段中部出现即可作为切分点（切在连接词前）
_COMPOUND_STRONG_CONNECTOR = re.compile(r"(?:然后|接着|顺便|另外)")
# 子句头部填充词（切分后剥离，可叠加：如「顺便再看看」→「看看」）
_COMPOUND_LEADING_FILLER = re.compile(r"^(?:先|然后|接着|再|另外|顺便|最后|同时|并且|之后|以后)+")
# 完成式前缀（上一子句的收尾引用，如 跑完之后/讲完/确认完/写好后/生成后）。
# {1,2} + 长词优先备选，避免「统计完成后」被剥成「成后…」这类残句。
_COMPOUND_COMPLETION_PREFIX = re.compile(
    r"^[\u4e00-\u9fa5]{1,2}(?:完之后|完以后|完后|好了之后|好了|完|好后|后)"
    r"(?:之后|以后|顺便|再|直接|然后)?"
)
# 单子句最小长度（低于此视为碎片丢弃）
_COMPOUND_MIN_CLAUSE_LEN = 2
# 分句上限（防超长枚举输入逐句分类的开销）
_COMPOUND_MAX_CLAUSES = 5


def split_compound_input(text: str) -> list:
    """识别复合指令输入并切分为子句列表

    触发条件（全部满足才返回子句，否则返回 []）：
    1. 切分后得到 ≥2 个非空子句；
    2. 存在复合信号：强连接词（然后/接着/顺便/另外）、句首「先」、
       完成式前缀（…完/…好后/…之后）、或子句头弱连接词（再/之后/最后…）。

    纯标点枚举（「查询STM32规格，包括封装和温度范围」）无复合信号，
    不触发，避免误伤单意图长句。

    Returns:
        子句文本列表（已剥离连接词/完成式前缀）；非复合输入返回 []。
    """
    if not text or not text.strip():
        return []

    clauses = []
    signal = False
    for frag in _COMPOUND_FRAG_DELIMS.split(text.strip()):
        frag = frag.strip()
        if not frag:
            continue
        # 完成式前缀（记信号）
        stripped = _COMPOUND_COMPLETION_PREFIX.sub("", frag, count=1)
        if stripped != frag:
            signal = True
        # 句首「先」（记信号）+ 头部填充词剥离
        if stripped.startswith("先"):
            signal = True
        filler_stripped = _COMPOUND_LEADING_FILLER.sub("", stripped, count=1).strip()
        if filler_stripped != stripped:
            signal = True
        stripped = filler_stripped
        # 强连接词中部切分（记信号）
        if _COMPOUND_STRONG_CONNECTOR.search(stripped):
            signal = True
            parts = _COMPOUND_STRONG_CONNECTOR.split(stripped)
        else:
            parts = [stripped]
        for part in parts:
            part_stripped = _COMPOUND_LEADING_FILLER.sub("", part, count=1).strip()
            if part_stripped != part:
                signal = True
            part = part_stripped
            if len(part) >= _COMPOUND_MIN_CLAUSE_LEN:
                clauses.append(part)
        if len(clauses) >= _COMPOUND_MAX_CLAUSES:
            break

    if len(clauses) < 2 or not signal:
        return []
    return clauses[:_COMPOUND_MAX_CLAUSES]


def _intent_label(intent_name: str) -> str:
    """意图中文名（NLU 描述符 label，缺失时回退枚举名）"""
    try:
        from .nlu_engine import INTENT_DESCRIPTORS
        for d in INTENT_DESCRIPTORS:
            if d.intent_name == intent_name:
                return d.label
    except Exception:
        pass
    return intent_name


def format_compound_reply(clause_results: list) -> str:
    """格式化复合指令的多意图识别结果（最小实现：按序返回子任务清单）。

    本地路由架构单次只执行一个操作，不支持原地多步编排；此处返回结构化
    子任务识别结果，由 Agent Loop（chat_with_tools）或用户逐条消化。

    Args:
        clause_results: [{text, intent, confidence, gated}, ...] 按输入顺序
    """
    lines = ["检测到复合指令，含 %d 个子任务（按输入顺序）：" % len(clause_results)]
    for i, r in enumerate(clause_results, 1):
        mark = "（不确定，置信度低于门槛）" if r.get("gated") else ""
        label = _intent_label(r["intent"])
        lines.append(
            "%d. [%s | %s | 置信度 %.2f]%s %s"
            % (i, r["intent"], label, r["confidence"], mark, r["text"])
        )
    lines.append(
        "提示：可切换到 Agent 模式按序执行上述子任务，或将子任务逐条发送给我。"
    )
    return chr(10).join(lines)


class TaskIntent(Enum):
    """任务意图分类 — 10 大类覆盖电子设计全流程"""
    TEXT_CHAT = auto()          # 通用文本对话/电子知识问答
    BOM_ANALYSIS = auto()       # BOM 物料分析/合并/校验
    BOM_HEALTH = auto()         # BOM 供应链健康（库存/替代料/成本/采购）
    RULE_CHECK = auto()         # PCB 设计规则检查 (DRC)
    PCB_ANALYSIS = auto()       # PCB 布局布线分析
    CODE_RULE_GEN = auto()      # 代码/DRC 规则/脚本生成
    REPORT_GEN = auto()         # 报告生成（HTML BOM/设计报告/统计）
    COMPONENT_LOOKUP = auto()   # 元件信息查询（datasheet/规格/参数/封装）
    VISUAL = auto()             # 图像分析（原理图/PCB截图/波形）
    LOCAL_ONLY = auto()         # 纯本地处理（统计/状态/文件操作）


@dataclass
class ProviderBinding:
    """单个厂商绑定"""
    name: str                  # 厂商名 (deepseek/openai/qwen/glm/moonshot/siliconflow)
    model: str                 # 具体模型
    api_key: str = ""
    base_url: str = ""

    def create_client(self) -> Optional[LLMClient]:
        if not self.api_key:
            return None
        return LLMClient(
            api_key=self.api_key,
            base_url=self.base_url or None,
            model=self.model or None,
            provider=self.name,
        )


@dataclass
class RouterConfig:
    """路由配置 — 每种意图绑定哪个厂商"""
    text_chat: ProviderBinding = field(default_factory=lambda: ProviderBinding(
        name="deepseek", model="deepseek-flash",
    ))
    bom_analysis: ProviderBinding = field(default_factory=lambda: ProviderBinding(
        name="deepseek", model="deepseek-flash",
    ))
    rule_check: ProviderBinding = field(default_factory=lambda: ProviderBinding(
        name="deepseek", model="deepseek-flash",
    ))
    pcb_analysis: ProviderBinding = field(default_factory=lambda: ProviderBinding(
        name="deepseek", model="deepseek-flash",
    ))
    code_rule_gen: ProviderBinding = field(default_factory=lambda: ProviderBinding(
        name="deepseek", model="deepseek-flash",
    ))
    bom_health: ProviderBinding = field(default_factory=lambda: ProviderBinding(
        name="deepseek", model="deepseek-flash",
    ))
    report_gen: ProviderBinding = field(default_factory=lambda: ProviderBinding(
        name="deepseek", model="deepseek-flash",
    ))
    component_lookup: ProviderBinding = field(default_factory=lambda: ProviderBinding(
        name="deepseek", model="deepseek-flash",
    ))
    visual: ProviderBinding = field(default_factory=lambda: ProviderBinding(
        name="moonshot", model="kimi-k3",
    ))

    def set_all(self, name: str, model: str):
        """快捷：所有意图用同一厂商（起步阶段）"""
        for field_name in self.__dataclass_fields__:
            setattr(self, field_name, ProviderBinding(name=name, model=model))


class LLMRouter:
    """多 LLM 路由网关

    根据任务意图自动选择最优模型。初期所有文本任务用同一 LLMClient，
    架构已预留按意图独立路由的能力。

    使用方式:
        router = LLMRouter.from_config()
        reply = router.route(TaskIntent.BOM_ANALYSIS).chat(prompt)
    """

    def __init__(self, bindings: dict[TaskIntent, ProviderBinding]):
        self._bindings = bindings
        self._clients: dict[str, LLMClient] = {}  # cache by provider+model

    @classmethod
    def from_config(cls, api_key: Optional[str] = None) -> "LLMRouter":
        """从 AppConfig 创建路由器"""
        key = api_key or app_config.llm.api_key
        url = app_config.llm.base_url
        model = app_config.llm.model
        provider = app_config.llm.provider

        binding = ProviderBinding(
            name=provider, model=model, api_key=key, base_url=url,
        )

        bindings = {intent: binding for intent in TaskIntent}
        # 视觉任务优先用原生多模态模型
        bindings[TaskIntent.VISUAL] = ProviderBinding(
            name="gemini", model="gemini-2.5-pro", api_key=key, base_url="https://generativelanguage.googleapis.com/v1beta/openai",
        )
        # 纯本地处理不需要模型
        bindings[TaskIntent.LOCAL_ONLY] = ProviderBinding(name="local", model="")

        return cls(bindings)

    # ── OOD 置信门（a12 批 2026-11-13）──

    # 默认阈值与依据见 src/config.py:NLUConfig 注释与
    # experiment_results/a12_intent_2026_11_13/engineering/threshold_curve.json。
    INTENT_GATE_EXECUTE_BAND = 0.70  # controller 执行带下限，门只在该带内生效

    @staticmethod
    def keyword_has_evidence(user_input: str) -> bool:
        """输入是否含任一意图的关键词佐证（与 NLUEngine OOD 门同口径）

        NLUEngine.classify 内置 OOD 门对 conf≥0.9 无佐证输入直接放行
        （硬编码 bypass）——本方法为 router 侧同口径佐证判定，供置信门
        把该 bypass 收紧为可配置阈值。
        判定失败（描述符不可用）时返回 True（宁可放行不误拦）。
        """
        lowered = user_input.lower()
        try:
            from .nlu_engine import INTENT_DESCRIPTORS
            for d in INTENT_DESCRIPTORS:
                for kw in d.keywords:
                    if kw and kw.lower() in lowered:
                        return True
        except Exception:
            return True
        try:
            from .tools import ToolRegistry
            for intent_enum in TaskIntent:
                for kw in ToolRegistry.get_keywords_by_intent(intent_enum.name):
                    if kw and kw.lower() in lowered:
                        return True
        except Exception:
            pass
        return False

    @classmethod
    def confidence_gate_intercept(
        cls, user_input: str, intent_name: str, confidence: float,
    ) -> bool:
        """OOD 置信门判定：True = 拦截（转澄清/降级，不得按原意图直接执行）

        仅作用于执行带（confidence ≥ 0.70 且意图非 TEXT_CHAT）；
        evidence_only 口径下只拦「无关键词佐证」的输入（纯 OOD 收紧，
        不动有佐证输入的现有分层行为——离线量化表明普通低置信门在
        eval 误拦 <3% 约束下无可用阈值）。
        """
        cfg = app_config.nlu
        if not cfg.intent_confidence_gate_enabled:
            return False
        if intent_name in ("TEXT_CHAT", TaskIntent.TEXT_CHAT.name):
            return False  # TEXT_CHAT 本身是兜底意图，无执行风险
        if confidence < cls.INTENT_GATE_EXECUTE_BAND:
            return False  # 执行带以下已有既有分层（legacy/澄清）接管
        if confidence >= cfg.intent_confidence_gate:
            return False
        if cfg.intent_confidence_gate_evidence_only and cls.keyword_has_evidence(user_input):
            return False
        return True

    def resolve(self, intent: TaskIntent) -> Optional[LLMClient]:
        """获取意图对应的 LLM 客户端（带缓存）"""
        binding = self._bindings.get(intent)
        if binding is None or binding.name == "local":
            return None

        cache_key = f"{binding.name}:{binding.model}"
        if cache_key not in self._clients:
            client = binding.create_client()
            if client:
                self._clients[cache_key] = client
                logger.info(
                    "Router: %s → %s/%s", intent.name, binding.name, binding.model,
                )

        return self._clients.get(cache_key)

    def execute(
        self,
        intent: TaskIntent,
        prompt: str,
        system_prompt: Optional[str] = None,
        on_token: Optional[Callable[[str], None]] = None,
    ) -> str:
        """端到端执行：路由 + 调用

        Returns:
            LLM 回复文本
        """
        client = self.resolve(intent)
        if client is None:
            return f"[本地处理] {intent.name}"

        try:
            if on_token:
                return client.chat_stream(
                    prompt, system_prompt=system_prompt, on_token=on_token,
                )
            return client.chat(prompt, system_prompt=system_prompt)
        except Exception as e:
            logger.error("LLM call failed for intent %s: %s", intent.name, e)
            return f"AI 调用失败 ({intent.name}): {e}"

    def classify_intent_with_confidence(self, user_input: str) -> tuple[TaskIntent, float]:
        """意图分类（带置信度）

        委托给 _classify_by_keyword（从 ToolRegistry 派生关键词）。
        NLU 引擎由 Controller 持有，Router 仅做关键词降级。

        Returns:
            (intent, confidence) — confidence 为 0.0-1.0
        """
        intent = self._classify_by_keyword(user_input)
        # 关键词命中 → 较高置信度；TEXT_CHAT fallback → 低置信度
        confidence = 0.80 if intent != TaskIntent.TEXT_CHAT else 0.30
        return (intent, confidence)

    def classify_intent(self, user_input: str) -> TaskIntent:
        """简单意图分类（向后兼容）

        委托给 classify_intent_with_confidence，仅返回意图。
        """
        intent, _ = self.classify_intent_with_confidence(user_input)
        return intent

    # 意图级关键词（Router 专用，ToolRegistry 不包含非工具意图如 VISUAL/CODE_RULE_GEN）
    _INTENT_KEYWORDS: dict[TaskIntent, tuple[str, ...]] = {
        TaskIntent.VISUAL: (
            "图片", "截图", "图像", "看图", "照片", "原理图",
            "电路图", "版图", "波形", "screenshot", "image", "photo",
        ),
        TaskIntent.CODE_RULE_GEN: (
            "生成", "创建", "编写", "写一个", "写一段", "新建",
            "脚本", "自动化", "批处理", "generate", "create rule",
        ),
        TaskIntent.RULE_CHECK: (
            "规则", "drc", "违规", "去耦",
            "信号线", "电源线", "线宽", "间距", "安规",
            "爬电", "差分", "设计规则", "过孔",
            "creepage", "clearance", "design rule",
            # 注意: "检查" 不在此列表 — 太通用，由 ToolRegistry 工具级关键词处理
        ),
        TaskIntent.BOM_ANALYSIS: (
            "bom", "合并", "物料", "元件", "型号", "封装",
            "位号", "查重", "校验", "清单", "材料", "零件",
            "器件", "元器件", "物料清单", "bom表", "归类",
            "整理", "同类", "merge", "duplicate", "validate",
        ),
        TaskIntent.PCB_ANALYSIS: (
            "pcb", "布局", "布线", "走线", "层", "板",
            "叠层", "阻抗", "载流", "信号完整性",
            "电路板", "pcb分析", "pcb布局",
            "layout", "routing", "stackup", "impedance",
        ),
    }

    def _classify_by_keyword(self, user_input: str) -> TaskIntent:
        """纯关键词意图分类

        优先用 ToolRegistry 聚合的关键词，辅以 _INTENT_KEYWORDS 兜底。
        2026-10-14 修复：原先按意图优先序先到先得，短关键词会抢占长关键词
        （RULE_CHECK「线宽」⊂ PCB_ANALYSIS 经 ToolRegistry 聚合到的
        calc_trace_width「走线宽度」）→ 跨意图取最长命中关键词，同长按
        VISUAL > CODE_RULE_GEN > RULE_CHECK > BOM_ANALYSIS > PCB_ANALYSIS 优先。
        """
        lowered = user_input.lower()

        intent_order = [
            TaskIntent.VISUAL, TaskIntent.CODE_RULE_GEN,
            TaskIntent.RULE_CHECK, TaskIntent.BOM_ANALYSIS, TaskIntent.PCB_ANALYSIS,
        ]

        best_intent: Optional[TaskIntent] = None
        best_len = 0
        for intent in intent_order:
            candidates = list(self._INTENT_KEYWORDS.get(intent, ()))
            # 再拼 ToolRegistry 工具关键词
            try:
                from .tools import ToolRegistry
                candidates += ToolRegistry.get_keywords_by_intent(intent.name)
            except ImportError:
                pass
            hit_len = max(
                (len(kw) for kw in candidates if kw and kw in lowered),
                default=0,
            )
            if hit_len > best_len:
                best_len = hit_len
                best_intent = intent

        return best_intent or TaskIntent.TEXT_CHAT

    @property
    def available_intents(self) -> list[TaskIntent]:
        """列出有可用客户端的意图"""
        return [i for i in TaskIntent if self.resolve(i) is not None]
