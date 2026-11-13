"""
项目全局常量集中管理
消除散落在各模块中的魔法数字和硬编码字符串
"""

import os
from enum import Enum
from dataclasses import dataclass
from pathlib import Path


# ══════════════════ 存储路径 ══════════════════

def app_home() -> Path:
    """应用数据目录（settings.json / sessions.db 的所在目录）。

    默认 `~/.eda_ai_assistant`；可用环境变量 `EDA_AI_HOME` 覆盖 —— 测试和
    受限环境（只读沙箱）靠它把落盘位置改到临时目录，避免 import 期就写用户主目录。
    """
    override = os.environ.get("EDA_AI_HOME")
    return Path(override).expanduser() if override else Path.home() / ".eda_ai_assistant"


# ══════════════════ 应用标识 ══════════════════
# 启动界面 / 标题栏 / 关于信息共用一处，别再各写各的版本号。
# （web/index.html 的 <title> 是静态 HTML，改版本时记得一起改。）

APP_NAME = "TraceWise"
APP_TAGLINE = "面向立创EDA的智能辅助设计"
APP_VERSION = "0.8.0"


# ══════════════════ 文件格式 ══════════════════

class SupportedFormat(str, Enum):
    """支持的 BOM 文件格式"""
    CSV = ".csv"
    XLSX = ".xlsx"
    XLS = ".xls"

    @classmethod
    def all_extensions(cls) -> tuple[str, ...]:
        return tuple(f.value for f in cls)

    @classmethod
    def is_supported(cls, extension: str) -> bool:
        return extension.lower() in cls.all_extensions()


# ══════════════════ BOM 常量 ══════════════════

@dataclass(frozen=True)
class BOMConstants:
    """BOM 模块常量"""

    # 合并容差
    DEFAULT_MERGE_TOLERANCE: float = 0.05

    # CSV 编码探测顺序
    CSV_ENCODINGS: tuple = ("utf-8", "utf-8-sig", "gbk", "gb2312")

    # 无源元件关键词
    PASSIVE_KEYWORDS: tuple = (
        "电阻", "电容", "电感", "磁珠",
        "resistor", "capacitor", "inductor",
    )

    # 报告分隔线
    REPORT_SEPARATOR: str = "─" * 50
    REPORT_DOUBLE_SEP: str = "=" * 50


# ══════════════════ LLM Provider 预设 ══════════════════

@dataclass(frozen=True)
class ProviderPreset:
    """单个 LLM 厂商预设 — 厂商/模型的单一事实来源 (SSOT)

    `models` 是**离线兜底**清单（新→旧）。真正权威的是运行时调
    `GET {base_url}/models` 拉到的实时列表（见 src/agent/model_catalog.py），
    所以这里不需要追着厂商发版跑 —— 只要保证没网时也能选到能用的型号。
    """

    name: str
    base_url: str
    default_model: str
    description: str
    icon: str = ""                              # 卡片角标，如 "DS"
    models: tuple[str, ...] = ()                # 离线兜底模型清单（新→旧）
    protocol: str = "openai"                    # "openai" | "anthropic"
    key_url: str = ""                           # 申请 API Key 的地址
    notes: str = ""                             # 使用提示（如参数限制）
    brand: str = ""                             # 展示用品牌名（卡片标题）


