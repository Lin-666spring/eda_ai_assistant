"""默认外观必须是浅色（2026-09-15）。

历史上有三处默认值是 "dark"：REST API 请求模型、API GET /settings 兜底、
桌面 GUI 的主题兜底。它们让「默认浅色」只在 Eel 前端成立，另外两个入口仍是深色。
本文件把 REST 两处锁住（Eel 入口由 tests/test_tool_catalog.py::test_theme_default_is_light 覆盖）。

2026-10-10 仓库治理批：src/gui/（PyQt5）整栈删除，原「桌面 GUI」三用例
（standalone 加载 src/gui/eda_theme.py）随之移除 —— 唯一 UI 栈是 web/，
其主题兜底由前端首屏引导脚本 + localStorage 决定。
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


# ── REST API ──


def test_settings_request_model_defaults_to_light():
    from src.api.models import SettingsRequest

    assert SettingsRequest().theme == "light"


def test_api_get_settings_falls_back_to_light(monkeypatch):
    # P1-7 后取值口径在 settings_facade.settings_view，接缝跟着实现走
    import src.settings_facade as facade

    monkeypatch.setattr(facade, "load_settings", lambda: {})
    from src.api import endpoints

    assert endpoints.get_settings()["theme"] == "light"


def test_api_get_settings_keeps_saved_theme(monkeypatch):
    import src.settings_facade as facade

    monkeypatch.setattr(facade, "load_settings", lambda: {"selected_theme": "dark"})
    from src.api import endpoints

    assert endpoints.get_settings()["theme"] == "dark"


# ── B6（v4 前端轮）：默认强调色与前端一致 ──


def test_settings_default_accent_is_frontend_brand_blue(monkeypatch):
    # B6：全新安装（未保存过 selected_accent）默认强调色 = 前端品牌钴蓝
    # #2565fe（web accent-dot 默认选中项）。旧默认 #5b8def 与前端不一致，
    # 用户首次打开设置页高亮的不是默认项。
    import src.settings_facade as facade

    monkeypatch.setattr(facade, "load_settings", lambda: {})
    from src.api import endpoints

    assert endpoints.get_settings()["accent"] == "#2565fe"


def test_main_get_settings_default_accent_matches(monkeypatch):
    # Eel 入口同一口径 —— facade.settings_view 是两个入口的公共取值
    import src.settings_facade as facade

    import main

    monkeypatch.setattr(facade, "load_settings", lambda: {})
    assert main.get_settings()["accent"] == "#2565fe"


def test_settings_saved_accent_still_wins(monkeypatch):
    # B6 只改默认值：保存过的 selected_accent 原样回读，不受影响
    import src.settings_facade as facade

    monkeypatch.setattr(facade, "load_settings", lambda: {"selected_accent": "#123456"})
    from src.api import endpoints

    assert endpoints.get_settings()["accent"] == "#123456"
