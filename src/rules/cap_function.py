"""去耦规则 v2 知识库接口（decap_v2 2026-12 批次 Phase 1）。

零 LLM、全离线确定性。KB（data/decap_kb.json）与引擎之间唯一接口是本模块；
KB 由 scripts/decap_v2_pilot.py 的 _IDENTITY_RAW / _MANUAL_RAW 代码表转录而来
（file:line + quote 已逐条运行时校验），引擎代码禁止 import 实验脚本。

KB 四段语义（Phase 0 影子判定已验证，见 experiment_results/decap_v2_2026_12/）：
- identity      身份压制表：非 IC（端子/连接器/开关/LED/晶体/磁珠/排母/占位模型）
                与成品模组/核心板/开发板/显示屏模块。suppress=false 的条目（身份反转
                仍为 IC、或不可查证）不得压制。
- excluded_parts BOM 串排除表：防近名误挂（如「MPU6050六轴陀螺仪」挂到 MPU-6050
                官方手册条目）；命中 → 视同无身份、无手册。
- prefix_patterns 前缀模式：LCKFB-（成品开发板）、CONN（连接器封装/料号/描述前缀）。
- manual        手册容值要求（requirements 类型化）：
                hf   高频去耦 {value_nf}，满足带 = [value_nf×0.5, max(value_nf×2, 200)] nF
                     （2026-12-14 Phase 2 修正，见 hf_satisfies docstring）；
                uf   体电容 {value_uf}，满足 = IC 电源网上最大电容 ≥ value_uf µF；
                negate_hf 手册明示不需 0.1µF By-pass（无 hf 要求）；
                verified_absent requirements=[]（手册明示查无 → hf 违规降级 WARNING）；
                internal 模组内部已含去耦（无外部要求；此类同时是 identity 命中，
                身份压制优先，manual 只作备注层）。

匹配语义与 pilot lookup 同口径：型号文本归一化（casefold + µ/μ/Μ→u + 去掉
[0-9a-z，中日韩] 以外字符）后，与 match/aliases 精确相等，或双向最长前缀互含
（BOM 行的型号可能只写在 value/description，故匹配文本=part_number+description+value）。
"""
import json
import logging
import re
import threading
from pathlib import Path
from typing import Optional

from .base import _is_gnd_net, _is_power_or_ground_net, _parse_capacitance

logger = logging.getLogger(__name__)

_KB_PATH = Path(__file__).resolve().parents[2] / "data" / "decap_kb.json"

_kb_lock = threading.Lock()
_kb_cache: Optional[dict] = None

_EMPTY_KB = {"identity": [], "excluded_parts": [], "prefix_patterns": [], "manual": []}

# ── 归一化 ──
# µ/μ/Μ（U+00B5/U+03BC/U+039C）统一成 u；再去掉 [0-9a-z + CJK] 以外的字符
# （空格/连字符/括号/逗号/点不影响匹配）。参考 pilot norm() 抄录的小函数。
_NON_ALNUM_CJK_RE = re.compile(r"[^0-9a-z\u4e00-\u9fff]")


def norm_text(s: str) -> str:
    """型号文本归一化（匹配口径单点维护，勿在规则里另写）。"""
    t = str(s or "").strip().replace("µ", "u").replace("μ", "u").replace("Μ", "u")
    return _NON_ALNUM_CJK_RE.sub("", t.casefold())


def match_item_text(item) -> str:
    """BOM 行匹配文本：part_number + description + value 拼接后归一。

    真实立创 BOM 的型号常只写在其中一个字段（v1 _row_text 同发现的口径），
    拼接后用 pilot 同款前缀互含匹配兜住三种写法。
    """
    return norm_text(
        f"{getattr(item, 'part_number', '')} {getattr(item, 'description', '')} "
        f"{getattr(item, 'value', '')}"
    )


# ── KB 懒加载（模块级缓存；损坏/缺席按空 KB 降级，引擎行为退回 v1）──

def load_decap_kb() -> dict:
    global _kb_cache
    if _kb_cache is None:
        with _kb_lock:
            if _kb_cache is None:
                try:
                    kb = json.loads(_KB_PATH.read_text(encoding="utf-8"))
                    for key in ("identity", "excluded_parts", "prefix_patterns", "manual"):
                        kb.setdefault(key, [])
                except Exception as e:
                    logger.warning("decap KB 加载失败（%s）：按空 KB 降级，去耦规则退回 v1 口径", e)
                    kb = dict(_EMPTY_KB)
                _kb_cache = kb
    return _kb_cache


