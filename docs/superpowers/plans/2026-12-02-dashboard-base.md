# Панель-приложение, этап 3: раздел «База» — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** вкладка «База» в панели-приложении: весь архив одной лентой записей со знаниями и фильтрами в адресе, состояние источников и кнопка «Синхронизировать сейчас».

**Architecture:** Новый модуль `brain/base_views.py` отбирает записи одним SQL-запросом (слово — через `records_fts`, тема — через общую с «Проектами» функцию `topic_views.record_ids`), считает знания по типам, собирает Markdown, таблицу источников и запускает синхронизацию той же задачей расписания, что значок меню (`launchctl kickstart`). Сервер отдаёт это по адресам `/api/feed…`, `/api/sources`, `/api/sync`. В интерфейсе — маршрут `#base?…` с фильтрами, страница `pages/BasePage.tsx` и три компонента: источники, фильтры, карточка записи.

**Tech Stack:** Python 3.9 stdlib, SQLite (FTS5 trigram); React 19.3.1, Vite 8.4.0, TypeScript 7.0.2; Playwright 1.65.1 для сквозной проверки.

Спецификация: `docs/superpowers/specs/2026-12-02-dashboard-base-design.md`. Этап 2: `docs/superpowers/plans/2026-12-02-dashboard-projects.md`.

## Global Constraints

- Python — только стандартная библиотека, системный `/usr/bin/python3` 3.9: в каждом модуле `from __future__ import annotations`, типы через `typing`.
- Тесты Python: `/usr/bin/python3 -m unittest discover -s tests` из корня проекта; после каждой задачи все проходят.
- Тексты MCP (`pages.*`) не меняются ни на символ; страница темы в «Проектах» отдаёт те же записи, что до этапа.
- Сервер сам `brain sync` не запускает: только `launchctl kickstart gui/<uid>/com.vladilen.brain-sync`. В тестах `launchctl` всегда подменён — настоящую синхронизацию тесты не запускают.
- Зависимости интерфейса не меняются: `react`, `react-dom` 19.3.1; для разработки — те же, что в `brain/app/package.json`.
- Долгие команды (npm, браузер) — с ограничением по времени: `perl -e 'alarm shift; exec @ARGV' 300 <команда>`.
- Сборка интерфейса `brain/app/dist/` коммитится вместе с исходниками.
- Тексты интерфейса на русском, на «ты». Комментарии в коде на русском.
- Коммиты — на русском, в конце `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Не трогать `data/`, `config.json`, `brain/web/`, команду `brain dashboard`, `launchd/`.
- Перед началом: ветка `feat/dashboard-base` от `feat/knowledge-core` (`git switch -c feat/dashboard-base`).
- Проверка на настоящей базе — только чтением: «Синхронизировать сейчас» на ней запускает настоящую синхронизацию.

## Карта файлов

| Файл | Задача | За что отвечает |
| --- | --- | --- |
| `brain/topic_views.py` (правка) | 1 | записи темы и темы записи — общие функции для страницы темы и ленты |
| `brain/base_views.py` (новый) | 1 | лента с фильтрами, счётчики знаний, Markdown, таблица источников, запуск синхронизации |
| `tests/test_base_views.py` (новый) | 1 | тесты данных «Базы» |
| `brain/server.py`, `tests/test_server.py` (правка) | 2 | адреса `/api/feed…`, `/api/sources`, `/api/sync` |
| `brain/app/src/route.ts` (заменён), `api.ts` (правка) | 3 | маршрут `#base` с фильтрами; запросы ленты и источников |
| `brain/app/src/pages/BasePage.tsx`, `components/SourcesCard.tsx`, `FeedFilters.tsx`, `FeedCard.tsx` (новые) | 3 | страница «Базы» |
| `brain/app/src/App.tsx`, `components/TopBar.tsx`, `styles/app.css` (правка) | 3 | вкладка «База» в шапке, метка синхронизации ведёт в «Базу», стили |
| `brain/app/tests/smoke.mjs`, `README.md` (правка) | 4 | сквозная проверка и документация |

---

### Task 1: Данные «Базы»

**Files:**
- Modify: `brain/topic_views.py` (новые функции перед `def topic_list`; `topic_page` берёт записи из них)
- Create: `brain/base_views.py`
- Create: `tests/test_base_views.py`

**Interfaces:**
- Consumes:
  - из `topic_views`: `_tree(conn) -> (rows, total, children)`, `_subtree(children, id) -> List[int]`, `_fact_records(conn) -> Dict[topic_id, Set[record_id]]`;
  - `folders.index(conn)`, `folders.links(conn, index)`, `folders.roots(conn) -> Dict[topic_id, root_id]`;
  - `context.atoms_of(raw) -> [(type, text)]`, `views.ATOM_TYPES`, `projects.project_key`, `render.source_name`, `connectors.registry()`, `health.sources(conn, now)`, `dashboard._files_seen(conn, cfg)`, `dashboard._alive(pid)`, `status.read`, `status.status_path`, `summarize.pending_count`;
  - из `tests/test_views.py`: `NOW`, `fresh_db()`, `seed(conn) -> (ids, a, b)`, `record(conn, ext, updated, title=)`, `card`.
- Produces:
  - `topic_views.record_ids(conn, name) -> Optional[Set[int]]` — записи темы и её частей, как на странице темы; нет темы — `None`;
  - `topic_views.record_topics(conn) -> Dict[int, List[str]]` — запись → верхние темы (по фактам и привязанным папкам);
  - `base_views.PAGE = 40`, `PAGE_MAX = 100`, `MD_LIMIT = 200`, `STATUSES = ("card", "wait", "err")`, `SYNC_AGENT = "com.vladilen.brain-sync"`, `class SyncError(Exception)`;
  - `base_views.feed(conn, cfg, q="", topic="", days=None, atom_type="", source="", status="", offset=0, limit=PAGE, now=None) -> {"total", "knowledge", "items": [{"id", "title", "source", "source_title", "folder", "updated_at", "topics", "status", "atoms": [{"type", "text"}], "atoms_total"}]}`; ошибки фильтров — `ValueError`;
  - `base_views.type_counts(conn) -> Dict[str, int]` — по всей базе;
  - `base_views.markdown(conn, cfg, now=None, **filters) -> {"markdown", "total", "truncated"}`;
  - `base_views.sources(conn, cfg, now=None) -> {"items": [...], "pending", "batch_limit"}`;
  - `base_views.start_sync(cfg, run=subprocess.run) -> str`, иначе `SyncError`.

- [ ] **Step 1: Написать падающие тесты — `tests/test_base_views.py`**

