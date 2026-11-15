# J17 文献核查报告（第 3 轮评审 · 待作者核实条目）

核查日期：2026-11-15
核查方式：WebSearch / WebFetch（Crossref、arXiv API、arXiv 官方页、OpenReview、GitHub 官方仓库、立创开发板官方 wiki、立创商城官方新闻）

---

## 1. ChatEDA 作者名单

**结论：作者序正确，评审猜测不成立；但题名与页码需更正补全。**

- 原条目 "Wu H, He Z, Zhang X, et al." 的作者序**正确**。第 2 作者确为 **He Z（Zhuolun He）**，不是 "Xie Z"。正式发表版（IEEE TCAD）共 7 位作者，完整顺序为：Haoyuan Wu, Zhuolun He, Xinyun Zhang, Xufeng Yao, Su Zheng, Haisheng Zheng, Bei Yu（Wu 与 He 为共同一作，期刊版 Wu 在前；arXiv 预印本 v4 中 He 在前，属版本差异）。
- 原条目题名有误：正式题名为 "...Autonomous Agent **for EDA**"，而非 "for Electronics Design"；且缺页码。卷期页：**2024, 43(10): 3184-3197**，DOI: 10.1109/TCAD.2024.3383347。

**建议题录**：Wu H, He Z, Zhang X, et al. ChatEDA: A Large Language Model Powered Autonomous Agent for EDA[J]. IEEE Transactions on Computer-Aided Design of Integrated Circuits and Systems, 2024, 43(10): 3184-3197.

**证据 URL**：
- Crossref（出版商登记元数据）：https://api.crossref.org/works/10.1109/TCAD.2024.3383347
- arXiv 预印本（页面标注 TCAD DOI）：https://arxiv.org/abs/2308.10204
- IEEE Xplore：https://ieeexplore.ieee.org/document/10485372

**置信度：高**（Crossref、arXiv 官方页、Semantic Scholar 三源一致）。

---

## 2. PCB-Bench 任务性质

**结论：被引题录本身正确；需更正的是论文正文的归类描述。**

- PCB-Bench 的实际任务是以 **PCB 布局与布线（placement and routing）** 为主题的 LLM/多模态 LLM 基准，并非泛化的「PCB 知识问答」基准。官方仓库说明其含三类任务：(1) 文本形式 QA/多选题（考察布局布线知识：元件摆放、布线策略、设计规则、信号完整性、EMI/EMC、电源规划等）；(2) 多模态图文 QA（针对 PCB 版图图像）；(3) PCB 设计理解（EDA 工具截图→描述）。
- 发表 venue：**ICLR 2026**（The Fourteenth International Conference on Learning Representations），已接收。
- 未发现其 arXiv 版本（官方 README 未提供 arXiv 链接；arXiv API 检索 "PCB-Bench" 为 0 结果）。注：网上部分搜索摘要将 PCB-Bench 关联到 arXiv:2408.09621，经核实该编号实为一篇训练数据打包策略论文（Yanbing Chen 等），**与 PCB-Bench 无关**，请勿误引。
- 论文正文将其归入「面向 PCB 知识的 LLM 评测（知识问答类）」**不准确**，应改为「面向 PCB 布局布线的（多模态）LLM 基准（任务以 QA 形式组织，考察布局布线知识与设计理解）」。

**建议题录**：Li J, Chen L, Yang B, Zhu J, Wang Y, Ma Y, Yang M. PCB-Bench: Benchmarking LLMs for Printed Circuit Board Placement and Routing[C]//The Fourteenth International Conference on Learning Representations (ICLR). 2026.

**证据 URL**：
- 官方 GitHub 仓库（含 BibTeX 与任务说明）：https://github.com/digailab/PCB-Bench
- OpenReview 论坛页（ICLR 2026）：https://openreview.net/forum?id=Q5QLu7XTWx

**置信度：高**（官方仓库 README/BibTeX 为一手来源；OpenReview 页面有反爬验证，接收信息由官方 BibTeX 与检索结果双重佐证）。

---

## 3. 2024 年同名 PCB-GPT（网表/JSON 生成方向）

**结论：未能核实存在。**

- 检索范围：arXiv API 全字段短语检索 "PCB-GPT"、site:arxiv.org 定向搜索、通用中英文 Web 搜索、GitHub 侧检索。**均未发现 2024 年末的 arXiv 预印本 "PCB-GPT"（PCB 网表/JSON 生成方向）**。
- 现存可查的近似命名工作仅有三项，均非评审所述对象：
  1. **pcbGPT**（论文已引）：arXiv:2606.01188，"pcbGPT: Automatic PCB Schematic Synthesis from Natural Language **Requirements**"，作者 Tobias King, Steven Kehrberg, Michael Beigl, Tobias Röddiger，2026-05-31 提交 —— 原理图合成方向。注意其准确题名以 "Natural Language Requirements" 结尾。
  2. **PCB-GPT**（UniPCB 论文内提出的模型，非独立论文）：arXiv:2601.19222（2026-01），基于 Qwen2.5-VL-7B 的 PCB 质量检测/缺陷定位多模态模型。
  3. 台湾电路板协会（TPCA）「PCB GPT 产业知识平台」（2026-05）：行业知识工具，非学术论文。
