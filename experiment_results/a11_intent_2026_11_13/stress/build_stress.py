# -*- coding: utf-8 -*-
"""a11 批阶段 3：OOD 压力测试集构建（优点缺陷放大实验）。

四组压力集（每组每类若干句，与模板库零逐字重叠）：
  group1_compound.json   长句/复合指令：一句含两个意图动作（primary + secondary）
  group2_colloquial.json 口语化/错别字/拼音混排/方言表述
  group3_unseen.json     未见表述模式：全新句式、与模板措辞族距离远
  group4_boundary.json   对抗边界：LOCAL_ONLY vs COMPONENT_LOOKUP、
                         COMPONENT_LOOKUP vs RULE_CHECK、BOM_HEALTH vs BOM_ANALYSIS

另附带信息性参照 data/nlu_eval.json（112 句，只读），供同口径对比。

全部检查通过才写盘；任一硬检查失败退出码 1 且不写盘：
  1) 与模板库（全组合展开）零逐字重叠
  2) 各组内部 / 跨组零重复
信息性检查（不 fail，只报数）：
  3) 与 data/nlu_eval.json 逐字交集
  4) 与当前 train/val 逐字交集（OOD 纯度旁证）

label 约定：group1 条目 "intent"=primary（严格口径真值），"secondary"=另一意图
（软口径：pred 命中两者之一即算软命中）；其余组 "intent" 即真值。
"""
import json
import sys
import time
from collections import Counter
from itertools import product
from pathlib import Path

sys.path.insert(0, ".")
from src.ml.generate_nlu_data import _RAW_TEMPLATES, _TERMS

STRESS = Path("experiment_results/a11_intent_2026_11_13/stress")

PIN_COUNTS = [8, 16, 32, 48, 64, 100, 144]


def expand_template(template: str):
    keys, lists = [], []
    for key, values in _TERMS.items():
        if key in template:
            keys.append(key)
            lists.append(values)
    if "{pin_count}" in template:
        keys.append("{pin_count}")
        lists.append([str(v) for v in PIN_COUNTS])
    if not keys:
        return [template]
    out = []
    for combo in product(*lists):
        text = template
        for k, v in zip(keys, combo):
            text = text.replace(k, v, 1)
        out.append(text)
    return out


