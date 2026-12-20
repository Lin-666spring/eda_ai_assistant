// ═══════════════════════════════════════════
//  Conversation Management —— P1-6 阶段C 自 app.js 拆出（原 818-963 行）
//  会话的建立/切换/删除/渲染
//  13 个模块按原文件顺序在 index.html 加载；顺序不可调换：
//  各文件按序拼接（去本头注释）与原 app.js 字节级一致。
// ═══════════════════════════════════════════

// ═══════════ Conversation Management ═══════════

function newConversation() {
  if (!currentAssistantInstance) {
    // No assistant yet — prompt user to create one
    showNewAssistantDialog();
    return;
  }
  // P1-22(a)（验收 2026-10-24）：建新对话即离开当前流的显示现场，在途流
  // 必须先作废（后端代次 +1，其后的 token/done/error 不再下发），半截回复
  // 由 clearChatMessages → _abortActiveStream 按发起会话定格落库 —— 否则
  // 旧流完成回调会把回复落进刚建的新会话。
  if (_activeStreamBubble) {
    try { eel.cancel_stream()(); } catch (e) {}
  }
  if (!conversations[currentAssistantInstance]) conversations[currentAssistantInstance] = [];
  const convs = conversations[currentAssistantInstance];
  convCounter++;
  const conv = {
    id: `conv_${Date.now()}_${convCounter}`,
    title: '新对话',
    workspaceId: currentWorkspaceId || DEFAULT_WORKSPACE_ID,
    messages: [],
    _loaded: true,
  };
  convs.unshift(conv);
  activeConvId = conv.id;
  _persistConversation(conv);
  _persistState();
  renderConversations();
  clearChatMessages();
  closeSubPage();
  showEmptyState(true);
  document.getElementById('chatInput').focus();
  // 新对话 = 后端历史也清零：此前只在切助手/重配置时清，「新对话」名不副实
  // —— LLM 还带着上一对话的 20 轮上下文（2026-10-10 前端批）。
  try { eel.clear_chat()(); } catch (e) {}
}

async function switchConversation(convId) {
  // P1-22(a)（验收 2026-10-24）：流式进行中切换会话必须先作废在途流 ——
  // 不作废时旧流完成回调把回复落进刚切走的活动会话（落错会话），或因
  // 气泡已被 clearChatMessages 置空而整条丢失。半截回复按发起会话定格
  // 落库（与停止生成同口径，clearChatMessages → _abortActiveStream 执行），
  // cancel_stream 使后端代次 +1，旧流其后的 token/done/error 不再下发。
  if (_activeStreamBubble) {
    try { eel.cancel_stream()(); } catch (e) {}
  }
  activeConvId = convId;
  _persistState();
  renderConversations();
  clearChatMessages();
  showEmptyState(false);
  closeSubPage();

  // 历史会话的消息是按需加载的（load_all 不带 messages）
  const conv = findConversation(convId);
  if (conv && !conv._loaded) {
    try {
      const resp = await eel.db_load_messages(convId)();
      if (resp && resp.ok) {
        conv.messages = (resp.messages || []).map(m => ({
          role: m.role,
          content: m.content,
          image: m.image || undefined,
          // 后端 B2（2026-12-20）：messages 表补了 created_at（毫秒 UTC）。
          // 旧库历史消息回填为 0 → appendBubble 不显示时间，而不是伪造「现在」。
          createdAt: m.created_at || 0,
        }));
      }
    } catch (e) {}
    conv._loaded = true;
  }
  if (activeConvId !== convId) return;   // 加载期间用户又切走了

  // 后端历史对齐到切过去的会话：清掉旧上下文并用该会话消息重建
  // （此前从不调用，跨「前端会话」串台 —— B 会话续着 A 会话的上下文答）。
  try {
    const msgs = (conv && conv.messages) || [];
    eel.clear_chat(msgs.map(m => ({ role: m.role, content: m.content })))();
  } catch (e) {}

  const msgs = (conv && conv.messages) || [];
  if (msgs.length > 0) {
    msgs.forEach(m => {
      if (m.image) appendBubbleWithImage(m.role, m.content, m.image, m.createdAt);
      else appendBubble(m.role, m.content, m.createdAt);
    });
  } else {
    showEmptyState(true);
  }
  document.getElementById('chatInput').focus();
}

function deleteConversation(convId, event) {
  event.stopPropagation();
  const conv = findConversation(convId);
  const title = conv ? conv.title : '此对话';
  showConfirmDialog({
    title: '删除对话',
    message: `确定要删除「${title}」吗？\n删除后无法恢复。`,
    okText: '删除',
    onOk: () => {
      _persistDeleteConversation(convId);
      const convs = conversations[currentAssistantInstance] || [];
      const idx = convs.findIndex(c => c.id === convId);
      if (idx < 0) return;
      convs.splice(idx, 1);

      if (activeConvId === convId) {
        const remaining = getWorkspaceConversations();
        if (remaining.length > 0) {
          switchConversation(remaining[0].id);
        } else {
          activeConvId = null;
          clearChatMessages();
          closeSubPage();
          showEmptyState(true);
        }
      }
      _persistState();
      renderConversations();
    },
  });
}

function findConversation(convId) {
  for (const aid of Object.keys(conversations)) {
    const found = conversations[aid].find(c => c.id === convId);
    if (found) return found;
  }
  return null;
}

function getActiveConversation() {
  if (!activeConvId) {
    newConversation();
  }
  return findConversation(activeConvId);
}