# 主流厂商预设 — 2026-10-26 核对（15 家）
# 说明：模型名核对于 2026-10-26，来源为各厂商官方文档/发布记录/下线公告。
#       过时与否不再靠这份表兜着：设置面板的「拉取最新模型」会直接问厂商。
LLM_PROVIDER_PRESETS: dict[str, ProviderPreset] = {
    "deepseek": ProviderPreset(
        "deepseek", "https://api.deepseek.com/v1", "deepseek-flash",
        "DeepSeek V4.1-Flash — 1M 上下文 / 384K 输出（deepseek-flash 即 V4.1-Flash-1017）",
        icon="DS", brand="DeepSeek",
        # 2026-09-14「v4-pro 全部路由到 Flash」的计划因用户反弹已于约 45 小时后
        # 撤回：v4-pro 仍独立计费在售。v4-flash 模型已退役但 id 仍被接受
        # （由 V4.1-Flash 按 Flash 价服务）。
        models=("deepseek-flash", "deepseek-v4-pro"),
        key_url="https://platform.deepseek.com/api_keys",
    ),
    "openai": ProviderPreset(
        "openai", "https://api.openai.com/v1", "gpt-6.1-sol",
        "OpenAI GPT-6.1 Sol — 主力旗舰；GPT-6 Astra 更强但工具调用需 Responses API",
        icon="OA", brand="OpenAI",
        # 默认给 Sol 而不是 Astra：Astra 走 Chat Completions 时**已移除
        # temperature/top_p/logprobs**，且 function calling 只在 Responses API 上。
        models=("gpt-6.1-sol", "gpt-6-astra", "gpt-6-sol", "gpt-6-luna"),
        key_url="https://platform.openai.com/api-keys",
        notes="gpt-6-astra 不接受 temperature，且工具调用需 Responses API",
    ),
    "qwen": ProviderPreset(
        "qwen", "https://dashscope.aliyuncs.com/compatible-mode/v1", "qwen3.8-max",
        "通义千问 3.8-Max — 1M 上下文，原生多模态",
        icon="QW", brand="通义千问",
        models=("qwen3.8-max", "qwen3.8-flash", "qwen3.7-plus"),
        key_url="https://bailian.console.aliyun.com/?apiKey=1",
    ),
    "glm": ProviderPreset(
        "glm", "https://open.bigmodel.cn/api/paas/v4", "glm-5.3",
        "智谱 GLM-5.3 — 编程旗舰；Flash 为多模态轻量版",
        icon="GL", brand="智谱 GLM",
        models=("glm-5.3", "glm-5.3-flash"),
        key_url="https://open.bigmodel.cn/usercenter/apikeys",
    ),
    "moonshot": ProviderPreset(
        "moonshot", "https://api.moonshot.cn/v1", "kimi-k3.1-pro",
        "月之暗面 Kimi K3.1 Pro — 1M 上下文",
        icon="KM", brand="Kimi",
        # K2 全系 2026-10-31 停新用户、12-31 全下线，不再入兜底清单。
        models=("kimi-k3.1-pro", "kimi-k3.1-pro-highspeed", "kimi-k3"),
        key_url="https://platform.moonshot.cn/console/api-keys",
    ),
    "siliconflow": ProviderPreset(
        "siliconflow", "https://api.siliconflow.cn/v1", "deepseek-ai/DeepSeek-V4.1-Flash",
        "硅基流动 — 第三方聚合，一个 Key 路由多家模型",
        icon="SF", brand="硅基流动",
        models=("deepseek-ai/DeepSeek-V4.1-Flash",
                "Qwen/Qwen3.8-27B",
                "deepseek-ai/DeepSeek-V4-Pro"),
        key_url="https://cloud.siliconflow.cn/account/ak",
    ),
    "gemini": ProviderPreset(
        "gemini", "https://generativelanguage.googleapis.com/v1beta/openai", "gemini-4-argon",
        "Google Gemini 4 Argon — 旗舰（1M 上下文，2026-10-13 GA）；3.8 Flash 为轻量档",
        icon="GM", brand="Gemini",
        models=("gemini-4-argon", "gemini-3.8-flash"),
        key_url="https://aistudio.google.com/app/apikey",
    ),
    "claude": ProviderPreset(
        "claude", "https://api.anthropic.com/v1/messages", "claude-opus-5-5",
        "Anthropic Claude Opus 5.5 — 原生 Messages API（非 OpenAI 兼容）",
        icon="CL", brand="Claude", protocol="anthropic",
        # Opus 5.5（2026-09-22）为当前旗舰；Fable 5.1 能力上限；
        # Sonnet 5.5 / Haiku 5.5 为次旗舰与轻量档；Opus 5 兜底保留。
        models=("claude-opus-5-5", "claude-fable-5-1", "claude-sonnet-5-5",
                "claude-haiku-5-5", "claude-opus-5"),
        key_url="https://console.anthropic.com/settings/keys",
    ),
    "doubao": ProviderPreset(
        "doubao", "https://ark.cn-beijing.volces.com/api/v3", "doubao-seed-2-1-pro-260628",
        "豆包 Seed 2.1 Pro — 字节跳动旗舰（日期后缀为版本快照）",
        icon="DB", brand="豆包",
        # 旧式点分 id（doubao-1.5-pro-256k 等）已失效：现行命名是
        # 连字符 + 日期快照后缀（1.5 系列已归入「往期」）。
        models=("doubao-seed-2-1-pro-260628", "doubao-seed-2-1-turbo-260628",
                "doubao-seed-2-0-pro-260215"),
        key_url="https://console.volcengine.com/ark",
        notes="方舟要求用「接入点 ID (ep-xxx)」或开通后的模型名",
    ),
    "minimax": ProviderPreset(
        "minimax", "https://api.minimax.io/v1", "MiniMax-M3.1-Flash",
        "MiniMax M3.1 Flash — 1M 上下文 / 128K 输出",
        icon="MM", brand="MiniMax",
        # M2.7 / M2.5 已于 2026-10-19 停新用户、11-18 全退役（自动路由 M3.1-Flash）。
        models=("MiniMax-M3.1-Flash", "MiniMax-M3"),
        key_url="https://platform.minimaxi.com/user-center/basic-information/interface-key",
    ),
    "hunyuan": ProviderPreset(
        "hunyuan", "https://tokenhub.tencentmaas.com/v1", "hy4-preview",
        "腾讯 TokenHub — 混元旧平台 2026-09-30 停服后的新家（hy4-preview 旗舰 / hy3 正式版）",
        icon="HY", brand="腾讯 TokenHub",
        # 官方迁移公告：旧 api.hunyuan.cloud.tencent.com 于 2026-09-30 全面停服，
        # 旧 hunyuan-turbo/large 等 id 全部下线（多数对应迁移到 hy3）。
        models=("hy4-preview", "hy3"),
        key_url="https://cloud.tencent.com/document/product/1729/131925",
        notes="需在 TokenHub 控制台重新创建 API Key（旧混元 Key 不通用）",
    ),
    "spark": ProviderPreset(
        "spark", "https://spark-api-open.xf-yun.com/x2", "spark-x",
        "讯飞星火 X2 — model 参数为 spark-x，走 /x2/ 专用路径",
        icon="XF", brand="讯飞星火",
        # 官方文档：X2 的 OpenAI 兼容端点是 /x2/（非 /v1/），
        # model 传 spark-x；历史 "x1" 传参指向 X1.5（走 /v2/）。
        models=("spark-x",),
        key_url="https://console.xfyun.cn/services/bm3",
        notes="星火 HTTP 接口用 APIPassword 鉴权（Bearer 方式）",
    ),
    "ernie": ProviderPreset(
        "ernie", "https://qianfan.baidubce.com/v2", "ernie-5.1",
        "百度千帆 ERNIE 5.1 — 文心旗舰，走千帆 v2 OpenAI 兼容端点",
        icon="BD", brand="百度千帆",
        # 4.5 系已落后两代（裸名 ernie-4.5 更是不在模型列表），不再入兜底。
        models=("ernie-5.1", "ernie-5.0"),
        key_url="https://console.bce.baidu.com/iam/#/iam/apikey/list",
        notes="需先在千帆平台开通对应模型后方可调用",
    ),
    "step": ProviderPreset(
        "step", "https://api.stepfun.com/v1", "step-5-preview",
        "阶跃星辰 Step 5 Preview — 1M 上下文旗舰；3.7 Flash 为稳定档",
        icon="ST", brand="阶跃星辰",
        # step-3 / step-2-16k 已于 2026-07-08 下线；step-3.5 官方 id 是
        # step-3.5-flash，已由 step-3.7-flash 取代，不再入兜底。
        models=("step-5-preview", "step-3.7-flash"),
        key_url="https://platform.stepfun.com/interface-key",
    ),
    "openrouter": ProviderPreset(
        "openrouter", "https://openrouter.ai/api/v1", "openai/gpt-6.1-sol",
        "OpenRouter — 海外聚合，一个 Key 路由多家旗舰模型",
        icon="OR", brand="OpenRouter",
        models=("openai/gpt-6.1-sol", "anthropic/claude-opus-5-5",
                "google/gemini-4-argon", "deepseek/deepseek-v4.1-flash-1017",
                "openai/gpt-6-astra"),
        key_url="https://openrouter.ai/keys",
        notes="模型名带厂商前缀，如 deepseek/deepseek-v4.1-flash-1017",
    ),
    # 自定义供应商（ccswitch 式，2026-10-25）：地址 / Key / 模型全部由
    # 用户在设置面板填写，预设只声明协议。OpenAI 兼容款覆盖几乎所有
    # 中转与自建网关（OneAPI / NewAPI / vLLM / LiteLLM / Ollama…）；
    # Claude 原生款服务 Anthropic 协议中转（ccswitch 的主场景）。
    # 字段留空是有意的 —— 完整性校验豁免见 tests/test_provider_catalog.py。
    "custom": ProviderPreset(
        "custom", "", "",
        "自定义供应商 — 任意 OpenAI 兼容端点（中转 / vLLM / LiteLLM / Ollama…）",
        icon="C+", brand="自定义 OpenAI 兼容",
        notes="API 地址填到 /v1；模型名可手填，或填好地址和 Key 后点「拉取最新模型」",
    ),
    "custom_anthropic": ProviderPreset(
        "custom_anthropic", "", "",
        "自定义供应商 — Claude 原生 Messages 协议（Anthropic 中转）",
        icon="CA", brand="自定义 Claude 原生", protocol="anthropic",
        notes="API 地址填到 /v1 或 /v1/messages 均可；模型名手填",
    ),
}