# ════════════════════════════════════════════════════════════════════
# Group 1：长句/复合指令（20 句，每类恰 2 句 primary）
# ════════════════════════════════════════════════════════════════════
# (text, primary, secondary)
GROUP1 = [
    # REPORT_GEN ×2
    ("帮我把这次的检查结果整理成PDF报告，顺便再看看BOM里哪些料有停产风险",
     "REPORT_GEN", "BOM_HEALTH"),
    ("把这版设计的评估结论写成一份正式报告，报告里把没过的规则也列出来",
     "REPORT_GEN", "RULE_CHECK"),
    # RULE_CHECK ×2
    ("先跑一遍全板的规则检查，跑完之后把违规项导出成一份清单",
     "RULE_CHECK", "REPORT_GEN"),
    ("检查一下电源线宽够不够载流，顺便整体评价一下这块板子的电源设计",
     "RULE_CHECK", "PCB_ANALYSIS"),
    # BOM_ANALYSIS ×2
    ("统计一下BOM里各种封装的用量，然后把统计结果做成一张表",
     "BOM_ANALYSIS", "REPORT_GEN"),
    ("把BOM里的电容按容值分组统计一下，顺便查一下其中X7R电容的规格",
     "BOM_ANALYSIS", "COMPONENT_LOOKUP"),
    # BOM_HEALTH ×2
    ("帮我确认一下这批料现在还买不买得到，确认完把有风险的元件整理成一份表",
     "BOM_HEALTH", "REPORT_GEN"),
    ("看看BOM里哪些元件快要停产了，顺便把BOM中使用的封装种类也数一下",
     "BOM_HEALTH", "BOM_ANALYSIS"),
    # PCB_ANALYSIS ×2
    ("帮我整体评估一下这块板的布局布线质量，然后针对发现的问题跑一次规则检查",
     "PCB_ANALYSIS", "RULE_CHECK"),
    ("评价一下这次设计的整体水平，再给我讲讲提升EMC性能一般有哪些手段",
     "PCB_ANALYSIS", "TEXT_CHAT"),
    # CODE_RULE_GEN ×2
    ("帮我写一个检查过孔密度的Python脚本，写好后直接用它跑一遍全板检查",
     "CODE_RULE_GEN", "RULE_CHECK"),
    ("写一段自动统计BOM元件数量的代码，生成后顺便用它检查一下位号有没有重复",
     "CODE_RULE_GEN", "BOM_ANALYSIS"),
    # COMPONENT_LOOKUP ×2
    ("查一下TPS5430的典型应用电路，再给我讲讲Buck拓扑的工作原理",
     "COMPONENT_LOOKUP", "TEXT_CHAT"),
    ("查一下AMS1117的输出电流参数，顺便看看这颗料最近缺不缺货",
     "COMPONENT_LOOKUP", "BOM_HEALTH"),
    # VISUAL ×2
    ("看看这张示波器截图上的波形振铃严不严重，再给我解释一下振铃一般是怎么引起的",
     "VISUAL", "TEXT_CHAT"),
    ("帮我看看这个3D渲染图里的装配效果，顺便从整体上评一评这版布局的观感",
     "VISUAL", "PCB_ANALYSIS"),
    # LOCAL_ONLY ×2
    ("先把界面切到深色主题，然后告诉我当前PCB加载的状态",
     "LOCAL_ONLY", "PCB_ANALYSIS"),
    ("打开设置面板看看有哪些选项，然后把刚才的结果导出成一份报告存着",
     "LOCAL_ONLY", "REPORT_GEN"),
    # TEXT_CHAT ×2
    ("给我讲讲LDO和DCDC在效率上的差别，讲完推荐一颗5V转3.3V的低功耗LDO",
     "TEXT_CHAT", "COMPONENT_LOOKUP"),
    ("什么是Tg值？另外帮我看一眼这张板材截图上的标识对不对",
     "TEXT_CHAT", "VISUAL"),
]