def _norm_key_index(entries) -> dict:
    """match+aliases → 归一化键索引。列表序遍历、同键后者覆盖（pilot 同语义）。"""
    idx: dict[str, dict] = {}
    for e in entries:
        for name in [e.get("match", ""), *e.get("aliases", [])]:
            k = norm_text(name)
            if k:
                idx[k] = e
    return idx


def _excluded_match(item) -> Optional[str]:
    """BOM 串排除表命中 → 返回理由；未命中 → None。

    排除语义与 pilot 一致：对 part_number 字段（pilot 的 part 即 pn）归一化后
    精确相等；拼接文本整体精确相等兜住 pn 空而 desc 载型号的行。只用精确相等
    （不用前缀），防止「MPU-6050」真芯片被「MPU6050六轴陀螺仪」误排除。
    """
    n_pn = norm_text(getattr(item, "part_number", ""))
    n_text = match_item_text(item)
    for e in load_decap_kb().get("excluded_parts", []):
        k = norm_text(e.get("match", ""))
        if k and (n_pn == k or n_text == k):
            return e.get("reason", "")
    return None


def _lookup(entries, item):
    """entries（identity/manual）通用匹配：排除表先行，精确相等 → 双向最长前缀。

    返回条目 dict 或 None（排除表命中视同 None）。
    """
    if _excluded_match(item) is not None:
        return None
    n = match_item_text(item)
    if not n:
        return None
    idx = _norm_key_index(entries)
    if n in idx:                       # 精确相等
        return idx[n]
    best = None                        # 双向前缀互含，最长键优先（pilot 同语义）
    for k, entry in idx.items():
        if n.startswith(k) or k.startswith(n):
            if best is None or len(k) > best[0]:
                best = (len(k), entry)
    return best[1] if best else None


def lookup_identity(item) -> Optional[dict]:
    """item → identity 条目或 None（排除表命中 → None）。"""
    return _lookup(load_decap_kb().get("identity", []), item)


def prefix_pattern_hit(item) -> bool:
    """prefix_patterns 命中：按 fields 逐一取字段值做大小写不敏感前缀匹配。

    LCKFB- 挂 part_number/description（成品开发板）；CONN 挂 package/part_number/
    description（连接器，B039 人审终判依据）。suppress=false 的模式不参与（当前
    两条均 suppress=true）。
    """
    for pat in load_decap_kb().get("prefix_patterns", []):
        if not pat.get("suppress", False):
            continue
        p = str(pat.get("prefix", "")).casefold()
        if not p:
            continue
        for field in pat.get("fields", []):
            v = str(getattr(item, field, "") or "").strip().casefold()
            if v.startswith(p):
                return True
    return False


def is_suppressed_ic(item) -> bool:
    """去耦目标收集处的身份压制：identity（suppress=true）或前缀模式命中。

    suppress=false 的 identity 条目（身份反转仍为 IC / 不可查证）不得压制。
    """
    entry = lookup_identity(item)
    if entry is not None and entry.get("suppress", False):
        return True
    return prefix_pattern_hit(item)


def lookup_manual(item) -> Optional[dict]:
    """item → manual 条目或 None（排除表命中 → None）。

    注意：identity suppress 命中优先于 manual（模组内部去耦的备注层不外溢），
    该顺序由调用方保证——IC 收集处先用 _is_module_not_ic（含 is_suppressed_ic）
    压制模组，未被压制的才做手册查询。
    """
    return _lookup(load_decap_kb().get("manual", []), item)


# ── 容值语义 ──

def cap_value_uf(item) -> Optional[float]:
    """电容容值（µF）：value 解析失败回退 description（A04 修复：S3 板 C3,C5
    行 value=''、容值写 description='0.1uF'）。"[REMOVED]" 自然解析失败 → None。
    """
    f = _parse_capacitance(getattr(item, "value", ""))
    if f is None:
        f = _parse_capacitance(getattr(item, "description", ""))
    if f is None:
        return None
    return f / 1e-6