DEFAULT_PROVIDER = "deepseek"

# 自定义供应商 key 集合 —— 预设字段故意留空（地址/模型由用户填），
# 各处「预设兜底」逻辑（config 的默认厂商回落、测试的预设完整性
# 校验）都要识别并豁免，别把空字段回填成 deepseek 预设。
CUSTOM_PROVIDER_KEYS = frozenset({"custom", "custom_anthropic"})


def get_provider_preset(provider: str | None) -> ProviderPreset:
    """按 key 取厂商预设，未知/空值回落默认厂商（大小写不敏感）。"""
    return LLM_PROVIDER_PRESETS.get(
        (provider or DEFAULT_PROVIDER).lower(),
        LLM_PROVIDER_PRESETS[DEFAULT_PROVIDER],
    )


# ══════════════════ Agent 常量 ══════════════════

@dataclass(frozen=True)
class AgentConstants:
    """AI Agent 常量"""

    DEFAULT_MODEL: str = "deepseek-flash"
    DEFAULT_BASE_URL: str = "https://api.deepseek.com/v1"
    DEFAULT_TEMPERATURE: float = 0.7
    DEFAULT_MAX_TOKENS: int = 4096
    HISTORY_MAX_TURNS: int = 20
    API_TIMEOUT: int = 120
    API_ENDPOINT: str = "/chat/completions"


