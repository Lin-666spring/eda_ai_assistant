// ═══════════════════════════════════════════
//  Stream Callbacks —— P1-6 阶段C 自 app.js 拆出（原 2788-2906 行）
//  eel 回调：onPCBChanged / 工具卡 / 流式 token 与收尾
//  13 个模块按原文件顺序在 index.html 加载；顺序不可调换：
//  各文件按序拼接（去本头注释）与原 app.js 字节级一致。
// ═══════════════════════════════════════════

// Called by Python file watcher
eel.expose(onPCBChanged, 'on_pcb_changed');
function onPCBChanged(filepath) {
  appendSystem(`[PCB]  检测到 PCB 文件变化: ${filepath}`);
  // 文件监听开启时 PCB 到位 → 刷新工具可用性（与 onStreamDone 同口径）
  refreshToolCatalog();
}

// ── Streaming callbacks (called by Python) ──

// 工具卡片标签 — 一律取 get_tools_catalog()（= ToolRegistry）下发的 label。
// 过去这里手抄过一份 name→中文 映射，9/14 个键和 ToolRegistry 对不上
// （validate_packages/check_rules/analyze_pcb…，rag_query 写成
// query_knowledge_base），Agent 模式的工具卡片一直显示英文原始名。
// 目录是启动时必载的（loadToolCatalog），只在目录加载失败的极端情况下退回原始名。
function toolCallLabel(toolName) {
  const t = getTool(toolName);
  return (t && t.label) || toolName;
}

// ═══════════ 工具流（对话内）═══════════
//
// 2026-12-15 重构。原先每次工具调用生成一张独立的 `.tool-call-card` 散插在对话流里：
//   · 一次回答调 5 个工具就是 5 块，把 AI 的结论挤出屏幕；
//   · 所有工具共用一个扳手图标，TOOL_ICONS 里那套语义图标白写了；
//   · 完成态用字符 '✓' 配 `var(--success)` —— 该 token 在样式表里根本不存在，
//     颜色一直是失效的（继承父级灰）；
//   · 「执行中…」+ spinner + 计时器三件套表达同一件事，冗余。
//
// 现在按主流 Agent 工具（Claude Code / Cursor / Manus）的做法：一次任务的所有工具
// 调用收拢成一条「步骤流」—— 每步一行（状态图标 + 工具名 + 耗时），整组跑完后折叠成
// 一行摘要「已完成 N 个工具 · X.Xs」，点击展开。信息一项没少（工具名 / 状态 / 耗时
// 全在），只是不再霸占对话流。
//
// 每行只留一个图标：状态。工具名本身已经说清是什么工具，再挂一个语义图标只会让
// 一行里挤两个图标（TOOL_ICONS 仍然服务于工具箱的能力卡片）。
//
// 对外契约不变：chat.js 仍按原名调用 _discardToolCards / _finishToolCard。

let _activeToolCards = [];   // 现在存的是 step（li），变量名保持兼容
let _activeToolFlow = null;

function _fmtDur(ms) {
  const s = ms / 1000;
  return s < 10 ? s.toFixed(1) + 's' : Math.round(s) + 's';
}

function _ensureToolFlow() {
  if (_activeToolFlow && _activeToolFlow.isConnected) return _activeToolFlow;
  const flow = document.createElement('div');
  flow.className = 'tool-flow';
  flow.dataset.state = 'running';
  flow.innerHTML = `
    <button type="button" class="tool-flow-head" aria-expanded="true" onclick="_toggleToolFlow(this)">
      <span class="tool-flow-chevron">${ICONS['chevron-right']}</span>
      <span class="tool-flow-summary">正在运行工具…</span>
      <span class="tool-flow-total"></span>
    </button>
    <ol class="tool-flow-steps"></ol>`;
  _activeStreamBubble.element.parentNode.insertBefore(flow, _activeStreamBubble.element);
  _activeToolFlow = flow;
  return flow;
}