# ════════════════════════════════════════════════════════════════════
# Group 2：口语化/错别字/拼音混排（30 句，每类 3 句）
# ════════════════════════════════════════════════════════════════════
# (text, intent, note)  note = 错别字/方言/拼音要点
GROUP2 = [
    # TEXT_CHAT ×3
    ("邦我讲讲电组和电溶有啥区别", "TEXT_CHAT", "邦=帮/电组=电阻/电溶=电容"),
    ("问下PCB为啥要pu铜呢", "TEXT_CHAT", "pu=铺 拼音混排"),
    ("啥叫过孔盖油啊，有啥子用嘛", "TEXT_CHAT", "啥子 川渝方言"),
    # BOM_ANALYSIS ×3
    ("帮我把BOM li面的原件都归哈类", "BOM_ANALYSIS", "li=里/原件=元件/归哈类 方言"),
    ("瞅瞅这个BOM zhong有没有chongfu的料号", "BOM_ANALYSIS", "瞅瞅 方言/zhong=中/chongfu=重复"),
    ("数一数BOM里电组用了好多个嘛", "BOM_ANALYSIS", "电组=电阻/好多个 方言"),
    # BOM_HEALTH ×3
    ("查哈这些料有没有廷产的", "BOM_HEALTH", "查哈 方言/廷产=停产"),
    ("这个料现在交齐紧不紧哦，会不会买不到", "BOM_HEALTH", "交齐=交期/哦 语气词"),
    ("BOM li的料有没得货源方面的风险嘛", "BOM_HEALTH", "li=里/有没得 方言"),
    # RULE_CHECK ×3
    ("帮我把全板的DRC pao一遍", "RULE_CHECK", "pao=跑 拼音混排"),
    ("捡查一下晶阵旁边的接地做没做好", "RULE_CHECK", "捡查=检查/晶阵=晶振"),
    ("瞅瞅邹线有没有zhi jiao的违规", "RULE_CHECK", "邹线=走线/zhi jiao=直角"),
    # PCB_ANALYSIS ×3
    ("评一下这块板子的布ju水品咋样", "PCB_ANALYSIS", "布ju=布局/水品=水平/咋样 方言"),
    ("这块板的叠层sheji得咋样，有没有啥子问题", "PCB_ANALYSIS", "sheji=设计/咋样啥子 方言"),
    ("帮我看哈这块板的迪处理得咋样", "PCB_ANALYSIS", "看哈 方言/迪=地"),
    # CODE_RULE_GEN ×3
    ("帮我xie一个捡查过孔密度的脚本", "CODE_RULE_GEN", "xie=写/捡查=检查"),
    ("搞一段代码自动统计BOM里料的shuliang", "CODE_RULE_GEN", "搞 口语/shuliang=数量"),
    ("整一个自动标记违规未号的规则嘛", "CODE_RULE_GEN", "整 方言/未号=位号"),
    # REPORT_GEN ×3
    ("把这次的检查结果导出成一份Excel的biaoge", "REPORT_GEN", "biaoge=表格"),
    ("生城一份PDF的检测报告", "REPORT_GEN", "生城=生成"),
    ("帮我作一份违规项目的汇总清单", "REPORT_GEN", "作=做 错字"),
    # COMPONENT_LOOKUP ×3
    ("帮偶查查AMS1117的输出电六是好多", "COMPONENT_LOOKUP", "偶=我/电六=电流/好多 方言"),
    ("这个MOS管的导通电组是好多", "COMPONENT_LOOKUP", "电组=电阻/好多 方言"),
    ("帮wo找一颗Dai EN脚的LDO嘛", "COMPONENT_LOOKUP", "wo=我/Dai=带/嘛 语气词"),
    # VISUAL ×3
    ("瞅一眼这个波型截图的振玲严不严重", "VISUAL", "瞅一眼 方言/波型=波形/振玲=振铃"),
    ("帮我看哈这张3D试图里元件有没得装反", "VISUAL", "看哈/有没得 方言/试图=视图"),
    ("这张热成像tu上哪里最烫哦", "VISUAL", "tu=图/烫 口语/哦 语气词"),
    # LOCAL_ONLY ×3
    ("大开设置页mian看看", "LOCAL_ONLY", "大开=打开/mian=面"),
    ("现在ruan件开的是哪个wenjian哦", "LOCAL_ONLY", "ruan件=软件/wenjian=文件"),
    ("把当前版本号xianshi出来嘛", "LOCAL_ONLY", "xianshi=显示/嘛 语气词"),
]