# ══════════════════ GUI 常量 ══════════════════

@dataclass(frozen=True)
class GUIConstants:
    """GUI 常量"""

    DEFAULT_WIDTH: int = 1280
    DEFAULT_HEIGHT: int = 800
    MIN_WIDTH: int = 960
    MIN_HEIGHT: int = 600

    # 两段式启动：先小窗显示加载态，再展开成正式界面。
    # SPLASH_* 同时喂给 Chrome 的 --window-size 和 eel 的 size=，
    # MAIN_* 只在展开时用（前端 resizeTo，见 web/index.html 内联 boot 脚本）。
    SPLASH_WIDTH: int = 480
    SPLASH_HEIGHT: int = 340
    MAIN_WIDTH: int = 1300
    MAIN_HEIGHT: int = 840
    SPLITTER_LEFT_RATIO: float = 0.4
    REPORT_TAB_INDEX: int = 2


# ══════════════════ HTML BOM 常量 ══════════════════

@dataclass(frozen=True)
class HTMLBOMConstants:
    """交互式 HTML BOM 常量"""

    ZOOM_MIN: float = 0.25
    ZOOM_MAX: float = 10.0
    ZOOM_STEP: float = 0.15
    ZOOM_DEFAULT: float = 1.0
    BOARD_MARGIN_MM: float = 3.0
    GRID_BASE_STEP: int = 25
    LABEL_VISIBLE_ZOOM: float = 0.55


# ══════════════════ PCB 常量 ══════════════════