```python
"""Тесты раздела «База»: /usr/bin/python3 -m unittest tests.test_base_views (из корня проекта)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_views import NOW, card, fresh_db, record, seed  # noqa: E402
from brain import base_views, db, facts, status as status_mod, topic_views  # noqa: E402
from brain.connectors.base import Record  # noqa: E402


class BaseCase(unittest.TestCase):
    """seed: a — «Субтитры для рилса» (решение и задача), b — «Шрифты лендинга» (факт), обе в club-landing,
    на a ссылается факт темы «Клуб». c — запись из почты без карточки, d — с ошибкой пересказа."""

    def setUp(self):
        self.cfg, self.conn = fresh_db()
        self.ids, self.a, self.b = seed(self.conn)
        db.upsert(self.conn, Record("gmail", "c", "Письмо про аренду", "текст письма", "2026-11-25T10:00:00Z"))
        self.c = self.conn.execute("SELECT id FROM records WHERE external_id = 'c'").fetchone()[0]
        self.d = record(self.conn, "d", "2026-11-24T10:00:00Z", title="Сломанный пересказ")
        self.conn.execute("UPDATE records SET summary_error = 'таймаут' WHERE id = ?", (self.d,))
        self.conn.commit()

    def ids_of(self, **filters):
        return [i["id"] for i in base_views.feed(self.conn, self.cfg, now=NOW, **filters)["items"]]


class FeedTests(BaseCase):
    def test_all_records_fresh_first_with_counts(self):
        data = base_views.feed(self.conn, self.cfg, now=NOW)
        self.assertEqual([i["id"] for i in data["items"]], [self.a, self.b, self.c, self.d])
        self.assertEqual((data["total"], data["knowledge"]), (4, 3))
        first = data["items"][0]
        self.assertEqual((first["source_title"], first["folder"], first["status"], first["atoms_total"]),
                         ("Codex", "club-landing", "card", 2))
        self.assertEqual(first["topics"], ["Клуб"])
        self.assertEqual([i["status"] for i in data["items"][2:]], ["wait", "err"])

    def test_word_matches_whole_record_and_picks_knowledge(self):
        self.assertEqual(self.ids_of(q="субтитры"), [self.a])
        self.assertEqual(self.ids_of(q="текст письма"), [self.c])           # слово только в тексте записи
        hit = base_views.feed(self.conn, self.cfg, q="ffmpeg", now=NOW)["items"][0]
        self.assertEqual(hit["atoms"], [{"type": "decision", "text": "Субтитры вшиваем через ffmpeg"}])
        self.assertEqual(self.ids_of(q="рилс шрифт"), [self.a, self.b])     # все слова, в разных полях
        self.assertEqual(self.ids_of(q="ab"), [self.a, self.b, self.c, self.d])  # короткие слова не фильтруют

    def test_type_filter_shows_only_that_knowledge(self):
        data = base_views.feed(self.conn, self.cfg, atom_type="todo", now=NOW)
        self.assertEqual([(i["id"], i["atoms"]) for i in data["items"]],
                         [(self.a, [{"type": "todo", "text": "Проверить шрифт на телефоне"}])])
        self.assertEqual(data["knowledge"], 1)

    def test_topic_period_source_status(self):
        self.assertEqual(self.ids_of(topic="клуб"), sorted(topic_views.record_ids(self.conn, "Клуб"), reverse=True))
        self.assertEqual(self.ids_of(days=2), [self.a])
        self.assertEqual(self.ids_of(source="gmail"), [self.c])
        self.assertEqual(self.ids_of(status="wait"), [self.c])
        self.assertEqual(self.ids_of(status="err"), [self.d])
        self.assertEqual(self.ids_of(status="card"), [self.a, self.b])

    def test_paging(self):
        page = base_views.feed(self.conn, self.cfg, offset=1, limit=2, now=NOW)
        self.assertEqual(([i["id"] for i in page["items"]], page["total"]), ([self.b, self.c], 4))

    def test_bad_filters(self):
        for kw in ({"atom_type": "nope"}, {"status": "nope"}, {"days": 0}, {"topic": "Нет такой"}):
            with self.assertRaises(ValueError):
                base_views.feed(self.conn, self.cfg, **kw)


class TopicRecordsTests(BaseCase):
    def test_feed_by_topic_matches_topic_page(self):
        page = topic_views.topic_page(self.conn, self.cfg, "Клуб", NOW)
        self.assertEqual(set(self.ids_of(topic="Клуб")), {r["id"] for r in page["records"]["items"]})
        self.assertIsNone(topic_views.record_ids(self.conn, "Нет такой"))

    def test_record_topics_through_linked_folder(self):
        facts.add_alias(self.conn, facts.find_topic(self.conn, "Клуб")["id"], "club-landing")
        self.conn.commit()
        self.assertEqual(topic_views.record_topics(self.conn)[self.b], ["Клуб"])


class TypesAndMarkdownTests(BaseCase):
    def test_type_counts_over_whole_base(self):
        self.assertEqual(base_views.type_counts(self.conn),
                         {"decision": 1, "todo": 1, "fix": 0, "command": 0, "error": 0, "fact": 1})

    def test_markdown_with_filters_and_limit(self):
        md = base_views.markdown(self.conn, self.cfg, now=NOW, atom_type="decision")
        self.assertEqual((md["total"], md["truncated"]), (1, False))
        self.assertIn("## Субтитры для рилса", md["markdown"])
        self.assertIn("- **решение:** Субтитры вшиваем через ffmpeg", md["markdown"])
        self.assertNotIn("Шрифты лендинга", md["markdown"])
        for i in range(base_views.MD_LIMIT + 5):
            record(self.conn, f"m{i}", "2026-10-01T10:00:00Z", title=f"Запись {i}")
        md = base_views.markdown(self.conn, self.cfg, now=NOW)
        self.assertTrue(md["truncated"])
        self.assertEqual(md["markdown"].count("\n## "), base_views.MD_LIMIT)


class SourcesTests(BaseCase):
    def test_sources_table(self):
        self.conn.execute("INSERT INTO sync_state (source, last_run_at, last_success_at, last_error) VALUES "
                          "('gmail', '2026-11-28T10:00:00Z', '2026-11-27T10:00:00Z', 'нет связи')")
        self.conn.commit()
        status_mod.status_path(self.cfg).write_text(json.dumps({"last_sync": {"codex": {"waiting": 2}}}))
        data = base_views.sources(self.conn, self.cfg, NOW)
        by = {s["source"]: s for s in data["items"]}
        self.assertEqual((by["codex"]["records"], by["codex"]["nocard"], by["codex"]["waiting"]), (3, 1, 2))
        self.assertEqual((by["gmail"]["error"], by["gmail"]["ran"], by["gmail"]["nocard"]), ("нет связи", True, 1))
        self.assertEqual((by["chatgpt"]["records"], by["chatgpt"]["ran"]), (0, False))
        self.assertTrue(by["chatgpt"]["hint"].startswith("Пока пусто"))
        self.assertEqual(by["codex"]["hint"], "")
        self.assertEqual(data["pending"], 2)


class StartSyncTests(BaseCase):
    def test_kickstart_and_its_errors(self):
        calls = []

        def ok(cmd, **kw):
            calls.append(cmd)
            return subprocess.CompletedProcess(cmd, 0, "", "")

        self.assertEqual(base_views.start_sync(self.cfg, run=ok), "Синхронизация запущена")
        self.assertEqual(calls[0][:2], ["/bin/launchctl", "kickstart"])
        self.assertTrue(calls[0][2].endswith("/" + base_views.SYNC_AGENT))
        with self.assertRaisesRegex(base_views.SyncError, "не установлена"):
            base_views.start_sync(self.cfg, run=lambda cmd, **kw: subprocess.CompletedProcess(cmd, 113, "", "нет"))
        status_mod.status_path(self.cfg).write_text(json.dumps({"state": "sync", "pid": os.getpid()}))
        with self.assertRaisesRegex(base_views.SyncError, "уже идёт"):
            base_views.start_sync(self.cfg, run=ok)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Убедиться, что тесты падают**

Run: `/usr/bin/python3 -m unittest tests.test_base_views 2>&1 | tail -3`
Expected: `FAILED (errors=1)` — `ImportError: cannot import name 'base_views'`.

- [ ] **Step 3: Общие записи темы в `brain/topic_views.py`**

Перед строкой `def topic_list(conn: sqlite3.Connection, cfg: dict, now: Optional[datetime] = None) -> dict:` вставить:

```python
def _records_of(conn: sqlite3.Connection, ids: List[int], index: Optional[Dict[str, dict]] = None,
                links: Optional[Dict[str, dict]] = None):
    """Записи темы с частями ids: (через факты, все — через факты и привязанные папки)."""
    index = index if index is not None else folders.index(conn)
    links = links if links is not None else folders.links(conn, index)
    by_facts = _fact_records(conn)
    from_facts = set().union(*(by_facts[i] for i in ids))
    return from_facts, from_facts | {r for k, link in links.items() if link["topic_id"] in ids for r in index[k]["records"]}


def record_ids(conn: sqlite3.Connection, name: str) -> Optional[Set[int]]:
    """Записи темы и её частей — те же, что на странице темы. Нет темы — None."""
    t = facts.find_topic(conn, name)
    if t is None:
        return None
    _tree_rows, _total, children = _tree(conn)
    return _records_of(conn, _subtree(children, t["id"]))[1]


def record_topics(conn: sqlite3.Connection) -> Dict[int, List[str]]:
    """Запись → верхние темы, к которым её относят факты и привязанные папки."""
    tops = folders.roots(conn)
    names = dict(conn.execute("SELECT id, name FROM topics").fetchall())
    out: Dict[int, Set[str]] = defaultdict(set)
    for tid, rids in _fact_records(conn).items():
        if tid in tops:
            for rid in rids:
                out[rid].add(names[tops[tid]])
    index = folders.index(conn)
    for key, link in folders.links(conn, index).items():
        if link["topic_id"] in tops:
            for rid in index[key]["records"]:
                out[rid].add(names[tops[link["topic_id"]]])
    return {rid: sorted(v) for rid, v in out.items()}
```

В `topic_page` заменить три строки

```python
    by_facts = _fact_records(conn)
    from_facts = set().union(*(by_facts[i] for i in ids))
    rids = from_facts | {r for k in mine for r in index[k]["records"]}
```

на

```python
    from_facts, rids = _records_of(conn, ids, index, links)
```

- [ ] **Step 4: `brain/base_views.py`**

```python
"""Раздел «База» панели-приложения: лента записей со знаниями, источники и запуск синхронизации.

Лента — записи по свежести с фильтрами по слову, теме, периоду, типу знания, источнику и статусу пересказа.
Спека: docs/superpowers/specs/2026-12-02-dashboard-base-design.md.
"""
from __future__ import annotations

import os
import re
import sqlite3
import subprocess
from datetime import datetime, timedelta, timezone
from typing import Callable, Dict, List, Optional, Tuple

from . import connectors, context, dashboard, health, projects, render, summarize, topic_views
from . import status as status_mod
from .views import ATOM_TYPES

PAGE, PAGE_MAX, MD_LIMIT = 40, 100, 200
STATUSES = ("card", "wait", "err")
SYNC_AGENT = "com.vladilen.brain-sync"   # задача расписания из launchd/; её же запускает значок меню
WORD = re.compile(r"\w+", re.U)
CARD = "r.summarized_hash IS NOT NULL AND r.summarized_hash = r.content_hash"


class SyncError(Exception):
    """Синхронизацию нельзя запустить: уже идёт или задача расписания не установлена."""


