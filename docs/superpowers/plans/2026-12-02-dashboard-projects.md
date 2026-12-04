# Панель-приложение, этап 2: раздел «Проекты» — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** вкладка «Проекты» в панели-приложении: список тем фактов с фильтром по виду, страница темы с фактами, записями и историей, правка тем и фактов с «Вернуть», привязка папок к темам.

**Architecture:** Новый модуль `brain/folders.py` решает, к какой теме относится папка (ручное решение из таблицы `topic_folders`, совпадение имени, доля фактов). `brain/topic_views.py` собирает список и страницу темы теми же выборками, что `pages.topic_page` для MCP, и оборачивает функции правки из `facts.py`. Сервер отдаёт их по новым адресам `/api/topics…`, `/api/folders…`. В интерфейсе появляются маршруты в хеше (`#projects`, `#topic/<имя>`, `?record=<id>`), главный экран выносится в `pages/HomePage.tsx`, добавляются `pages/ProjectsPage.tsx` и `pages/TopicPage.tsx` с диалогами правки.

**Tech Stack:** Python 3.9 stdlib, SQLite; React 19.3.1, Vite 8.4.0, TypeScript 7.0.2; Playwright 1.65.1 для сквозной проверки.

Спецификация: `docs/superpowers/specs/2026-12-02-dashboard-projects-design.md`. Этап 1: `docs/superpowers/plans/2026-12-01-dashboard-app.md`.

## Global Constraints

- Python — только стандартная библиотека, системный `/usr/bin/python3` 3.9: в каждом модуле `from __future__ import annotations`, типы через `typing`.
- Тесты Python: `/usr/bin/python3 -m unittest discover -s tests` из корня проекта; после каждой задачи все проходят.
- Тексты MCP (`pages.overview`, `topic_page`, `open_items_page`, `ideas_page`) не меняются ни на символ.
- Правка тем и фактов идёт только через функции `facts.py` (`rename_topic`, `set_parent`, `set_kind`, `merge_topics`, `move_fact`, `set_status`, `reopen`): MCP и терминал видят те же изменения.
- Из панели новые темы не заводятся и вид `self` не назначается.
- Зависимости интерфейса не меняются: `react`, `react-dom` 19.3.1; для разработки — те же, что в `brain/app/package.json`.
- Долгие команды (npm, браузер) — с ограничением по времени: `perl -e 'alarm shift; exec @ARGV' 300 <команда>`.
- Сборка интерфейса `brain/app/dist/` коммитится вместе с исходниками.
- Тексты интерфейса на русском, на «ты». Комментарии в коде на русском.
- Коммиты — `feat: …` на русском, в конце `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Не трогать `data/`, `config.json`, `brain/web/`, команду `brain dashboard`.
- Перед началом: ветка `feat/dashboard-projects` от `feat/knowledge-core` (`git switch -c feat/dashboard-projects`).
- Проверка на настоящей базе — только на копии (`sqlite3` backup в папку сессии) или без действий правки: настоящие факты не менять.

## Карта файлов

| Файл | Задача | За что отвечает |
| --- | --- | --- |
| `brain/folders.py` (новый) | 1 | к какой теме относится папка; ручная привязка, отвязка, сброс |
| `brain/db.py`, `brain/facts.py` (правка) | 1 | таблица `topic_folders`; слияние тем переносит ручные привязки |
| `brain/topic_views.py` (новый) | 2 | список тем, страница темы, обёртки правки для JSON |
| `brain/views.py` (правка) | 2 | «Где шла работа» по темам; порядок источников в состоянии |
| `brain/server.py` (правка) | 3 | адреса `/api/topics…`, `/api/facts/<id>/move`, `/api/folders…` |
| `brain/app/src/route.ts`, `labels.ts` (новые) | 4 | маршруты в хеше; подписи видов и типов |
| `brain/app/src/pages/HomePage.tsx` (новый), `App.tsx` (переписан) | 4 | главный экран отдельной страницей; маршрутизация |
| `brain/app/src/pages/ProjectsPage.tsx` (новый) | 4 | список тем |
| `brain/app/src/pages/TopicPage.tsx` и компоненты правки (новые) | 5 | страница темы, диалоги, меню, строки фактов, записи |
| `tests/test_folders.py`, `tests/test_topic_views.py` (новые) | 1, 2 | тесты привязки и данных |
| `tests/app_fixture.py`, `brain/app/tests/smoke.mjs`, `README.md` (правка) | 6 | сквозная проверка и документация |

---

### Task 1: Привязка папок к темам

**Files:**
- Create: `brain/folders.py`
- Modify: `brain/db.py` (SCHEMA, перед строкой `-- В поиске только актуальные факты.`)
- Modify: `brain/facts.py` (`merge_topics`, перед `DELETE FROM topics`)
- Create: `tests/test_folders.py`

**Interfaces:**
- Consumes: `projects.project_key(project) -> (key, name)`, `facts.find_topic`, `facts.get_or_create_topic(..., parent=)`; из `tests/test_views.py` — `fresh_db()`, `record(conn, ext, updated, title=, project=)`.
- Produces:
  - `folders.SHARE = 0.6`, `folders.MIN_VOTES = 3`;
  - `folders.index(conn) -> Dict[str, {"name": str, "records": List[int]}]` — записи свежие сверху;
  - `folders.roots(conn) -> Dict[int, int]` — тема → её верхняя тема;
  - `folders.links(conn, folders=None) -> Dict[str, {"topic_id": Optional[int], "origin": "manual"|"name"|"facts", "votes": Optional[Tuple[int, int]]}]`;
  - `folders.set_link(conn, key, topic) -> str`, `folders.unlink(conn, key) -> str`, `folders.reset(conn, key) -> str` — `ValueError`, если папки или темы нет;
  - `folders.unlinked(conn) -> List[{"key", "name", "records", "manual"}]` — папки без темы, больше записей выше.

- [ ] **Step 1: Написать падающие тесты**

Создать `tests/test_folders.py`:

```python
"""Тесты привязки папок к темам: /usr/bin/python3 -m unittest tests.test_folders (из корня проекта)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_views import fresh_db, record  # noqa: E402
from brain import facts, folders  # noqa: E402


class FolderCase(unittest.TestCase):
    def setUp(self):
        self.cfg, self.conn = fresh_db()
        self.club = facts.get_or_create_topic(self.conn, "Клуб", "project")
        self.landing = facts.get_or_create_topic(self.conn, "Лендинг клуба", "project", parent="Клуб")
        facts.add_alias(self.conn, self.landing["id"], "club-landing")
        self.reels = facts.get_or_create_topic(self.conn, "Рилсы", "project")
        self.conn.commit()

    def folder(self, name, n, topic=None, facts_each=1):
        """n записей в папке ~/dev/<name>; у каждой facts_each фактов в теме topic."""
        for i in range(n):
            rid = record(self.conn, f"{name}{i}", f"2026-11-2{i % 9}T10:00:00Z", title=f"{name} {i}", project=f"~/dev/{name}")
            for k in range(facts_each if topic else 0):
                facts.add_fact(self.conn, topic["id"], "state", f"{name} {i}.{k}", "2026-11-20T10:00:00Z", "model", record_id=rid)
        self.conn.commit()


class AutoLinkTests(FolderCase):
    def test_name_links_to_the_topic_itself_not_its_root(self):
        self.folder("club-landing", 2)
        self.assertEqual(folders.links(self.conn)["club-landing"],
                         {"topic_id": self.landing["id"], "origin": "name", "votes": None})

    def test_facts_link_to_the_root_topic_when_most_facts_agree(self):
        self.folder("renderer", 3, self.landing)        # 3 факта в части «Клуба»
        link = folders.links(self.conn)["renderer"]
        self.assertEqual((link["topic_id"], link["origin"], link["votes"]), (self.club["id"], "facts", (3, 3)))

    def test_no_link_below_threshold(self):
        self.folder("mixed", 3, self.club)
        rid = record(self.conn, "mixed-x", "2026-11-21T10:00:00Z", project="~/dev/mixed")
        for k in range(3):
            facts.add_fact(self.conn, self.reels["id"], "state", f"рилс {k}", "2026-11-20T10:00:00Z", "model", record_id=rid)
        self.conn.commit()
        self.assertNotIn("mixed", folders.links(self.conn))     # 3 из 6 — меньше 60%
        self.folder("few", 2, self.club)
        self.assertNotIn("few", folders.links(self.conn))       # 2 факта — меньше трёх

    def test_dropped_facts_do_not_vote(self):
        self.folder("noise", 3, self.club)
        for (fid,) in self.conn.execute("SELECT id FROM facts").fetchall():
            facts.set_status(self.conn, fid, "dropped")
        self.assertNotIn("noise", folders.links(self.conn))


class ManualLinkTests(FolderCase):
    def test_manual_link_wins_and_reset_returns_the_rule(self):
        self.folder("club-landing", 2)
        self.assertIn("привязана", folders.set_link(self.conn, "club-landing", "Рилсы"))
        self.assertEqual(folders.links(self.conn)["club-landing"]["topic_id"], self.reels["id"])
        folders.reset(self.conn, "club-landing")
        self.assertEqual(folders.links(self.conn)["club-landing"]["origin"], "name")

    def test_unlinked_folder_is_not_linked_again(self):
        self.folder("club-landing", 2)
        folders.unlink(self.conn, "club-landing")
        self.assertEqual(folders.links(self.conn)["club-landing"], {"topic_id": None, "origin": "manual", "votes": None})
        self.assertEqual(folders.unlinked(self.conn),
                         [{"key": "club-landing", "name": "club-landing", "records": 2, "manual": True}])

    def test_unknown_folder_and_topic_are_errors(self):
        self.folder("club-landing", 1)
        with self.assertRaises(ValueError):
            folders.set_link(self.conn, "nope", "Клуб")
        with self.assertRaises(ValueError):
            folders.set_link(self.conn, "club-landing", "Нет такой")

    def test_merge_moves_manual_links_to_the_target(self):
        self.folder("reels-app", 1)
        folders.set_link(self.conn, "reels-app", "Рилсы")
        facts.merge_topics(self.conn, "Рилсы", "Клуб")
        self.assertEqual(folders.links(self.conn)["reels-app"]["topic_id"], self.club["id"])

    def test_unlinked_lists_folders_without_topic_biggest_first(self):
        self.folder("small", 1)
        self.folder("big", 3)
        self.folder("club-landing", 5)
        self.assertEqual([(f["key"], f["records"], f["manual"]) for f in folders.unlinked(self.conn)],
                         [("big", 3, False), ("small", 1, False)])


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Убедиться, что тесты падают**

Run: `/usr/bin/python3 -m unittest tests.test_folders 2>&1 | tail -3`
Expected: `ImportError: cannot import name 'folders' from 'brain'`.

- [ ] **Step 3: Таблица ручных привязок**

В `brain/db.py` в строке `SCHEMA` перед строкой `-- В поиске только актуальные факты.` вставить:

```sql
-- Ручная привязка папки или репозитория к теме (brain/folders.py). topic_id NULL — отвязана руками,
-- автоматическое правило её больше не привязывает.
CREATE TABLE IF NOT EXISTS topic_folders (
    project_key TEXT PRIMARY KEY,
    topic_id INTEGER,
    updated_at TEXT NOT NULL
);
```

`db.connect` выполняет `SCHEMA` при каждом подключении, поэтому таблица появится и в существующих базах; миграция не нужна.

- [ ] **Step 4: Слияние тем переносит ручные привязки**

В `brain/facts.py` в функции `merge_topics` перед строкой `    conn.execute("DELETE FROM topics WHERE id = ?", (src["id"],))` вставить:

```python
    # Ручные привязки папок к source переходят к target: иначе ссылались бы на удалённую тему.
    conn.execute("UPDATE topic_folders SET topic_id = ? WHERE topic_id = ?", (dst["id"], src["id"]))
```

- [ ] **Step 5: Модуль `brain/folders.py`**

```python
"""Привязка папок и репозиториев к темам фактов.