@dataclass(frozen=True)
class PCBConstants:
    """PCB 解析与规则检查常量"""

    # 层名称（立创 EDA 导出）
    TOP_LAYER: str = "TopLayer"
    BOTTOM_LAYER: str = "BottomLayer"

    # ── 走线类规则阈值 ──
    # 2026-09 用 76 个唯一真实 .epro2 设计校准；度量口径与分位数见
    #   scripts/calibrate_trace_thresholds.py
    #   experiment_results/trace_threshold_calibration/report.txt
    # 信号线宽不用单一下限，按「绝对工艺下限 + 本板主流线宽」两级判定：
    #   - ABS：细于 0.1mm(≈4mil，一般厂最小) → 可能做不出来
    #   2026-10-09 噪声清扫：删除「细于本板主流线宽 0.6 倍」相对条款——焊盘颈口
    #   是标准做法，金样 129 条全是这一类。0.127mm 下限也否决：≤2 层板有 438 个
    #   网落在 [0.1,0.127)、一板 149 网，会重演「一板 500 条」误报。
    SIGNAL_TRACE_ABS_MIN_WIDTH_MM: float = 0.1
    # 时钟包地长度门（2026-10-09 校准）：包地防的是长距离耦合，金样被标时钟网
    #   长度 <10mm 占 31%、<15mm 占 14%（晶振/SPI 短跑线包地没有意义），
    #   ≥15mm 才提示，249 → ~140 条。
    CLOCK_GUARD_MIN_LENGTH_MM: float = 15.0
    SIGNAL_NET_KEYWORDS: tuple = (              # 低速信号网络关键词
        "SCK", "SCL", "SDA", "MISO", "MOSI", "SS",
        "TX", "RX", "SPI", "I2C", "UART",
        "CLK", "RST", "INT", "CS",
    )

    # 走线到板框最小间距 (mm)。JLC 铜到边最小 0.2 / 推荐 0.3。
    #   实测 40 个有真实板框的设计：最小 0.292mm，<0.3 的仅 2 条折线。
    TRACE_EDGE_CLEARANCE_MIN_MM: float = 0.3

    # 过孔密度：只对「高速网络」生效，单网络过孔数达到该值即告警。
    #   校准前对全部网络生效：646 个网络 / 73 个设计（GND 缝合孔上千个也报）；
    #   限定高速网络后 27 个网络 / 9 个设计。
    VIA_DENSITY_MAX_PER_NET: int = 5
    VIA_DENSITY_NET_KEYWORDS: tuple = ("CLK", "PWM", "SW", "SENSE", "FB", "DRV", "GATE", "DRIVE")

    # ── 布局类距离阈值（批5 2026-10-10 自 layout_rules 内联魔数收编，值不变）──
    LAYOUT_BOARD_EDGE_CLEARANCE_MM: float = 3.0     # 元件距板边最小间隙
    LAYOUT_DECOUPLE_MAX_DIST_MM: float = 15.0       # 去耦电容距 IC 最大距离
    LAYOUT_CRYSTAL_MCU_MAX_DIST_MM: float = 25.0    # 晶振距 MCU 最大距离
    LAYOUT_MOUNT_HOLE_KEEPOUT_MM: float = 3.0       # 安装孔禁布半径
    LAYOUT_TEMP_HEAT_MIN_DIST_MM: float = 10.0      # 温敏元件距热源最小距离
    LAYOUT_EMI_IF_MAX_DIST_MM: float = 30.0         # EMI 滤波器件距接口最大距离
    LAYOUT_CONN_BOARD_EDGE_MM: float = 10.0         # 连接器距板边最大距离

    # 特征阻抗判定容差（相对目标值）。批4 2026-10-10 审计残留：原先在
    #   geometry_rules._check_impedance_matching 两处硬编码 0.25，收编常量。
    #   出处：常见工程实践 ±10% 制造公差（USB2.0 差分 90Ω±15%、LVDS 100Ω±10%
    #   均为整板阻抗公差），叠加线宽/介质厚度批次波动与估算叠层误差的
    #   设计余量，工程上放宽到 ±25% 再判越界。
    IMPEDANCE_TOLERANCE: float = 0.25

    # 3W 串扰：间距系数（经验准则）+ 平行重叠长度门限。
    #   只用最短距离判定时 74/74 个设计全中（交叉/过孔处必然接近）；
    #   要求平行重叠 >5mm 后降到 242 对 / 34 个设计。
    CROSSTALK_SPACING_FACTOR: float = 3.0
    CROSSTALK_MIN_PARALLEL_MM: float = 5.0

    # 走线拐角（锐角 / 直角）：判定的是**内角**，45° 布线产生的拐角是 135°。
    #   2026-09 用 76 个唯一真实设计（78 个 .epro2 去重）校准：
    #   scripts/calibrate_trace_thresholds.py --no-crosstalk
    #   --out experiment_results/acute_angle_calibration
    #   串联后拐角共 110231 处，以 135°/130° 为主（45° 布线）；内角 <89° 的锐角
    #   862 处 / 63 设计（中位 3 处/板），直角 2146 处 / 75 设计。锐角里有一部分是
    #   焊盘入口处 <0.05mm 的短桩（属焊盘几何而非布线选择），用最小腿长门限滤除
    #   （不加门限时 <90° 有 1440 处）。
    TRACE_ACUTE_ANGLE_MAX_DEG: float = 89.0    # 内角 < 此值 → 锐角（酸陷阱）
    TRACE_RIGHT_ANGLE_MIN_DEG: float = 89.0    # 内角落在 [min,max] → 直角
    TRACE_RIGHT_ANGLE_MAX_DEG: float = 91.0
    # 2026-10-09 噪声清扫校准（78 板金样，experiment_results/violation_noise_2026-10-09）：
    #   0.05 挡不住覆铜网格/焊盘 void 的弦线短桩（0.016~0.07mm），金样 439 条
    #   锐角里 369 条「最尖 45.0°」全是网格画法（45° 折线布线内角只会是 135°/90°）。
    #   另见闭合环豁免（Corner.is_closed，铺铜外框/void 轮廓）。
    TRACE_CORNER_MIN_LEG_MM: float = 0.25      # 拐角任一侧腿短于此值视为退化
    TRACE_CORNER_ARTIFACT_ANGLE_FLOOR_DEG: float = 1.0  # <此值 = 折返/链跳数值伪影，非可制造缺陷
    TRACE_CORNER_VIA_SNAP_MM: float = 0.3      # 顶点吸附过孔圆心 → 结合点几何，非布线拐角
    TRACE_CORNER_GRID_EPS_DEG: float = 0.3     # 内角与 45° 栅格角偏差小于此值 → 端点相接/折返
    TRACE_CORNER_PAD_LEG_MM: float = 0.5       # 两腿均短于此值且贴近焊盘/过孔 → 焊盘入口几何
    TRACE_CORNER_PAD_CLEAR_MM: float = 1.0     # 「贴近焊盘/过孔」的判定半径 (mm)

    # 差分对：长度失配门限 (mm) 与「未紧耦合」间距门限（线宽倍数）。
    #   ground truth 来自工程 NET 规则 (differentialName)，576 对。
    #   失配：p50=0.023 / p75=0.181 / p90=1.63mm；>0.5mm 命中 115 对 / 32 设计
    #        （原 5mil：152 对 / 40 设计）。
    #   对内最小间距/线宽：p25=1.77 / p50=2.10 / p90=2.71 / p95=3.0W；
    #        >3W 仅 16 对，>4W 6 对 → 门限取 3W。
    DIFF_PAIR_MAX_SKEW_MM: float = 0.5
    DIFF_PAIR_MAX_GAP_FACTOR: float = 3.0

    # 电源线规则
    POWER_NET_KEYWORDS: tuple = (               # 电源网络关键词
        "VCC", "VDD", "VEE", "VSS",
        "PWR", "POWER", "VBUS", "VBAT",
        "+5V", "+3.3V", "+12V", "+1.8V",
        "5V", "3V3", "3.3V", "12V", "1.8V",
        "VIN", "VOUT", "VREF",
        "GND", "AGND", "DGND", "PGND",
    )

    # IPC-2221 简化载流参数 (1oz 铜厚, 10°C 温升)
    IPC_K_FACTOR: float = 0.048     # 外层 K 系数
    IPC_TEMP_RISE: float = 10.0     # 允许温升 (°C)
    IPC_COPPER_OZ: float = 1.0      # 铜厚 (oz)
    POWER_CURRENT_DEFAULT_A: float = 0.5  # 无BOM信息时的默认电流估算

    # 模数分离
    ANALOG_COMPONENT_KW: tuple = (            # 模拟元件关键词
        "运放", "比较器", "ADC", "DAC",
        "OP", "LM", "AD", "TL",
        "传感器", "sensor",
        "模拟开关", "analog switch",
    )
    DIGITAL_COMPONENT_KW: tuple = (           # 数字元件关键词
        "MCU", "FPGA", "CPLD", "DSP",
        "STM32", "ESP32", "ATmega",
        "74HC", "74LS", "ARM",
    )
    AD_SEPARATION_MIN_MM: float = 5.0         # 模拟/数字最小分离距离 (mm)

    # 文件格式
    SUPPORTED_PCB_FORMATS: tuple = (".json", ".epro", ".epro2")