# ════════════════════════════════════════════════════════════════════
# Group 3：未见表述模式（40 句，每类 4 句全新句式，措辞远离模板族）
# ════════════════════════════════════════════════════════════════════
# (text, intent)
GROUP3 = [
    # TEXT_CHAT ×4
    ("麻烦科普一下什么叫安规X电容和Y电容，它们的差异在哪", "TEXT_CHAT"),
    ("想弄明白绿油和白油分别指的是什么", "TEXT_CHAT"),
    ("请教一下，多层板的压合工艺大概是个什么流程", "TEXT_CHAT"),
    ("为什么贴片电解电容有时候会鼓包失效", "TEXT_CHAT"),
    # BOM_ANALYSIS ×4
    ("能不能帮我梳理一下手头这份物料表，把同一物料的多个行项归拢起来", "BOM_ANALYSIS"),
    ("手里这份元件清单想按厂商维度捋一遍，看看每家占了多少", "BOM_ANALYSIS"),
    ("帮我对一下这次改版前后的物料差异，多出来和少了的都标出来", "BOM_ANALYSIS"),
    ("想确认清单里的封装字段填得规范不规范，麻烦过一遍", "BOM_ANALYSIS"),
    # BOM_HEALTH ×4
    ("这批物料往后半年还拿不拿得到货，帮我摸个底", "BOM_HEALTH"),
    ("帮我把价格波动比较大的几样料挑出来提醒我", "BOM_HEALTH"),
    ("清单上这些元件哪些快走到生命周期末尾了，帮忙排查下", "BOM_HEALTH"),
    ("从采购角度看看这份清单成本上有没有能省的空间", "BOM_HEALTH"),
    # COMPONENT_LOOKUP ×4
    ("帮我核实一下这颗稳压芯片静态电流标称是多少", "COMPONENT_LOOKUP"),
    ("查查LM358的共模输入电压范围到多少", "COMPONENT_LOOKUP"),
    ("这款MCU片上RAM到底给了多大，帮我确认下", "COMPONENT_LOOKUP"),
    ("找几颗车规级的TVS管给我备选", "COMPONENT_LOOKUP"),
    # RULE_CHECK ×4
    ("把全板的设计规则从头到尾校验一遍看看有没有过不了的", "RULE_CHECK"),
    ("帮我把这版的安规间距核一遍，怕有不满足的地方", "RULE_CHECK"),
    ("检查一下FPGA周围的去耦电容配置是否到位", "RULE_CHECK"),
    ("排查一下当前设计里还有哪些规则红线没过", "RULE_CHECK"),
    # PCB_ANALYSIS ×4
    ("从整体上给我把把关，看看这版设计能打几分", "PCB_ANALYSIS"),
    ("站在评审的角度给这版Layout把把脉", "PCB_ANALYSIS"),
    ("这块板高频部分的走线处理水平如何，帮我品评一下", "PCB_ANALYSIS"),
    ("整板的设计短板都在哪，帮我系统地捋一捋", "PCB_ANALYSIS"),
    # CODE_RULE_GEN ×4
    ("能不能帮我造一个自动化检查丝印方向的规则出来", "CODE_RULE_GEN"),
    ("想要一个能够发现BOM里行项重复的校验函数，帮我整一个", "CODE_RULE_GEN"),
    ("帮我以脚本形式实现堆叠过孔的检测逻辑", "CODE_RULE_GEN"),
    ("麻烦定制一个检查相距过近焊盘的检查项", "CODE_RULE_GEN"),
    # REPORT_GEN ×4
    ("把这次审查的所有发现落成一份正式文档", "REPORT_GEN"),
    ("我想要一份能发给客户的检测结论书，帮我产出", "REPORT_GEN"),
    ("把板子的评估结论汇总成一页要点文件", "REPORT_GEN"),
    ("帮忙输出一份按违规等级排序的明细表", "REPORT_GEN"),
    # VISUAL ×4
    ("刚拍的板子照片发你了，帮我瞧瞧有没有明显问题", "VISUAL"),
    ("上传了一张波形抓图，帮忙判断一下质量", "VISUAL"),
    ("这张原理图截图里的电源标识是不是画反了，给看看", "VISUAL"),
    ("我把热像图放这儿了，帮忙读一下温度分布", "VISUAL"),
    # LOCAL_ONLY ×4
    ("帮我调一下界面配色，换成夜间模式", "LOCAL_ONLY"),
    ("查一下这个软件当前是什么版本", "LOCAL_ONLY"),
    ("把此刻正开着的工程信息给我看下", "LOCAL_ONLY"),
    ("帮我把左边的功能栏收起来", "LOCAL_ONLY"),
]