function _setToolFlowExpanded(flow, open) {
  flow.classList.toggle('is-collapsed', !open);
  const head = flow.querySelector('.tool-flow-head');
  if (head) head.setAttribute('aria-expanded', open ? 'true' : 'false');
}

function _toggleToolFlow(head) {
  const flow = head.closest('.tool-flow');
  if (flow) _setToolFlowExpanded(flow, flow.classList.contains('is-collapsed'));
}

eel.expose(onToolCall, 'on_tool_call');
function onToolCall(toolName) {
  // P1-26（验收 2026-10-24）：本轮回答确实动用了工具 → 完成时才允许进报告栈
  _streamHadToolCall = true;
  if (!_activeStreamBubble) return;
  const label = toolCallLabel(toolName);
  const flow = _ensureToolFlow();

  // 上一步收尾：串行执行，所以「新的工具开始」即「上一个结束」
  const prev = _activeToolCards[_activeToolCards.length - 1];
  if (prev) _finishToolCard(prev);

  const step = document.createElement('li');
  step.className = 'tool-flow-step';
  step.dataset.state = 'running';
  step.dataset.tool = toolName;
  step.innerHTML = `
    <span class="tool-flow-state"><span class="tool-flow-spinner"></span></span>
    <span class="tool-flow-name">${escapeHtml(label)}</span>
    <span class="tool-flow-time">0.0s</span>`;
  flow.querySelector('.tool-flow-steps').appendChild(step);
  _activeToolCards.push(step);

  // 卡片自带计时器：让「慢工具」看起来是在跑，而不是卡住。
  // 500ms 刷新足够 —— 原先 100ms 只是往同一个文本节点重复写同一个值。
  const t0 = Date.now();
  const timeEl = step.querySelector('.tool-flow-time');
  step._elapsed = () => Date.now() - t0;
  step._stopTimer = () => {
    if (step._timerId) { clearInterval(step._timerId); step._timerId = null; }
    step._finalMs = Date.now() - t0;
    if (timeEl) timeEl.textContent = _fmtDur(step._finalMs);
  };
  step._timerId = setInterval(() => {
    if (timeEl) timeEl.textContent = _fmtDur(Date.now() - t0);
  }, 500);

  const sum = flow.querySelector('.tool-flow-summary');
  if (sum) sum.textContent = `正在运行 ${_activeToolCards.length} 个工具`;

  // 气泡里的思考文案跟着工具走
  if (_activeStreamBubble.think) _activeStreamBubble.think(`正在调用「${label}」`);
  scrollChat();
}

/** 单步收尾：spinner → 对勾，计时器定稿。幂等。 */
function _finishToolCard(c) {
  if (!c || c.dataset.state !== 'running') return;
  c.dataset.state = 'done';
  if (c._stopTimer) c._stopTimer();
  const st = c.querySelector('.tool-flow-state');
  if (st) st.innerHTML = ICONS['check'];
}

/** 整组收尾：全部定稿 + 写摘要 + 折叠。
 *  state: 'done'（正常跑完）| 'stopped'（用户点停止）| 'error'（中断）。 */
function _settleToolFlow(state) {
  _activeToolCards.forEach(c => _finishToolCard(c));
  const flow = _activeToolFlow;
  const n = _activeToolCards.length;
  _activeToolCards = [];
  _activeToolFlow = null;
  if (!flow || !n) return;

  const total = Array.from(flow.querySelectorAll('.tool-flow-step'))
    .reduce((s, el) => s + (el._finalMs || 0), 0);
  flow.dataset.state = state;
  const sum = flow.querySelector('.tool-flow-summary');
  const tot = flow.querySelector('.tool-flow-total');
  if (sum) {
    sum.textContent = state === 'done' ? `已完成 ${n} 个工具`
      : state === 'stopped' ? `已停止 · 完成 ${n - 1}/${n} 个工具`
      : `执行中断 · 完成 ${n - 1}/${n} 个工具`;
  }
  if (tot && total) tot.textContent = _fmtDur(total);
  // 跑完默认折叠：摘要已经说清「跑了几个、花多久」，明细按需展开。
  // 保留全部信息，只是不再占据对话流。
  _setToolFlowExpanded(flow, false);
}

