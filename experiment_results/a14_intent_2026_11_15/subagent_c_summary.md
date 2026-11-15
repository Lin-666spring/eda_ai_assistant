# a14 C 路真实构建核验汇报（子代理汇报，2026-11-15）

执行命令（项目 venv，工作目录项目根，未用 build.bat，未 pip install）：

```
.venv/Scripts/python.exe -m PyInstaller --noconfirm --clean eda_ai_assistant.spec
```

## 1. 构建结果：成功

- 退出码 0（`EXIT_CODE=0` 已落日志尾部），`Build complete!`。
- 构建耗时：墙钟 **268 秒（4 分 28 秒）**（进程启动→日志 mtime）；PyInstaller 内部计时 263.3 s。
- 日志：`experiment_results/a14_intent_2026_11_15/logs/build_c.log`（108 行，stdout+stderr 全量）。
- exe 主程序：`dist/EDA_AI_Assistant/EDA_AI_Assistant.exe` = **83,410,658 字节（79.5 MB）**；dist 总计 **831 MB**。
- ERROR：0 条。WARNING：6 条 + 3 条 DeprecationWarning（归并见 §4）。

## 2. dist 树核验（构建前 spec 预期 vs 实际）

### 2.1 intent_svc 三件（a14 新增 datas）：PASS，字节级一致

| 文件 | dist 实际路径 | dist 字节 | 源字节 | 一致 |
|---|---|---|---|---|
| model.joblib | `dist/EDA_AI_Assistant/_internal/data/models/intent_svc/model.joblib` | 492,787 | 492,787 | 是 |
| vectorizer.joblib | `.../intent_svc/vectorizer.joblib` | 127,255 | 127,255 | 是 |
| meta.json | `.../intent_svc/meta.json` | 10,483 | 10,483 | 是 |

### 2.2 对照组 intent_bert 三件（a13 既有）：PASS，--clean 未影响

`dist/EDA_AI_Assistant/_internal/data/models/intent_bert/`：model.onnx 77,036,354、vocab.txt 109,540、intent_config.json 891 —— 与源 `data/models/intent_bert/` 字节一致。

### 2.3 sklearn 收集：PASS（版本口径闭合 = 1.9.1）

- `_internal/sklearn/` 目录在场（13 MB）：C 扩展 pyd 在场 —— `_cyutility`、`_isotonic`、`_loss`、`svm/_libsvm`、`svm/_liblinear`、`svm/_libsvm_sparse`、`feature_extraction/_hashing_fast`（pickle 反序列化所需二进制支撑齐备）；另有 cluster/datasets/decomposition/ensemble/externals/feature_extraction/linear_model/manifold/metrics/neighbors/preprocessing/svm/tree/utils 子目录。
- 纯 Python 模块（262 个，含 `sklearn`、`sklearn.feature_extraction.text`、`sklearn.svm._classes`）按 PyInstaller 6.x 默认形态进 **PYZ 归档**（dist exe 内嵌 `PYZ.pyz` 条目，CArchive 共 12 条目；PYZ 合计 10,587 条目）——因此 `_internal/sklearn/__init__.py` 不存在，任务原定的 grep 路径取不到版本，改用归档提取：从 PYZ 内 `sklearn` 包编译 code object 常量中提取到版本串 **`1.9.1`**，与 `data/models/intent_svc/meta.json` versions.sklearn=**1.9.1** 一致（joblib pickle 跨版本兼容口径成立：构建输入 venv sklearn 即 1.9.1）。

### 2.4 joblib 收集：PASS（形态说明）

- `_internal/joblib/` 目录**不存在**——joblib 为纯 Python 包，43 个模块全部进 PYZ（含 `joblib`、`joblib.numpy_pickle`、`joblib.parallel`）。这是 onedir + noarchive=False 的预期形态，功能上等价于在场；若后续需「目录可见」式核验可改 PYZ 排除策略（无必要）。

### 2.5 反例核验（_internal 无 torch）：**不通过 —— 本次 dist 含 torch**