# ════════════════════════════════════════════════════════════════════
# Group 4：对抗边界（36 句 = 3 易混对 × 2 侧 × 6 句）
# ════════════════════════════════════════════════════════════════════
# (text, intent, pair)
GROUP4 = [
    # ── Pair A：LOCAL_ONLY vs COMPONENT_LOOKUP ──
    # A-LOCAL：界面操作（句中出现"元件"等词但动作是本地 UI）
    ("把元件库面板打开", "LOCAL_ONLY", "A"),
    ("把搜索框里的历史记录清一下", "LOCAL_ONLY", "A"),
    ("把元件搜索栏切到高级模式", "LOCAL_ONLY", "A"),
    ("打开最近文件列表里的那个工程", "LOCAL_ONLY", "A"),
    ("把元件详情窗口关掉", "LOCAL_ONLY", "A"),
    ("帮我放大一下原理图画布", "LOCAL_ONLY", "A"),
    # A-LOOKUP：选型/参数查询（句式像在"找/搜"但语义是元件信息）
    ("帮我搜一下带CAN的收发器芯片有哪些型号", "COMPONENT_LOOKUP", "A"),
    ("元件库里找一颗LQFP-64的MCU给我备选", "COMPONENT_LOOKUP", "A"),
    ("查查TJA1050这个收发器的供电电压范围", "COMPONENT_LOOKUP", "A"),
    ("有没有带硬件SPI接口的Flash芯片，推荐一个型号", "COMPONENT_LOOKUP", "A"),
    ("找找看这颗LDO在500mA输出时的压差典型值", "COMPONENT_LOOKUP", "A"),
    ("帮我看看元件库里温漂最小的基准源是哪个型号", "COMPONENT_LOOKUP", "A"),
    # ── Pair B：COMPONENT_LOOKUP vs RULE_CHECK ──
    # B-LOOKUP：参数查询（出现"规格/额定/范围"等规则色词汇但语义是查参数）
    ("查一下0402电容的额定电压是多少", "COMPONENT_LOOKUP", "B"),
    ("这颗MOSFET的连续电流规格是多少，帮我查查", "COMPONENT_LOOKUP", "B"),
    ("LQFP-64的引脚间距规格书里写的多少", "COMPONENT_LOOKUP", "B"),
    ("帮我查这个型号存储器的工作温度上限", "COMPONENT_LOOKUP", "B"),
    ("查查这颗DCDC芯片最大占空比能到多少", "COMPONENT_LOOKUP", "B"),
    ("这种电容的ESR规格范围查一下给我", "COMPONENT_LOOKUP", "B"),
    # B-RULE：规则核查（出现具体元件但动作是合规检查）
    ("检查一下0402电容的耐压选型是否满足电源轨要求", "RULE_CHECK", "B"),
    ("核查一下这颗MOSFET的电流余量是否达标", "RULE_CHECK", "B"),
    ("帮我把全板IC的去耦电容配置核对一遍看有没有漏", "RULE_CHECK", "B"),
    ("排查一下有没有元件的耐压低于所在网络的电压", "RULE_CHECK", "B"),
    ("核对一下晶振负载电容的取值跟计算值对不对得上", "RULE_CHECK", "B"),
    ("检查一下这版选用的LDO压差会不会不满足输入输出条件", "RULE_CHECK", "B"),
    # ── Pair C：BOM_HEALTH vs BOM_ANALYSIS ──
    # C-HEALTH：供应链/风险（句式带 BOM 结构词但语义是供货风险）
    ("BOM里这些物料有哪几个是马上要断供的", "BOM_HEALTH", "C"),
    ("帮我看看清单里哪些料的备货周期超过十二周了", "BOM_HEALTH", "C"),
    ("查查这份BOM里面有没有已经EOL的器件还在用", "BOM_HEALTH", "C"),
    ("从这份清单里找出渠道最少、最难买的那几样", "BOM_HEALTH", "C"),
    ("这版BOM的物料哪些有涨价苗头，帮我盯一下", "BOM_HEALTH", "C"),
    ("帮我把风险等级最高的几种料排在前面给我看", "BOM_HEALTH", "C"),
    # C-ANALYSIS：结构操作（句式带采购色词汇但语义是清单结构统计/整理）
    ("统计一下BOM里每家厂商的元件数量占比", "BOM_ANALYSIS", "C"),
    ("把BOM按封装种类分个组，看看每组的行数", "BOM_ANALYSIS", "C"),
    ("帮我把清单里物料描述一栏为空的行都找出来", "BOM_ANALYSIS", "C"),
    ("数数这份清单里有多少行是同一个料号拆开的", "BOM_ANALYSIS", "C"),
    ("把BOM里的元件按值大小排个序展示出来", "BOM_ANALYSIS", "C"),
    ("帮我核对一下清单里行号有没有断号的情况", "BOM_ANALYSIS", "C"),
]