/** 错误收尾：正在跑的那步标失败，整组保留 —— 直接抹掉的话用户无从判断卡在哪。 */
function _failToolFlow() {
  _activeToolCards.forEach(c => {
    if (c.dataset.state !== 'running') return;
    c.dataset.state = 'error';
    if (c._stopTimer) c._stopTimer();
    const st = c.querySelector('.tool-flow-state');
    if (st) st.innerHTML = ICONS['x'];
  });
  _settleToolFlow('error');
}

/** P1-22(c)（验收 2026-10-24）：丢弃工具流必须先 clearInterval —— 只 remove
 *  节点的话，步骤自带的计时器仍在往已脱离 DOM 的元素写文本，
 *  长会话下定时器与节点双双泄漏（clearChatMessages / 新一轮流 / 错误收尾
 *  共用本入口；需要保留可见的收尾走 _settleToolFlow）。 */
function _discardToolCards() {
  _activeToolCards.forEach(c => { if (c._stopTimer) c._stopTimer(); });
  _activeToolCards = [];
  if (_activeToolFlow) { _activeToolFlow.remove(); _activeToolFlow = null; }
}

eel.expose(onStreamToken, 'on_stream_token');
function onStreamToken(token) {
  if (_activeStreamBubble) {
    _streamTokenCount++;
    _activeStreamBubble.updateToken(token);
  }
}

eel.expose(onStreamDone, 'on_stream_done');
function onStreamDone(fullText) {
  // 工具流整组收尾：定稿 + 写摘要 + 折叠
  _settleToolFlow('done');
  if (_activeStreamBubble) {
    _activeStreamBubble.finalize(fullText);
    // P1-22(a)（验收 2026-10-24）：落库绑定「发起流时」的会话 —— 回调到达时
    // activeConvId 可能已被切走，用完成时的活动会话会把回复写错地方。
    const convId = _activeStreamConvId || activeConvId;
    const conv = findConversation(convId);
    if (conv) {
      const text = _activeStreamBubble.getText();
      conv.messages.push({ role: 'ai', content: text });
      _persistMessage(convId, 'ai', text);
    }
    // P1-26（验收 2026-10-24）：仅当本轮流式回答确实调用过工具（产出了
    // 报告/工具成果）才入报告栈并切右面板 —— 纯闲聊不再抢走用户正在看的
    // BOM 表（是否强切由 showReport 按用户当前视面决定）。
    if (_streamHadToolCall) showReport(fullText);
    _activeStreamBubble = null;
    _streamTokenCount = 0;
  }
  disableInput(false);
  setStatus('就绪');
  renderConversations();
  // Agent 循环里可能调用了导入类工具（BOM/PCB 到位）→ 后台刷新可用性
  refreshToolCatalog();
}

eel.expose(onStreamError, 'on_stream_error');
function onStreamError(errorMsg) {
  // P1-22(c)：中断时把在途那步标失败并保留整组（原先直接丢弃，用户看不到卡在哪）
  _failToolFlow();
  if (_activeStreamBubble) {
    _activeStreamBubble.finalize(' 流式输出中断: ' + errorMsg);
    // P1-22(a)（验收 2026-10-24）：错误收尾同 onStreamDone 口径 —— 按
    // 发起会话落库，否则切走会话后中断回复会写错地方或整条丢失。
    const convId = _activeStreamConvId || activeConvId;
    const conv = findConversation(convId);
    if (conv) {
      const text = _activeStreamBubble.getText();
      conv.messages.push({ role: 'ai', content: text });
      _persistMessage(convId, 'ai', text);
    }
    _activeStreamBubble = null;
    _streamTokenCount = 0;
  }
  disableInput(false);
  setStatus('错误');
  renderConversations();
}