Папка (ключ projects.project_key: ~/dev/club-landing и vladilenm/club_landing — одна папка) относится к теме:
1. по ручному решению в topic_folders — оно главнее всего; topic_id NULL — «отвязана руками»;
2. по имени: ключ папки совпадает с именем или синонимом темы — к этой самой теме, не к её корню;
3. по фактам: не меньше SHARE фактов о записях папки относятся к одной верхней теме, и их не меньше MIN_VOTES.
Автоматическая привязка не хранится, а считается на лету: это один проход по записям и fact_sources.
Спека: docs/superpowers/specs/2026-12-02-dashboard-projects-design.md.
"""
from __future__ import annotations

import sqlite3
from collections import Counter
from typing import Dict, List, Optional

from . import facts, projects
from .timeutil import now_iso

SHARE, MIN_VOTES = 0.6, 3


def index(conn: sqlite3.Connection) -> Dict[str, dict]:
    """Папки базы: ключ → {"name", "records": [id]} (записи свежие сверху)."""
    out: Dict[str, dict] = {}
    seen: Dict[Optional[str], tuple] = {}
    for rid, project in conn.execute("SELECT id, project FROM records ORDER BY updated_at DESC"):
        if project not in seen:
            seen[project] = projects.project_key(project)
        key, name = seen[project]
        if key:
            out.setdefault(key, {"name": name, "records": []})["records"].append(rid)
    return out


def roots(conn: sqlite3.Connection) -> Dict[int, int]:
    """Тема → её верхняя тема, без запроса на каждый факт."""
    parent = dict(conn.execute("SELECT id, parent_id FROM topics").fetchall())
    out = {}
    for tid in parent:
        cur, seen = tid, set()
        while parent.get(cur) in parent and cur not in seen:
            seen.add(cur)
            cur = parent[cur]
        out[tid] = cur
    return out


def links(conn: sqlite3.Connection, folders: Optional[Dict[str, dict]] = None) -> Dict[str, dict]:
    """Решение по каждой папке, у которой оно есть: ключ → {"topic_id", "origin", "votes"}.
    origin: manual — руками (topic_id None — отвязана), name — по имени, facts — по доле фактов (votes = (за, всего))."""
    folders = folders if folders is not None else index(conn)
    manual = dict(conn.execute("SELECT project_key, topic_id FROM topic_folders").fetchall())
    tops = roots(conn)
    of_record = {rid: key for key, f in folders.items() for rid in f["records"]}
    votes: Dict[str, Counter] = {}
    for rid, tid in conn.execute(
            """SELECT s.record_id, f.topic_id FROM fact_sources s JOIN facts f ON f.id = s.fact_id
               WHERE f.status != 'dropped'"""):
        key = of_record.get(rid)
        if key and tid in tops:
            votes.setdefault(key, Counter())[tops[tid]] += 1
    out: Dict[str, dict] = {}
    for key in folders:
        if key in manual:
            out[key] = {"topic_id": manual[key] if manual[key] in tops else None, "origin": "manual", "votes": None}
            continue
        named = facts.find_topic(conn, key)
        if named is not None:
            out[key] = {"topic_id": named["id"], "origin": "name", "votes": None}
            continue
        v = votes.get(key)
        if v:
            tid, count = v.most_common(1)[0]
            total = sum(v.values())
            if count >= MIN_VOTES and count / total >= SHARE:
                out[key] = {"topic_id": tid, "origin": "facts", "votes": (count, total)}
    return out


def _folder(conn: sqlite3.Connection, key: str) -> str:
    key = (key or "").strip()
    if key not in index(conn):
        raise ValueError(f"папки «{key}» в базе нет")
    return key


def _save(conn: sqlite3.Connection, key: str, topic_id: Optional[int]) -> None:
    conn.execute("INSERT OR REPLACE INTO topic_folders (project_key, topic_id, updated_at) VALUES (?, ?, ?)",
                 (key, topic_id, now_iso()))
    conn.commit()


def set_link(conn: sqlite3.Connection, key: str, topic: str) -> str:
    key = _folder(conn, key)
    t = facts.find_topic(conn, topic)
    if t is None:
        raise ValueError(f"тема не найдена: {topic}")
    _save(conn, key, t["id"])
    return f"Папка {key} привязана к «{t['name']}»"


def unlink(conn: sqlite3.Connection, key: str) -> str:
    key = _folder(conn, key)
    _save(conn, key, None)
    return f"Папка {key} отвязана и больше не привяжется автоматически"


def reset(conn: sqlite3.Connection, key: str) -> str:
    key = _folder(conn, key)
    conn.execute("DELETE FROM topic_folders WHERE project_key = ?", (key,))
    conn.commit()
    return f"Для папки {key} снова действует автоматическая привязка"


def unlinked(conn: sqlite3.Connection) -> List[dict]:
    """Папки без темы, больше записей — выше. manual — отвязана руками (а не просто не нашлась)."""
    folders = index(conn)
    decided = links(conn, folders)
    out = [{"key": k, "name": f["name"], "records": len(f["records"]),
            "manual": decided.get(k, {}).get("origin") == "manual"}
           for k, f in folders.items() if decided.get(k, {}).get("topic_id") is None]
    out.sort(key=lambda f: (-f["records"], f["key"]))
    return out
```

- [ ] **Step 6: Убедиться, что тесты проходят**

Run: `/usr/bin/python3 -m unittest discover -s tests 2>&1 | tail -3`
Expected: `OK`, 9 новых тестов в `tests.test_folders`.

- [ ] **Step 7: Коммит**

```bash
git add brain/folders.py brain/db.py brain/facts.py tests/test_folders.py
git commit -m "feat: привязка папок к темам фактов — автоматически и вручную

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 2: Данные раздела «Проекты»

**Files:**
- Create: `brain/topic_views.py`
- Modify: `brain/views.py` (импорт, `work`, `sync_state`)
- Modify: `tests/test_views.py` (`HomeTests`)
- Create: `tests/test_topic_views.py`

**Interfaces:**
- Consumes: `folders.index`, `folders.links`, `folders.roots`, `folders.set_link`, `folders.unlink`, `folders.reset` (задача 1); `views.fact_json`; `pages._facts`, `pages.open_sorted`, `pages.overdue_days`, `pages.is_stale`, `pages.OPEN_TYPES`; `facts.list_topics`, `facts.find_topic`, `facts.TYPES`; `render.source_name`.
- Produces:
  - `topic_views.topic_list(conn, cfg, now=None) -> {"topics": [TopicCard], "all": [{"name", "kind", "facts", "depth"}], "folders": {"total", "linked", "linked_records"}}`; `TopicCard = {"name", "kind", "facts", "open", "overdue", "parts", "records", "last", "types": {type: count}}`;
  - `topic_views.topic_page(conn, cfg, name, now=None) -> Optional[dict]` с ключами `name, kind, aliases, parent, parts, facts, history, folders, records, from_facts, last`; факт — `views.fact_json` плюс `part, stale, status, closed_at`; папка — `{"key", "name", "origin", "votes", "records", "topic"}`; записи — `{"total", "items": [{"id", "title", "source", "source_title", "folder", "updated_at"}]}`;
  - правка, каждая возвращает `{"message": str, "name": Optional[str]}`: `topic_views.rename_topic(conn, name, new_name)`, `set_parent(conn, name, parent)`, `set_kind(conn, name, kind)`, `merge(conn, name, into)`, `move_fact(conn, fact_id, topic)`, `folder(conn, key, body)`;
  - `views.work` — у элементов новый ключ `"topic": Optional[str]`, папки с темой собраны под верхней темой с ключом `topic:<имя>`;
  - `views.sync_state` — новый ключ `"sources": [ключи источников в порядке connectors.registry()]`.

- [ ] **Step 1: Написать падающие тесты**

Создать `tests/test_topic_views.py`:

```python
"""Тесты раздела «Проекты»: /usr/bin/python3 -m unittest tests.test_topic_views (из корня проекта)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_views import NOW, fresh_db, seed  # noqa: E402
from brain import facts, folders, topic_views, views  # noqa: E402


class TopicCase(unittest.TestCase):
    """«Клуб» из seed (4 факта, записи a и b в папке club-landing) + часть «Лендинг клуба» с синонимом club-landing,
    тема «я» и человек «Иван»."""

    def setUp(self):
        self.cfg, self.conn = fresh_db()
        self.ids, self.a, self.b = seed(self.conn)
        self.landing = facts.get_or_create_topic(self.conn, "Лендинг клуба", "project", parent="Клуб")
        facts.add_alias(self.conn, self.landing["id"], "club-landing")
        self.part_fact = facts.add_fact(self.conn, self.landing["id"], "state", "Лендинг на Next.js", "2026-11-25T10:00:00Z", "model")
        me = facts.get_or_create_topic(self.conn, "Владилен", "self")
        facts.add_fact(self.conn, me["id"], "state", "Пишет курсы", "2026-10-01T10:00:00Z", "model")
        ivan = facts.get_or_create_topic(self.conn, "Иван", "person")
        facts.add_fact(self.conn, ivan["id"], "agreement", "Созвон в среду", "2026-11-26T12:00:00Z", "model")
        self.conn.commit()


class TopicListTests(TopicCase):
    def test_top_topics_with_self_first_then_by_activity(self):
        data = topic_views.topic_list(self.conn, self.cfg, NOW)
        self.assertEqual([t["name"] for t in data["topics"]], ["Владилен", "Клуб", "Иван"])
        club = data["topics"][1]
        self.assertEqual((club["kind"], club["facts"], club["open"], club["overdue"], club["parts"], club["records"]),
                         ("project", 5, 2, 1, 1, 2))
        self.assertEqual(club["types"], {"task": 2, "priority": 1, "decision": 1, "state": 1})
        self.assertEqual(club["last"], "2026-11-27T11:00:00Z")

    def test_all_topics_and_folder_totals(self):
        data = topic_views.topic_list(self.conn, self.cfg, NOW)
        self.assertEqual({t["name"]: t["depth"] for t in data["all"]},
                         {"Владилен": 0, "Иван": 0, "Клуб": 0, "Лендинг клуба": 1})
        self.assertEqual(data["folders"], {"total": 1, "linked": 1, "linked_records": 2})


class TopicPageTests(TopicCase):
    def test_page_by_alias_gives_canonical_name_and_structure(self):
        page = topic_views.topic_page(self.conn, self.cfg, "клуб", NOW)
        self.assertEqual((page["name"], page["kind"], page["parent"]), ("Клуб", "project", None))
        self.assertEqual(page["parts"], [{"name": "Лендинг клуба", "facts": 1}])
        self.assertEqual(list(page["facts"]), ["state", "decision", "task", "priority"])
        self.assertEqual(page["facts"]["state"][0]["part"], "Лендинг клуба")
        self.assertIsNone(page["facts"]["task"][0]["part"])
        self.assertEqual([f["text"] for f in page["facts"]["task"]], ["Выложить пост", "Проверить шрифт"])

    def test_records_come_from_facts_and_linked_folders_without_repeats(self):
        page = topic_views.topic_page(self.conn, self.cfg, "Клуб", NOW)
        self.assertEqual(page["from_facts"], 1)
        self.assertEqual(page["records"]["total"], 2)
        self.assertEqual([r["id"] for r in page["records"]["items"]], [self.a, self.b])
        self.assertEqual(page["records"]["items"][0]["folder"], "club-landing")
        self.assertEqual(page["folders"], [{"key": "club-landing", "name": "club-landing", "origin": "name",
                                            "votes": None, "records": 2, "topic": "Лендинг клуба"}])

    def test_part_page_shows_its_parent_and_folder(self):
        page = topic_views.topic_page(self.conn, self.cfg, "Лендинг клуба", NOW)
        self.assertEqual(page["parent"], "Клуб")
        self.assertEqual([f["key"] for f in page["folders"]], ["club-landing"])

    def test_history_without_noise(self):
        facts.set_status(self.conn, self.ids["open"], "done")
        facts.set_status(self.conn, self.ids["decision"], "dropped")
        page = topic_views.topic_page(self.conn, self.cfg, "Клуб", NOW)
        self.assertEqual([(f["id"], f["status"]) for f in page["history"]], [(self.ids["open"], "done")])

    def test_missing_topic_is_none(self):
        self.assertIsNone(topic_views.topic_page(self.conn, self.cfg, "Нет такой"))


class EditTests(TopicCase):
    def test_rename_and_back(self):
        self.assertEqual(topic_views.rename_topic(self.conn, "Клуб", "Клуб «Незаменимые»")["name"], "Клуб «Незаменимые»")
        self.assertEqual(topic_views.rename_topic(self.conn, "Клуб «Незаменимые»", "Клуб")["name"], "Клуб")

    def test_parent_kind_and_their_undo(self):
        self.assertIn("часть", topic_views.set_parent(self.conn, "Иван", "Клуб")["message"])
        self.assertEqual(topic_views.topic_page(self.conn, self.cfg, "Иван")["parent"], "Клуб")
        topic_views.set_parent(self.conn, "Иван", None)
        self.assertIsNone(topic_views.topic_page(self.conn, self.cfg, "Иван")["parent"])
        topic_views.set_kind(self.conn, "Иван", "area")
        self.assertEqual(facts.find_topic(self.conn, "Иван")["kind"], "area")
        with self.assertRaises(ValueError):
            topic_views.set_kind(self.conn, "Иван", "self")

    def test_merge_returns_target_name(self):
        self.assertEqual(topic_views.merge(self.conn, "Иван", "клуб")["name"], "Клуб")
        self.assertEqual(facts.find_topic(self.conn, "Иван")["name"], "Клуб")

    def test_move_fact_only_to_existing_topic(self):
        self.assertEqual(topic_views.move_fact(self.conn, self.part_fact, "клуб")["name"], "Клуб")
        self.assertEqual(facts.get_fact(self.conn, self.part_fact)["topic_id"], facts.find_topic(self.conn, "Клуб")["id"])
        with self.assertRaises(ValueError):
            topic_views.move_fact(self.conn, self.part_fact, "Новая тема")
        self.assertIsNone(facts.find_topic(self.conn, "Новая тема"))

    def test_folder_link_unlink_reset(self):
        self.assertIn("отвязана", topic_views.folder(self.conn, "club-landing", {"topic": None})["message"])
        self.assertEqual(topic_views.topic_page(self.conn, self.cfg, "Клуб")["records"]["total"], 1)
        topic_views.folder(self.conn, "club-landing", {"topic": "Иван"})
        self.assertEqual([f["key"] for f in topic_views.topic_page(self.conn, self.cfg, "Иван")["folders"]], ["club-landing"])
        topic_views.folder(self.conn, "club-landing", {"reset": True})
        self.assertEqual(folders.links(self.conn)["club-landing"]["origin"], "name")
        with self.assertRaises(ValueError):
            topic_views.folder(self.conn, "club-landing", {})


class WorkByTopicTests(TopicCase):
    def test_week_work_groups_linked_folders_under_their_top_topic(self):
        self.assertEqual(views.work(self.conn, NOW)["items"], [
            {"key": "topic:Клуб", "name": "Клуб", "count": 2, "last_title": "Субтитры для рилса", "topic": "Клуб"}])


if __name__ == "__main__":
    unittest.main()
```

В `tests/test_views.py` в `HomeTests.test_changes_work_and_weekly` заменить ожидание `work`:

```python
        self.assertEqual(self.home["work"], {"records": 2, "projects": 1, "items": [
            {"key": "club-landing", "name": "club-landing", "count": 2, "last_title": "Субтитры для рилса",
             "topic": None}]})
```

и в `HomeTests.test_sources_topics_and_types` заменить последнюю проверку:

```python
        sync = dict(self.home["sync"])
        self.assertEqual(sync.pop("sources")[:2], ["claude_code", "codex"])
        self.assertEqual(sync, {"state": "none", "finished_at": None, "progress": None, "errors": []})
```

- [ ] **Step 2: Убедиться, что тесты падают**

Run: `/usr/bin/python3 -m unittest tests.test_topic_views tests.test_views 2>&1 | grep -E "Error|FAIL" | head -5`
Expected: `ImportError: cannot import name 'topic_views'` и падение двух проверок `HomeTests`.

- [ ] **Step 3: «Где шла работа» по темам и порядок источников в `brain/views.py`**

В импорте `from . import connectors, context, dashboard, facts, health, pages, projects, render, topics` добавить `folders`:

```python
from . import connectors, context, dashboard, facts, folders, health, pages, projects, render, topics
```

Заменить функцию `work` целиком:

```python
def work(conn: sqlite3.Connection, now: Optional[datetime] = None) -> dict:
    """Где шла работа: записи за неделю по темам. Папка, привязанная к теме (brain/folders.py), считается
    за верхнюю тему этой темы; непривязанная папка остаётся со своим именем."""
    links = folders.links(conn)
    tops = folders.roots(conn)
    names = dict(conn.execute("SELECT id, name FROM topics").fetchall())
    groups: Dict[str, dict] = {}
    total = 0
    for r in conn.execute(
            """SELECT project, COALESCE(ai_title, title) AS title FROM records
               WHERE updated_at > ? ORDER BY updated_at DESC""", (_since(WORK_DAYS, now),)):
        total += 1
        key, name = projects.project_key(r["project"])
        if not key:
            continue
        tid = (links.get(key) or {}).get("topic_id")
        topic = names[tops.get(tid, tid)] if tid is not None else None
        group_key = f"topic:{topic}" if topic else key
        group = groups.setdefault(group_key, {"key": group_key, "name": topic or name, "count": 0,
                                              "last_title": r["title"], "topic": topic})
        group["count"] += 1
    items = sorted(groups.values(), key=lambda g: -g["count"])
    return {"records": total, "projects": len(items), "items": items[:WORK_LIMIT]}
```

В функции `sync_state` заменить строку `return {...}` на:

```python
    # sources — порядок источников: по нему интерфейс красит записи на любой странице одинаково.
    return {"state": state, "finished_at": st.get("finished_at"), "progress": st.get("progress"), "errors": errors,
            "sources": [m["source"] for m in connectors.registry()]}
