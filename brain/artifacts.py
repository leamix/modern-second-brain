"""Артефакты записи для карточки в панели: ссылки, файлы и команды из её текста и знаний.

Ничего не хранится в базе: считаем при открытии карточки по всему тексту записи. Правила — те же, что
у прежней панели (brain/web/app.js, artifacts), только там они шли по первым 6000 знакам.
"""
from __future__ import annotations

import re
from typing import Dict, List, Optional, Sequence, Tuple
from urllib.parse import unquote, urlsplit

MAX_LINKS, MAX_FILES, MAX_COMMANDS = 40, 40, 30

URL = re.compile(r"https?://[^\s<>\"'`\]]+")
ATTACHMENTS = re.compile(r"\[вложения: ([^\]]+)\]")
FILE_EXT = ("py|js|mjs|cjs|ts|tsx|jsx|md|mdx|json|jsonl|html|css|scss|sh|yml|yaml|toml|swift|sql|txt|csv|pdf|png|"
            "jpe?g|webp|svg|mp4|mov|m4a|mp3|docx?|xlsx?|pptx?|zip|env|lock|plist|ipynb")
# \w здесь — только латиница и цифры, как в JavaScript: русские слова с точкой файлами не считаем.
FILE = re.compile(rf"(?:~|\.{{1,2}})?(?:/?[\w.@+-]+/)*[\w.@+-]+\.(?:{FILE_EXT})(?![\w/])", re.I | re.A)
NOT_FILES = re.compile(r"^(next|node|three|vue|react|d3|anime|express|nuxt|nest|chart|alpine|socket|p5)\.js$", re.I)
CODE_BLOCK = re.compile(r"```(?:bash|sh|shell|zsh|console)\n(.*?)```", re.S)
INLINE = re.compile(r"`([^`\n]+)`")
INLINE_CMD = re.compile(r"`([^`\n]{3,200})`")
CMD_START = re.compile(r"^(\$ )?(git|npm|npx|pnpm|yarn|bun|node|python3?|pip3?|uv|brain|bin/brain|curl|gh|docker|brew|"
                       r"make|ffmpeg|claude|codex|vercel|ssh|cd|ls|cat|rm|mkdir|open|launchctl|sqlite3|psql|cargo|go|"
                       r"swift|xcodebuild)\b")


def _url(raw: str) -> str:
    """Знаки препинания в конце — не часть ссылки; скобку оставляем, если открытых в ссылке больше."""
    u = re.sub(r"[.,;:!?…)*]+$", "", raw)
    if u.count("(") > u.count(")"):
        u = re.sub(r"[.,;:!?…*]+$", "", raw)
    return u


def _links(text: str, location: Optional[str]) -> Tuple[List[Dict[str, str]], str]:
    """Ссылки по порядку появления и текст без них (чтобы «site.com/page.html» не стал файлом)."""
    found: Dict[str, Dict[str, str]] = {}

    def take(m: "re.Match[str]") -> str:
        u = _url(m.group(0))
        parts = urlsplit(u)
        host = parts.hostname or ""
        if "." in host and u not in found:
            path = unquote(parts.path + ("?" + parts.query if parts.query else "")).rstrip("/") or "/"
            found[u] = {"url": u, "host": re.sub(r"^www\.", "", host), "path": path}
        return " "

    rest = URL.sub(take, text)
    if location and re.match(r"https?://", location):
        found.pop(location, None)   # источник и так открывается кнопкой в шапке карточки
    return list(found.values()), rest


def _files(rest: str) -> List[str]:
    out: Dict[str, None] = {}
    for m in ATTACHMENTS.finditer(rest):
        for f in m.group(1).split(", "):
            out[f.strip()] = None
    for m in FILE.finditer(ATTACHMENTS.sub(" ", rest)):
        f = m.group(0)
        if not NOT_FILES.match(f) and re.search(r"[a-zа-я]", f.split(".")[0], re.I) and len(f) > 4:
            out[f] = None
    return list(out)


def _commands(body: str, atoms: Sequence[Tuple[str, str]]) -> List[str]:
    out: Dict[str, None] = {}

    def add(c: str) -> None:
        c = re.sub(r"^\$ ", "", c.strip())
        if 2 < len(c) < 300:
            out[c] = None

    for kind, text in atoms:
        if kind == "command":
            for c in INLINE.findall(text) or [text]:
                add(c)
    for block in CODE_BLOCK.findall(body):
        for line in block.split("\n"):
            if line.strip() and not line.strip().startswith("#"):
                add(line)
    for c in INLINE_CMD.findall(body):
        if CMD_START.match(c):
            add(c)
    return list(out)


def extract(body: str, atoms: Sequence[Tuple[str, str]], location: Optional[str]) -> dict:
    """{"links": [{"url", "host", "path"}], "files": [str], "commands": [str]} — с ограничением длины списков."""
    text = "\n".join([body or ""] + [t for _, t in atoms])
    links, rest = _links(text, location)
    return {"links": links[:MAX_LINKS], "files": _files(rest)[:MAX_FILES],
            "commands": _commands(body or "", atoms)[:MAX_COMMANDS]}