# ══════════════════ 单例实例 ══════════════════

BOM = BOMConstants()
AGENT = AgentConstants()
GUI = GUIConstants()
HTML = HTMLBOMConstants()
# ══════════════════ 供应链常量 ══════════════════

@dataclass(frozen=True)
class SupplyConstants:
    """立创商城 API + BOM 健康检查常量"""

    # LCSC 官方 OpenAPI
    LCSC_API_BASE: str = "https://wmsc.lcsc.com/openapi"
    LCSC_API_SEARCH: str = "/v1/product/search"       # 关键字搜索
    LCSC_API_DETAIL: str = "/v1/product/detail"        # 商品详情
    LCSC_API_TIMEOUT: int = 15
    LCSC_MAX_PAGE_SIZE: int = 30

    # jlcsearch 公开 API（无需认证）
    JLCSEARCH_API: str = "https://jlcsearch.tscircuit.com/api"
    JLCSEARCH_TIMEOUT: int = 10

    # 缓存
    CACHE_TTL_HOURS: int = 24
    CACHE_DIR_NAME: str = "lcsc_cache"

    # BOM 健康检查
    LIFE_WARN_THRESHOLD_DAYS: int = 180         # 库存不足时开始预警
    PRICE_ESTIMATE_QTY: int = 100               # 估价用的批量数量
    ALT_MAX_RECOMMEND: int = 5                  # 替代料最多推荐数

    # 生命周期关键词
    EOL_KEYWORDS: tuple = ("NRND", "EOL", "Obsolete", "Discontinued", "停产")