def _words(q: str) -> List[str]:
    """Слова запроса не короче трёх букв: короче полнотекстовый индекс (trigram) не ищет."""
    return [w for w in WORD.findall((q or "").lower().replace("ё", "е")) if len(w) >= 3]


def _stem(word: str) -> str:
    """Та же грубая основа, что у search.query_terms: «субтитры» найдёт и «субтитров»."""
    if word.isalpha() and len(word) >= 4:
        return word[:-2] if len(word) >= 6 else word[:-1]
    return word


def _match(words: List[str]) -> str:
    """Все слова должны быть в записи; каждое — само слово или его основа."""
    return " AND ".join("(" + " OR ".join(f'"{v}"' for v in dict.fromkeys((w, _stem(w)))) + ")" for w in words)


def _atoms(raw: Optional[str]) -> List[Dict[str, str]]:
    return [{"type": t, "text": x} for t, x in context.atoms_of(raw) if t]


def _select(conn: sqlite3.Connection, q: str, topic: str, days: Optional[int], atom_type: str, source: str,
            status: str, now: Optional[datetime]) -> List[Tuple[sqlite3.Row, List[dict]]]:
    """Все записи под фильтрами, свежие сверху, и знания, которые у каждой показать."""
    if atom_type and atom_type not in ATOM_TYPES:
        raise ValueError("type: одно из " + ", ".join(ATOM_TYPES))
    if status and status not in STATUSES:
        raise ValueError("status: одно из " + ", ".join(STATUSES))
    if days is not None and days < 1:
        raise ValueError("days: от 1")
    where, params = ["1"], []
    words = _words(q)
    if words:
        where.append("r.id IN (SELECT rowid FROM records_fts WHERE records_fts MATCH ?)")
        params.append(_match(words))
    if topic:
        ids = topic_views.record_ids(conn, topic)
        if ids is None:
            raise ValueError(f"темы «{topic}» нет")
        if not ids:
            return []
        where.append(f"r.id IN ({', '.join('?' * len(ids))})")
        params.extend(sorted(ids))
    if days:
        since = (now or datetime.now(timezone.utc)) - timedelta(days=days)
        where.append("r.updated_at > ?")
        params.append(since.strftime("%Y-%m-%dT%H:%M:%SZ"))
    if atom_type:
        where.append("r.atoms LIKE ?")
        params.append(f"%[{atom_type}]%")
    if source:
        where.append("r.source = ?")
        params.append(source)
    if status == "card":
        where.append(CARD)
    elif status == "wait":
        where.append(f"NOT ({CARD}) AND r.summary_error IS NULL")
    elif status == "err":
        where.append(f"NOT ({CARD}) AND r.summary_error IS NOT NULL")
    rows = conn.execute(
        f"""SELECT r.id, r.source, COALESCE(r.ai_title, r.title) AS title, r.project, r.updated_at, r.atoms,
                   ({CARD}) AS card, r.summary_error FROM records r WHERE {" AND ".join(where)}
            ORDER BY r.updated_at DESC""", params).fetchall()
    out = []
    for r in rows:
        atoms = _atoms(r["atoms"])
        shown = [a for a in atoms if a["type"] == atom_type] if atom_type else atoms
        if atom_type and not shown:
            continue
        # Слова, которых нет в названии, ищем в знаниях: показываем те, где они есть.
        own = [w for w in words if w not in (r["title"] or "").lower().replace("ё", "е")]
        if own:
            hit = [a for a in shown if all(_stem(w) in a["text"].lower().replace("ё", "е") for w in own)]
            if hit:
                shown = hit
        out.append((r, shown))
    return out


def feed(conn: sqlite3.Connection, cfg: dict, q: str = "", topic: str = "", days: Optional[int] = None,
         atom_type: str = "", source: str = "", status: str = "", offset: int = 0, limit: int = PAGE,
         now: Optional[datetime] = None) -> dict:
    found = _select(conn, q, topic, days, atom_type, source, status, now)
    limit, offset = max(1, min(int(limit), PAGE_MAX)), max(0, int(offset))
    page = found[offset:offset + limit]
    topics_of = topic_views.record_topics(conn) if page else {}
    items = []
    for r, shown in page:
        key, name = projects.project_key(r["project"])
        items.append({
            "id": r["id"], "title": r["title"], "source": r["source"], "source_title": render.source_name(r["source"]),
            "folder": name if key else "", "updated_at": r["updated_at"], "topics": topics_of.get(r["id"], []),
            "status": "card" if r["card"] else ("err" if r["summary_error"] else "wait"),
            "atoms": shown, "atoms_total": len(_atoms(r["atoms"])),
        })
    return {"total": len(found), "knowledge": sum(len(shown) for _, shown in found), "items": items}


def type_counts(conn: sqlite3.Connection) -> Dict[str, int]:
    """Сколько знаний каждого типа во всей базе — для счётчиков на кнопках фильтра."""
    out = {t: 0 for t in ATOM_TYPES}
    for (raw,) in conn.execute("SELECT atoms FROM records WHERE atoms IS NOT NULL AND atoms != ''"):
        for a in _atoms(raw):
            if a["type"] in out:
                out[a["type"]] += 1
    return out


WORD_TYPE = {"decision": "решение", "todo": "задача", "fix": "исправление", "command": "команда",
             "error": "ошибка", "fact": "факт"}


def markdown(conn: sqlite3.Connection, cfg: dict, now: Optional[datetime] = None, **filters) -> dict:
    """Лента с фильтрами Markdown-текстом для вставки в нейронку: до MD_LIMIT записей."""
    data = feed(conn, cfg, offset=0, limit=PAGE_MAX, now=now, **filters)
    items = data["items"]
    if data["total"] > len(items):
        items = items + feed(conn, cfg, offset=len(items), limit=MD_LIMIT - len(items), now=now, **filters)["items"]
    parts = []
    for r in items[:MD_LIMIT]:
        meta = ", ".join(x for x in (r["source_title"], r["folder"], r["updated_at"][:10]) if x)
        lines = [f"## {r['title']}", meta]
        if r["atoms"]:
            lines.append("")
            lines += [f"- **{WORD_TYPE.get(a['type'], a['type'])}:** {a['text']}" for a in r["atoms"]]
        parts.append("\n".join(lines))
    head = f"# База: {data['total']} записей"
    if data["total"] > MD_LIMIT:
        head += f" (здесь первые {MD_LIMIT})"
    return {"markdown": head + "\n\n" + "\n\n".join(parts) + "\n", "total": data["total"],
            "truncated": data["total"] > MD_LIMIT}