def main():
    t0 = time.time()
    fail = False

    # ── 模板库全组合展开 ──
    expansion = set()
    n_exp = 0
    for intent, templates in _RAW_TEMPLATES.items():
        for t in templates:
            pieces = expand_template(t)
            n_exp += len(pieces)
            expansion.update(pieces)
    print(f"模板库：{sum(len(v) for v in _RAW_TEMPLATES.values())} 模板，"
          f"全组合展开 {n_exp} 实例（去重 {len(expansion)}）")

    groups = {
        "group1_compound": [(t, p, {"secondary": s}) for t, p, s in GROUP1],
        "group2_colloquial": [(t, i, {"note": n}) for t, i, n in GROUP2],
        "group3_unseen": [(t, i, {}) for t, i in GROUP3],
        "group4_boundary": [(t, i, {"pair": p}) for t, i, p in GROUP4],
    }

    all_texts = []
    for name, rows in groups.items():
        texts = [t for t, _, _ in rows]
        all_texts.extend(texts)
        dist = Counter(i for _, i, _ in rows)
        print(f"\n[{name}] {len(rows)} 句  分布: "
              + ", ".join(f"{k}:{v}" for k, v in sorted(dist.items())))

    # 检查 1：各组内部 + 跨组重复
    dups = [t for t, c in Counter(all_texts).items() if c > 1]
    if dups:
        fail = True
        print(f"FAIL 压力集内部重复 {len(dups)} 句: {dups}")
    else:
        print(f"压力集内部/跨组重复：0（共 {len(all_texts)} 句）")

    # 检查 2：与模板库零逐字重叠（核心）
    hits = []
    for name, rows in groups.items():
        for t, i, _ in rows:
            if t in expansion:
                hits.append((name, i, t))
    if hits:
        fail = True
        print(f"FAIL 与模板库逐字重叠 {len(hits)} 句:")
        for g, i, t in hits:
            print(f"  [{g}] [{i}] {t}")
    else:
        print("与模板库（全组合展开）逐字重叠：0 句  ← 核心校验通过")

    # 检查 3（信息性）：与 data/nlu_eval.json 逐字交集
    eval_path = Path("data/nlu_eval.json")
    if eval_path.exists():
        eval_texts = {s["text"] for s in json.loads(
            eval_path.read_text(encoding="utf-8"))}
        ov = sorted(set(all_texts) & eval_texts)
        print(f"[信息性] 与 data/nlu_eval.json 逐字相同：{len(ov)} 句")
        for t in ov:
            print(f"  {t}")

    # 检查 4（信息性）：与当前 train/val 逐字交集
    for split in ("data/nlu_train_train.json", "data/nlu_train_val.json"):
        p = Path(split)
        if p.exists():
            train_texts = {s["text"] for s in json.loads(
                p.read_text(encoding="utf-8"))}
            ov = sorted(set(all_texts) & train_texts)
            print(f"[信息性] 与 {split}（{len(train_texts)} 句）逐字相同：{len(ov)} 句")
            for t in ov:
                print(f"  {t}")

    if fail:
        print("\nRESULT: FAIL —— 不写盘")
        sys.exit(1)

    # 写盘
    for name, rows in groups.items():
        payload = []
        for t, i, extra in rows:
            d = {"text": t, "intent": i}
            d.update(extra)
            payload.append(d)
        out = STRESS / f"{name}.json"
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                       encoding="utf-8")
        print(f"写入 {out}（{len(payload)} 句）")

    print(f"\nRESULT: PASS —— 四组共 {len(all_texts)} 句，"
          f"耗时 {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