@dataclass(frozen=True)
class WatcherConstants:
    """文件监听常量"""

    DEBOUNCE_SEC: float = 2.0
    PCB_EXTENSIONS: tuple = (".json", ".epro", ".epro2")
    # 立创 EDA 默认项目路径候选
    DEFAULT_WATCH_DIRS: tuple = (
        "Documents/LCEDA",
        "Documents/EasyEDA",
        "LCEDA",
    )


# ══════════════════ 闭环收敛常量 ══════════════════

@dataclass(frozen=True)
class ConvergenceConfig:
    """迭代收敛引擎常量 — 控制 ConvergenceMonitor 的终止判定阈值。

    所有阈值集中于此便于实验调参与论文消融，避免散落在策略类中。
    """

    # 迭代轮次上限（与历史 MAX_ROUNDS=3 保持一致）
    DEFAULT_MAX_ROUNDS: int = 3

    # 发散判定：本轮阻断违规数 > 首轮阻断数 × 该系数 → DIVERGED
    DIVERGENCE_FACTOR: float = 1.5

    # 发散判定：连续递增的阻断数轮数阈值（实际比较 streak+1 个数据点）
    DIVERGENCE_STREAK: int = 2

    # 震荡检测周期（A→B→A 模式，比较第 k 轮与第 k-period 轮指纹）
    OSCILLATION_PERIOD: int = 2

    # 文本指纹哈希长度（sha1 前缀，平衡碰撞率与可读性）
    FINGERPRINT_HASH_LEN: int = 12


# ══════════════════ 单例实例 ══════════════════

PCB = PCBConstants()
SUPPLY = SupplyConstants()
WATCHER = WatcherConstants()
CONVERGENCE = ConvergenceConfig()