def sources(conn: sqlite3.Connection, cfg: dict, now: Optional[datetime] = None) -> dict:
    """Таблица источников — как в прежней панели — и очередь пересказа."""
    now = now or datetime.now(timezone.utc)
    week = (now - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
    total = dict(conn.execute("SELECT source, COUNT(*) FROM records GROUP BY source").fetchall())
    recent = dict(conn.execute("SELECT source, COUNT(*) FROM records WHERE updated_at > ? GROUP BY source", (week,)).fetchall())
    nocard = dict(conn.execute(f"SELECT r.source, COUNT(*) FROM records r WHERE NOT ({CARD}) GROUP BY r.source").fetchall())
    sync = {r["source"]: dict(r) for r in conn.execute("SELECT * FROM sync_state")}
    silence = {s["source"]: s for s in health.sources(conn, now)}
    seen = dashboard._files_seen(conn, cfg)
    waiting = (status_mod.read(status_mod.status_path(cfg)).get("last_sync") or {})
    items = []
    for m in connectors.registry():
        s, sil, n = sync.get(m["connector"]) or {}, silence.get(m["source"]) or {}, total.get(m["source"], 0)
        items.append({
            "source": m["source"], "title": m["title"], "about": m["about"], "hint": "" if n else m["hint"],
            "records": n, "week": recent.get(m["source"], 0), "nocard": nocard.get(m["source"], 0),
            "waiting": (waiting.get(m["connector"]) or {}).get("waiting", 0),
            "skipped": max(0, seen[m["source"]] - n) if m["source"] in seen else None,
            "ran": bool(s), "last_success": s.get("last_success_at"), "error": s.get("last_error"),
            "silent_days": sil.get("silent_days"), "usual_days": sil.get("usual_days"), "quiet": bool(sil.get("quiet")),
        })
    return {"items": items, "pending": summarize.pending_count(conn), "batch_limit": int(cfg["llm"].get("batch_limit", 40))}


def start_sync(cfg: dict, run: Callable = subprocess.run) -> str:
    """Запуск синхронизации из панели — той же задачей расписания, что значок: launchd не даст запустить вторую."""
    st = status_mod.read(status_mod.status_path(cfg))
    if st.get("state") in ("sync", "summarize") and dashboard._alive(st.get("pid")):
        raise SyncError("Синхронизация уже идёт")
    try:
        done = run(["/bin/launchctl", "kickstart", f"gui/{os.getuid()}/{SYNC_AGENT}"],
                   capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        done = None
    if done is None or done.returncode != 0:
        raise SyncError("Синхронизация по расписанию не установлена. Запусти в терминале: brain sync")
    return "Синхронизация запущена"
```

- [ ] **Step 5: Убедиться, что тесты проходят**

Run: `/usr/bin/python3 -m unittest discover -s tests 2>&1 | tail -3`
Expected: `OK`, 327 тестов (в `tests.test_base_views` — 12; тесты страницы темы в `tests.test_topic_views` не меняются и проходят).

- [ ] **Step 6: Коммит**

```bash
git add brain/topic_views.py brain/base_views.py tests/test_base_views.py
git commit -m "feat: данные раздела «База» — лента, счётчики знаний, Markdown, источники, запуск синхронизации

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 2: Адреса сервера

**Files:**
- Modify: `brain/server.py` (импорт; метод `api` перед `return self.api_topics(...)`; новый метод `api_base` перед `def read_json`)
- Modify: `tests/test_server.py` (импорт `base_views`; новый класс `BaseApiTests` перед `class StaticTests`)

**Interfaces:**
- Consumes: всё из задачи 1; в `server.py` — `_int(value, name)` (разбор числа из адреса, 400 при ошибке), `ApiError`; в тестах — `ServerCase.call(path, method, body, cookie, headers)`, `mock`, `urllib.parse`.
- Produces: `GET /api/feed?q=&topic=&days=&type=&source=&status=&offset=&limit=` → лента; `GET /api/feed/types` → `{type: int}`; `GET /api/feed/markdown?…` → `{"markdown", "total", "truncated"}`; `GET /api/sources`; `POST /api/sync` → `{"ok": true, "message"}`, «уже идёт» и «не установлена» — 409 с текстом. Ошибки фильтров (тип, статус, период, неизвестная тема) — 400.

- [ ] **Step 1: Написать падающие тесты**

В `tests/test_server.py` строку `from brain import cli, db, facts, projects, server  # noqa: E402` заменить на:

```python
from brain import base_views, cli, db, facts, projects, server  # noqa: E402
```

Перед строкой `class StaticTests(ServerCase):` вставить:

```python
class BaseApiTests(ServerCase):
    def test_feed_filters_and_errors(self):
        status, body, _ = self.call("/api/feed")
        self.assertEqual((status, body["total"], len(body["items"])), (200, 2, 2))
        self.assertEqual(self.call("/api/feed", cookie=False)[0], 401)
        self.assertEqual(self.call("/api/feed?type=todo")[1]["total"], 1)
        q = urllib.parse.quote("субтитры")
        self.assertEqual([i["title"] for i in self.call(f"/api/feed?q={q}")[1]["items"]], ["Субтитры для рилса"])
        self.assertEqual(self.call("/api/feed?type=nope")[0], 400)
        self.assertEqual(self.call("/api/feed?topic=" + urllib.parse.quote("Нет такой"))[0], 400)

    def test_types_markdown_sources(self):
        self.assertEqual(self.call("/api/feed/types")[1]["decision"], 1)
        md = self.call("/api/feed/markdown?type=decision")[1]
        self.assertIn("Субтитры вшиваем через ffmpeg", md["markdown"])
        sources = self.call("/api/sources")[1]
        self.assertEqual(next(s for s in sources["items"] if s["source"] == "codex")["records"], 2)

    def test_sync_runs_kickstart_and_reports_conflicts(self):
        with mock.patch("brain.base_views.start_sync", return_value="Синхронизация запущена") as start:
            status, body, _ = self.call("/api/sync", "POST", {})
        self.assertEqual((status, body["message"]), (200, "Синхронизация запущена"))
        start.assert_called_once()
        with mock.patch("brain.base_views.start_sync", side_effect=base_views.SyncError("Синхронизация уже идёт")):
            status, body, _ = self.call("/api/sync", "POST", {})
        self.assertEqual((status, body["error"]), (409, "Синхронизация уже идёт"))
        self.assertEqual(self.call("/api/sync", "POST", {}, headers={"Origin": "http://evil.example"})[0], 403)
```

- [ ] **Step 2: Убедиться, что тесты падают**

Run: `/usr/bin/python3 -m unittest tests.test_server.BaseApiTests 2>&1 | tail -3`
Expected: `FAILED (errors=3)` — `KeyError`: все адреса отвечают 404, в ответе нет нужных полей.

- [ ] **Step 3: Подключить адреса**

В `brain/server.py` строку `from . import dashboard, db, folders, topic_views, views` заменить на:

```python
from . import base_views, dashboard, db, folders, topic_views, views
```

В методе `api` перед строкой `            return self.api_topics(conn, method, path)` вставить:

```python
            if path.startswith(("/api/feed", "/api/sources", "/api/sync")):
                return self.api_base(conn, method, path, query)
```

Перед строкой `    def read_json(self) -> dict:` вставить:

```python
    # Раздел «База»: лента записей, источники, запуск синхронизации.
    def api_base(self, conn: sqlite3.Connection, method: str, path: str, query: dict) -> dict:
        def q(name: str) -> str:
            return (query.get(name) or [""])[0]

        filters = {"q": q("q"), "topic": q("topic"), "days": _int(q("days"), "days"), "atom_type": q("type"),
                   "source": q("source"), "status": q("status")}
        if method == "GET" and path == "/api/feed":
            return base_views.feed(conn, self.app.cfg, offset=_int(q("offset"), "offset") or 0,
                                   limit=_int(q("limit"), "limit") or base_views.PAGE, **filters)
        if method == "GET" and path == "/api/feed/types":
            return base_views.type_counts(conn)
        if method == "GET" and path == "/api/feed/markdown":
            return base_views.markdown(conn, self.app.cfg, **filters)
        if method == "GET" and path == "/api/sources":
            return base_views.sources(conn, self.app.cfg)
        if method == "POST" and path == "/api/sync":
            try:
                return {"ok": True, "message": base_views.start_sync(self.app.cfg)}
            except base_views.SyncError as exc:
                raise ApiError(409, str(exc))
        raise ApiError(404, "Нет такого адреса")
```

- [ ] **Step 4: Убедиться, что тесты проходят**

Run: `/usr/bin/python3 -m unittest discover -s tests 2>&1 | tail -3`
Expected: `OK`, 330 тестов; в `tests.test_server` — 26.

- [ ] **Step 5: Коммит**

```bash
git add brain/server.py tests/test_server.py
git commit -m "feat: адреса сервера для «Базы» — лента, счётчики, Markdown, источники, синхронизация

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 3: Раздел «База» в интерфейсе

**Files:**
- Replace: `brain/app/src/route.ts`
- Modify: `brain/app/src/api.ts`, `brain/app/src/App.tsx`, `brain/app/src/components/TopBar.tsx`, `brain/app/src/styles/app.css` (в конец)
- Create: `brain/app/src/components/SourcesCard.tsx`, `brain/app/src/components/FeedFilters.tsx`, `brain/app/src/components/FeedCard.tsx`, `brain/app/src/pages/BasePage.tsx`
- Modify (сборкой): `brain/app/dist/`

**Interfaces:**
- Consumes: адреса задачи 2; из этапов 1–2: `api.status()` → `Sync`, `api.topics()` → `TopicList`, `Atom`, `ApiError`, `request`; `format.ts` — `dm`, `hm`, `n`, `plural`, `words`, `message`, `RECORDS`, `sourceColor`; `TYPE_WORD` из `components/SearchHero.tsx`; `topicHref` из `route.ts`; `ToastState` из `components/Toast.tsx`.
- Produces:
  - `route.ts`: `type BaseFilters {q, topic, days, type, source, status}`, `NO_FILTERS`, страница `{page: "base"; filters}`, `pageOf(route) -> Page`; `parseHash`/`toHash` понимают `#base?…`;
  - `api.ts`: типы `FeedItem`, `Feed`, `SourceRow`, `Sources`; методы `api.feed(filters, offset, signal)`, `feedTypes()`, `feedMarkdown(filters)`, `sources()`, `startSync()`;
  - `BasePage({ filters, notify, openRecord })`; разметка для сквозной проверки: `#feed .rcard`, `.rhead`, `[data-type="<тип>"]`, `.bcount`, `#bq`, `#btopic`, `#syncbtn`, `#srcdet`.

- [ ] **Step 1: `src/route.ts` — заменить файл целиком**

```ts
// Адрес страницы — в хеше: пусто или #?q=… — «Сегодня», #projects — список тем, #topic/<имя> — тема,
// #base?type=…&topic=… — «База» с фильтрами ленты. ?record=<id> открывает карточку записи поверх любой страницы.
export type BaseFilters = { q: string; topic: string; days: number; type: string; source: string; status: string };
export const NO_FILTERS: BaseFilters = { q: "", topic: "", days: 0, type: "", source: "", status: "" };
export type Page =
  | { page: "home"; q: string } | { page: "projects" } | { page: "topic"; name: string }
  | { page: "base"; filters: BaseFilters };
export type Route = Page & { record: number | null };

export function parseHash(hash: string): Route {
  const raw = hash.replace(/^#/, "");
  const legacy = /^record\/(\d+)$/.exec(raw); // адрес карточки из этапа 1
  if (legacy) return { page: "home", q: "", record: Number(legacy[1]) };
  const cut = raw.indexOf("?");
  const path = cut < 0 ? raw : raw.slice(0, cut);
  const params = new URLSearchParams(cut < 0 ? "" : raw.slice(cut + 1));
  const record = /^\d+$/.test(params.get("record") ?? "") ? Number(params.get("record")) : null;
  if (path === "projects") return { page: "projects", record };
  if (path === "base") {
    const get = (k: string) => params.get(k) ?? "";
    const days = Number(get("days"));
    return { page: "base", record, filters: {
      q: get("q"), topic: get("topic"), days: Number.isInteger(days) && days > 0 ? days : 0,
      type: get("type"), source: get("source"), status: get("status"),
    } };
  }
  const topic = /^topic\/(.+)$/.exec(path);
  if (topic) return { page: "topic", name: decodeURIComponent(topic[1]), record };
  return { page: "home", q: params.get("q") ?? "", record };
}

export function toHash(page: Page, record: number | null = null): string {
  const params = new URLSearchParams();
  if (page.page === "home" && page.q) params.set("q", page.q);
  if (page.page === "base") {
    for (const [k, v] of Object.entries(page.filters)) if (v) params.set(k, String(v));
  }
  if (record !== null) params.set("record", String(record));
  const path = page.page === "projects" ? "projects" : page.page === "topic" ? `topic/${encodeURIComponent(page.name)}`
    : page.page === "base" ? "base" : "";
  const query = params.toString();
  return `#${path}${query ? `?${query}` : ""}`;
}

// Страница без карточки записи.
export function pageOf(route: Route): Page {
  if (route.page === "home") return { page: "home", q: route.q };
  if (route.page === "topic") return { page: "topic", name: route.name };
  if (route.page === "base") return { page: "base", filters: route.filters };
  return { page: "projects" };
}

export const topicHref = (name: string) => toHash({ page: "topic", name });
export const go = (hash: string) => { location.hash = hash; };
```

- [ ] **Step 2: `src/api.ts` — типы и запросы «Базы»**

После первой строки (`// Запросы к серверу панели …`) вставить:

```ts
import type { BaseFilters } from "./route";
```

Перед строкой `export class ApiError extends Error {` вставить:

```ts
// Раздел «База» (brain/base_views.py).
export type FeedItem = {
  id: number; title: string; source: string; source_title: string; folder: string; updated_at: string;
  topics: string[]; status: "card" | "wait" | "err"; atoms: Atom[]; atoms_total: number;
};
export type Feed = { total: number; knowledge: number; items: FeedItem[] };
export type SourceRow = {
  source: string; title: string; about: string; hint: string; records: number; week: number; nocard: number;
  waiting: number; skipped: number | null; ran: boolean; last_success: string | null; error: string | null;
  silent_days: number | null; usual_days: number | null; quiet: boolean;
};
export type Sources = { items: SourceRow[]; pending: number; batch_limit: number };
```

В объекте `api` после строки ``resetFolder: (key: string) => post<Edit>(`/api/folders/${encodeURIComponent(key)}`, { reset: true }),`` вставить:

```ts
  feed: (f: BaseFilters, offset = 0, signal?: AbortSignal) => request<Feed>(`/api/feed?${feedQuery(f, { offset })}`, { signal }),
  feedTypes: () => request<Record<string, number>>("/api/feed/types"),
  feedMarkdown: (f: BaseFilters) => request<{ markdown: string; total: number; truncated: boolean }>(`/api/feed/markdown?${feedQuery(f)}`),
  sources: () => request<Sources>("/api/sources"),
  startSync: () => post<{ ok: boolean; message: string }>("/api/sync", {}),
```

и перед строкой `function post<T>(path: string, body: unknown): Promise<T> {` вставить:

```ts
function feedQuery(f: BaseFilters, extra: Record<string, number> = {}): string {
  const query = new URLSearchParams();
  for (const [k, v] of Object.entries({ ...f, ...extra })) if (v) query.set(k, String(v));
  return query.toString();
}
```

- [ ] **Step 3: `src/components/SourcesCard.tsx`**

```tsx
import type { SourceRow, Sources, Sync } from "../api";
import { dm, hm, n, plural, RECORDS, sourceColor, words } from "../format";

const running = (s: Sync | null) => s?.state === "sync" || s?.state === "summarize";

function syncLabel(run: Sync | null, starting: boolean): string {
  if (run?.state === "summarize" && run.progress) return `Пересказываю ${run.progress.done} из ${run.progress.total}`;
  if (run?.state === "summarize") return "Пересказываю…";
  if (run?.state === "sync" || starting) return "Забираю новое…";
  return "Синхронизировать сейчас";
}

function ago(iso: string): string {
  const days = (Date.now() - new Date(iso).getTime()) / 864e5;
  if (days < 1 / 24) return "только что";
  if (days < 1) return `${Math.round(days * 24)} ч назад`;
  return `${Math.round(days)} дн. назад`;
}

function State({ s }: { s: SourceRow }) {
  if (!s.records && s.hint) return <span className="hintc">{s.hint}</span>;
  if (s.error) return <><span className="pill bad">ошибка</span><span className="msg">{s.error}</span></>;
  if (!s.ran) return <span className="pill">не запускалась</span>;
  const silence = s.silent_days && s.silent_days >= 1
    ? ` · ${s.quiet ? "тихо" : "записей нет"} ${s.silent_days} дн.${s.usual_days ? `, обычно до ${s.usual_days}` : ""}` : "";
  return <><span className="pill ok">работает</span> <span className="muted">{s.last_success ? ago(s.last_success) : ""}{silence}</span></>;
}

// Источники: строка состояния, кнопка синхронизации и таблица по ссылке «Подробно».
export function SourcesCard({ data, run, starting, onSync }: {
  data: Sources; run: Sync | null; starting: boolean; onSync: () => void;
}) {
  const keys = data.items.map((s) => ({ source: s.source }));
  const working = data.items.filter((s) => s.records > 0).length;
  const errors = data.items.filter((s) => s.error);
  const busy = starting || running(run);
  const runs = Math.ceil(data.pending / data.batch_limit);
  const dot = (s: SourceRow) => `dot ${s.error ? "err" : s.records ? "" : "off"}`.trim();
  return (
    <div className="card glass srccard" id="sources">
      <div className="srcsum">
        <div className="sgroup">
          <div className="dots">{data.items.map((s) => <span key={s.source} className={dot(s)} title={s.title} />)}</div>
          <span className="txt">
            <b>{working} из {data.items.length}</b> {plural(working, ["источник приносит", "источника приносят", "источников приносят"])} записи
            {errors.length > 0 && <> · <span className="warn">ошибка: {errors.map((s) => s.title).join(", ")}</span></>}
            {" · "}{data.pending ? `в очереди пересказа ${words(data.pending, RECORDS)}` : "очередь пересказа пуста"}
            {run?.finished_at && ` · обновлено ${dm(run.finished_at)}, ${hm(run.finished_at)}`}
          </span>
        </div>
        <span className="sp" />
        <button className="btn primary" type="button" id="syncbtn" disabled={busy} onClick={onSync}>{syncLabel(run, starting)}</button>
        <details className="srcdet" id="srcdet">
          <summary>Подробно по источникам</summary>
          <table className="htable">
            <thead><tr><th>Источник</th><th>Состояние</th><th>Записей</th><th className="opt">За неделю</th><th className="opt">Без карточки</th><th className="opt">Ещё идут</th><th className="opt">Пропущено</th></tr></thead>
            <tbody>
              {data.items.map((s) => (
                <tr key={s.source}>
                  <td><span className={dot(s)} style={s.records && !s.error ? { background: sourceColor(keys, s.source) } : undefined} /> {s.title}</td>
                  <td><State s={s} /></td>
                  <td className="num">{n(s.records)}</td>
                  <td className="num opt">{s.week ? `+${n(s.week)}` : "—"}</td>
                  <td className="num opt">{s.nocard ? n(s.nocard) : "—"}</td>
                  <td className="num opt">{s.waiting ? n(s.waiting) : "—"}</td>
                  <td className="num opt">{s.skipped === null ? "—" : n(s.skipped)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="queue">
            {data.pending
              ? `Без карточки ${words(data.pending, RECORDS)}: их разберут ${runs === 1 ? "на следующей синхронизации" : `ближайшие ${runs} синхронизации`} (до ${data.batch_limit} за раз). `
              : "Очередь пересказа пуста. "}
            «Ещё идут» — разговоры, где меньше 30 минут назад что-то происходило. «Пропущено» — файлы без твоих сообщений
            и из исключённых проектов. Синхронизация по расписанию идёт сама; кнопка запускает её сейчас.
          </p>
        </details>
      </div>
    </div>
  );
}
```

- [ ] **Step 4: `src/components/FeedFilters.tsx`**

```tsx
import { useEffect, useRef, useState } from "react";
import type { SourceRow } from "../api";
import { n, sourceColor } from "../format";
import type { BaseFilters } from "../route";

const TYPES: [string, string][] = [["", "Все"], ["decision", "Решения"], ["todo", "Задачи"], ["fix", "Исправления"],
  ["command", "Команды"], ["error", "Ошибки"], ["fact", "Факты"]];
const DAYS: [number, string][] = [[0, "Всё время"], [7, "Неделя"], [30, "Месяц"], [365, "Год"]];
const STATUSES: [string, string][] = [["", "Любой статус"], ["wait", "Без карточки"], ["err", "Ошибка пересказа"]];
const DELAY = 250;

// Фильтры ленты. Слово уходит через 250 мс после последнего нажатия и не копит историю браузера.
export function FeedFilters({ filters, types, topics, sources, onChange }: {
  filters: BaseFilters; types: Record<string, number> | null; topics: { name: string; depth: number }[];
  sources: SourceRow[]; onChange: (next: Partial<BaseFilters>, replace?: boolean) => void;
}) {
  const [q, setQ] = useState(filters.q);
  const sent = useRef(filters.q);
  useEffect(() => { if (filters.q !== sent.current) { sent.current = filters.q; setQ(filters.q); } }, [filters.q]);
  useEffect(() => {
    if (q === sent.current) return;
    const id = setTimeout(() => { sent.current = q; onChange({ q }, true); }, DELAY);
    return () => clearTimeout(id);
  }, [q, onChange]);
  const all = types ? Object.values(types).reduce((a, b) => a + b, 0) : 0;
  const keys = sources.map((s) => ({ source: s.source }));

  return (
    <div className="bfilters">
      <div className="row1">
        <input type="search" id="bq" placeholder="Слово в записи или знании" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Слово в записи или знании" />
        <select id="btopic" aria-label="Тема" value={filters.topic} onChange={(e) => onChange({ topic: e.target.value })}>
          <option value="">Все темы</option>
          {topics.map((t) => <option key={t.name} value={t.name}>{"  ".repeat(t.depth)}{t.name}</option>)}
        </select>
        <div className="seg" role="group" aria-label="Период">
          {DAYS.map(([v, t]) => <button key={v} type="button" aria-pressed={filters.days === v} onClick={() => onChange({ days: v })}>{t}</button>)}
        </div>
      </div>
      <div className="chips" role="group" aria-label="Тип знания">
        {TYPES.map(([v, t]) => (
          <button key={v} type="button" data-type={v} aria-pressed={filters.type === v} onClick={() => onChange({ type: v })}>
            {t}{types && <span className="num">{n(v ? types[v] ?? 0 : all)}</span>}
          </button>
        ))}
      </div>
      <div className="chips" role="group" aria-label="Источник и статус">
        <button type="button" aria-pressed={!filters.source} onClick={() => onChange({ source: "" })}>Все источники</button>
        {sources.filter((s) => s.records > 0).map((s) => (
          <button key={s.source} type="button" data-src={s.source} aria-pressed={filters.source === s.source} onClick={() => onChange({ source: s.source })}>
            <i style={{ background: sourceColor(keys, s.source) }} />{s.title}
          </button>
        ))}
        <span className="gap" />
        {STATUSES.map(([v, t]) => (
          <button key={v} type="button" data-st={v} aria-pressed={filters.status === v} onClick={() => onChange({ status: v })}>{t}</button>
        ))}
      </div>
    </div>
  );
}
```

- [ ] **Step 5: `src/components/FeedCard.tsx`**

```tsx
import { useState } from "react";
import type { FeedItem } from "../api";
import { hm, plural, sourceColor } from "../format";
import { topicHref } from "../route";
import { TYPE_WORD } from "./SearchHero";

const SHOWN = 3;
const KNOWLEDGE: [string, string, string] = ["знание", "знания", "знаний"];

// Запись в ленте «Базы»: название, источник, папка, темы и знания. full — показать все знания (идёт отбор по типу или слову).
export function FeedCard({ item, full, sources, openRecord }: {
  item: FeedItem; full: boolean; sources: { source: string }[]; openRecord: (id: number) => void;
}) {
  const [open, setOpen] = useState(false);
  const shown = full || open ? item.atoms : item.atoms.slice(0, SHOWN);
  const rest = item.atoms.length - shown.length;
  return (
    <article className="rcard glass" data-id={item.id}>
      <button className="rhead" type="button" onClick={() => openRecord(item.id)}>
        <i style={{ background: sourceColor(sources, item.source) }} /><b>{item.title}</b><span className="t">{hm(item.updated_at)}</span>
      </button>
      <div className="rmeta">
        <span>{item.source_title}</span>
        {item.folder && <span>{item.folder}</span>}
        {item.topics.map((t) => <a key={t} href={topicHref(t)}>{t}</a>)}
        {item.status === "wait" && <span className="pill">без карточки</span>}
        {item.status === "err" && <span className="pill bad">ошибка пересказа</span>}
      </div>
      {shown.length > 0 && (
        <ul className="ratoms">
          {shown.map((a, i) => <li key={i}><span className={`ty ${a.type}`}>{TYPE_WORD[a.type] ?? a.type}</span><span>{a.text}</span></li>)}
        </ul>
      )}
      {rest > 0 && <button className="rmore" type="button" onClick={() => setOpen(true)}>ещё {rest} {plural(rest, KNOWLEDGE)}</button>}
    </article>
  );
}
```

- [ ] **Step 6: `src/pages/BasePage.tsx`**

```tsx
import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError, type Feed, type Sources, type Sync, type TopicList } from "../api";
import { FeedCard } from "../components/FeedCard";
import { FeedFilters } from "../components/FeedFilters";
import { SourcesCard } from "../components/SourcesCard";
import type { ToastState } from "../components/Toast";
import { message, n, plural, RECORDS, words } from "../format";
import { toHash, type BaseFilters } from "../route";

const POLL = 3000, START_LIMIT = 20000, WATCH_LIMIT = 30 * 60 * 1000;
const KNOWLEDGE: [string, string, string] = ["знание", "знания", "знаний"];
const running = (s: Sync | null) => s?.state === "sync" || s?.state === "summarize";

function dayLabel(iso: string): string {
  const d = new Date(iso), today = new Date();
  today.setHours(0, 0, 0, 0);
  const day = new Date(d);
  day.setHours(0, 0, 0, 0);
  const diff = Math.round((today.getTime() - day.getTime()) / 864e5);
  if (diff === 0) return "Сегодня";
  if (diff === 1) return "Вчера";
  return d.toLocaleDateString("ru-RU", { day: "numeric", month: "long", ...(d.getFullYear() !== today.getFullYear() && { year: "numeric" }) }).replace(" г.", "");
}

// «База»: источники с синхронизацией и лента всех записей со знаниями, фильтры — в адресе.
export function BasePage({ filters, notify, openRecord }: {
  filters: BaseFilters; notify: (t: ToastState) => void; openRecord: (id: number) => void;
}) {
  const [feed, setFeed] = useState<Feed | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [more, setMore] = useState(false);
  const [types, setTypes] = useState<Record<string, number> | null>(null);
  const [topics, setTopics] = useState<TopicList["all"]>([]);
  const [sources, setSources] = useState<Sources | null>(null);
  const [run, setRun] = useState<Sync | null>(null);
  const [starting, setStarting] = useState(false);
  const watch = useRef<{ baseline: string | null; since: number; saw: boolean } | null>(null);

  const apply = useCallback((next: Partial<BaseFilters>, replace = false) => {
    const hash = toHash({ page: "base", filters: { ...filters, ...next } });
    if (replace) location.replace(hash); else location.hash = hash;
  }, [filters]);

  const loadFeed = useCallback(async (signal?: AbortSignal) => {
    try {
      setFeed(await api.feed(filters, 0, signal));
      setError(null);
    } catch (e) {
      if ((e as Error).name === "AbortError") return;
      // Тема из адреса пропала (переименовали, слили) — сбрасываем её и говорим об этом.
      if (e instanceof ApiError && e.status === 400 && filters.topic && e.message.startsWith("темы")) {
        notify({ text: `Темы «${filters.topic}» нет` });
        location.replace(toHash({ page: "base", filters: { ...filters, topic: "" } }));
        return;
      }
      setError(message(e));
    }
  }, [filters, notify]);
  const loadSources = useCallback(() => api.sources().then(setSources).catch((e) => setError(message(e))), []);

  useEffect(() => {
    const ctl = new AbortController();
    void loadFeed(ctl.signal);
    return () => ctl.abort();
  }, [loadFeed]);
  useEffect(() => {
    void loadSources();
    api.feedTypes().then(setTypes).catch(() => undefined);
    api.topics().then((d) => setTopics(d.all)).catch(() => undefined);
    api.status().then(setRun).catch(() => undefined);
  }, [loadSources]);

  // Пока идёт синхронизация — спрашиваем состояние раз в 3 секунды; закончилась — перечитываем ленту и источники.
  useEffect(() => {
    if (!starting && !running(run)) return;
    const id = setInterval(async () => {
      try {
        const s = await api.status();
        setRun(s);
        const w = watch.current;
        if (w && running(s)) w.saw = true;
        // Задача запустилась, но синхронизация так и не началась — не ждём её полчаса.
        if (w && !w.saw && !running(s) && s.finished_at === w.baseline && Date.now() - w.since > START_LIMIT) {
          watch.current = null;
          setStarting(false);
          notify({ text: "Синхронизация не началась. Проверь задачу расписания или запусти в терминале: brain sync" });
          return;
        }
        if (!running(s) && (!w || s.finished_at !== w.baseline || Date.now() - w.since > WATCH_LIMIT)) {
          watch.current = null;
          setStarting(false);
          void loadSources();
          void loadFeed();
          api.feedTypes().then(setTypes).catch(() => undefined);
        }
      } catch { /* сервер недоступен — повторим на следующем шаге */ }
    }, POLL);
    return () => clearInterval(id);
  }, [starting, run, loadSources, loadFeed, notify]);

  const sync = async () => {
    setStarting(true);
    watch.current = { baseline: run?.finished_at ?? null, since: Date.now(), saw: false };
    try {
      notify({ text: (await api.startSync()).message });
    } catch (e) {
      setStarting(false);
      watch.current = null;
      notify({ text: message(e) });
    }
  };
  const loadMore = async () => {
    if (!feed) return;
    setMore(true);
    try {
      const next = await api.feed(filters, feed.items.length);
      setFeed({ ...feed, items: [...feed.items, ...next.items] });
    } catch (e) {
      notify({ text: `Не получилось догрузить: ${message(e)}` });
    } finally {
      setMore(false);
    }
  };
  const copy = async () => {
    try {
      const md = await api.feedMarkdown(filters);
      await navigator.clipboard.writeText(md.markdown);
      notify({ text: md.truncated ? `Скопированы первые 200 из ${n(md.total)} записей` : `Скопировано: ${words(md.total, RECORDS)}` });
    } catch (e) {
      notify({ text: `Не получилось скопировать: ${message(e)}` });
    }
  };

  const days: [string, Feed["items"]][] = [];
  for (const item of feed?.items ?? []) {
    const label = dayLabel(item.updated_at);
    if (days.length && days[days.length - 1][0] === label) days[days.length - 1][1].push(item);
    else days.push([label, [item]]);
  }
  const keys = (sources?.items ?? []).map((s) => ({ source: s.source }));
  const full = Boolean(filters.type || filters.q);
  const filtered = Object.values(filters).some(Boolean);
  const connected = sources?.items.filter((s) => s.records > 0).length ?? 0;

  return (
    <>
      <header className="phead rise">
        <p className="crumbs">03 / База</p>
        <h1>База</h1>
        <p className="lede">
          {sources ? `${words(sources.items.reduce((s, x) => s + x.records, 0), RECORDS)} из ${words(connected, ["источника", "источников", "источников"])} — весь архив. ` : ""}
          У каждой записи — знания, которые модель из неё вынесла: решения, задачи, исправления, команды.
        </p>
      </header>
      {error && <p className="banner" role="alert">{error}</p>}
      {sources && <SourcesCard data={sources} run={run} starting={starting} onSync={() => void sync()} />}
      <FeedFilters filters={filters} types={types} topics={topics} sources={sources?.items ?? []} onChange={apply} />
      {feed ? (
        <div id="feed">
          <div className="bcount">
            <span>{words(feed.total, RECORDS)}, {words(feed.knowledge, KNOWLEDGE)} — свежие сверху</span>
            {feed.total > 0 && <button className="btn" type="button" id="copy" onClick={() => void copy()}>Скопировать как Markdown</button>}
          </div>
          {days.map(([label, list]) => (
            <div className="day" key={label}>
              <h3>{label}</h3>
              {list.map((item) => <FeedCard key={item.id} item={item} full={full} sources={keys} openRecord={openRecord} />)}
            </div>
          ))}
          {feed.total === 0 && (
            <p className="empty">
              Ничего не нашлось.{" "}
              {filtered && <button className="more inline" type="button" onClick={() => apply({ q: "", topic: "", days: 0, type: "", source: "", status: "" })}>Сбросить фильтры</button>}
            </p>
          )}
          {feed.items.length < feed.total && (
            <button className="more" type="button" id="more" disabled={more} onClick={() => void loadMore()}>
              Показать ещё {Math.min(40, feed.total - feed.items.length)} {plural(Math.min(40, feed.total - feed.items.length), RECORDS)}
            </button>
          )}
        </div>
      ) : !error && <div className="skel" style={{ height: 320, marginTop: 20 }} aria-busy="true" aria-label="Загрузка" />}
      <footer />
    </>
  );
}
```

- [ ] **Step 7: `src/App.tsx` — страница «База», метка синхронизации ведёт в неё**

Строку `import { go, parseHash, toHash, type Page, type Route } from "./route";` заменить на:

```tsx
import { BasePage } from "./pages/BasePage";
import { go, pageOf, parseHash, toHash, type Route } from "./route";
```

Строку, которая начинается с `  const page: Page = route.page === "home"`, заменить на:

```tsx
  const page = pageOf(route);
```

Блок

```tsx
  const toSources = () => {
    setHow({ open: true, step: "sources" });
    if (route.page !== "home") go("#");
  };
```

заменить на:

```tsx
  // Метка синхронизации в шапке ведёт к источникам в «Базе».
  const toSources = () => go("#base");
```

После строки `        {route.page === "projects" && <ProjectsPage />}` вставить:

```tsx
        {route.page === "base" && <BasePage filters={route.filters} notify={setToast} openRecord={openRecord} />}
```

- [ ] **Step 8: `src/components/TopBar.tsx` — «База» становится внутренней вкладкой**

Две строки

```tsx
// «Граф» и «База» пока открывают прежнюю панель в новой вкладке.
const LEGACY: [string, string][] = [["Граф", "/legacy/#graph"], ["База", "/legacy/#records"]];
```

заменить на:

```tsx
// «Граф» пока открывает прежнюю панель в новой вкладке.
const LEGACY: [string, string][] = [["Граф", "/legacy/#graph"]];
```

В кнопке «Проекты» условие `aria-current={page !== "home" ? "page" : undefined}` заменить на `aria-current={page === "projects" || page === "topic" ? "page" : undefined}`. После закрывающей `))}` списка `LEGACY.map(...)` вставить:

```tsx
          <button type="button" aria-current={page === "base" ? "page" : undefined} onClick={() => go("#base")}>База</button>
```

- [ ] **Step 9: Стили раздела — в конец `src/styles/app.css`**

```css
/* ---- Раздел «База» */
.srccard { padding: 0; }
.srcsum { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 16px; padding: 14px 20px; }
.srcsum .sgroup { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; min-width: 0; }
.srcsum .dots { display: flex; gap: 6px; flex: none; }
.srcsum .txt { font-size: 14px; color: var(--ink-muted); }
.srcsum .txt b { color: var(--ink); font-weight: 500; }
.srcsum .txt .warn { color: var(--danger); }
.srcsum .sp { flex: 1; }
.srcdet { width: 100%; }
.srcdet > summary { font-size: 13.5px; font-weight: 500; color: var(--accent-text); }
.htable { width: 100%; margin-top: 12px; border-collapse: collapse; font-size: 14px; }
.htable th { padding: 0 8px 8px; font: 500 11px var(--font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--ink-subtle); text-align: right; border-bottom: 1px solid var(--hair); }
.htable th:first-child, .htable th:nth-child(2) { text-align: left; }
.htable td { padding: 9px 8px; border-bottom: 1px solid var(--hair); text-align: right; vertical-align: top; }
.htable td:first-child, .htable td:nth-child(2) { text-align: left; }
.htable td:first-child { white-space: nowrap; font-weight: 500; }
.htable .num { font-size: 13px; }
.htable .msg { display: block; margin-top: 3px; font-size: 12.5px; color: var(--danger); }
.htable .hintc { font-size: 12.5px; color: var(--ink-muted); }
.htable .muted { color: var(--ink-subtle); font-size: 12.5px; }
.queue { margin: 12px 0 0; font-size: 13px; color: var(--ink-muted); }
.bfilters { display: flex; flex-direction: column; gap: 10px; margin: 20px 0 14px; }
.bfilters .row1 { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
.bfilters input, .bfilters select { height: 34px; padding: 0 12px; border: 1px solid var(--glass-edge); border-radius: var(--r-m); background: var(--glass-strong); font: 400 14px var(--font-body); color: var(--ink); max-width: 100%; }
.bfilters input { width: 300px; }
.bfilters select { width: 240px; }
.bfilters input:focus, .bfilters select:focus { outline: none; border-color: var(--accent); box-shadow: 0 0 0 3px var(--accent-soft); }
.chips { display: flex; flex-wrap: wrap; gap: 4px; }
.chips button { display: inline-flex; align-items: center; gap: 6px; height: 28px; padding: 0 10px; border: 1px solid var(--hair); border-radius: 14px; background: var(--glass); font-size: 13px; color: var(--ink-muted); }
.chips button[aria-pressed="true"] { background: var(--accent-soft); border-color: transparent; color: var(--accent-text); font-weight: 500; }
.chips i { width: 7px; height: 7px; border-radius: 50%; }
.chips .num { font: 400 11px var(--font-mono); color: var(--ink-subtle); }
.chips .gap { width: 12px; }
.bcount { display: flex; justify-content: space-between; align-items: center; gap: 12px; margin-bottom: 8px; font-size: 13.5px; color: var(--ink-muted); }
.day { margin-top: 18px; }
.day h3 { margin-bottom: 6px; font: 500 12px var(--font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--ink-subtle); }
.rcard { padding: 12px 16px; border-radius: var(--r-m); margin-bottom: 8px; min-width: 0; }
.rhead { display: grid; grid-template-columns: 8px minmax(0, 1fr) auto; gap: 10px; align-items: baseline; width: 100%; padding: 0; border: 0; background: none; text-align: left; }
.rhead i { width: 7px; height: 7px; border-radius: 50%; }
.rhead b { font-weight: 500; font-size: 15px; overflow-wrap: anywhere; }
.rhead:hover b { color: var(--accent-text); }
.rhead .t { font: 400 12px var(--font-mono); color: var(--ink-subtle); white-space: nowrap; }
.rmeta { display: flex; flex-wrap: wrap; gap: 4px 10px; margin: 4px 0 0 18px; font-size: 12.5px; color: var(--ink-muted); }
.rmeta a { color: var(--accent-text); text-decoration: none; font-weight: 500; }
.rmeta a:hover { text-decoration: underline; }
.ratoms { margin: 8px 0 0 18px; }
.ratoms li { display: grid; grid-template-columns: 100px minmax(0, 1fr); gap: 10px; padding: 4px 0; font-size: 14px; line-height: 1.45; overflow-wrap: anywhere; }
.ratoms .ty { font: 500 11px var(--font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--ink-subtle); padding-top: 2px; }
.ratoms .ty.todo { color: var(--warning); }
.ratoms .ty.decision { color: var(--accent-text); }
.ratoms .ty.error { color: var(--danger); }
.rmore { margin: 2px 0 0 128px; padding: 0; border: 0; background: none; font-size: 13px; color: var(--accent-text); }
.rmore:hover { text-decoration: underline; }
@media (max-width: 760px) {
  .htable .opt { display: none; }
  .htable td:first-child { white-space: normal; }
  .bfilters input, .bfilters select { width: 100%; }
  .bfilters .seg { flex-wrap: wrap; }
  .bcount { flex-direction: column; align-items: flex-start; }
  .rhead .t { display: none; }
  .ratoms { margin-left: 0; }
  .ratoms li { grid-template-columns: minmax(0, 1fr); gap: 0; }
  .rmore { margin-left: 0; }
}
```

- [ ] **Step 10: Собрать и проверить**

```bash
cd brain/app && perl -e 'alarm shift; exec @ARGV' 120 npm run build && cd ../.. && bin/brain serve --open
```

Если сервер уже запущен значком меню, сначала выйди из значка: порт 8787 занят.

Expected: сборка без ошибок типов. В браузере (только чтение, кнопку синхронизации не нажимать):
1. Вкладка «База» в шапке — внутренняя, без стрелки; «Граф» по-прежнему открывает прежнюю панель.
2. Лента по дням, свежие сверху; у записей — источник, папка, темы ссылками, знания; «Показать ещё» догружает следующие 40.
3. Фильтр «Решения» оставляет у записей только решения, адрес — `#base?type=decision`; «Назад» в браузере возвращает прежний фильтр.
4. Ввод слова фильтрует ленту без новых записей в истории браузера; адрес `#base?q=…` открывает ленту с этим словом.
5. Тема из списка и ссылка на тему в карточке ленты открывают свою страницу; `#base?topic=Нет такой` показывает уведомление и сбрасывает тему.
6. Клик по названию открывает карточку записи поверх ленты (`?record=<id>`).
7. «Скопировать как Markdown» кладёт в буфер ленту с фильтрами.
8. «Подробно» раскрывает таблицу источников; метка синхронизации в шапке ведёт в «Базу».
9. 375px — без горизонтальной прокрутки, колонки таблицы «за неделю», «без карточки», «ещё идут», «пропущено» спрятаны.

Остановить сервер: `Ctrl+C`.

- [ ] **Step 11: Коммит**

```bash
git add brain/app/src brain/app/dist
git commit -m "feat: раздел «База» в панели — лента с фильтрами, источники, синхронизация

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 4: Сквозная проверка и README

**Files:**
- Modify: `brain/app/tests/smoke.mjs`
- Modify: `README.md` (раздел «Панель-приложение (новая)»)

**Interfaces:**
- Consumes: разметку задачи 3: `.tabs button`, `#feed .rcard`, `.rhead`, `[data-type="todo"]`, `.bcount`, `#bq`, `#syncbtn`, `.rp`, `.toast`; тестовую базу `tests/app_fixture.py` (не меняется).
- Produces: `npm run test:smoke` проверяет «Сегодня», «Проекты» и «Базу».

- [ ] **Step 1: Ответ 409 сценарий вызывает сам — не считать его ошибкой**

В `brain/app/tests/smoke.mjs` строку

```js
  page.on("console", (message) => { if (message.type() === "error") failures.push(message.text()); });
```

заменить на:

```js
  // 409 сценарий вызывает сам (синхронизация «не установлена»): браузер пишет такой ответ в консоль как ошибку.
  page.on("console", (message) => {
    if (message.type() === "error" && !/status of 409/.test(message.text())) failures.push(message.text());
  });
```

- [ ] **Step 2: Сценарий «Базы»**

Перед строкой `  // Телефон: без горизонтальной прокрутки.` вставить:

```js
  // «База»: тип знания и слово в адресе, карточка записи и «Назад», синхронизация (ответ сервера подменён).
  await page.locator(".tabs button", { hasText: "База" }).click();
  await page.locator("#feed .rcard").first().waitFor();
  await page.locator('[data-type="todo"]').click();
  await page.locator(".bcount", { hasText: "1 запись" }).waitFor();
  assert.match(await page.locator("#feed").innerText(), /Проверить шрифт на телефоне/);
  await page.locator("#bq").fill("субтитры");
  await page.waitForURL(/q=/);
  await page.locator(".bcount", { hasText: "1 запись" }).waitFor();
  await page.locator("#feed .rhead").first().click();
  await page.locator(".rp h2", { hasText: "Субтитры для рилса" }).waitFor();
  await page.goBack();
  await page.locator(".rp").waitFor({ state: "detached" });
  assert.match(decodeURIComponent(page.url()), /#base\?q=субтитры&type=todo$/);
  await page.route("**/api/sync", (route) => route.fulfill({
    status: 409, contentType: "application/json",
    body: JSON.stringify({ error: "Синхронизация по расписанию не установлена. Запусти в терминале: brain sync" }),
  }));
  await page.locator("#syncbtn").click();
  await page.locator(".toast", { hasText: "не установлена" }).waitFor();
  assert.equal(await page.locator("#syncbtn").isEnabled(), true);
```

- [ ] **Step 3: Прогнать сквозную проверку**

Run: `cd brain/app && perl -e 'alarm shift; exec @ARGV' 300 npm run test:smoke`
Expected: последняя строка `ok`.

- [ ] **Step 4: README**

В разделе «Панель-приложение (новая)» строку

```markdown
- «Граф» и «База» пока открывают прежнюю панель (`/legacy/`), описанную ниже.
```

заменить на:

```markdown
- **База** (`#base`, фильтры в адресе: `#base?type=decision&topic=…`) — весь архив одной лентой: записи по
  дням, у каждой — темы из «Проектов» и знания. Фильтры: слово (все слова — в любом поле записи), тема,
  период, тип знания (решения, задачи, исправления, команды, ошибки, факты — бывшая вкладка «Знания»),
  источник, статус пересказа. «Скопировать как Markdown» отдаёт ленту с фильтрами, до 200 записей.
  Сверху — состояние источников (таблица по ссылке «Подробно») и «Синхронизировать сейчас»: кнопка
  запускает ту же задачу расписания, что значок (`launchctl kickstart`), и показывает прогресс пересказа.
  Метка синхронизации в шапке ведёт сюда.
- «Граф» пока открывает прежнюю панель (`/legacy/`), описанную ниже.
```

В том же разделе «`brain/views.py` и `brain/topic_views.py` (данные для JSON» заменить на «`brain/views.py`, `brain/topic_views.py` и `brain/base_views.py` (данные для JSON», а в строке «- Спеки: …» после `docs/superpowers/specs/2026-12-02-dashboard-projects-design.md` поставить запятую и добавить строку:

```markdown
  `docs/superpowers/specs/2026-12-02-dashboard-base-design.md`.
```

- [ ] **Step 5: Все проверки разом**

```bash
/usr/bin/python3 -m unittest discover -s tests 2>&1 | tail -3
cd brain/app && perl -e 'alarm shift; exec @ARGV' 120 npm run build && git -C ../.. status --short brain/app/dist
```

Expected: `OK` (330 тестов); сборка без ошибок; `git status` по `brain/app/dist` пуст.

- [ ] **Step 6: Коммит**

```bash
git add brain/app/tests/smoke.mjs README.md
git commit -m "test: сквозная проверка раздела «База»; docs: раздел в README

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

## Что остаётся после этапа 3

Из раздела «Открыто» спецификации:

- служебные записи без карточек («Ответь одним словом: ок») стоят в начале ленты — прятать ли записи без карточки по умолчанию;
- счётчики типов знаний — по всей базе (так сейчас) или по текущим фильтрам.

Следующий этап — «Граф»: открыт вопрос, становятся ли узлы-проекты темами фактов.