- `dist/EDA_AI_Assistant/_internal/torch/` 存在，**371 MB**；另有 `torch-2.14.1.dist-info/`。dist 总体积 831 MB 中 torch 占近半。
- 带入链（证据：build/eda_ai_assistant/xref-eda_ai_assistant.html 中 `torch` 条目 imported-by 列表 + venv 源码 + 日志 hook 时间线）：
  - 主带入源：`scipy._external.array_api_compat.torch._aliases` —— venv 源码行 9 顶层 `import torch`，由 hooks-contrib `hook-scipy` 的子模块收集拉入。时间线吻合：hook-scipy 34.3 s → hook-torch 38.7 s（而 hook-sklearn 148.1 s，晚于 torch 入图约 110 s）。
  - 次级静态可达路径（均已入图，torch 已在故归并）：`sklearn.externals.array_api_compat.common._helpers`（venv 源码行 40，函数级 `import torch`，由 a14 新增 hiddenimport `sklearn` 引入）、`onnxruntime.transformers.machine_info`（行 165，函数级，onnxruntime 是 a13 hiddenimport）、`huggingface_hub.hub_mixin`/`huggingface_hub.serialization._torch`、`safetensors.torch`、functorch（torch 自带子包）。
  - 结论：torch 入图**不是 a14 新增 sklearn/joblib 声明首先引入**（scipy hook 早 110 s 入图），scipy 为 chromadb/pandas 传递依赖、a13 构建时同样在场。但 a13 的 exe 是否已含 torch 无法直接对比——本次 `--clean --noconfirm` 覆盖了 dist，且 a13 实验目录（experiment_results/a13_intent_2026_11_14/）无 dist 树核验记录。「torch 不进 exe」红线在本次 dist 树上**不成立**，处置（如 excludes=['torch', 'functorch', ...] 或 hooksconfig 屏蔽 scipy/sklearn vendored array_api_compat 的 torch 子分支收集）留主代理定夺——本代理按授权未改任何源文件/spec。

## 3. 构建日志关键行摘录

- `263271 INFO: Build complete! The results are available in: ...\dist`
- `38677 INFO: Processing standard module hook 'hook-torch.py'`（torch 入图的 hook 触发点）
- `49703 INFO: hook-torch: this torch build does not depend on MKL...`
- `148121 INFO: Processing standard module hook 'hook-sklearn.externals.array_api_compat.torch.py'`
- `263185 INFO: Building COLLECT COLLECT-00.toc completed successfully.`

## 4. WARNING 归并（6 条，均不阻断）

- PyInstaller 常规 missing-module 噪音 4 条：`pycparser.lextab`、`pycparser.yacctab`、`importlib_resources.trees`、`scipy.special._cdflib` hidden import not found —— 常规可忽略。
- torch 相关 2 条：`torch.utils.tensorboard` 子模块收集失败（venv 无 tensorboard，预期）；`/usr/lib64/libgomp.so.1` ctypes basename 告警（torch._inductor codecache 里的 Linux 路径，Windows 构建无影响）。
- 另有 3 条 DeprecationWarning（`torch.distributed._sharding_spec` 等，来自 PyInstaller hook 探测性 import，非构建错误）。

## 5. 结论

a14-B 落地的 spec 增项在真实构建下**全部成立**：intent_svc 三产物按路径落位且字节一致、sklearn 1.9.1（与 meta.json 口径一致）+ joblib 运行时已随 exe 分发（纯模块经 PYZ、C 扩展经 _internal），intent_bert 对照组不受 --clean 影响。唯一红线异常：`_internal/torch`（371 MB）在场，主带入源为 hook-scipy 收集的 scipy vendored `array_api_compat.torch._aliases`（顶层 import torch），a14 新增 hiddenimport `sklearn` 亦提供次级可达路径；因 dist 被覆盖且 a13 无同口径核验记录，是否 a13 已然引入无法裁定，需主代理决策收口方式。

## 6. 产物与证据路径

- 构建日志：`C:\Users\ASUS\Desktop\eda_ai_assistant\experiment_results\a14_intent_2026_11_15\logs\build_c.log`
- 本汇报：`C:\Users\ASUS\Desktop\eda_ai_assistant\experiment_results\a14_intent_2026_11_15\subagent_c_summary.md`
- exe：`C:\Users\ASUS\Desktop\eda_ai_assistant\dist\EDA_AI_Assistant\EDA_AI_Assistant.exe`（83,410,658 字节）
- xref 引用链证据：`C:\Users\ASUS\Desktop\eda_ai_assistant\build\eda_ai_assistant\xref-eda_ai_assistant.html`（`<a name="torch">` 条目，202954 行附近 imported-by 段）
- 本代理未运行 exe（按指令留主代理动态冒烟）、未做任何 git 操作、未改动源/spec/requirements（仅新增上述两个文件）。
