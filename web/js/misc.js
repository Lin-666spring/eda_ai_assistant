// ═══════════════════════════════════════════
//  Misc —— P1-6 阶段C 自 app.js 拆出（原 3243-3320 行）
//  Toast / 主动设计建议 / 键盘快捷键 / 快捷键提示
//  13 个模块按原文件顺序在 index.html 加载；顺序不可调换：
//  各文件按序拼接（去本头注释）与原 app.js 字节级一致。
// ═══════════════════════════════════════════

// ═══════════ Toast Notifications ═══════════

function showToast(msg, type) {
  type = type || 'info';
  var t = document.createElement('div');
  t.className = 'toast toast-' + type;
  t.textContent = msg;
  // 样式全部交给 style.css 的 .toast / .toast-{success,error}。
  // 此前这里内联写死了 #2ecc71 / #e74c3c，与设计系统的语义色脱节，
  // 且深色主题下亮度对不上（2026-12-15 收敛）。
  document.body.appendChild(t);
  setTimeout(function() { t.style.opacity = '0'; t.style.transition = 'opacity .3s'; }, 2500);
  setTimeout(function() { if (t.parentNode) t.parentNode.removeChild(t); }, 3000);
}

// ═══════════ Design Suggestions (proactive) ═══════════

async function showDesignSuggestions() {
  try {
    var raw = await eel.get_design_suggestions()();
    if (!raw) return;
    // Show in right panel report tab
    var stack = document.getElementById('reportStack');
    if (stack) {
      var div = document.createElement('div');
      div.className = 'design-suggestion-card';
      // raw 来自导入的 BOM 内容，必须走 renderMarkdown（剥 HTML + 中和
      // javascript: 链接）；此前是全项目唯一裸用 marked.parse 的路径。
      div.innerHTML = '<div class="design-suggestion-title">AI 设计意图识别</div>' +
        '<div class="design-suggestion-body">' + renderMarkdown(raw) + '</div>';
      stack.insertBefore(div, stack.firstChild);
    }
    // Also toast
    var firstLine = raw.split('\n')[1] || '';
    if (firstLine) showToast('AI: ' + firstLine.replace(/^#+\s*/, '').replace(/\[.*?\]/, '').trim(), 'info');
  } catch(e) { /* silent */ }
}

// ═══════════ Keyboard Shortcuts ═══════════

document.addEventListener('keydown', function(e) {
  // Ctrl+Enter: send message
  if (e.ctrlKey && e.key === 'Enter') {
    e.preventDefault();
    sendChat();
    return;
  }
  // Escape: close settings/modal
  if (e.key === 'Escape') {
    var overlay = document.getElementById('settingsOverlay');
    if (overlay && overlay.classList.contains('show')) {
      closeSettings();
      return;
    }
  }
  // Ctrl+B: import BOM
  if (e.ctrlKey && e.key === 'b') {
    e.preventDefault();
    document.getElementById('bomFileInput').click();
    return;
  }
  // Ctrl+R: run multi-agent review
  if (e.ctrlKey && e.key === 'r') {
    e.preventDefault();
    runMultiAgentReview();
    return;
  }
});

// ═══════════ Keyboard shortcut hint ═══════════

(function addShortcutHints() {
  var input = document.getElementById('chatInput');
  if (input) {
    input.title = 'Enter 发送 | Shift+Enter 换行 | Ctrl+Enter 快速发送 | Ctrl+B 导入BOM | Ctrl+R 多智能体审查';
  }
})();

// ═══════════ 右侧面板拖拽调宽 ═══════════
//
// BOM 表格 5 列在默认 392px 里型号列仍会被截断（STM32F103C8…）。给面板左缘加一条
// 拖拽手柄，宽度写进 --panel-w（#rightPanel 就是 width: var(--panel-w)），
// 记忆在 localStorage。只改 CSS 变量，不动后端、也不动表格列宽逻辑。

(function initPanelResizer() {
  var panel = document.getElementById('rightPanel');
  if (!panel) return;
  var MIN = 320, MAX = 640, KEY = 'eda-panel-w';

  var handle = document.createElement('div');
  handle.className = 'panel-resizer';
  handle.title = '拖拽调整面板宽度';
  panel.appendChild(handle);

  function apply(w) {
    document.documentElement.style.setProperty('--panel-w', Math.round(w) + 'px');
  }
  // 恢复上次宽度（非法值一律丢弃，保留样式表里的默认值）
  try {
    var saved = parseFloat(localStorage.getItem(KEY));
    if (saved >= MIN && saved <= MAX) apply(saved);
  } catch (e) {}

  var dragging = false;
  function onMove(e) {
    if (!dragging) return;
    // 面板贴窗口右缘：左缘的 x 就是「窗口宽 - 面板宽」
    apply(Math.max(MIN, Math.min(MAX, window.innerWidth - e.clientX)));
  }
  function onUp() {
    if (!dragging) return;
    dragging = false;
    handle.classList.remove('is-dragging');
    panel.classList.remove('is-resizing');
    document.body.style.userSelect = '';
    document.removeEventListener('mousemove', onMove);
    document.removeEventListener('mouseup', onUp);
    try {
      localStorage.setItem(KEY, getComputedStyle(document.documentElement)
        .getPropertyValue('--panel-w').trim());
    } catch (e) {}
  }
  handle.addEventListener('mousedown', function (e) {
    e.preventDefault();
    dragging = true;
    handle.classList.add('is-dragging');
    panel.classList.add('is-resizing');   // 拖拽时关掉 width 过渡，否则跟手会拖泥带水
    document.body.style.userSelect = 'none';
    document.addEventListener('mousemove', onMove);
    document.addEventListener('mouseup', onUp);
  });
})();