- 处理建议：在评审方提供确切出处（arXiv 编号/链接）之前，**不应在论文中新增该引用**；若论文正文已提及此工作，建议删除或改为脚注说明「存在命名相近的独立工作，待出处确认」。

**证据 URL**：
- arXiv API 检索（"PCB-GPT" 全字段，仅命中 UniPCB）：http://export.arxiv.org/api/query?search_query=all:%22PCB-GPT%22&max_results=20
- 同名模型出处：https://arxiv.org/abs/2601.19222
- 论文已引的 pcbGPT：https://arxiv.org/abs/2606.01188

**置信度：中高**（否定性结论；检索已覆盖 arXiv 官方 API、arXiv 站内、中英文 Web 与 GitHub，但理论上无法穷尽所有拼写变体与非 arXiv 渠道）。

---

## 4. 泰山派主控型号

**结论：论文表述正确（初代泰山派为 RK3566；泰山派 3M 存在且主控为 RK3576）。**

- 立创开发板官方 wiki 显示泰山派系列共三款：**泰山派 1M-RK3566、泰山派 1F-RK3566、泰山派 3M-RK3576**。「泰山派 3M」确实存在，主控为 **RK3576**（出厂预装 Android 14，文档路径 tspi-3-rk3576）。
- 初代「泰山派」开发板（2024-01 上架）主控为 **RK3566**（立创商城官方新闻）。因此：若论文写「泰山派（RK3576）」则错；写「**泰山派 3M（RK3576）**」则正确。按任务描述，论文原文为「立创·泰山派3M（RK3576）开发板」，**无需修改**，仅需注意不要与初代泰山派（RK3566）混称。

**证据 URL**：
- 立创开发板官方 wiki（泰山派 3M-RK3576，含全系列型号）：https://wiki.lckfb.com/zh-hans/tspi-3-rk3576/
- 立创商城官方新闻（初代泰山派主控 RK3566）：https://www.szlcsc.com/news/15076.html

**置信度：高**（官方 wiki 与立创商城官方新闻均为一手来源）。

---

## 5. GLM-4 系列技术报告

**结论：评审建议成立，arXiv:2406.12793 存在且即 GLM-4 技术报告；引用时须用实际题名。**

- arXiv:2406.12793 存在，即 ChatGLM/GLM-4 官方技术报告（GLM Team，智谱 AI / 清华）。v1 提交 2024-06-18，v2 更新 2024-07-30。报告以 GLM-4 系列（GLM-4、GLM-4-Air、GLM-4-9B）及 GLM-4 All Tools 为主。
- 注意：正式题名**不是** "GLM-4 Technical Report"，而是 "ChatGLM: A Family of Large Language Models from GLM-130B to GLM-4 All Tools"，署名为 "GLM Team"（Zeng A 等 58 人）。引用时请照实际题名与署名。

**建议题录**：GLM Team, Zeng A, Xu B, et al. ChatGLM: A Family of Large Language Models from GLM-130B to GLM-4 All Tools[EB/OL]. arXiv:2406.12793, 2024.

**证据 URL**：
- arXiv 官方摘要页：https://arxiv.org/abs/2406.12793
- arXiv API 元数据（题名/作者/日期）：http://export.arxiv.org/api/query?id_list=2406.12793

**置信度：高**（arXiv 官方页面与 API 一手来源）。

---

## 汇总表

| # | 条目 | 结论 | 置信度 |
|---|------|------|--------|
| 1 | ChatEDA 作者 | 作者序正确（He Z 无误，非 Xie Z）；题名应为 "for EDA"，补页码 43(10): 3184-3197 | 高 |
| 2 | PCB-Bench | 题录正确（ICLR 2026，布局布线基准）；需更正正文中「PCB 知识问答类」的归类 | 高 |
| 3 | 2024 PCB-GPT | 未能核实存在；建议评审方提供出处，暂不新增引用 | 中高（否定性） |
| 4 | 泰山派主控 | 论文「泰山派 3M（RK3576）」正确；初代泰山派为 RK3566，勿混称 | 高 |
| 5 | GLM-4 技术报告 | arXiv:2406.12793 存在；实际题名为 "ChatGLM: ... GLM-4 All Tools"（GLM Team） | 高 |