```

- [ ] **Step 4: Модуль `brain/topic_views.py`**

```python
"""Раздел «Проекты» панели-приложения: список тем, страница темы и её правка — структурой для JSON.

Проект — тема фактов; записи к ней приходят через факты и через привязанные папки (brain/folders.py).
Факты на странице — те же выборки, что у pages.topic_page для MCP.
Спека: docs/superpowers/specs/2026-12-02-dashboard-projects-design.md.
"""
from __future__ import annotations

import sqlite3
from collections import Counter, defaultdict
from datetime import datetime
from typing import Dict, List, Optional, Set

from . import facts, folders, pages, render
from .views import fact_json

HISTORY_LIMIT, RECORDS_LIMIT = 20, 300
PANEL_KINDS = ("project", "person", "area")   # «я» из панели не назначается: такая тема на базу одна


def _tree(conn: sqlite3.Connection):
    """Темы деревом, суммы актуальных фактов вместе с частями и дети каждой темы."""
    tree = facts.list_topics(conn)
    total = {t["id"]: t["active"] for t in tree}
    for t in reversed(tree):  # части стоят после родителя: снизу вверх суммы доходят до верхних тем
        if t["parent_id"] in total:
            total[t["parent_id"]] += total[t["id"]]
    children: Dict[int, List[int]] = defaultdict(list)
    for t in tree:
        if t["parent_id"] in total:
            children[t["parent_id"]].append(t["id"])
    return tree, total, children


def _subtree(children: Dict[int, List[int]], tid: int) -> List[int]:
    out, queue = [], [tid]
    while queue:
        x = queue.pop(0)
        if x not in out:
            out.append(x)
            queue += children.get(x, [])
    return out


def _fact_records(conn: sqlite3.Connection) -> Dict[int, Set[int]]:
    """Тема → записи, на которые ссылаются её факты (шум не в счёт)."""
    out: Dict[int, Set[int]] = defaultdict(set)
    for rid, tid in conn.execute(
            """SELECT s.record_id, f.topic_id FROM fact_sources s JOIN facts f ON f.id = s.fact_id
               WHERE f.status != 'dropped'"""):
        out[tid].add(rid)
    return out


def _folder_records(index: Dict[str, dict], links: Dict[str, dict]) -> Dict[int, Set[int]]:
    """Тема → записи привязанных к ней папок."""
    out: Dict[int, Set[int]] = defaultdict(set)
    for key, link in links.items():
        if link["topic_id"] is not None and key in index:
            out[link["topic_id"]].update(index[key]["records"])
    return out


def topic_list(conn: sqlite3.Connection, cfg: dict, now: Optional[datetime] = None) -> dict:
    """Верхние темы с актуальными фактами (тема «я» первой, дальше по последней активности) и все темы для выбора."""
    tree, total, children = _tree(conn)
    index = folders.index(conn)
    links = folders.links(conn, index)
    by_facts, by_folders = _fact_records(conn), _folder_records(index, links)
    active = pages._facts(conn, "f.status = 'active'")
    updated = dict(conn.execute("SELECT id, updated_at FROM records").fetchall())
    cards = []
    for t in tree:
        if t["depth"] or not total[t["id"]]:
            continue
        ids = set(_subtree(children, t["id"]))
        own = [f for f in active if f["topic_id"] in ids]
        open_ = [f for f in own if f["type"] in pages.OPEN_TYPES]
        recs = set().union(*(by_facts[i] | by_folders[i] for i in ids))
        last = max([f["valid_from"] for f in own] + [updated[r] for r in recs if r in updated])
        cards.append({"name": t["name"], "kind": t["kind"], "facts": len(own), "open": len(open_),
                      "overdue": sum(1 for f in open_ if pages.overdue_days(f, now)), "parts": len(children[t["id"]]),
                      "records": len(recs), "last": last, "types": dict(Counter(f["type"] for f in own))})
    cards.sort(key=lambda c: c["last"], reverse=True)
    cards.sort(key=lambda c: c["kind"] != "self")
    linked = [k for k, link in links.items() if link["topic_id"] is not None]
    return {
        "topics": cards,
        "all": [{"name": t["name"], "kind": t["kind"], "facts": total[t["id"]], "depth": t["depth"]} for t in tree],
        "folders": {"total": len(index), "linked": len(linked),
                    "linked_records": sum(len(index[k]["records"]) for k in linked)},
    }


def _fact(conn: sqlite3.Connection, f, home: int, stale_days: int, now: Optional[datetime]) -> dict:
    return dict(fact_json(conn, f, now), part=f["topic_name"] if f["topic_id"] != home else None,
                stale=pages.is_stale(f, now, stale_days), status=f["status"], closed_at=f["closed_at"])


def topic_page(conn: sqlite3.Connection, cfg: dict, name: str, now: Optional[datetime] = None) -> Optional[dict]:
    """Страница темы по имени или синониму; в ответе — каноническое имя. Нет темы — None."""
    t = facts.find_topic(conn, name)
    if t is None:
        return None
    tree, total, children = _tree(conn)
    ids = _subtree(children, t["id"])
    marks = ", ".join("?" * len(ids))
    stale_days = int(cfg["knowledge"]["stale_days"])
    active = pages._facts(conn, f"f.topic_id IN ({marks}) AND f.status = 'active'", ids)
    grouped: Dict[str, list] = {}
    for type_ in facts.TYPES:
        rows = [f for f in active if f["type"] == type_]
        if type_ in pages.OPEN_TYPES:
            rows = pages.open_sorted(rows)
        if rows:
            grouped[type_] = [_fact(conn, f, t["id"], stale_days, now) for f in rows]
    history = pages._facts(conn, f"f.topic_id IN ({marks}) AND f.status NOT IN ('active', 'dropped')", ids,
                           "COALESCE(f.closed_at, f.updated_at) DESC")[:HISTORY_LIMIT]
    index = folders.index(conn)
    links = folders.links(conn, index)
    mine = [k for k, link in links.items() if link["topic_id"] in ids]
    by_facts = _fact_records(conn)
    from_facts = set().union(*(by_facts[i] for i in ids))
    rids = from_facts | {r for k in mine for r in index[k]["records"]}
    rows = conn.execute(
        f"""SELECT id, source, COALESCE(ai_title, title) AS title, project, updated_at FROM records
            WHERE id IN ({", ".join("?" * len(rids))}) ORDER BY updated_at DESC""", list(rids)).fetchall() if rids else []
    folder_of = {r: k for k in index for r in index[k]["records"]}
    parent = facts.get_topic(conn, t["parent_id"]) if t["parent_id"] else None
    names = {x["id"]: x["name"] for x in tree}
    last = max([f["valid_from"] for f in active] + [r["updated_at"] for r in rows[:1]] or [""])
    return {
        "name": t["name"], "kind": t["kind"],
        "aliases": [r[0] for r in conn.execute("SELECT alias FROM topic_aliases WHERE topic_id = ? ORDER BY alias", (t["id"],))],
        "parent": parent["name"] if parent is not None else None,
        "parts": [{"name": x["name"], "facts": total[x["id"]]} for x in tree if x["parent_id"] == t["id"]],
        "facts": grouped,
        "history": [_fact(conn, f, t["id"], stale_days, now) for f in history],
        "folders": [{"key": k, "name": index[k]["name"], "origin": links[k]["origin"], "votes": links[k]["votes"],
                     "records": len(index[k]["records"]), "topic": names[links[k]["topic_id"]]}
                    for k in sorted(mine, key=lambda k: -len(index[k]["records"]))],
        "records": {"total": len(rows), "items": [
            {"id": r["id"], "title": r["title"], "source": r["source"], "source_title": render.source_name(r["source"]),
             "folder": index[folder_of[r["id"]]]["name"] if r["id"] in folder_of else "", "updated_at": r["updated_at"]}
            for r in rows[:RECORDS_LIMIT]]},
        "from_facts": len(from_facts),
        "last": last,
    }


# ---- Правка. Каждая функция возвращает {"message", "name"}: name — каноническое имя темы после действия.
def _name(conn: sqlite3.Connection, name: str) -> str:
    t = facts.find_topic(conn, name)
    if t is None:
        raise ValueError(f"тема не найдена: {name}")
    return t["name"]


def rename_topic(conn: sqlite3.Connection, name: str, new_name) -> dict:
    message = facts.rename_topic(conn, name, str(new_name or ""))
    return {"message": message, "name": _name(conn, str(new_name))}


def set_parent(conn: sqlite3.Connection, name: str, parent) -> dict:
    return {"message": facts.set_parent(conn, name, parent or None), "name": _name(conn, name)}


def set_kind(conn: sqlite3.Connection, name: str, kind) -> dict:
    if kind not in PANEL_KINDS:
        raise ValueError("вид: одно из " + ", ".join(PANEL_KINDS))
    return {"message": facts.set_kind(conn, name, kind), "name": _name(conn, name)}


def merge(conn: sqlite3.Connection, name: str, into) -> dict:
    target = _name(conn, str(into or ""))
    return {"message": facts.merge_topics(conn, name, target), "name": target}


def move_fact(conn: sqlite3.Connection, fact_id, topic) -> dict:
    """Перенос только в существующую тему: новые темы из панели не заводятся."""
    target = _name(conn, str(topic or ""))
    return {"message": facts.move_fact(conn, fact_id, target), "name": target}


def folder(conn: sqlite3.Connection, key: str, body: dict) -> dict:
    """{"topic": имя} — привязать, {"topic": null} — отвязать, {"reset": true} — вернуть автоматику."""
    if body.get("reset"):
        return {"message": folders.reset(conn, key), "name": None}
    if "topic" not in body:
        raise ValueError("нужно topic или reset")
    if body["topic"] is None:
        return {"message": folders.unlink(conn, key), "name": None}
    return {"message": folders.set_link(conn, key, str(body["topic"])), "name": _name(conn, str(body["topic"]))}
```

- [ ] **Step 5: Убедиться, что тесты проходят**

Run: `/usr/bin/python3 -m unittest discover -s tests 2>&1 | tail -3`
Expected: `OK`.

- [ ] **Step 6: Коммит**

```bash
git add brain/topic_views.py brain/views.py tests/test_topic_views.py tests/test_views.py
git commit -m "feat: данные раздела «Проекты» — список тем, страница темы, правка

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 3: Адреса сервера

**Files:**
- Modify: `brain/server.py` (импорты; конец метода `api`; новый метод `api_topics`)
- Modify: `tests/test_server.py` (импорт `urllib.parse`; новый класс `TopicApiTests` перед `class StaticTests`)

**Interfaces:**
- Consumes: всё из задач 1–2; `ServerCase.call(path, method, body, cookie, headers)` из `tests/test_server.py`.
- Produces: `GET /api/topics`, `GET /api/topics/<имя>` (404 — «Такой темы нет»), `POST /api/topics/<имя>/(rename|parent|kind|merge)` с полями `name`/`parent`/`kind`/`into`, `POST /api/facts/<id>/move` `{"topic"}`, `GET /api/folders` → `{"items": [...]}`, `POST /api/folders/<ключ>` `{"topic": имя|null}` или `{"reset": true}`. Ответ правки: `{"ok": true, "message", "name"}`. Ошибки функций правки — 400 с их текстом.

- [ ] **Step 1: Написать падающие тесты**

В `tests/test_server.py` после строки `import urllib.error` добавить `import urllib.parse`. Перед строкой `class StaticTests(ServerCase):` вставить:

```python
class TopicApiTests(ServerCase):
    def path(self, name, tail=""):
        return "/api/topics/" + urllib.parse.quote(name, safe="") + tail

    def test_list_and_page(self):
        status, body, _ = self.call("/api/topics")
        self.assertEqual((status, [t["name"] for t in body["topics"]]), (200, ["Клуб"]))
        self.assertEqual(self.call("/api/topics", cookie=False)[0], 401)
        status, body, _ = self.call(self.path("клуб"))
        self.assertEqual((status, body["name"]), (200, "Клуб"))
        self.assertEqual(self.call(self.path("Нет такой"))[0], 404)

    def test_name_with_slash(self):
        conn = db.connect(self.cfg["db_path"])
        facts.add_fact(conn, facts.get_or_create_topic(conn, "Коворк/Код", "project")["id"], "state", "Есть",
                       "2026-11-20T10:00:00Z", "model")
        conn.commit()
        conn.close()
        self.assertEqual(self.call(self.path("Коворк/Код"))[1]["name"], "Коворк/Код")

    def test_rename_and_back_and_errors(self):
        status, body, _ = self.call(self.path("Клуб", "/rename"), "POST", {"name": "Клуб 2"})
        self.assertEqual((status, body["ok"], body["name"]), (200, True, "Клуб 2"))
        self.assertEqual(self.call(self.path("Клуб 2", "/rename"), "POST", {"name": "Клуб"})[1]["name"], "Клуб")
        status, body, _ = self.call(self.path("Клуб", "/rename"), "POST", {"name": ""})
        self.assertEqual(status, 400)
        self.assertIn("имя", body["error"])
        self.assertEqual(self.call(self.path("Клуб", "/kind"), "POST", {"kind": "self"})[0], 400)
        self.assertEqual(self.call(self.path("Клуб", "/merge"), "POST", {"into": "Клуб"},
                                   headers={"Origin": "http://evil.example"})[0], 403)

    def test_move_fact_to_missing_topic_is_400(self):
        status, body, _ = self.call(f"/api/facts/{self.ids['open']}/move", "POST", {"topic": "Новая"})
        self.assertEqual(status, 400)
        self.assertIn("не найдена", body["error"])

    def test_folders_list_link_and_reset(self):
        self.assertEqual([f["key"] for f in self.call("/api/folders")[1]["items"]], ["club-landing"])
        status, body, _ = self.call("/api/folders/club-landing", "POST", {"topic": "Клуб"})
        self.assertEqual((status, body["name"]), (200, "Клуб"))
        self.assertEqual(self.call("/api/folders")[1]["items"], [])
        self.call("/api/folders/club-landing", "POST", {"reset": True})
        self.assertEqual([f["key"] for f in self.call("/api/folders")[1]["items"]], ["club-landing"])
        self.assertEqual(self.call("/api/folders/nope", "POST", {"reset": True})[0], 400)
```

- [ ] **Step 2: Убедиться, что тесты падают**

Run: `/usr/bin/python3 -m unittest tests.test_server.TopicApiTests 2>&1 | tail -3`
Expected: `FAILED (failures=5)` — все адреса отвечают 404.

- [ ] **Step 3: Подключить адреса**

В `brain/server.py`:

```python
from urllib.parse import parse_qs, unquote, urlsplit

from . import dashboard, db, folders, topic_views, views
```

В методе `api` заменить последнюю строку перед `finally:` — `            raise ApiError(404, "Нет такого адреса")` — на:

```python
            return self.api_topics(conn, method, path)
```

и сразу после метода `api` (перед `def read_json`) добавить:

```python
    # Раздел «Проекты»: темы, их правка и привязка папок. Имя темы и ключ папки в адресе — encodeURIComponent.
    TOPIC_EDITS = {"rename": (topic_views.rename_topic, "name"), "parent": (topic_views.set_parent, "parent"),
                   "kind": (topic_views.set_kind, "kind"), "merge": (topic_views.merge, "into")}

    def api_topics(self, conn: sqlite3.Connection, method: str, path: str) -> dict:
        if method == "GET" and path == "/api/topics":
            return topic_views.topic_list(conn, self.app.cfg)
        m = re.fullmatch(r"/api/topics/([^/]+)", path)
        if method == "GET" and m:
            page = topic_views.topic_page(conn, self.app.cfg, unquote(m.group(1)))
            if page is None:
                raise ApiError(404, "Такой темы нет")
            return page
        m = re.fullmatch(r"/api/topics/([^/]+)/(rename|parent|kind|merge)", path)
        if method == "POST" and m:
            func, field = self.TOPIC_EDITS[m.group(2)]
            return dict(func(conn, unquote(m.group(1)), self.read_json().get(field)), ok=True)
        m = re.fullmatch(r"/api/facts/(\d+)/move", path)
        if method == "POST" and m:
            return dict(topic_views.move_fact(conn, int(m.group(1)), self.read_json().get("topic")), ok=True)
        if method == "GET" and path == "/api/folders":
            return {"items": folders.unlinked(conn)}
        m = re.fullmatch(r"/api/folders/([^/]+)", path)
        if method == "POST" and m:
            return dict(topic_views.folder(conn, unquote(m.group(1)), self.read_json()), ok=True)
        raise ApiError(404, "Нет такого адреса")
```

- [ ] **Step 4: Убедиться, что тесты проходят**

Run: `/usr/bin/python3 -m unittest discover -s tests 2>&1 | tail -3`
Expected: `OK`, в `tests.test_server` 23 теста.

- [ ] **Step 5: Коммит**

```bash
git add brain/server.py tests/test_server.py
git commit -m "feat: адреса сервера для тем, правки и привязки папок

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 4: Маршруты, главный экран отдельной страницей и список тем

**Files:**
- Create: `brain/app/src/route.ts`, `brain/app/src/labels.ts`, `brain/app/src/pages/HomePage.tsx`, `brain/app/src/pages/ProjectsPage.tsx`
- Replace: `brain/app/src/App.tsx`, `brain/app/src/api.ts`, `brain/app/src/format.ts`, `brain/app/src/components/TopBar.tsx`
- Modify: `brain/app/src/components/SearchHero.tsx`, `brain/app/src/components/Activity.tsx`, `brain/app/src/styles/app.css` (в конец)
- Modify (сборкой): `brain/app/dist/`

**Interfaces:**
- Consumes: адреса задачи 3.
- Produces:
  - `route.ts`: `type Page`, `type Route`, `parseHash(hash) -> Route`, `toHash(page, record=null) -> string`, `topicHref(name)`, `go(hash)`;
  - `labels.ts`: `KIND`, `FACT_TYPES`, `STATUS_WORD`, `FACTS`, `PARTS`;
  - `api.ts`: типы `TopicCard`, `TopicList`, `TopicFact`, `FolderLink`, `RecordRow`, `TopicPage`, `FreeFolder`, `Edit`; методы `api.topics`, `topic`, `renameTopic`, `setParent`, `setKind`, `mergeTopic`, `moveFact`, `folders`, `linkFolder`, `resetFolder`; `setStatus` принимает `"done" | "active" | "wrong" | "dropped"`; у `Sync` поле `sources`, у элементов `Home.work.items` поле `topic`;
  - `format.ts`: `message(e)`, `monthName(iso)`;
  - `HomePage({ sync, query, how, onHow, notify, openRecord })`, `ProjectsPage()`, `TopBar({ sync, page, onSync })`, `SearchHero({ home, query?, onOpen })`.

- [ ] **Step 1: `src/route.ts`**

```ts
// Адрес страницы — в хеше: пусто или #?q=… — «Сегодня», #projects — список тем, #topic/<имя> — тема.
// ?record=<id> в конце любого из них открывает карточку записи поверх страницы.
export type Page = { page: "home"; q: string } | { page: "projects" } | { page: "topic"; name: string };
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
  const topic = /^topic\/(.+)$/.exec(path);
  if (topic) return { page: "topic", name: decodeURIComponent(topic[1]), record };
  return { page: "home", q: params.get("q") ?? "", record };
}

export function toHash(page: Page, record: number | null = null): string {
  const params = new URLSearchParams();
  if (page.page === "home" && page.q) params.set("q", page.q);
  if (record !== null) params.set("record", String(record));
  const path = page.page === "projects" ? "projects" : page.page === "topic" ? `topic/${encodeURIComponent(page.name)}` : "";
  const query = params.toString();
  return `#${path}${query ? `?${query}` : ""}`;
}

export const topicHref = (name: string) => toHash({ page: "topic", name });
export const go = (hash: string) => { location.hash = hash; };
```

- [ ] **Step 2: `src/labels.ts`**

```ts
// Подписи видов тем и типов фактов, общие для списка и страницы темы.
import type { Forms } from "./format";

export const KIND: Record<string, [string, string]> = {
  project: ["Проект", "Проекты"], person: ["Человек", "Люди"], area: ["Область", "Области"], self: ["О тебе", "О тебе"],
};
// Порядок как у facts.TYPES; цвет — та же палитра, что у полосы «Факты по типам» на главном экране.
export const FACT_TYPES: { type: string; title: string; color: string }[] = [
  { type: "state", title: "Состояние", color: "--s1" }, { type: "decision", title: "Решения", color: "--s2" },
  { type: "task", title: "Задачи", color: "--s3" }, { type: "agreement", title: "Договорённости", color: "--s4" },
  { type: "priority", title: "Приоритеты", color: "--s6" }, { type: "idea", title: "Идеи", color: "--s5" },
];
export const STATUS_WORD: Record<string, string> = {
  done: "выполнено", cancelled: "отменено", replaced: "заменён", wrong: "ошибка",
};
export const FACTS: Forms = ["факт", "факта", "фактов"];
export const PARTS: Forms = ["часть", "части", "частей"];
```

- [ ] **Step 3: `src/api.ts` — заменить файл целиком**

```ts
// Запросы к серверу панели и формы его ответов (brain/views.py).
export type Fact = {
  id: number; topic: string; type: string; text: string; valid_from: string;
  due: string | null; overdue_days: number; age_days: number; records: number[];
};
export type Change = {
  id: number; topic: string; text: string; kind: "replaced" | "done" | "cancelled" | "decision";
  old_text: string | null; at: string;
};
export type Source = {
  source: string; title: string; about: string; records: number; week: number;
  error: string | null; silent_days: number | null;
};
export type Sync = {
  state: string; finished_at: string | null;
  progress: { done: number; total: number; current: string | null } | null;
  errors: { source: string; error: string }[];
  sources: string[];
};
export type Home = {
  generated_at: string;
  counts: { sources_on: number; sources_all: number; records: number; knowledge: number; facts: number; topics: number };
  attention: { overdue: Fact[]; open: Fact[]; stale: Fact[]; priorities: Fact[] };
  changes: { total: number; items: Change[] };
  work: { records: number; projects: number; items: { key: string; name: string; count: number; last_title: string; topic: string | null }[] };
  weekly: { week: string; count: number }[];
  sources: Source[];
  week_topics: string[];
  fact_types: { type: string; title: string; count: number }[];
  topics: { total: number; kinds: Record<string, number>; top: { name: string; kind: string; total: number }[] };
  sync: Sync;
};
export type Atom = { type: string; text: string };
export type SearchItem = {
  id: number; title: string; source: string; source_title: string; project: string; updated_at: string; atom: Atom | null;
};
export type SearchResult = { total: number; capped: boolean; items: SearchItem[] };
export type RecordCard = {
  id: number; source: string; source_title: string; title: string; project: { key: string; name: string } | null;
  location: string | null; started_at: string | null; updated_at: string; summary: string | null;
  questions: string[]; keywords: string[]; atoms: Atom[];
  facts: { id: number; topic: string; type: string; text: string; status: string }[];
  similar: { id: number; source: string; title: string; updated_at: string; score: number }[];
  preview: string; body_len: number;
};
export type SearchParams = { q: string; type: string; days: number; source: string };

// Раздел «Проекты» (brain/topic_views.py).
export type TopicCard = {
  name: string; kind: string; facts: number; open: number; overdue: number; parts: number; records: number;
  last: string; types: Record<string, number>;
};
export type TopicList = {
  topics: TopicCard[];
  all: { name: string; kind: string; facts: number; depth: number }[];
  folders: { total: number; linked: number; linked_records: number };
};
export type TopicFact = Fact & { part: string | null; stale: boolean; status: string; closed_at: string | null };
export type FolderLink = {
  key: string; name: string; origin: "manual" | "name" | "facts"; votes: [number, number] | null; records: number; topic: string;
};
export type RecordRow = { id: number; title: string; source: string; source_title: string; folder: string; updated_at: string };
export type TopicPage = {
  name: string; kind: string; aliases: string[]; parent: string | null;
  parts: { name: string; facts: number }[];
  facts: Record<string, TopicFact[]>;
  history: TopicFact[];
  folders: FolderLink[];
  records: { total: number; items: RecordRow[] };
  from_facts: number; last: string;
};
export type FreeFolder = { key: string; name: string; records: number; manual: boolean };
export type Edit = { ok: boolean; message: string; name: string | null };

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit, retry = true): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, { credentials: "same-origin", ...init });
  } catch (e) {
    if ((e as Error).name === "AbortError") throw e;
    throw new ApiError(0, "Сервер остановлен. Открой базу из значка в меню.");
  }
  // База занята синхронизацией: одна повторная попытка.
  if (res.status === 503 && retry) {
    await new Promise((done) => setTimeout(done, 800));
    return request<T>(path, init, false);
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(res.status, (data as { error?: string }).error || `Ошибка ${res.status}`);
  return data as T;
}

export const api = {
  home: () => request<Home>("/api/home"),
  status: () => request<Sync>("/api/status"),
  search: (p: SearchParams, signal?: AbortSignal) => {
    const query = new URLSearchParams({ q: p.q });
    if (p.type) query.set("type", p.type);
    if (p.days) query.set("days", String(p.days));
    if (p.source) query.set("source", p.source);
    return request<SearchResult>(`/api/search?${query}`, { signal });
  },
  record: (id: number) => request<RecordCard>(`/api/records/${id}`),
  setStatus: (id: number, status: "done" | "active" | "wrong" | "dropped") =>
    post<{ ok: boolean; message: string }>(`/api/facts/${id}/status`, { status }),
  topics: () => request<TopicList>("/api/topics"),
  topic: (name: string) => request<TopicPage>(topicPath(name)),
  renameTopic: (name: string, to: string) => post<Edit>(topicPath(name, "rename"), { name: to }),
  setParent: (name: string, parent: string | null) => post<Edit>(topicPath(name, "parent"), { parent }),
  setKind: (name: string, kind: string) => post<Edit>(topicPath(name, "kind"), { kind }),
  mergeTopic: (name: string, into: string) => post<Edit>(topicPath(name, "merge"), { into }),
  moveFact: (id: number, topic: string) => post<Edit>(`/api/facts/${id}/move`, { topic }),
  folders: () => request<{ items: FreeFolder[] }>("/api/folders"),
  linkFolder: (key: string, topic: string | null) => post<Edit>(`/api/folders/${encodeURIComponent(key)}`, { topic }),
  resetFolder: (key: string) => post<Edit>(`/api/folders/${encodeURIComponent(key)}`, { reset: true }),
};

