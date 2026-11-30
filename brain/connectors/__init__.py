"""Реестр коннекторов. Новый источник = новый файл + строка в ALL + секция в config.

Отсюда же берут список источников и их названия CLI, MCP, панель и значок в строке меню."""
from __future__ import annotations

from typing import Dict, List, Set

from .base import ApiConnector, Batch, BatchConnector, Connector, FileConnector
from .chatgpt_export import ChatGPTExportConnector
from .claude_code import ClaudeCodeConnector
from .codex import CodexConnector
from .cursor import CursorConnector
from .github import GitHubConnector
from .gmail import GmailConnector
from .kimi import KimiConnector
from .notion import NotionConnector
from .obsidian import ObsidianConnector
from .obsidian_api import ObsidianApiConnector
from .slack import SlackConnector
from .telegram import TelegramConnector
from .yandex_mail import YandexMailConnector
from .youtube import YouTubeConnector

ALL = {c.name: c for c in (ClaudeCodeConnector, CodexConnector, CursorConnector, ChatGPTExportConnector, GitHubConnector,
                           GmailConnector, YandexMailConnector, KimiConnector, NotionConnector,
                           YouTubeConnector, TelegramConnector, ObsidianConnector, SlackConnector)}


def enabled(cfg: dict, only: str = None) -> List[Connector]:
    out = []
    for name, cls in ALL.items():
        if only and name != only:
            continue
        if cfg["sources"].get(name, {}).get("enabled"):
            if name == "obsidian" and cfg["sources"][name].get("mode") == "local_api":
                out.append(ObsidianApiConnector(cfg))
                continue
            out.append(cls(cfg))
    return out


def registry() -> List[dict]:
    """Источники в порядке показа. source — ключ записей, connector — ключ настроек и sync_state."""
    return [{"source": c.source, "connector": c.name, "title": c.title, "about": c.about,
             "type": "api" if issubclass(c, ApiConnector) else "file", "hint": c.empty_hint}
            for c in ALL.values()]


def shown(cfg: dict, with_records: Set[str]) -> List[dict]:
    """Источники для панели: включённые в настройках и те, где уже есть записи. Выключенный пустой — не показываем."""
    return [m for m in registry()
            if cfg["sources"].get(m["connector"], {}).get("enabled") or m["source"] in with_records]


def source_names() -> Dict[str, str]:
    return {c.source: c.title for c in ALL.values()}