// ── 时间：会话分段与相对时间 ──
//
// 取数优先级（后端 B1 已于 2026-12-20 补上时间戳）：
//   1. c.updatedAt —— 本次运行内 _persistMessage 写的内存值，最新鲜；
//   2. c.updated_at / c.updatedAt —— 后端 conversations.updated_at，
//      loadPersistedState 归一化时已映射成 updatedAt；
//   3. 从 id 解析创建时间 —— 新建会话的 id 形如 conv_<毫秒>_<n>，
//      兜住「后端有会话但时间戳为 0」的旧库迁移数据；
//   4. 都没有 → 0，归入「更早」，行内不显示时间。

function _convTime(c) {
  if (c.updatedAt) return c.updatedAt;
  if (c.updated_at) return c.updated_at;
  const m = /^conv_(\d{10,})_/.exec(c.id || '');
  return m ? Number(m[1]) : 0;
}

function _convBucket(ts) {
  if (!ts) return '更早';
  const now = new Date();
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const day = 86400000;
  if (ts >= today) return '今天';
  if (ts >= today - day) return '昨天';
  if (ts >= today - 7 * day) return '本周';
  return '更早';
}

function _fmtRelTime(ts) {
  if (!ts) return '';
  const d = new Date(ts);
  const now = new Date();
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const day = 86400000;
  // 今天与昨天都显示具体时刻 —— 分段标题已经说了「昨天」，行里再写一遍是重复
  if (ts >= today - day) {
    return String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0');
  }
  if (ts >= today - 7 * day) return Math.floor((today - ts) / day) + 1 + ' 天前';
  return (d.getMonth() + 1) + '/' + d.getDate();
}

// ── 会话搜索 ──
let _convQuery = '';

function setConvQuery(q) {
  _convQuery = q || '';
  renderConversations();
}

function toggleConvSearch() {
  const box = document.getElementById('convSearchBox');
  const input = document.getElementById('convSearchInput');
  if (!box) return;
  if (box.hasAttribute('hidden')) {
    box.removeAttribute('hidden');
    if (input) input.focus();
  } else {
    box.setAttribute('hidden', '');
    if (input) input.value = '';
    setConvQuery('');
  }
}

function _renderConvItem(c) {
  // 未加载过消息的历史会话用后端给的条数，别一律显示 0
  const n = (c.messages || []).length || c.messageCount || 0;
  const ts = _convTime(c);
  // 状态点：正在流式生成的会话用强调色脉冲，其余为空心点
  const running = c.id === activeConvId && !!_activeStreamBubble;
  return `
    <div class="session-item ${c.id === activeConvId ? 'active' : ''} ${running ? 'is-running' : ''}"
         onclick="switchConversation('${c.id}')" title="${escapeAttr(c.title)}（${n} 条消息）">
      <i class="session-item-dot"></i>
      <span class="session-item-name">${escapeHtml(c.title)}</span>
      <span class="session-item-time">${_fmtRelTime(ts)}</span>
      <button class="session-item-del" onclick="deleteConversation('${c.id}', event)" title="删除会话">
        <svg width="10" height="10" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5"><line x1="3" y1="3" x2="13" y2="13"/><line x1="13" y1="3" x2="3" y2="13"/></svg>
      </button>
    </div>`;
}

function renderConversations() {
  updateSessionBar();
  const container = document.getElementById('conversationList');
  const countEl = document.getElementById('conversationCount');
  if (!container) return;
  if (!currentAssistantInstance) {
    if (countEl) countEl.textContent = '';
    // 空态必须带行动点：原来只有一行灰字「请先新建助手」，而真正的入口是侧栏
    // 底部那个「未创建助手」下拉 —— 它长得不像「新建」，用户找不到下一步。
    // 按钮用 .sb-nav-item（列表项样式），不用实心强调色：侧栏是导航区，
    // 主行动点在对话区。
    container.innerHTML = `
      <div class="session-empty">
        <div class="session-empty-title">还没有助手实例</div>
        <div class="session-empty-hint">助手决定这段对话能用哪些能力</div>
        <button class="sb-nav-item session-empty-action" onclick="showNewAssistantDialog()">
          <svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><line x1="8" y1="3" x2="8" y2="13"/><line x1="3" y1="8" x2="13" y2="8"/></svg>
          <span>新建助手</span>
        </button>
      </div>`;
    return;
  }
  // 左侧栏只显示「当前工作区」下的对话 —— 工作区隔离的核心
  const all = getWorkspaceConversations();
  const q = _convQuery.trim().toLowerCase();
  const convs = q ? all.filter(c => (c.title || '').toLowerCase().includes(q)) : all;
  if (countEl) countEl.textContent = all.length ? String(all.length) : '';
  if (convs.length === 0) {
    container.innerHTML = q
      ? '<div class="session-empty">没有匹配的会话</div>'
      : '<div class="session-empty">暂无历史会话<br>点击上方「新建对话」开始</div>';
    return;
  }

  // 按时间倒序，再按 今天 / 昨天 / 本周 / 更早 分段（ZCode 的「最近更新」视图）
  const sorted = convs.slice().sort((a, b) => _convTime(b) - _convTime(a));
  let html = '';
  ['今天', '昨天', '本周', '更早'].forEach(bucket => {
    const items = sorted.filter(c => _convBucket(_convTime(c)) === bucket);
    if (!items.length) return;
    html += `<div class="sb-conv-group"><span>${bucket}</span></div>`;
    html += items.map(_renderConvItem).join('');
  });
  container.innerHTML = html;
}