function post<T>(path: string, body: unknown): Promise<T> {
  return request<T>(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
}

const topicPath = (name: string, action?: string) => `/api/topics/${encodeURIComponent(name)}${action ? `/${action}` : ""}`;
```

- [ ] **Step 4: `src/format.ts` — заменить файл целиком**

```ts
// Числа, склонения и даты по-русски.
import { ApiError } from "./api";

const nf = new Intl.NumberFormat("ru-RU");
export const n = (x: number) => nf.format(x);

export type Forms = [string, string, string];

export function plural(x: number, [one, few, many]: Forms): string {
  const a = Math.abs(x) % 100;
  const b = a % 10;
  if (a > 10 && a < 20) return many;
  if (b === 1) return one;
  return b >= 2 && b <= 4 ? few : many;
}

export const words = (x: number, forms: Forms) => `${n(x)} ${plural(x, forms)}`;

// «2026-12-02» без времени — полдень, чтобы дата не съехала на день в часовых поясах западнее UTC.
const date = (iso: string) => new Date(/^\d{4}-\d\d-\d\d$/.test(iso) ? `${iso}T12:00:00` : iso);
export const dm = (iso: string) => date(iso).toLocaleDateString("ru-RU", { day: "numeric", month: "short" }).replace(".", "");
export const hm = (iso: string) => date(iso).toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" });

// Цвет источника — по его месту в списке источников главного экрана.
export function sourceColor(sources: { source: string }[], key: string): string {
  const i = sources.findIndex((s) => s.source === key);
  return `var(--s${(Math.max(i, 0) % 7) + 1})`;
}

export const RECORDS: Forms = ["запись", "записи", "записей"];

// Текст ошибки для уведомления: у ответа сервера — его сообщение.
export const message = (e: unknown) => (e instanceof ApiError ? e.message : "Не получилось загрузить данные");

// «ноябрь 2026» — заголовок группы записей по месяцам.
export const monthName = (iso: string) => date(iso).toLocaleDateString("ru-RU", { month: "long", year: "numeric" }).replace(" г.", "");
```

- [ ] **Step 5: `src/pages/HomePage.tsx` — главный экран из прежнего `App.tsx`**

```tsx
import { useCallback, useEffect, useRef, useState } from "react";
import { api, type Fact, type Home, type Sync } from "../api";
import type { AttTab } from "../App";
import { Activity } from "../components/Activity";
import { AttentionCard } from "../components/AttentionCard";
import { ChangesCard } from "../components/ChangesCard";
import { HowItWorks, type HowState } from "../components/HowItWorks";
import { SearchHero } from "../components/SearchHero";
import { StatStrip } from "../components/StatStrip";
import type { ToastState } from "../components/Toast";
import { message } from "../format";

function Skeleton() {
  return (
    <div aria-busy="true" aria-label="Загрузка">
      <div className="skel" style={{ height: 180, marginTop: 44 }} />
      <div className="skel" style={{ height: 56, marginTop: 28 }} />
      <div className="skel" style={{ height: 320, marginTop: 28 }} />
    </div>
  );
}

// «Сегодня»: поиск, показатели, задачи, изменения, активность и устройство базы.
export function HomePage({ sync, query, how, onHow, notify, openRecord }: {
  sync: Sync | null; query: string; how: HowState; onHow: (state: HowState) => void;
  notify: (toast: ToastState) => void; openRecord: (id: number) => void;
}) {
  const [home, setHome] = useState<Home | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<AttTab>("overdue");
  const picked = useRef(false);

  const load = useCallback(async () => {
    try {
      const data = await api.home();
      setHome(data);
      setError(null);
      if (!picked.current) {
        picked.current = true;
        setTab(data.attention.overdue.length ? "overdue" : "open");
      }
    } catch (e) {
      setError(message(e));
    }
  }, []);

  // Первая загрузка и каждая закончившаяся синхронизация.
  const finished = sync?.finished_at ?? null;
  useEffect(() => { void load(); }, [load, finished]);

  // Сервер недоступен — пробуем снова раз в 5 секунд.
  useEffect(() => {
    if (!error) return;
    const id = setInterval(() => { void load(); }, 5000);
    return () => clearInterval(id);
  }, [error, load]);

  // «Готово»: задача сразу уходит из списка; не получилось — возвращаем и говорим об этом.
  const closeTask = async (fact: Fact) => {
    const without = (list: Fact[]) => list.filter((f) => f.id !== fact.id);
    setHome((h) => h && {
      ...h, attention: { ...h.attention, overdue: without(h.attention.overdue), open: without(h.attention.open), stale: without(h.attention.stale) },
    });
    try {
      await api.setStatus(fact.id, "done");
      notify({
        text: "Задача закрыта",
        action: {
          label: "Вернуть",
          run: () => {
            api.setStatus(fact.id, "active").catch((e) => notify({ text: `Не получилось вернуть задачу: ${message(e)}` })).finally(() => void load());
          },
        },
      });
    } catch (e) {
      notify({ text: `Не получилось закрыть задачу: ${message(e)}` });
      void load();
    }
  };
  const toChanges = () => document.getElementById("changes")?.scrollIntoView({ behavior: "smooth", block: "center" });

  return (
    <>
      {error && <p className="banner" role="alert">{error}</p>}
      {home ? (
        <>
          <SearchHero home={home} query={query} onOpen={openRecord} />
          <StatStrip home={home} tab={tab} onTab={setTab} onWeek={toChanges} />
          <div className="section rise">
            <div className="sec-head"><h2>Сейчас</h2></div>
            <div className="grid cols-2-1">
              <AttentionCard attention={home.attention} tab={tab} onTab={setTab} onDone={closeTask} />
              <ChangesCard changes={home.changes} />
            </div>
          </div>
          <Activity home={home} />
          <HowItWorks home={home} open={how.open} step={how.step} onChange={onHow} />
          <footer />
        </>
      ) : (
        !error && <Skeleton />
      )}
    </>
  );
}
```

- [ ] **Step 6: `src/pages/ProjectsPage.tsx`**

```tsx
import { useEffect, useState } from "react";
import { api, type TopicCard, type TopicList } from "../api";
import { dm, message, n, plural, RECORDS, words } from "../format";
import { FACT_TYPES, FACTS, KIND, PARTS } from "../labels";
import { go, topicHref } from "../route";

const FILTERS: [string, string][] = [["all", "Все"], ["project", "Проекты"], ["person", "Люди"], ["area", "Области"]];
const norm = (s: string) => s.toLowerCase().replace(/ё/g, "е");

function Split({ types }: { types: Record<string, number> }) {
  return (
    <div className="split">
      {FACT_TYPES.filter((t) => types[t.type]).map((t) => (
        <i key={t.type} style={{ flex: types[t.type], background: `var(${t.color})` }} title={`${t.title}: ${types[t.type]}`} />
      ))}
    </div>
  );
}

function Card({ topic }: { topic: TopicCard }) {
  return (
    <button type="button" className={`pcard glass${topic.kind === "self" ? " self" : ""}`} onClick={() => go(topicHref(topic.name))}>
      <div>
        <span className="kind">{KIND[topic.kind]?.[0] ?? topic.kind}{topic.parts > 0 && ` · ${words(topic.parts, PARTS)}`}</span>
        <h3>{topic.name}</h3>
      </div>
      <div className="nums">
        <span><b>{n(topic.facts)}</b> {plural(topic.facts, FACTS)}</span>
        {topic.open > 0 && <span><b>{topic.open}</b> в работе</span>}
        {topic.overdue > 0 && <span className="pill bad">{topic.overdue} просрочено</span>}
        {topic.records > 0 && <span><b>{n(topic.records)}</b> {plural(topic.records, RECORDS)}</span>}
      </div>
      <Split types={topic.types} />
      <div className="foot"><span>последнее — {dm(topic.last)}</span></div>
    </button>
  );
}

// «Проекты»: верхние темы фактов — проекты, люди, области; тема «о тебе» первой.
export function ProjectsPage() {
  const [data, setData] = useState<TopicList | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [kind, setKind] = useState("all");
  const [q, setQ] = useState("");

  useEffect(() => {
    api.topics().then((d) => { setData(d); setError(null); }).catch((e) => setError(message(e)));
  }, []);

  if (error) return <p className="banner" role="alert">{error}</p>;
  if (!data) return <div className="skel" style={{ height: 320, marginTop: 44 }} aria-busy="true" aria-label="Загрузка" />;
  const count = (k: string) => data.topics.filter((t) => k === "all" || t.kind === k).length;
  const shown = data.topics.filter((t) => (kind === "all" || t.kind === kind) && (!q || norm(t.name).includes(norm(q))));
  const f = data.folders;

  return (
    <>
      <header className="phead rise">
        <p className="crumbs">02 / Проекты</p>
        <h1>Проекты</h1>
        <p className="lede">
          {words(data.topics.length, ["тема", "темы", "тем"])} с актуальными фактами: проекты, люди и области.
          К темам привязано {f.linked} из {words(f.total, ["папки", "папок", "папок"])} — {words(f.linked_records, RECORDS)}.
        </p>
      </header>
      <div className="ptools">
        <div className="seg" role="group" aria-label="Вид темы">
          {FILTERS.map(([k, name]) => (
            <button key={k} type="button" aria-pressed={kind === k} onClick={() => setKind(k)}>{name}<span className="num">{count(k)}</span></button>
          ))}
        </div>
        <input type="search" id="pq" placeholder="Найти тему" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Найти тему" />
        <span className="hint">свежие сверху</span>
      </div>
      <div className="tlegend">
        {FACT_TYPES.map((t) => <span key={t.type}><i style={{ background: `var(${t.color})` }} />{t.title}</span>)}
      </div>
      <div className="pgrid" id="pgrid">
        {shown.map((t) => <Card key={t.name} topic={t} />)}
        {shown.length === 0 && <p className="empty">Таких тем нет.</p>}
      </div>
      <footer />
    </>
  );
}
```

- [ ] **Step 7: `src/App.tsx` — заменить файл целиком**

Страница темы появится в задаче 5; до неё адрес `#topic/…` показывает пустую страницу.

```tsx
import { useCallback, useEffect, useState } from "react";
import { api, type Sync } from "./api";
import type { HowState } from "./components/HowItWorks";
import { RecordPanel } from "./components/RecordPanel";
import { Toast, type ToastState } from "./components/Toast";
import { TopBar } from "./components/TopBar";
import { HomePage } from "./pages/HomePage";
import { ProjectsPage } from "./pages/ProjectsPage";
import { go, parseHash, toHash, type Page, type Route } from "./route";

export type AttTab = "overdue" | "open" | "stale" | "priorities";
export type Step = "sources" | "records" | "facts" | "topics";

export function App() {
  const [route, setRoute] = useState<Route>(() => parseHash(location.hash));
  const [sync, setSync] = useState<Sync | null>(null);
  const [how, setHow] = useState<HowState>({ open: false, step: null });
  const [toast, setToast] = useState<ToastState | null>(null);
  const closeToast = useCallback(() => setToast(null), []);

  useEffect(() => {
    const onHash = () => { setRoute(parseHash(location.hash)); };
    addEventListener("hashchange", onHash);
    return () => removeEventListener("hashchange", onHash);
  }, []);
  // Новая страница — сверху; открытие и закрытие карточки записи прокрутку не трогают.
  const pageKey = route.page === "topic" ? `topic:${route.name}` : route.page;
  useEffect(() => { scrollTo(0, 0); }, [pageKey]);

  // Состояние синхронизации — раз в 30 секунд, на любой странице: метка в шапке и перечитывание «Сегодня».
  useEffect(() => {
    let alive = true;
    const tick = () => api.status().then((s) => { if (alive) setSync(s); }).catch(() => undefined);
    void tick();
    const id = setInterval(tick, 30000);
    return () => { alive = false; clearInterval(id); };
  }, []);

  const page: Page = route.page === "home" ? { page: "home", q: route.q } : route.page === "projects" ? { page: "projects" } : { page: "topic", name: route.name };
  const openRecord = (id: number) => go(toHash(page, id));
  const closeRecord = () => {
    history.replaceState(null, "", location.pathname + location.search + toHash(page));
    setRoute({ ...route, record: null });
  };
  const toSources = () => {
    setHow({ open: true, step: "sources" });
    if (route.page !== "home") go("#");
  };

  return (
    <>
      <TopBar sync={sync} page={route.page} onSync={toSources} />
      <main className="wrap">
        {route.page === "home" && (
          <HomePage sync={sync} query={route.q} how={how} onHow={setHow} notify={setToast} openRecord={openRecord} />
        )}
        {route.page === "projects" && <ProjectsPage />}
      </main>
      {route.record !== null && (
        <RecordPanel id={route.record} sources={(sync?.sources ?? []).map((source) => ({ source }))} onClose={closeRecord} onOpen={openRecord} />
      )}
      {toast && <Toast {...toast} onClose={closeToast} />}
    </>
  );
}
```

- [ ] **Step 8: Шапка, поиск из адреса, ссылка на тему в «Где шла работа»**

`src/components/TopBar.tsx` — заменить файл целиком:

```tsx
import { useEffect, useState } from "react";
import type { Sync } from "../api";
import { dm, hm, plural } from "../format";
import { go, type Route } from "../route";
import { Icon } from "./Icon";

// «Граф» и «База» пока открывают прежнюю панель в новой вкладке.
const LEGACY: [string, string][] = [["Граф", "/legacy/#graph"], ["База", "/legacy/#records"]];
const THEME_KEY = "brain.theme";

function syncLabel(sync: Sync): string {
  if (sync.state === "sync" || sync.state === "summarize") return "Идёт синхронизация";
  if (!sync.finished_at) return "Синхронизации ещё не было";
  return `${dm(sync.finished_at)}, ${hm(sync.finished_at)}`;
}

export function TopBar({ sync, page, onSync }: { sync: Sync | null; page: Route["page"]; onSync: () => void }) {
  const [theme, setTheme] = useState<string | null>(() => localStorage.getItem(THEME_KEY));

  useEffect(() => {
    if (theme) document.documentElement.dataset.theme = theme;
  }, [theme]);

  const toggle = () => {
    const dark = theme ? theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
    const next = dark ? "light" : "dark";
    localStorage.setItem(THEME_KEY, next);
    setTheme(next);
  };
  const errors = sync?.errors.length ?? 0;

  return (
    <header className="top">
      <div className="wrap">
        <span className="brand">Второй мозг</span>
        <nav className="tabs" aria-label="Разделы">
          <button type="button" aria-current={page === "home" ? "page" : undefined} onClick={() => go("#")}>Сегодня</button>
          <button type="button" aria-current={page !== "home" ? "page" : undefined} onClick={() => go("#projects")}>Проекты</button>
          {LEGACY.map(([name, href]) => (
            <a key={href} className="tablink" href={href} target="_blank" rel="noopener" title="Откроется прежняя панель">
              {name}<Icon name="out" />
            </a>
          ))}
        </nav>
        <span className="sp" />
        {sync && (
          <button className="chip" type="button" id="sync" onClick={onSync} title="Когда обновлялись данные и состояние источников">
            <span className={`dot${errors ? " err" : ""}`} />
            {syncLabel(sync)}
            {errors > 0 && <span className="warn"> · {errors} {plural(errors, ["ошибка", "ошибки", "ошибок"])}</span>}
          </button>
        )}
        <button className="chip" type="button" id="theme" onClick={toggle}>Тема</button>
      </div>
    </header>
  );
}
```

В `src/components/SearchHero.tsx` заменить строки

```tsx
export function SearchHero({ home, onOpen }: { home: Home; onOpen: (id: number) => void }) {
  const [q, setQ] = useState("");
```

на

```tsx
export function SearchHero({ home, query = "", onOpen }: { home: Home; query?: string; onOpen: (id: number) => void }) {
  const [q, setQ] = useState(query);
```

и сразу после строки `  const text = q.trim();` вставить:

```tsx

  // Запрос пришёл из адреса (#?q=…, кнопка «Найти упоминания» на странице темы) — сразу ищем.
  useEffect(() => {
    if (!query) return;
    setQ(query);
    setOpen(true);
    input.current?.focus();
  }, [query]);
```

В `src/components/Activity.tsx` после первой строки импорта добавить `import { topicHref } from "../route";` и заменить строку

```tsx
                <div><b>{p.name}</b><span>{p.last_title}</span></div>
```

на

```tsx
                <div><b>{p.topic ? <a className="plink" href={topicHref(p.topic)}>{p.name}</a> : p.name}</b><span>{p.last_title}</span></div>
```

- [ ] **Step 9: Стили раздела — в конец `src/styles/app.css`**

```css
/* ---- Раздел «Проекты» */
.phead .crumbs { margin: 0; font: 500 12px var(--font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--ink-subtle); }
.phead .crumbs a, .phead .lede a { color: var(--accent-text); text-decoration: none; }
.phead .crumbs a:hover, .phead .lede a:hover { text-decoration: underline; }
.phead .lede { max-width: 70ch; }
.ptools { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; margin-bottom: 16px; }
.ptools input { height: 34px; width: 260px; padding: 0 12px; border: 1px solid var(--glass-edge); border-radius: var(--r-m); background: var(--glass-strong); font: 400 14px var(--font-body); color: var(--ink); }
.ptools input:focus { outline: none; border-color: var(--accent); box-shadow: 0 0 0 3px var(--accent-soft); }
.ptools .hint { margin-left: auto; }
.tlegend { display: flex; flex-wrap: wrap; gap: 4px 16px; margin: 0 0 14px; font-size: 13px; color: var(--ink-muted); }
.tlegend i { display: inline-block; width: 9px; height: 9px; margin-right: 6px; border-radius: 2px; }
.pgrid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 14px; }
.pcard { display: flex; flex-direction: column; gap: 8px; padding: 16px 18px; border-radius: var(--r-l); text-align: left; cursor: pointer; transition: border-color 120ms; }
.pcard:hover { border-color: var(--line-strong); }
.pcard.self { grid-column: 1 / -1; flex-direction: row; align-items: center; gap: 18px; }
.pcard .kind { font: 500 11px var(--font-mono); letter-spacing: .07em; text-transform: uppercase; color: var(--ink-subtle); }
.pcard h3 { font: 400 22px/1.2 var(--font-display); letter-spacing: -.005em; }
.pcard .nums { display: flex; flex-wrap: wrap; gap: 4px 12px; font-size: 13px; color: var(--ink-muted); }
.pcard .nums b { font-weight: 500; color: var(--ink); }
.pcard .split { display: flex; gap: 2px; height: 6px; margin-top: auto; }
.pcard .split i { border-radius: 2px; min-width: 3px; }
.pcard .foot { font-size: 12.5px; color: var(--ink-subtle); }
.pcard.self .split { width: 220px; margin: 0; }
a.plink { color: inherit; text-decoration: none; }
a.plink:hover { color: var(--accent-text); text-decoration: underline; }

.thead { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; flex-wrap: wrap; }
.thead h1 { margin-top: 8px; }
.tmeta { display: flex; flex-wrap: wrap; gap: 6px 14px; margin-top: 8px; font-size: 13.5px; color: var(--ink-muted); }
.tmeta b { font-weight: 500; color: var(--ink); }
.parts { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 12px; }
.parts button { height: 28px; padding: 0 11px; border: 1px solid var(--hair); border-radius: 14px; background: var(--glass); font-size: 13px; color: var(--ink-muted); }
.parts button:hover { color: var(--ink); border-color: var(--line-strong); }
.parts button span { margin-left: 6px; font: 400 11px var(--font-mono); color: var(--ink-subtle); }
.btn { display: inline-flex; align-items: center; gap: 6px; height: 34px; padding: 0 14px; border: 1px solid var(--glass-edge); border-radius: var(--r-m); background: var(--glass-strong); font: 500 14px var(--font-body); color: var(--ink); }
.btn:hover { border-color: var(--line-strong); }
.btn:disabled { opacity: .5; cursor: default; }
.btn.primary { background: var(--accent); border-color: var(--accent); color: var(--color-on-accent); }
.btn.danger { background: var(--danger-soft); border-color: transparent; color: var(--danger); }
.menu { position: relative; }
.menu-pop { position: absolute; right: 0; top: calc(100% + 6px); z-index: 25; min-width: 230px; padding: 4px; border: 1px solid var(--glass-edge); border-radius: var(--r-m); background: var(--glass-strong); -webkit-backdrop-filter: var(--frost); backdrop-filter: var(--frost); box-shadow: var(--shadow-pop); }
.menu-pop button { display: block; width: 100%; padding: 8px 10px; border: 0; border-radius: var(--r-s); background: none; text-align: left; font: 400 14px var(--font-body); color: var(--ink); }
.menu-pop button:hover { background: var(--accent-soft); }
.menu-pop button.danger { color: var(--danger); }
.menu-pop hr { margin: 4px 0; border: 0; border-top: 1px solid var(--hair); }
.cols-1-1 { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 16px; align-items: start; }
.stack { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
.fact { display: grid; grid-template-columns: minmax(0, 1fr) auto auto; gap: 2px 8px; padding: 10px 0; border-top: 1px solid var(--hair); }
.fact:first-child { border-top: 0; padding-top: 2px; }
.fold-body .fact:first-child { padding-top: 10px; }
.fact p { font-size: 14.5px; line-height: 1.45; }
.dots { width: 30px; height: 30px; border: 0; border-radius: 50%; background: none; color: var(--ink-subtle); font: 700 16px/1 var(--font-body); }
.dots:hover { background: var(--hair); color: var(--ink); }
.fact .menu-pop { min-width: 210px; }
.part { font: 500 11px var(--font-mono); letter-spacing: .05em; text-transform: uppercase; color: var(--accent-text); }
.more.inline { margin: 0; padding: 0; }
.folders { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; margin-bottom: 12px; }
.folder { display: inline-flex; align-items: center; gap: 6px; height: 28px; padding: 0 4px 0 10px; border: 1px solid var(--hair); border-radius: 14px; background: var(--glass); font: 400 12.5px var(--font-mono); color: var(--ink); }
.folder small { font: 400 12px var(--font-body); color: var(--ink-subtle); }
.folder button { width: 22px; height: 22px; border: 0; border-radius: 50%; background: none; color: var(--ink-subtle); }
.folder button:hover { background: var(--danger-soft); color: var(--danger); }
.addf { height: 28px; padding: 0 11px; border: 1px dashed var(--line-strong); border-radius: 14px; background: none; font-size: 13px; color: var(--accent-text); }
.note { font-size: 13px; color: var(--ink-muted); }
.month { margin: 14px 0 4px; font: 500 12px var(--font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--ink-subtle); }
.rec { display: grid; grid-template-columns: 8px minmax(0, 1fr) auto; gap: 10px; align-items: baseline; width: 100%; padding: 7px 0; border: 0; border-top: 1px solid var(--hair); background: none; text-align: left; }
.rec:hover b { color: var(--accent-text); }
.rec i { width: 7px; height: 7px; border-radius: 50%; }
.rec b { font-weight: 500; font-size: 14.5px; }
.rec span { font: 400 12px var(--font-mono); color: var(--ink-subtle); white-space: nowrap; }
.rec small { display: block; margin-top: 2px; font-size: 12.5px; color: var(--ink-muted); }
.dialog-wrap { position: fixed; inset: 0; z-index: 40; display: grid; place-items: center; background: rgba(14, 11, 20, .34); }
.dialog { width: min(480px, calc(100vw - 32px)); padding: 22px 24px; border-radius: var(--r-l); background: var(--glass-strong); border: 1px solid var(--glass-edge); -webkit-backdrop-filter: var(--frost); backdrop-filter: var(--frost); box-shadow: var(--shadow-pop); }
.dialog h2 { font: 400 24px/1.25 var(--font-display); }
.dialog > p { margin-top: 8px; font-size: 14.5px; color: var(--ink-muted); }
.dialog input { width: 100%; height: 38px; margin-top: 14px; padding: 0 12px; border: 1px solid var(--line-strong); border-radius: var(--r-m); background: var(--surface); font: 400 15px var(--font-body); color: var(--ink); }
.dialog .derr { margin-top: 8px; font-size: 13.5px; color: var(--danger); }
.dlist { max-height: 260px; overflow-y: auto; margin-top: 8px; }
.dlist button { display: flex; justify-content: space-between; gap: 12px; width: 100%; padding: 8px 10px; border: 0; border-radius: var(--r-s); background: none; text-align: left; font: 400 14.5px var(--font-body); color: var(--ink); }
.dlist button:hover, .dlist button.on { background: var(--accent-soft); }
.dlist small { color: var(--ink-subtle); font: 400 12px var(--font-mono); white-space: nowrap; }
.dialog .row { display: flex; justify-content: flex-end; gap: 8px; margin-top: 18px; }
@media (max-width: 980px) {
  .cols-1-1 { grid-template-columns: minmax(0, 1fr); }
  .pcard.self { flex-direction: column; align-items: flex-start; }
  .pcard.self .split { width: 100%; }
}
@media (max-width: 640px) { .ptools input { width: 100%; } .ptools .hint { display: none; } }
```

- [ ] **Step 10: Собрать и проверить**

```bash
cd brain/app && perl -e 'alarm shift; exec @ARGV' 120 npm run build && cd ../.. && bin/brain serve --open
```

Expected: сборка без ошибок типов. В браузере:
1. «Сегодня» выглядит как раньше; вкладка «Проекты» в шапке — внутренняя, без стрелки.
2. `#projects` показывает список тем: «о тебе» первой, фильтр по виду и поиск работают.
3. Адрес `#?q=рилс` открывает «Сегодня» с этим запросом в поиске.
4. Карточка записи с главного экрана открывается по адресу `#?record=<id>`, «Назад» в браузере её закрывает.
5. Старый адрес `#record/<id>` по-прежнему открывает карточку.

Остановить сервер: `Ctrl+C`.

- [ ] **Step 11: Коммит**

```bash
git add brain/app/src brain/app/dist
git commit -m "feat: маршруты панели, главный экран отдельной страницей, список тем

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 5: Страница темы и правка

**Files:**
- Create: `brain/app/src/components/Dialog.tsx`, `Menu.tsx`, `TopicPicker.tsx`, `FactRow.tsx`, `TopicRecords.tsx`
- Create: `brain/app/src/pages/TopicPage.tsx`
- Modify: `brain/app/src/App.tsx` (импорт и строка маршрута темы)
- Modify (сборкой): `brain/app/dist/`

**Interfaces:**
- Consumes: всё из задачи 4.
- Produces: `Dialog({ title, text?, onClose, children })`, `Confirm({ title, text, ok, onOk, onClose })`, `Prompt({ title, text, value, ok, onOk: (value) => Promise<void>, onClose })` — ошибка `onOk` показывается в окне; `Menu({ label, title, className?, items })`, `type MenuItem`; `TopicPicker({ title, text, exclude, ok, danger?, onPick, onClose })`; `FactRow({ fact, done, actions })`, `type FactActions`; `TopicRecords({ page, sources, notify, openRecord, reload })`; `TopicPage({ name, sources, notify, openRecord })`.

- [ ] **Step 1: `src/components/Dialog.tsx`**

```tsx
import { useEffect, useState, type ReactNode } from "react";

// Окно поверх страницы: Esc и клик по затемнению закрывают его.
export function Dialog({ title, text, onClose, children }: {
  title: string; text?: ReactNode; onClose: () => void; children: ReactNode;
}) {
  useEffect(() => {
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    document.addEventListener("keydown", key);
    return () => document.removeEventListener("keydown", key);
  }, [onClose]);
  return (
    <div className="dialog-wrap" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="dialog" role="dialog" aria-modal="true" aria-label={title}>
        <h2>{title}</h2>
        {text && <p>{text}</p>}
        {children}
      </div>
    </div>
  );
}

// Подтверждение необратимого действия.
export function Confirm({ title, text, ok, onOk, onClose }: {
  title: string; text: ReactNode; ok: string; onOk: () => void; onClose: () => void;
}) {
  return (
    <Dialog title={title} text={text} onClose={onClose}>
      <div className="row">
        <button className="btn" type="button" onClick={onClose}>Отмена</button>
        <button className="btn danger" type="button" onClick={onOk}>{ok}</button>
      </div>
    </Dialog>
  );
}

// Ввод одной строки с ошибкой от сервера: окно не закрывается, пока действие не удалось.
export function Prompt({ title, text, value, ok, onOk, onClose }: {
  title: string; text: ReactNode; value: string; ok: string; onOk: (value: string) => Promise<void>; onClose: () => void;
}) {
  const [draft, setDraft] = useState(value);
  const [error, setError] = useState<string | null>(null);
  const submit = async () => {
    try { await onOk(draft.trim()); } catch (e) { setError((e as Error).message); }
  };
  return (
    <Dialog title={title} text={text} onClose={onClose}>
      <input id="dname" autoFocus value={draft} onChange={(e) => { setDraft(e.target.value); setError(null); }}
        onKeyDown={(e) => { if (e.key === "Enter") void submit(); }} aria-label={title} />
      {error && <p className="derr" role="alert">{error}</p>}
      <div className="row">
        <button className="btn" type="button" onClick={onClose}>Отмена</button>
        <button className="btn primary" type="button" onClick={() => void submit()}>{ok}</button>
      </div>
    </Dialog>
  );
}
```

- [ ] **Step 2: `src/components/Menu.tsx`**

```tsx
import { useEffect, useRef, useState, type ReactNode } from "react";

export type MenuItem = { label: string; run: () => void; danger?: boolean } | "sep";

// Кнопка с выпадающим списком действий; закрывается кликом мимо и по Esc.
export function Menu({ label, title, className = "btn", items }: {
  label: ReactNode; title: string; className?: string; items: MenuItem[];
}) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const outside = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", outside);
    document.addEventListener("keydown", key);
    return () => { document.removeEventListener("mousedown", outside); document.removeEventListener("keydown", key); };
  }, [open]);
  return (
    <div className="menu" ref={box}>
      <button className={className} type="button" aria-label={title} title={title} aria-expanded={open} onClick={() => setOpen(!open)}>{label}</button>
      {open && (
        <div className="menu-pop" role="menu">
          {items.map((item, i) => item === "sep" ? <hr key={i} /> : (
            <button key={item.label} type="button" role="menuitem" className={item.danger ? "danger" : ""}
              onClick={() => { setOpen(false); item.run(); }}>{item.label}</button>
          ))}
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 3: `src/components/TopicPicker.tsx`**

```tsx
import { useEffect, useState, type ReactNode } from "react";
import { api, type TopicList } from "../api";
import { message, words } from "../format";
import { FACTS } from "../labels";
import { Dialog } from "./Dialog";

// Выбор темы с поиском: перенос факта, родитель, слияние. Список — все темы базы, части с отступом.
export function TopicPicker({ title, text, exclude, ok, danger = false, onPick, onClose }: {
  title: string; text: ReactNode; exclude: string[]; ok: string; danger?: boolean;
  onPick: (name: string) => void; onClose: () => void;
}) {
  const [all, setAll] = useState<TopicList["all"] | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [chosen, setChosen] = useState<string | null>(null);
  useEffect(() => { api.topics().then((d) => setAll(d.all)).catch((e) => setFailed(message(e))); }, []);
  const norm = (s: string) => s.toLowerCase().replace(/ё/g, "е");
  const list = (all ?? []).filter((t) => !exclude.includes(t.name) && norm(t.name).includes(norm(q)));

  return (
    <Dialog title={title} text={text} onClose={onClose}>
      <input id="tq" autoFocus placeholder="Название темы" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Найти тему" />
      {failed && <p className="derr" role="alert">{failed}</p>}
      <ul className="dlist">
        {list.map((t) => (
          <li key={t.name}>
            <button type="button" className={t.name === chosen ? "on" : ""} style={{ paddingLeft: 10 + t.depth * 14 }}
              onClick={() => setChosen(t.name)} onDoubleClick={() => onPick(t.name)}>
              <span>{t.name}</span><small>{words(t.facts, FACTS)}</small>
            </button>
          </li>
        ))}
        {all && list.length === 0 && <li className="empty">Таких тем нет.</li>}
      </ul>
      <div className="row">
        <button className="btn" type="button" onClick={onClose}>Отмена</button>
        <button className={`btn ${danger ? "danger" : "primary"}`} type="button" disabled={!chosen} onClick={() => chosen && onPick(chosen)}>{ok}</button>
      </div>
    </Dialog>
  );
}
```

- [ ] **Step 4: `src/components/FactRow.tsx`**

```tsx
import type { TopicFact } from "../api";
import { dm } from "../format";
import { Icon } from "./Icon";
import { Menu } from "./Menu";

export type FactActions = {
  onDone: (fact: TopicFact) => void; onMove: (fact: TopicFact) => void;
  onWrong: (fact: TopicFact) => void; onNoise: (fact: TopicFact) => void; openRecord: (id: number) => void;
};

function Due({ fact }: { fact: TopicFact }) {
  if (!fact.due) return null;
  return fact.overdue_days
    ? <span className="pill bad">срок {dm(fact.due)}, на {fact.overdue_days} дн.</span>
    : <span className="pill">срок {dm(fact.due)}</span>;
}

// Факт на странице темы: пометка части, срок, «Готово» у задач и договорённостей, меню правки.
export function FactRow({ fact, done, actions }: { fact: TopicFact; done: boolean; actions: FactActions }) {
  return (
    <div className="fact" data-fact={fact.id}>
      <div>
        <p>{fact.text}</p>
        <div className="meta">
          {fact.part && <span className="part">{fact.part}</span>}
          <Due fact={fact} />
          {fact.stale && <span className="pill">давно без движения</span>}
          <span>№{fact.id} · {dm(fact.valid_from)}</span>
          {fact.records.length > 0 && (
            <button className="more inline" type="button" onClick={() => actions.openRecord(fact.records[0])}>запись</button>
          )}
        </div>
      </div>
      {done ? (
        <button className="check" type="button" data-done={fact.id} aria-label="Готово" title="Готово" onClick={() => actions.onDone(fact)}>
          <Icon name="check" />
        </button>
      ) : <span />}
      <Menu label="⋯" title="Действия с фактом" className="dots" items={[
        { label: "Перенести в другую тему…", run: () => actions.onMove(fact) },
        { label: "Это ошибка…", run: () => actions.onWrong(fact) },
        { label: "Это шум — убрать", run: () => actions.onNoise(fact) },
      ]} />
    </div>
  );
}
```

- [ ] **Step 5: `src/components/TopicRecords.tsx`**

```tsx
import { useEffect, useState } from "react";
import { api, type FolderLink, type FreeFolder, type TopicPage } from "../api";
import { dm, message, monthName, RECORDS, sourceColor, words } from "../format";
import { go, toHash } from "../route";
import { Dialog } from "./Dialog";
import type { ToastState } from "./Toast";

const STEP = 12;

function why(f: FolderLink, topic: string): string {
  const base = f.origin === "manual" ? "привязана вручную" : f.origin === "name" ? "имя совпадает с темой"
    : `${f.votes?.[0]} из ${f.votes?.[1]} фактов о теме`;
  return f.topic !== topic ? `${base} · ${f.topic}` : base;
}

function FolderDialog({ onPick, onClose }: { onPick: (f: FreeFolder) => void; onClose: () => void }) {
  const [items, setItems] = useState<FreeFolder[] | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  useEffect(() => { api.folders().then((d) => setItems(d.items)).catch((e) => setFailed(message(e))); }, []);
  return (
    <Dialog title="Привязать папку" text="Записи из папки появятся на странице темы. Здесь папки и репозитории без темы, больше записей — выше." onClose={onClose}>
      {failed && <p className="derr" role="alert">{failed}</p>}
      <ul className="dlist">
        {(items ?? []).map((f) => (
          <li key={f.key}><button type="button" onClick={() => onPick(f)}><span>{f.name}</span><small>{words(f.records, RECORDS)}{f.manual ? " · отвязана" : ""}</small></button></li>
        ))}
        {items && items.length === 0 && <li className="empty">Все папки уже привязаны к темам.</li>}
      </ul>
      <div className="row"><button className="btn" type="button" onClick={onClose}>Отмена</button></div>
    </Dialog>
  );
}

// Записи темы: привязанные папки (с причиной и отвязкой) и записи по месяцам, свежие сверху.
export function TopicRecords({ page, sources, notify, openRecord, reload }: {
  page: TopicPage; sources: string[]; notify: (t: ToastState) => void; openRecord: (id: number) => void; reload: () => Promise<void>;
}) {
  const [limit, setLimit] = useState(STEP);
  const [picking, setPicking] = useState(false);
  const colors = sources.map((source) => ({ source }));

  const change = async (action: () => Promise<unknown>, text: string, undo: () => Promise<unknown>) => {
    try {
      await action();
      await reload();
      notify({ text, action: { label: "Вернуть", run: () => { undo().then(reload).catch((e) => notify({ text: `Не получилось вернуть: ${message(e)}` })); } } });
    } catch (e) {
      notify({ text: `Не получилось: ${message(e)}` });
    }
  };
  const unlink = (f: FolderLink) => change(() => api.linkFolder(f.key, null), `Папка ${f.name} отвязана`,
    () => (f.origin === "manual" ? api.linkFolder(f.key, f.topic) : api.resetFolder(f.key)));
  const link = (f: FreeFolder) => {
    setPicking(false);
    void change(() => api.linkFolder(f.key, page.name), `Папка ${f.name} привязана к «${page.name}»`,
      () => (f.manual ? api.linkFolder(f.key, null) : api.resetFolder(f.key)));
  };

  const items = page.records.items.slice(0, limit);
  const months: [string, typeof items][] = [];
  for (const r of items) {
    const m = monthName(r.updated_at);
    if (months.length && months[months.length - 1][0] === m) months[months.length - 1][1].push(r);
    else months.push([m, [r]]);
  }
  const hidden = page.records.items.length - items.length;

  return (
    <div className="section rise" id="t-records">
      <div className="sec-head"><h2>Записи</h2></div>
      <div className="card glass">
        <div className="card-head">
          <h3>Записи по теме</h3>
          <button className="link" type="button" id="mentions" onClick={() => go(toHash({ page: "home", q: page.name }))}>Найти упоминания в архиве →</button>
        </div>
        <div className="folders">
          {page.folders.map((f) => (
            <span className="folder" key={f.key} title={why(f, page.name)}>
              {f.name} <small>{f.records} · {why(f, page.name)}</small>
              <button type="button" data-unlink={f.key} aria-label={`Отвязать папку ${f.name}`} onClick={() => void unlink(f)}>✕</button>
            </span>
          ))}
          <button className="addf" type="button" id="addf" onClick={() => setPicking(true)}>+ Привязать папку</button>
        </div>
        <p className="note">
          {page.from_facts ? `${words(page.from_facts, RECORDS)} — источники фактов темы` : "Факты темы не ссылаются на записи"}
          {page.folders.length > 0 && ", остальные — из привязанных папок"}. Записи из Notion, Telegram и почты попадают сюда только через факты.
        </p>
        {items.length === 0 && <p className="empty">Привязанных записей нет. Найди упоминания в архиве или привяжи папку.</p>}
        {months.map(([m, list]) => (
          <div key={m}>
            <p className="month">{m}</p>
            {list.map((r) => (
              <button type="button" className="rec" key={r.id} data-rec={r.id} onClick={() => openRecord(r.id)}>
                <i style={{ background: sourceColor(colors, r.source) }} />
                <div><b>{r.title}</b><small>{r.source_title}{r.folder && ` · ${r.folder}`}</small></div>
                <span>{dm(r.updated_at)}</span>
              </button>
            ))}
          </div>
        ))}
        {hidden > 0 && <button className="more" type="button" onClick={() => setLimit(limit + 50)}>Показать ещё {Math.min(hidden, 50)}</button>}
        {page.records.total > page.records.items.length && (
          <p className="note">Показаны {page.records.items.length} самых свежих из {page.records.total}.</p>
        )}
      </div>
      {picking && <FolderDialog onPick={link} onClose={() => setPicking(false)} />}
    </div>
  );
}
```

- [ ] **Step 6: `src/pages/TopicPage.tsx`**

```tsx
import { useCallback, useEffect, useState } from "react";
import { api, ApiError, type TopicFact, type TopicPage as Page } from "../api";
import { Confirm, Dialog, Prompt } from "../components/Dialog";
import { FactRow, type FactActions } from "../components/FactRow";
import { Menu, type MenuItem } from "../components/Menu";
import type { ToastState } from "../components/Toast";
import { TopicPicker } from "../components/TopicPicker";
import { TopicRecords } from "../components/TopicRecords";
import { dm, message, n, plural, RECORDS, words } from "../format";
import { FACTS, KIND, STATUS_WORD } from "../labels";
import { go, topicHref } from "../route";

type Modal =
  | { kind: "rename" } | { kind: "parent" } | { kind: "type" } | { kind: "merge" }
  | { kind: "move"; fact: TopicFact } | { kind: "wrong"; fact: TopicFact } | null;

const BLOCKS: { type: string; title: string; done: boolean; limit: number }[] = [
  { type: "state", title: "Состояние", done: false, limit: 6 }, { type: "decision", title: "Решения", done: false, limit: 5 },
  { type: "task", title: "Задачи", done: true, limit: 5 }, { type: "agreement", title: "Договорённости", done: true, limit: 5 },
  { type: "priority", title: "Приоритеты", done: false, limit: 5 }, { type: "idea", title: "Идеи", done: false, limit: 4 },
];
const LEFT = ["state", "decision"];

function Block({ list, title, done, limit, type, actions }: {
  list: TopicFact[]; title: string; done: boolean; limit: number; type: string; actions: FactActions;
}) {
  const [all, setAll] = useState(false);
  const shown = all ? list : list.slice(0, limit);
  return (
    <div className="card glass" id={`t-${type}`}>
      <div className="card-head"><h3>{title}</h3><span className="hint">{list.length}</span></div>
      {shown.map((f) => <FactRow key={f.id} fact={f} done={done} actions={actions} />)}
      {list.length > shown.length && <button className="more" type="button" onClick={() => setAll(true)}>Показать ещё {list.length - shown.length}</button>}
    </div>
  );
}

// Страница темы: что верно сейчас, записи и история; правка темы и фактов с «Вернуть», где это возможно.
export function TopicPage({ name, sources, notify, openRecord }: {
  name: string; sources: string[]; notify: (t: ToastState) => void; openRecord: (id: number) => void;
}) {
  const [page, setPage] = useState<Page | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [missing, setMissing] = useState(false);
  const [modal, setModal] = useState<Modal>(null);

  const load = useCallback(async () => {
    try {
      const p = await api.topic(name);
      setPage(p);
      setError(null);
      // Открыли по синониму — в адресе каноническое имя.
      if (p.name !== name) history.replaceState(null, "", location.pathname + location.search + topicHref(p.name));
    } catch (e) {
      if (e instanceof ApiError && e.status === 404) setMissing(true);
      else setError(message(e));
    }
  }, [name]);
  useEffect(() => { void load(); }, [load]);

  if (missing) {
    return (
      <header className="phead rise">
        <p className="crumbs"><a href="#projects">Проекты</a></p>
        <h1>Такой темы нет</h1>
        <p className="lede">Возможно, её переименовали или слили с другой. <a href="#projects">Все темы</a></p>
      </header>
    );
  }
  if (error) return <p className="banner" role="alert">{error}</p>;
  if (!page) return <div className="skel" style={{ height: 320, marginTop: 44 }} aria-busy="true" aria-label="Загрузка" />;

  const close = () => setModal(null);
  // Действие → перечитать страницу (или перейти к теме follow) → уведомление; undo — обратное действие для «Вернуть».
  const run = async (action: () => Promise<unknown>, text: string, undo?: () => Promise<unknown>, follow?: string) => {
    try {
      await action();
      if (follow && follow !== page.name) go(topicHref(follow));
      else await load();
      notify({
        text,
        action: undo && {
          label: "Вернуть",
          run: () => { undo().then(() => load()).catch((e) => notify({ text: `Не получилось вернуть: ${message(e)}` })); },
        },
      });
    } catch (e) {
      notify({ text: `Не получилось: ${message(e)}` });
    }
  };

  const actions: FactActions = {
    openRecord,
    onDone: (f) => run(() => api.setStatus(f.id, "done"), "Задача закрыта", () => api.setStatus(f.id, "active")),
    onNoise: (f) => run(() => api.setStatus(f.id, "dropped"), `Факт №${f.id} убран как шум`, () => api.setStatus(f.id, "active")),
    onWrong: (f) => setModal({ kind: "wrong", fact: f }),
    onMove: (f) => setModal({ kind: "move", fact: f }),
  };
  const items: MenuItem[] = [
    { label: "Переименовать…", run: () => setModal({ kind: "rename" }) },
    { label: "Сделать частью другой темы…", run: () => setModal({ kind: "parent" }) },
    ...(page.parent ? [{ label: `Отделить от «${page.parent}»`, run: () => void run(
      () => api.setParent(page.name, null), `«${page.name}» теперь самостоятельная тема`, () => api.setParent(page.name, page.parent)) }] : []),
    ...(page.kind !== "self" ? [{ label: "Сменить вид…", run: () => setModal({ kind: "type" }) }] : []),
    "sep",
    { label: "Слить с другой темой…", run: () => setModal({ kind: "merge" }), danger: true },
  ];
  const open = [...(page.facts.task ?? []), ...(page.facts.agreement ?? [])];
  const over = open.filter((f) => f.overdue_days).length;
  const decisions = page.facts.decision?.length ?? 0;
  const active = Object.values(page.facts).reduce((sum, list) => sum + list.length, 0);
  const scroll = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
  const block = (b: typeof BLOCKS[number]) => page.facts[b.type]?.length
    ? <Block key={b.type} list={page.facts[b.type]} title={b.title} done={b.done} limit={b.limit} type={b.type} actions={actions} />
    : null;

  return (
    <>
      <header className="phead rise">
        <p className="crumbs">
          <a href="#projects">Проекты</a>
          {page.parent && <> / <a href={topicHref(page.parent)}>{page.parent}</a></>} / {KIND[page.kind]?.[0] ?? page.kind}
        </p>
        <div className="thead">
          <div>
            <h1>{page.name}</h1>
            <div className="tmeta">
              {page.aliases.length > 0 && <span>Синонимы: {page.aliases.join(", ")}</span>}
              {page.last && <span>Последнее — <b>{dm(page.last)}</b></span>}
            </div>
          </div>
          <Menu label="Править тему ▾" title="Править тему" items={items} />
        </div>
        {page.parts.length > 0 && (
          <div className="parts">
            {page.parts.map((p) => <button key={p.name} type="button" onClick={() => go(topicHref(p.name))}>{p.name}<span>{p.facts}</span></button>)}
          </div>
        )}
      </header>

      <div className="stats glass rise" id="tstats">
        <button type="button" className={over ? "bad" : ""} onClick={() => scroll("t-task")}><strong>{over}</strong><span>{plural(over, ["задача просрочена", "задачи просрочены", "задач просрочено"])}</span></button>
        <button type="button" onClick={() => scroll("t-task")}><strong>{open.length}</strong><span>в работе</span></button>
        <button type="button" onClick={() => scroll("t-decision")}><strong>{decisions}</strong><span>{plural(decisions, ["решение", "решения", "решений"])}</span></button>
        <button type="button" onClick={() => scroll("t-records")}><strong>{n(page.records.total)}</strong><span>{plural(page.records.total, RECORDS)}</span></button>
      </div>

      <div className="section rise">
        <div className="sec-head"><h2>Что верно сейчас</h2></div>
        {active === 0 ? <p className="empty">Актуальных фактов нет.</p> : (
          <div className="cols-1-1">
            <div className="stack">{BLOCKS.filter((b) => LEFT.includes(b.type)).map(block)}</div>
            <div className="stack">{BLOCKS.filter((b) => !LEFT.includes(b.type)).map(block)}</div>
          </div>
        )}
      </div>

      <TopicRecords page={page} sources={sources} notify={notify} openRecord={openRecord} reload={load} />

      {page.history.length > 0 && (
        <div className="section rise">
          <div className="sec-head"><h2>История</h2></div>
          <details className="card glass fold">
            <summary><span className="chain">{words(page.history.length, ["факт закрыт или заменён", "факта закрыты или заменены", "фактов закрыты или заменены"])}</span></summary>
            <div className="fold-body">
              {page.history.map((f) => (
                <div className="fact" key={f.id}>
                  <div>
                    <p>{f.text}</p>
                    <div className="meta">
                      {f.part && <span className="part">{f.part}</span>}
                      <span className={`pill ${f.status === "done" ? "ok" : ""}`.trim()}>{STATUS_WORD[f.status] ?? f.status}</span>
                      <span>№{f.id} · {dm(f.closed_at ?? f.valid_from)}</span>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </details>
        </div>
      )}
      <footer />

      {modal?.kind === "rename" && (
        <Prompt title="Переименовать тему" text="Старое имя останется синонимом: ИИ и поиск по-прежнему найдут тему по нему."
          value={page.name} ok="Переименовать" onClose={close}
          onOk={async (to) => {
            const res = await api.renameTopic(page.name, to);
            const from = page.name, now = res.name ?? to;
            close();
            go(topicHref(now));
            notify({ text: `Тема переименована в «${now}»`, action: { label: "Вернуть", run: () => {
              api.renameTopic(now, from).then(() => go(topicHref(from))).catch((e) => notify({ text: `Не получилось вернуть: ${message(e)}` }));
            } } });
          }} />
      )}
      {modal?.kind === "parent" && (
        <TopicPicker title="Сделать частью" ok="Готово" exclude={[page.name, ...page.parts.map((p) => p.name)]}
          text={`«${page.name}» станет частью выбранной темы: её факты будут видны и на странице родителя.`} onClose={close}
          onPick={(to) => { close(); void run(() => api.setParent(page.name, to), `«${page.name}» теперь часть «${to}»`, () => api.setParent(page.name, page.parent)); }} />
      )}
      {modal?.kind === "type" && (
        <Dialog title="Вид темы" text={`Сейчас: ${(KIND[page.kind]?.[0] ?? page.kind).toLowerCase()}.`} onClose={close}>
          <ul className="dlist">
            {["project", "person", "area"].map((k) => (
              <li key={k}><button type="button" className={k === page.kind ? "on" : ""} onClick={() => {
                close();
                if (k !== page.kind) void run(() => api.setKind(page.name, k), `Вид темы: ${KIND[k][0].toLowerCase()}`, () => api.setKind(page.name, page.kind));
              }}><span>{KIND[k][0]}</span></button></li>
            ))}
          </ul>
          <div className="row"><button className="btn" type="button" onClick={close}>Отмена</button></div>
        </Dialog>
      )}
      {modal?.kind === "merge" && (
        <TopicPicker title="Слить с другой темой" ok="Слить" danger exclude={[page.name]} onClose={close}
          text={`Все ${words(active, FACTS)} «${page.name}» переедут в выбранную тему, имя «${page.name}» станет её синонимом. Отменить слияние нельзя.`}
          onPick={(to) => { close(); void run(() => api.mergeTopic(page.name, to), `«${page.name}» влита в «${to}»`, undefined, to); }} />
      )}
      {modal?.kind === "move" && (
        <TopicPicker title="Перенести факт" ok="Перенести" exclude={[modal.fact.topic]} onClose={close}
          text={`Факт №${modal.fact.id} переедет в выбранную тему вместе со ссылками на записи.`}
          onPick={(to) => {
            const f = modal.fact;
            close();
            void run(() => api.moveFact(f.id, to), `Факт №${f.id} перенесён в «${to}»`, () => api.moveFact(f.id, f.topic));
          }} />
      )}
      {modal?.kind === "wrong" && (
        <Confirm title="Это ошибка?" ok="Пометить ошибкой" onClose={close}
          text={`Факт №${modal.fact.id} уйдёт в историю как ошибка. Если он заменил более старый факт, тот снова станет актуальным. Отменить это нельзя.`}
          onOk={() => { const f = modal.fact; close(); void run(() => api.setStatus(f.id, "wrong"), `Факт №${f.id} помечен ошибкой`); }} />
      )}
    </>
  );
}
```

- [ ] **Step 7: Подключить страницу темы в `src/App.tsx`**

После строки `import { ProjectsPage } from "./pages/ProjectsPage";` добавить:

```tsx
import { TopicPage } from "./pages/TopicPage";
```

После строки `        {route.page === "projects" && <ProjectsPage />}` добавить:

```tsx
        {route.page === "topic" && (
          <TopicPage key={route.name} name={route.name} sources={sync?.sources ?? []} notify={setToast} openRecord={openRecord} />
        )}
```

- [ ] **Step 8: Собрать и проверить на копии базы**

Правка на этой странице меняет факты, поэтому проверять её нужно на копии. Сделать копию и запустить сервер на ней:

```bash
cd brain/app && perl -e 'alarm shift; exec @ARGV' 120 npm run build && cd ../..
COPY="$TMPDIR/brain-copy" && mkdir -p "$COPY" && chmod 700 "$COPY"
/usr/bin/python3 - "$COPY" <<'EOF'
import os, sqlite3, sys
sys.path.insert(0, ".")
from brain import config
cfg = config.load()
src = sqlite3.connect(f"file:{os.path.expanduser(cfg['db_path'])}?mode=ro", uri=True)
dst = sqlite3.connect(os.path.join(sys.argv[1], "brain.db"))
src.backup(dst)
dst.close()
os.chmod(os.path.join(sys.argv[1], "brain.db"), 0o600)
EOF
/usr/bin/python3 - "$COPY" <<'EOF'
import os, sys
sys.path.insert(0, ".")
from brain import config, server
cfg = config.load()
cfg["db_path"] = os.path.join(sys.argv[1], "brain.db")
httpd, app = server.make_server(cfg, port=8790)
print(server.open_url(app.port, app.token), flush=True)
httpd.serve_forever()
EOF
```

Открыть напечатанную ссылку, затем `#projects` и любую тему. Expected:
1. Шапка с крошками и синонимами, чипы частей, строка показателей, блоки фактов, «Записи по теме» с папками, «История».
2. «Готово» у задачи убирает её, «Вернуть» возвращает.
3. «Править тему → Переименовать…»: занятое имя — ошибка в окне, окно не закрывается; новое имя — адрес меняется, «Вернуть» возвращает прежнее имя и адрес.
4. ✕ у папки отвязывает её, «Вернуть» возвращает.
5. «⋯ → Перенести в другую тему…» открывает выбор темы, Esc закрывает.
6. Клик по записи открывает карточку с `?record=` в адресе, Esc возвращает на тему.
7. «Найти упоминания в архиве» открывает «Сегодня» с именем темы в поиске.
8. Ширина 375px — без горизонтальной прокрутки.

Остановить сервер `Ctrl+C`, удалить копию: `rm -r "$TMPDIR/brain-copy"`.

- [ ] **Step 9: Коммит**

```bash
git add brain/app/src brain/app/dist
git commit -m "feat: страница темы — факты, записи, история и правка с «Вернуть»

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 6: Сквозная проверка и README

**Files:**
- Modify: `tests/app_fixture.py`
- Replace: `brain/app/tests/smoke.mjs`
- Modify: `README.md` (раздел «Панель-приложение (новая)»)

**Interfaces:**
- Consumes: разметку задач 4–5: `.tabs button`, `.pcard`, `h1`, `#t-task [data-done]`, `.thead .menu > button`, `.menu-pop button`, `#dname`, `[data-unlink]`, `.folder`, `.rec`, `.rp`, `.toast`.
- Produces: `npm run test:smoke` проверяет и «Сегодня», и «Проекты».

- [ ] **Step 1: Папка тестовой базы привязывается к теме по имени**

В `tests/app_fixture.py` после строки `club = facts.get_or_create_topic(conn, "Клуб", "project")` добавить:

```python
facts.add_alias(conn, club["id"], "club-landing")  # папка привязывается к теме по имени
```

- [ ] **Step 2: `brain/app/tests/smoke.mjs` — заменить файл целиком**

Изменения против этапа 1: карточка записи на главном экране открывается по `#?record=<id>`; добавлен сценарий раздела «Проекты».

```js
// Сквозная проверка панели на тестовой базе: вход, показатели, поиск с фильтром, карточка записи, «Готово» и «Вернуть».
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { createInterface } from "node:readline";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const out = await mkdtemp(join(tmpdir(), "brain-app-test-"));
const server = spawn(process.env.PYTHON || "/usr/bin/python3", [join(root, "tests/app_fixture.py"), out],
  { cwd: root, stdio: ["ignore", "pipe", "inherit"] });
const firstLine = await new Promise((ok, fail) => {
  createInterface({ input: server.stdout }).once("line", ok);
  server.once("exit", (code) => fail(new Error(`сервер завершился с кодом ${code}`)));
});
const { url } = JSON.parse(firstLine);
const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || "chrome", headless: true });
const failures = [];

try {
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  // Шрифты с Google Fonts не нужны: проверка не должна ходить в сеть.
  await ctx.route(/^https:\/\/fonts\./, (route) => route.fulfill({ contentType: "text/css", body: "" }));
  const page = await ctx.newPage();
  page.on("pageerror", (error) => failures.push(error.stack));
  page.on("console", (message) => { if (message.type() === "error") failures.push(message.text()); });

  await page.goto(url);
  await page.locator("#stats").waitFor({ timeout: 5000 });
  assert.equal(new URL(page.url()).search, "", "токен убран из адреса после входа");
  assert.match(await page.locator("#stats").innerText(), /1\s+задача просрочена/);
  assert.match(await page.locator("#att-list").innerText(), /Выложить пост/);

  // Поиск: запись находится по названию, фильтр «Задачи» показывает задачу из карточки.
  await page.locator("#q").fill("субтитры");
  await page.locator("#res [data-id]").first().waitFor();
  assert.match(await page.locator("#res").innerText(), /Субтитры для рилса/);
  await page.locator('[data-f="type"][data-v="todo"]').click();
  await page.locator("#res .ty", { hasText: "задача" }).waitFor();
  assert.match(await page.locator("#res").innerText(), /Проверить шрифт на телефоне/);

  // Карточка записи открывается по Enter и закрывается по Esc.
  await page.locator("#q").press("Enter");
  await page.locator(".rp h2", { hasText: "Субтитры для рилса" }).waitFor();
  assert.match(page.url(), /#\?record=\d+$/);
  await page.keyboard.press("Escape");
  await page.locator(".rp").waitFor({ state: "detached" });

  // «Готово» убирает задачу, «Вернуть» возвращает.
  await page.locator("#att-list [data-done]").first().click();
  await page.locator(".toast", { hasText: "Задача закрыта" }).waitFor();
  assert.doesNotMatch(await page.locator("#att-list").innerText(), /Выложить пост/);
  await page.locator(".toast button").click();
  await page.locator("#att-list", { hasText: "Выложить пост" }).waitFor();

  // «Проекты»: тема, «Готово» и «Вернуть», переименование и «Вернуть», отвязка папки и «Вернуть», запись и «Назад».
  const club = () => page.locator("h1").filter({ hasText: /^Клуб$/ });
  await page.locator(".tabs button", { hasText: "Проекты" }).click();
  await page.locator(".pcard", { hasText: "Клуб" }).click();
  await club().waitFor();
  assert.match(decodeURIComponent(page.url()), /#topic\/Клуб$/);
  await page.locator("#t-task [data-done]").first().click();
  await page.locator(".toast", { hasText: "Задача закрыта" }).waitFor();
  assert.doesNotMatch(await page.locator("#t-task").innerText(), /Выложить пост/);
  await page.locator(".toast button").click();
  await page.locator("#t-task", { hasText: "Выложить пост" }).waitFor();

  await page.locator(".thead .menu > button").click();
  await page.locator(".menu-pop button", { hasText: "Переименовать" }).click();
  await page.locator("#dname").fill("Клуб 2");
  await page.locator("#dname").press("Enter");
  await page.locator("h1", { hasText: "Клуб 2" }).waitFor();
  await page.locator(".toast", { hasText: "переименована" }).locator("button").click();
  await club().waitFor();

  await page.locator('[data-unlink="club-landing"]').click();
  await page.locator(".toast", { hasText: "отвязана" }).waitFor();
  assert.equal(await page.locator(".folder").count(), 0);
  await page.locator(".toast button").click();
  await page.locator(".folder", { hasText: "club-landing" }).waitFor();

  await page.locator(".rec").first().click();
  await page.locator(".rp h2", { hasText: "Субтитры для рилса" }).waitFor();
  await page.goBack();
  await page.locator(".rp").waitFor({ state: "detached" });
  await club().waitFor();

  // Телефон: без горизонтальной прокрутки.
  await page.setViewportSize({ width: 375, height: 812 });
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 375);

  assert.deepEqual(failures, []);
  console.log("ok");
} finally {
  await browser.close();
  server.kill();
  await rm(out, { recursive: true, force: true });
}
```

- [ ] **Step 3: Запустить**

```bash
cd brain/app && perl -e 'alarm shift; exec @ARGV' 180 npm run test:smoke
```

Expected: `ok`.

- [ ] **Step 4: README**

В разделе «Панель-приложение (новая)» заменить строку

```markdown
- «Проекты», «Граф» и «База» пока открывают прежнюю панель (`/legacy/`), описанную ниже.
```

на

```markdown
- **Проекты** (`#projects`, `#topic/<имя>`) — темы фактов: проекты, люди, области, тема «о тебе» первой.
  На странице темы — что верно сейчас (состояние, решения, задачи, договорённости, приоритеты, идеи; факты
  частей с пометкой), записи и история. Тему можно переименовать, слить с другой, сделать частью другой,
  сменить вид; факт — перенести в другую тему, пометить ошибкой или шумом. Всё, кроме слияния и «ошибки»,
  отменяется кнопкой «Вернуть». Это те же правки, что `brain topics` и `brain fact`: MCP видит их сразу.
- Записи темы — из её фактов и из привязанных папок (`brain/folders.py`). Папка привязывается сама, если её
  имя совпадает с именем или синонимом темы или если не меньше 60% фактов о её записях (минимум три)
  относятся к одной теме. Ручная привязка и отвязка хранятся в таблице `topic_folders` и главнее правила.
  Записи из Notion, Telegram и почты попадают на страницу темы только через факты; упоминания имени темы
  открывает «Найти упоминания в архиве».
- «Граф» и «База» пока открывают прежнюю панель (`/legacy/`), описанную ниже.
```

В том же разделе в строке про код заменить «`brain/views.py` (данные для JSON …» на «`brain/views.py` и `brain/topic_views.py` (данные для JSON …», а строку «- Спека: `docs/superpowers/specs/2026-12-01-dashboard-app-design.md`.» — на:

```markdown
- Спеки: `docs/superpowers/specs/2026-12-01-dashboard-app-design.md`, `docs/superpowers/specs/2026-12-02-dashboard-projects-design.md`.
```

- [ ] **Step 5: Все проверки разом**

```bash
/usr/bin/python3 -m unittest discover -s tests 2>&1 | tail -3
cd brain/app && perl -e 'alarm shift; exec @ARGV' 120 npm run build && git -C ../.. status --short brain/app/dist
```

Expected: `OK` (около 315 тестов); сборка без ошибок; `git status` по `brain/app/dist` пуст.

- [ ] **Step 6: Коммит**

```bash
git add tests/app_fixture.py brain/app/tests/smoke.mjs README.md
git commit -m "test: сквозная проверка раздела «Проекты»; docs: раздел в README

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

## Что остаётся после этапа 2

Из раздела «Открыто» спецификации:

- сортировка списка тем;
- порог автоматической привязки 60% и три факта;
- длинный блок «Состояние» у больших тем;
- ошибка занятого имени предлагает команду терминала `brain topics merge` — в панели уместнее «слей их через меню темы».

Следующий этап — «База».