def hf_satisfies(cap_uf: float, value_nf: float) -> bool:
    """高频去耦满足带：cap_uf ∈ [value_nf×0.5, max(value_nf×2, 200)] nF（换 µF，含端点）。

    2026-12-14 Phase 2 修正（收口首跑根因）：原带 [value_nf, value_nf×10] 上沿
    100nF 要求 → 1µF，过宽——板上 100nF 全部移除后，剩余 1µF 体电容被误判
    「高频覆盖」，per-IC hf / shared 违规不再产出、C 组评分差缩水（12 条 B 真危害
    被吞）。人审终判语义是「专用 0.1µF 位失守」（如 MSPM0 §9.1.1、CH340DS1 p2）：
    1µF 体电容非专用高频位。修正后：
    - 100nF 要求 → [50, 200]nF（下沿对齐 v1 自身 50–500nF 类带，上沿 200nF
      对齐 pilot 影子判定 80–200nF 口径、并排除 1µF）；
    - 10nF 要求（STM32F103）→ [5, 200]nF——必须仍含 100nF（B019 基线九颗
      100nF 在移除前须判满足），故上沿取 max(2×, 200nF) 而非裸 2×；
    - 47nF 要求 → [23.5, 200]nF。

    容差 1e-6 µF（=1pF）：解析浮点（1e-7 → 0.09999…µF）须落进档位下沿。
    """
    lo_nf, hi_nf = value_nf * 0.5, max(value_nf * 2.0, 200.0)
    return (lo_nf / 1000.0 - 1e-6) <= cap_uf <= (hi_nf / 1000.0 + 1e-6)


# shared 统计用的通用高频带（50nF–500nF）：网级「N 个 100nF 覆盖 M 个 IC」
# 比检查的电容计数口径（比 per-IC hf 满足带略宽：47nF 也算高频电容）。
# 2026-12-14 Phase 2 修正：上沿 1µF → 500nF，缘由同 hf_satisfies（1µF 体电容
# 非专用高频位）；shared 统计带与 electrical_check 的「有去耦」带判定共用
# 此常量，自动同步。
HF_CLASS_BAND = (0.05, 0.5)
_BAND_EPS = 1e-6


def in_hf_class_band(cap_uf: float) -> bool:
    """电容是否落在通用高频带 HF_CLASS_BAND（µF，含端点，1pF 容差）。"""
    return (HF_CLASS_BAND[0] - _BAND_EPS) <= cap_uf <= (HF_CLASS_BAND[1] + _BAND_EPS)


# ── 网级判定 ──

def ic_power_nets(item, netlist) -> list:
    """IC 的电源网集合：该 IC 任一位号引脚所在的、网名为电源且非地的网。

    网判定复用 base._is_power_or_ground_net（非地）与 _is_gnd_net。空列表 =
    网名不可判（诚实不报，调用方跳过该 IC）。
    """
    nets: list = []
    for ref in getattr(item, "reference_list", []) or []:
        token = f"{ref}."
        for net, pins in (netlist or {}).items():
            if net in nets:
                continue
            if not (_is_power_or_ground_net(net) and not _is_gnd_net(net)):
                continue
            for p in pins or []:
                if str(p).startswith(token):
                    nets.append(net)
                    break
    return nets


def _pin_nets(pin: str, netlist) -> list:
    """一个引脚（"C5.1"）所在的网名列表。"""
    out = []
    for net, pins in (netlist or {}).items():
        if pin in {str(p) for p in (pins or [])}:
            out.append(net)
    return out


def classify_cap_nets(pin1: str, pin2: str, netlist) -> str:
    """电容两引脚的网级分类："GP"|"GS"|"SS"|"?"。

    两网（该电容两引脚所在网）并集：含地网且另一网是电源名 → GP（去耦类）；
    含地网、无电源网 → GS（信号↔地，定时/缓冲类）；两网都非地 → SS（信号
    耦合类）；任一网名都解析不到 → "?"。网判定复用 base 的电源/地网口径
    （与 pilot judge_c 同语义，仅 data_gap 细化为 "?"）。
    """
    nets: list = []
    for n in _pin_nets(str(pin1), netlist) + _pin_nets(str(pin2), netlist):
        if n not in nets:
            nets.append(n)
    if not nets:
        return "?"
    gnd = [n for n in nets if _is_gnd_net(n)]
    pwr = [n for n in nets if (not _is_gnd_net(n)) and _is_power_or_ground_net(n)]
    if gnd and pwr:
        return "GP"
    if gnd:
        return "GS"
    return "SS"
