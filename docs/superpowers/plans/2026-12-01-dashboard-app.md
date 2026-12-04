# Панель-приложение, этап 1: сервер, API и главный экран — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `brain serve --open` поднимает локальный сервер с JSON API и открывает новый главный экран на React: поиск с фильтрами, показатели, задачи с кнопкой «Готово», изменения за неделю, активность, карточка записи.

**Architecture:** Сервер на стандартной библиотеке Python (`brain/server.py`) слушает `127.0.0.1`, пускает по токену запуска и отдаёт `/api/*` и собранный интерфейс из `brain/app/dist/`. Данные для JSON собирает `brain/views.py` поверх тех же выборок, что строят тексты для MCP (`brain/pages.py`). Интерфейс — Vite + React + TypeScript в `brain/app/`, сборка лежит в репозитории. Старая панель (`brain dashboard`) не меняется и открывается из новой по ссылкам «Проекты», «Граф», «База».

**Tech Stack:** Python 3.9 stdlib (`http.server`, `sqlite3`, `unittest`), React 19.3.1, Vite 8.4.0, TypeScript 7.0.2, Playwright 1.65.1 (только сквозная проверка), Swift (значок меню).

Спецификация: `docs/superpowers/specs/2026-12-01-dashboard-app-design.md`.

## Global Constraints

- Python — только стандартная библиотека, системный `/usr/bin/python3` версии 3.9: в каждом модуле `from __future__ import annotations`, типы через `typing.Optional/List/Dict`, без `match` и без `X | None` в выполняемом коде.
- Тесты Python: `/usr/bin/python3 -m unittest discover -s tests` из корня проекта. Все существующие тесты должны проходить после каждой задачи.
- Тексты, которые отдают MCP и терминал (`pages.overview`, `open_items_page`, `topic_page`, `ideas_page`), не меняются ни на символ.
- Сервер слушает только `127.0.0.1`. Заголовков CORS не отдаёт.
- Зависимости интерфейса ровно такие: `react` 19.3.1 и `react-dom` 19.3.1; для разработки — `vite` 8.4.0, `@vitejs/plugin-react` 6.3.0, `typescript` 7.0.2, `@types/react` 19.3.3, `@types/react-dom` 19.3.0, `playwright` 1.65.1. Других пакетов не добавлять.
- `npm install` и `npm ci` запускать без `--omit=optional`: TypeScript 7 и Vite 8 ставят платформенные бинарники как необязательные зависимости.
- Команды, которые могут зависнуть (npm, браузер), запускать с ограничением по времени: `perl -e 'alarm shift; exec @ARGV' 300 <команда>`.
- Разделы меню называются «Сегодня», «Проекты», «Граф», «База». Тексты интерфейса на русском, обращение на «ты».
- Комментарии в коде на русском, как в остальном проекте. Сообщения коммитов — в стиле `feat: …` на русском; в конце сообщения строка `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Не трогать `data/`, `config.json`, `brain/web/` и команду `brain dashboard`.
- Перед началом: ветка `feat/dashboard-app` от `feat/knowledge-core` (`git switch -c feat/dashboard-app`). Слой фактов есть только в `feat/knowledge-core`.

## Карта файлов

| Файл | Задача | За что отвечает |
| --- | --- | --- |
| `brain/pages.py` (правка) | 1 | `change_items` — изменения за период структурой; `changes` строит из неё прежний текст |
| `brain/facts.py` (правка) | 1 | `reopen` — вернуть закрытый факт в актуальные |
| `brain/search.py` (правка) | 2 | фильтр по типу знания и знание записи в результате |
| `brain/views.py` (новый) | 3, 4 | данные главного экрана, поиска и карточки записи для JSON |
| `brain/server.py` (новый) | 5, 6 | HTTP-сервер: проверки доступа, маршруты, статика, старая панель, запуск |
| `brain/cli.py` (правка) | 6 | команда `brain serve` |
| `brain/app/` (новая папка) | 7–9 | интерфейс: исходники в `src/`, сборка в `dist/` |
| `menubar/BrainBar.swift` (правка) | 10 | «Открыть базу» запускает сервер |
| `tests/test_views.py`, `tests/test_server.py` (новые) | 1–6 | тесты выборок и сервера |
| `tests/app_fixture.py`, `brain/app/tests/smoke.mjs` (новые) | 11 | сквозная проверка в браузере |
| `README.md` (правка) | 11 | раздел про `brain serve` |

---

### Task 1: Изменения структурой и «открыть заново»

**Files:**
- Modify: `brain/pages.py` (функция `changes`, строки 128–151)
- Modify: `brain/facts.py` (после `set_status`, в конце файла)
- Create: `tests/test_views.py`

**Interfaces:**
- Consumes: `pages._facts`, `pages._since`, `facts.get_fact`, `facts.reindex_fact`, `facts.STATUS_DONE_WORDS`.
- Produces: `pages.change_items(conn, now=None, days=7) -> List[dict]` — словари `{"id": int, "topic": str, "text": str, "kind": "replaced"|"done"|"cancelled"|"decision", "old_text": Optional[str], "at": str}`, свежие сверху. `facts.reopen(conn, fact_id, now=None) -> str`. В `tests/test_views.py` — помощники `make_cfg(tmp)`, `fresh_db()`, `record(conn, ext, updated, body=..., title=..., project=None) -> int`, `card(conn, rid, atoms, summary, keywords)`, `seed(conn) -> (dict, int, int)` и константа `NOW`.

- [ ] **Step 1: Написать падающие тесты**

Создать `tests/test_views.py`:

```python
"""Тесты данных панели-приложения: /usr/bin/python3 -m unittest tests.test_views (из корня проекта)."""
from __future__ import annotations

import copy
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from brain import config, db, facts, pages, projects  # noqa: E402
from brain.connectors.base import Record  # noqa: E402

NOW = datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc)


def make_cfg(tmp: Path) -> dict:
    cfg = copy.deepcopy(config.DEFAULTS)
    cfg["db_path"] = str(tmp / "brain.db")
    cfg.setdefault("knowledge", {})["enabled"] = True
    return cfg


def fresh_db():
    cfg = make_cfg(Path(tempfile.mkdtemp()))
    projects.configure(cfg)  # правила проектов глобальные: другой тест мог оставить свои
    return cfg, db.connect(cfg["db_path"])


def record(conn, ext, updated, body="текст записи", title="Запись", project=None) -> int:
    db.upsert(conn, Record("codex", ext, title, body, updated, project=project))
    conn.commit()
    return conn.execute("SELECT id FROM records WHERE external_id = ?", (ext,)).fetchone()[0]


def card(conn, rid, atoms="", summary="", keywords="") -> None:
    """Карточка записи, как после пересказа, и свежий поисковый индекс."""
    conn.execute("UPDATE records SET atoms = ?, summary = ?, keywords = ?, summarized_hash = content_hash WHERE id = ?",
                 (atoms, summary, keywords, rid))
    db.reindex(conn, rid)
    conn.commit()


def seed(conn):
    """Тема «Клуб»: просроченная задача, открытая задача, приоритет, решение; две записи с карточками."""
    a = record(conn, "a", "2026-11-27T10:00:00Z", title="Субтитры для рилса", project="~/dev/club-landing")
    card(conn, a, "[decision] Субтитры вшиваем через ffmpeg\n[todo] Проверить шрифт на телефоне",
         "Собрали рилс с субтитрами", "рилс, субтитры")
    b = record(conn, "b", "2026-11-26T10:00:00Z", title="Шрифты лендинга", project="~/dev/club-landing")
    card(conn, b, "[fact] Шрифт Golos", "Выбрали шрифт", "шрифт, рилс")
    club = facts.get_or_create_topic(conn, "Клуб", "project")
    ids = {
        "overdue": facts.add_fact(conn, club["id"], "task", "Выложить пост", "2026-11-20T10:00:00Z", "model",
                                  due="2026-11-25", record_id=a),
        "open": facts.add_fact(conn, club["id"], "task", "Проверить шрифт", "2026-11-26T10:00:00Z", "model"),
        "priority": facts.add_fact(conn, club["id"], "priority", "Запуск модуля", "2026-11-27T10:00:00Z", "model"),
        "decision": facts.add_fact(conn, club["id"], "decision", "Пишем без ё", "2026-11-27T11:00:00Z", "model"),
    }
    conn.commit()
    return ids, a, b


class ChangeItemsTests(unittest.TestCase):
    def setUp(self):
        self.cfg, self.conn = fresh_db()

    def test_change_items_carry_the_same_facts_as_text_lines(self):
        t = facts.get_or_create_topic(self.conn, "Клуб", "project")
        old = facts.add_fact(self.conn, t["id"], "state", "Цена 10", "2026-11-20T10:00:00Z", "model")
        new = facts.add_fact(self.conn, t["id"], "state", "Цена 12", "2026-11-27T10:00:00Z", "model")
        facts.change_status(self.conn, old, "replaced", replaced_by=new, now="2026-11-27T10:00:00Z")
        task = facts.add_fact(self.conn, t["id"], "task", "Написать пост", "2026-11-25T10:00:00Z", "model")
        facts.change_status(self.conn, task, "done", now="2026-11-28T09:00:00Z")
        decision = facts.add_fact(self.conn, t["id"], "decision", "Пишем без ё", "2026-11-26T10:00:00Z", "model")
        self.conn.commit()

        items = pages.change_items(self.conn, NOW)

        self.assertEqual([(c["id"], c["kind"], c["text"]) for c in items],
                         [(task, "done", "Написать пост"), (new, "replaced", "Цена 12"),
                          (decision, "decision", "Пишем без ё")])
        self.assertEqual(items[1]["old_text"], "Цена 10")
        self.assertEqual({c["topic"] for c in items}, {"Клуб"})
        self.assertEqual(pages.changes(self.conn, NOW), [
            f"[№{task}] Клуб: Написать пост — выполнено 2026-11-28",
            f"[№{new}] Клуб: Цена 12 (было: Цена 10) — 2026-11-27",
            f"[№{decision}] Клуб: решение — Пишем без ё — 2026-11-26",
        ])


class ReopenTests(unittest.TestCase):
    def setUp(self):
        self.cfg, self.conn = fresh_db()
        self.topic = facts.get_or_create_topic(self.conn, "Клуб", "project")

    def test_reopen_returns_closed_task_to_active_and_to_search(self):
        task = facts.add_fact(self.conn, self.topic["id"], "task", "Написать пост", "2026-11-25T10:00:00Z", "model")
        facts.set_status(self.conn, task, "done")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM facts_fts WHERE rowid = ?", (task,)).fetchone()[0], 0)

        message = facts.reopen(self.conn, task)

        row = facts.get_fact(self.conn, task)
        self.assertEqual((row["status"], row["closed_at"]), ("active", None))
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM facts_fts WHERE rowid = ?", (task,)).fetchone()[0], 1)
        self.assertIn(f"№{task}", message)

    def test_reopen_refuses_active_wrong_and_missing_facts(self):
        active = facts.add_fact(self.conn, self.topic["id"], "task", "Раз", "2026-11-25T10:00:00Z", "model")
        wrong = facts.add_fact(self.conn, self.topic["id"], "state", "Два", "2026-11-25T10:00:00Z", "model")
        facts.set_status(self.conn, wrong, "wrong")
        for fact_id in (active, wrong, 999, "abc"):
            with self.assertRaises(ValueError):
                facts.reopen(self.conn, fact_id)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Убедиться, что тесты падают**

Run: `/usr/bin/python3 -m unittest tests.test_views -v`
Expected: 3 ошибки — `AttributeError: module 'brain.pages' has no attribute 'change_items'` и `module 'brain.facts' has no attribute 'reopen'`.

- [ ] **Step 3: Вынести изменения в `change_items`**

В `brain/pages.py` заменить функцию `changes` целиком на две функции:

```python
def change_items(conn: sqlite3.Connection, now: Optional[datetime] = None, days: int = CHANGES_DAYS) -> List[dict]:
    """Что поменялось за период — структурой: замены, закрытые задачи, новые решения. Свежие сверху.
    Этот же список строками отдаёт changes: панель и ИИ видят одно и то же."""
    since = _since(days, now)
    items: List[dict] = []
    seen = set()
    for r in conn.execute(
            """SELECT new.id, new.text, new.valid_from, old.text AS old_text, t.name AS topic_name
               FROM facts old JOIN facts new ON new.id = old.replaced_by JOIN topics t ON t.id = new.topic_id
               WHERE old.status = 'replaced' AND new.status = 'active' AND new.valid_from >= ?
                 AND old.valid_from <= new.valid_from
               ORDER BY old.valid_from DESC""", (since,)):
        if r["id"] in seen:
            continue
        seen.add(r["id"])
        items.append({"id": r["id"], "topic": r["topic_name"], "text": r["text"], "kind": "replaced",
                      "old_text": r["old_text"], "at": r["valid_from"]})
    for f in _facts(conn, "f.status IN ('done', 'cancelled') AND f.closed_at >= ?", (since,)):
        items.append({"id": f["id"], "topic": f["topic_name"], "text": f["text"], "kind": f["status"],
                      "old_text": None, "at": f["closed_at"]})
    for f in _facts(conn, "f.status = 'active' AND f.type = 'decision' AND f.valid_from >= ?", (since,)):
        if f["id"] not in seen:
            items.append({"id": f["id"], "topic": f["topic_name"], "text": f["text"], "kind": "decision",
                          "old_text": None, "at": f["valid_from"]})
    items.sort(key=lambda item: item["at"], reverse=True)
    return items


def changes(conn: sqlite3.Connection, now: Optional[datetime] = None, days: int = CHANGES_DAYS) -> List[str]:
    lines = []
    for c in change_items(conn, now, days):
        head = f"[№{c['id']}] {c['topic']}: "
        if c["kind"] == "replaced":
            lines.append(f"{head}{c['text']} (было: {c['old_text']}) — {c['at'][:10]}")
        elif c["kind"] == "decision":
            lines.append(f"{head}решение — {c['text']} — {c['at'][:10]}")
        else:
            word = "выполнено" if c["kind"] == "done" else "отменено"
            lines.append(f"{head}{c['text']} — {word} {c['at'][:10]}")
    return lines
```

- [ ] **Step 4: Добавить `reopen`**

В конец `brain/facts.py`:

```python
REOPENABLE = ("done", "cancelled", "dropped")


def reopen(conn: sqlite3.Connection, fact_id, now: Optional[str] = None) -> str:
    """Вернуть закрытый факт в актуальные: отмена случайного «Готово» в панели.
    «Ошибку» так не вернуть: set_status уже оживил то, что она заменяла."""
    try:
        row = get_fact(conn, int(fact_id))
    except (TypeError, ValueError):
        row = None
    if row is None:
        raise ValueError(f"№{fact_id} нет")
    if row["status"] not in REOPENABLE:
        raise ValueError(f"№{row['id']} нельзя открыть заново: статус {row['status']}")
    conn.execute("UPDATE facts SET status = 'active', closed_at = NULL, updated_at = ? WHERE id = ?",
                 (now or now_iso(), row["id"]))
    reindex_fact(conn, row["id"])
    conn.commit()
    return f"№{row['id']} ({row['text']}) — снова актуален."
```

- [ ] **Step 5: Убедиться, что тесты проходят и старые не сломаны**

Run: `/usr/bin/python3 -m unittest tests.test_views tests.test_knowledge -v 2>&1 | tail -5`
Expected: `OK`, ни одного `FAIL` или `ERROR`. `tests.test_knowledge` проверяет прежние тексты страниц.

- [ ] **Step 6: Коммит**

```bash
git add brain/pages.py brain/facts.py tests/test_views.py
git commit -m "feat: изменения за период структурой и возврат закрытого факта

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 2: Поиск с фильтром по типу знания

**Files:**
- Modify: `brain/search.py`
- Test: `tests/test_views.py`

**Interfaces:**
- Consumes: помощники `fresh_db`, `seed`, `NOW` из задачи 1.
- Produces: `search.search(..., atom_type: Optional[str] = None)` — новый необязательный параметр в конце; каждый результат получает ключ `"atom"`: `{"type": str, "text": str}` или `None`. `search.best_atom(atoms, terms, atom_type=None) -> Optional[dict]`.

- [ ] **Step 1: Написать падающие тесты**

В `tests/test_views.py` добавить импорт `from brain import search as search_mod  # noqa: E402` рядом с остальными импортами `brain` и класс перед `if __name__`:

```python
class SearchAtomTests(unittest.TestCase):
    def setUp(self):
        self.cfg, self.conn = fresh_db()
        self.ids, self.a, self.b = seed(self.conn)

    def test_result_carries_the_knowledge_that_matched(self):
        found = search_mod.search(self.conn, "субтитры", now=NOW)
        self.assertEqual([r["id"] for r in found], [self.a])
        self.assertEqual(found[0]["atom"], {"type": "decision", "text": "Субтитры вшиваем через ffmpeg"})

    def test_record_found_by_title_has_no_atom_when_nothing_matched_in_knowledge(self):
        found = search_mod.search(self.conn, "лендинга", now=NOW)
        self.assertEqual([(r["id"], r["atom"]) for r in found], [(self.b, None)])

    def test_type_filter_keeps_records_with_that_kind_of_knowledge(self):
        found = search_mod.search(self.conn, "субтитры", atom_type="todo", now=NOW)
        self.assertEqual([(r["id"], r["atom"]) for r in found],
                         [(self.a, {"type": "todo", "text": "Проверить шрифт на телефоне"})])
        self.assertEqual(search_mod.search(self.conn, "субтитры", atom_type="command", now=NOW), [])

    def test_best_atom_prefers_more_matching_words(self):
        atoms = "[fact] Шрифт Golos\n[fact] Шрифт Golos на телефоне"
        self.assertEqual(search_mod.best_atom(atoms, ["шрифт", "телефон"]),
                         {"type": "fact", "text": "Шрифт Golos на телефоне"})
        self.assertIsNone(search_mod.best_atom(atoms, ["субтит"]))
        self.assertIsNone(search_mod.best_atom(None, ["шрифт"]))
```

- [ ] **Step 2: Убедиться, что тесты падают**

Run: `/usr/bin/python3 -m unittest tests.test_views.SearchAtomTests -v`
Expected: `KeyError: 'atom'`, `TypeError: search() got an unexpected keyword argument 'atom_type'`, `AttributeError: … 'best_atom'`.

- [ ] **Step 3: Реализовать**

В `brain/search.py` после строки `WORD = re.compile(r"\w+", re.U)` добавить:

```python
ATOM = re.compile(r"^\[(\w+)\]\s*(.*)$", re.S)
```

После функции `query_terms` добавить:

```python
def best_atom(atoms: Optional[str], terms: List[str], atom_type: Optional[str] = None) -> Optional[dict]:
    """Знание записи, в котором больше всего слов запроса. С atom_type смотрим только этот тип,
    и годится любое такое знание: запись могла найтись по названию. Без типа — только с совпадением."""
    best, best_hits = None, -1
    for line in (atoms or "").splitlines():
        m = ATOM.match(line.strip())
        if not m or (atom_type and m.group(1) != atom_type):
            continue
        low = m.group(2).lower()
        hits = sum(1 for t in terms if t in low)
        if hits > best_hits:
            best, best_hits = {"type": m.group(1), "text": m.group(2)}, hits
    if best is None or (not atom_type and best_hits == 0):
        return None
    return best
```

В сигнатуре `search` после `now: Optional[datetime] = None,` добавить параметр:

```python
    atom_type: Optional[str] = None,
```

В теле `search` сразу после строк

```python
    terms = query_terms(query)
    if not terms:
        return []
```

добавить строку (слова запроса без добавленной ниже фразы):

```python
    stems = list(terms)
```

После блока `if days is not None: …` (перед `sql = f"""`) добавить:

```python
    if atom_type:
        # Грубый отбор в SQL, точный — в best_atom.
        where.append("r.atoms LIKE ?")
        params.append(f"%[{atom_type}]%")
```

В запросе заменить строку `SELECT r.id, r.source, r.title, r.ai_title, r.summary, r.project, r.location,` на:

```python
        SELECT r.id, r.source, r.title, r.ai_title, r.summary, r.project, r.location, r.atoms,
```

В цикле `for row in rows:` первыми строками тела добавить:

```python
        atom = best_atom(row["atoms"], stems, atom_type)
        if atom_type and atom is None:
            continue
```

и в словарь результата после `"updated_at": row["updated_at"],` добавить:

```python
            "atom": atom,
```

- [ ] **Step 4: Убедиться, что тесты проходят**

Run: `/usr/bin/python3 -m unittest discover -s tests 2>&1 | tail -4`
Expected: `OK` (возможны `skipped`). Тесты MCP и CLI не изменились: новый ключ `atom` они не читают.

- [ ] **Step 5: Коммит**

```bash
git add brain/search.py tests/test_views.py
git commit -m "feat: поиск с фильтром по типу знания и знанием в результате

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 3: Данные главного экрана — `views.home`

**Files:**
- Create: `brain/views.py`
- Test: `tests/test_views.py`

**Interfaces:**
- Consumes: `pages.change_items` (задача 1), `pages._facts`, `pages.open_sorted`, `pages.overdue_days`, `pages.is_stale`, `pages.TYPE_TITLES`, `facts.list_topics`, `facts.TYPES`, `connectors.registry()`, `health.sources`, `projects.project_key`, `topics.record_topics`, `topics.normalize`, `context.atoms_of`, `status.read`, `status.status_path`, `dashboard._alive`.
- Produces: `views.home(conn, cfg, now=None) -> dict`, `views.sync_state(conn, cfg) -> dict`, `views.fact_json(conn, f, now=None) -> dict`. Форма ответа `home`:

```
{"generated_at": str,
 "counts": {"sources_on", "sources_all", "records", "knowledge", "facts", "topics"},
 "attention": {"overdue": [fact], "open": [fact], "stale": [fact], "priorities": [fact]},
 "changes": {"total": int, "items": [change]},
 "work": {"records": int, "projects": int, "items": [{"key", "name", "count", "last_title"}]},
 "weekly": [{"week": "YYYY-MM-DD", "count": int}],          # 12 недель, старые первыми
 "sources": [{"source", "title", "about", "records", "week", "error", "silent_days"}],
 "week_topics": [str],
 "fact_types": [{"type", "title", "count"}],
 "topics": {"total": int, "kinds": {kind: int}, "top": [{"name", "kind", "total"}]},
 "sync": {"state": str, "finished_at": Optional[str], "progress": Optional[dict], "errors": [{"source", "error"}]}}
fact = {"id", "topic", "type", "text", "valid_from", "due", "overdue_days", "age_days", "records": [int]}
```

- [ ] **Step 1: Написать падающий тест**

В `tests/test_views.py` добавить `views` в импорт `from brain import …` и класс перед `if __name__`:

```python
class HomeTests(unittest.TestCase):
    def setUp(self):
        self.cfg, self.conn = fresh_db()
        self.ids, self.a, self.b = seed(self.conn)
        self.home = views.home(self.conn, self.cfg, NOW)

    def test_counts(self):
        counts = self.home["counts"]
        self.assertEqual((counts["records"], counts["knowledge"], counts["facts"], counts["topics"]), (2, 3, 4, 1))
        self.assertEqual(counts["sources_on"], 1)
        self.assertGreaterEqual(counts["sources_all"], 9)

    def test_attention_splits_overdue_open_and_priorities(self):
        att = self.home["attention"]
        self.assertEqual([f["id"] for f in att["overdue"]], [self.ids["overdue"]])
        self.assertEqual(att["overdue"][0], {
            "id": self.ids["overdue"], "topic": "Клуб", "type": "task", "text": "Выложить пост",
            "valid_from": "2026-11-20T10:00:00Z", "due": "2026-11-25", "overdue_days": 3, "age_days": 8,
            "records": [self.a]})
        self.assertEqual([f["id"] for f in att["open"]], [self.ids["open"]])
        self.assertEqual(att["stale"], [])
        self.assertEqual([f["id"] for f in att["priorities"]], [self.ids["priority"]])

    def test_task_without_mentions_for_long_goes_to_stale(self):
        old = facts.add_fact(self.conn, facts.find_topic(self.conn, "Клуб")["id"], "task", "Старое дело",
                             "2026-09-01T10:00:00Z", "model")
        self.conn.commit()
        att = views.home(self.conn, self.cfg, NOW)["attention"]
        self.assertEqual([f["id"] for f in att["stale"]], [old])
        self.assertNotIn(old, [f["id"] for f in att["open"]])

    def test_changes_work_and_weekly(self):
        self.assertEqual(self.home["changes"]["total"], 1)
        self.assertEqual(self.home["changes"]["items"][0]["kind"], "decision")
        self.assertEqual(self.home["work"], {"records": 2, "projects": 1, "items": [
            {"key": "club-landing", "name": "club-landing", "count": 2, "last_title": "Субтитры для рилса"}]})
        weekly = self.home["weekly"]
        self.assertEqual(len(weekly), 12)
        self.assertEqual(weekly[-1], {"week": "2026-11-23", "count": 2})
        self.assertEqual(sum(w["count"] for w in weekly), 2)

    def test_sources_topics_and_types(self):
        codex = next(s for s in self.home["sources"] if s["source"] == "codex")
        self.assertEqual((codex["records"], codex["week"], codex["error"]), (2, 2, None))
        self.assertEqual(self.home["week_topics"], ["рилс"])
        self.assertEqual(self.home["fact_types"], [
            {"type": "decision", "title": "Решения", "count": 1}, {"type": "task", "title": "Задачи", "count": 2},
            {"type": "priority", "title": "Приоритеты", "count": 1}])
        self.assertEqual(self.home["topics"], {"total": 1, "kinds": {"project": 1},
                                               "top": [{"name": "Клуб", "kind": "project", "total": 4}]})
        self.assertEqual(self.home["sync"], {"state": "none", "finished_at": None, "progress": None, "errors": []})
```

- [ ] **Step 2: Убедиться, что тест падает**

Run: `/usr/bin/python3 -m unittest tests.test_views.HomeTests -v`
Expected: `ImportError: cannot import name 'views' from 'brain'`.

- [ ] **Step 3: Реализовать `brain/views.py`**

```python
"""Данные для панели-приложения: те же выборки, что у страниц для ИИ (pages), но структурой для JSON.

Сервер (server.py) только отдаёт то, что собрано здесь. Спека:
docs/superpowers/specs/2026-12-01-dashboard-app-design.md.
"""
from __future__ import annotations

import sqlite3
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from . import connectors, context, dashboard, facts, health, pages, projects, topics
from . import status as status_mod
from .timeutil import age_days, parse

ISO = "%Y-%m-%dT%H:%M:%SZ"
WEEKS, WORK_DAYS = 12, 7
WORK_LIMIT, CHANGES_LIMIT, TOPICS_LIMIT, WEEK_TOPICS = 5, 20, 8, 7


def _now(now: Optional[datetime]) -> datetime:
    return now or datetime.now(timezone.utc)


def _since(days: int, now: Optional[datetime]) -> str:
    return (_now(now) - timedelta(days=days)).strftime(ISO)


def fact_json(conn: sqlite3.Connection, f, now: Optional[datetime] = None) -> dict:
    records = [r[0] for r in conn.execute(
        "SELECT record_id FROM fact_sources WHERE fact_id = ? ORDER BY record_id DESC LIMIT 3", (f["id"],))]
    return {"id": f["id"], "topic": f["topic_name"], "type": f["type"], "text": f["text"],
            "valid_from": f["valid_from"], "due": f["due"], "overdue_days": pages.overdue_days(f, now),
            "age_days": int(age_days(f["valid_from"], _now(now))), "records": records}


def attention(conn: sqlite3.Connection, cfg: dict, now: Optional[datetime] = None) -> dict:
    """Открытые задачи и договорённости — так же, как на странице open_items, и свежие приоритеты."""
    stale_days = int(cfg["knowledge"]["stale_days"])
    rows = pages.open_sorted(pages._facts(conn, "f.status = 'active' AND f.type IN ('task', 'agreement')"))
    priorities = [f for f in pages._facts(conn, "f.status = 'active' AND f.type = 'priority'")
                  if not pages.is_stale(f, now, stale_days)]

    def to_json(items) -> List[dict]:
        return [fact_json(conn, f, now) for f in items]

    return {
        "overdue": to_json(f for f in rows if pages.overdue_days(f, now)),
        "open": to_json(f for f in rows if not pages.overdue_days(f, now) and not pages.is_stale(f, now, stale_days)),
        "stale": to_json(f for f in rows if pages.is_stale(f, now, stale_days)),
        "priorities": to_json(priorities),
    }


def topic_stats(conn: sqlite3.Connection) -> dict:
    """Темы с актуальными фактами в них самих или в частях: сколько их, каких видов и самые наполненные."""
    tree = facts.list_topics(conn)
    total = {t["id"]: t["active"] for t in tree}
    for t in reversed(tree):  # части стоят после родителя: снизу вверх суммы доходят до верхних тем
        if t["parent_id"] in total:
            total[t["parent_id"]] += total[t["id"]]
    shown = [t for t in tree if total[t["id"]]]
    top = sorted((t for t in shown if t["depth"] == 0), key=lambda t: -total[t["id"]])[:TOPICS_LIMIT]
    return {"total": len(shown), "kinds": dict(Counter(t["kind"] for t in shown)),
            "top": [{"name": t["name"], "kind": t["kind"], "total": total[t["id"]]} for t in top]}


def counts(conn: sqlite3.Connection, topics_total: int) -> dict:
    registry = connectors.registry()
    with_records = {r[0] for r in conn.execute("SELECT DISTINCT source FROM records")}
    knowledge = sum(len(context.atoms_of(r[0])) for r in conn.execute(
        "SELECT atoms FROM records WHERE atoms IS NOT NULL AND atoms != ''"))
    return {
        "sources_on": sum(1 for m in registry if m["source"] in with_records),
        "sources_all": len(registry),
        "records": conn.execute("SELECT COUNT(*) FROM records").fetchone()[0],
        "knowledge": knowledge,
        "facts": conn.execute("SELECT COUNT(*) FROM facts WHERE status = 'active'").fetchone()[0],
        "topics": topics_total,
    }


def work(conn: sqlite3.Connection, now: Optional[datetime] = None) -> dict:
    """Где шла работа: записи за неделю по проектам. Проект — папка или репозиторий (projects.project_key)."""
    groups: Dict[str, dict] = {}
    total = 0
    for r in conn.execute(
            """SELECT project, COALESCE(ai_title, title) AS title FROM records
               WHERE updated_at > ? ORDER BY updated_at DESC""", (_since(WORK_DAYS, now),)):
        total += 1
        key, name = projects.project_key(r["project"])
        if not key:
            continue
        group = groups.setdefault(key, {"key": key, "name": name, "count": 0, "last_title": r["title"]})
        group["count"] += 1
    items = sorted(groups.values(), key=lambda g: -g["count"])
    return {"records": total, "projects": len(items), "items": items[:WORK_LIMIT]}


def weekly(conn: sqlite3.Connection, now: Optional[datetime] = None) -> List[dict]:
    """Записи по неделям (понедельник — начало), по дате последней активности. Старые недели первыми."""
    today = _now(now).date()
    monday = today - timedelta(days=today.weekday())
    starts = [monday - timedelta(weeks=i) for i in range(WEEKS - 1, -1, -1)]
    since = datetime.combine(starts[0], datetime.min.time(), timezone.utc).strftime(ISO)
    count: Counter = Counter()
    for (updated,) in conn.execute("SELECT updated_at FROM records WHERE updated_at >= ?", (since,)):
        dt = parse(updated)
        if dt is not None:
            day = dt.date()
            count[day - timedelta(days=day.weekday())] += 1
    return [{"week": s.isoformat(), "count": count[s]} for s in starts]


def sources(conn: sqlite3.Connection, now: Optional[datetime] = None) -> List[dict]:
    total = dict(conn.execute("SELECT source, COUNT(*) FROM records GROUP BY source").fetchall())
    week = dict(conn.execute("SELECT source, COUNT(*) FROM records WHERE updated_at > ? GROUP BY source",
                             (_since(WORK_DAYS, now),)).fetchall())
    # sync_state ведётся по имени коннектора, записи — по источнику (connectors.registry).
    errors = dict(conn.execute("SELECT source, last_error FROM sync_state WHERE last_error IS NOT NULL").fetchall())
    silent = {s["source"]: s["silent_days"] for s in health.sources(conn, now)}
    return [{"source": m["source"], "title": m["title"], "about": m["about"],
             "records": total.get(m["source"], 0), "week": week.get(m["source"], 0),
             "error": errors.get(m["connector"]), "silent_days": silent.get(m["source"])}
            for m in connectors.registry()]


def week_topics(conn: sqlite3.Connection, cfg: dict, now: Optional[datetime] = None) -> List[str]:
    """Темы недели: ключевые слова карточек, которые встретились в записях недели хотя бы дважды."""
    banned = {topics.normalize(s) for s in (cfg.get("topic_stopwords") or ())}
    count: Counter = Counter()
    display: Dict[str, str] = {}
    for r in conn.execute(
            """SELECT keywords, COALESCE(ai_title, title) AS title FROM records
               WHERE updated_at > ? AND keywords IS NOT NULL AND keywords != ''""", (_since(WORK_DAYS, now),)):
        for key, word in topics.record_topics(r["keywords"], r["title"]):
            if key not in banned:
                count[key] += 1
                display.setdefault(key, word)
    return [display[k] for k, c in count.most_common(WEEK_TOPICS) if c >= 2]


def fact_types(conn: sqlite3.Connection) -> List[dict]:
    rows = dict(conn.execute("SELECT type, COUNT(*) FROM facts WHERE status = 'active' GROUP BY type").fetchall())
    return [{"type": t, "title": pages.TYPE_TITLES[t], "count": rows[t]} for t in facts.TYPES if rows.get(t)]


def sync_state(conn: sqlite3.Connection, cfg: dict) -> dict:
    """Что brain делает сейчас (data/status.json) и ошибки источников."""
    st = status_mod.read(status_mod.status_path(cfg))
    state = st.get("state") or "none"
    if state in ("sync", "summarize") and not dashboard._alive(st.get("pid")):
        state = "interrupted"
    errors = [{"source": r["source"], "error": r["last_error"]} for r in conn.execute(
        "SELECT source, last_error FROM sync_state WHERE last_error IS NOT NULL ORDER BY source")]
    return {"state": state, "finished_at": st.get("finished_at"), "progress": st.get("progress"), "errors": errors}


def home(conn: sqlite3.Connection, cfg: dict, now: Optional[datetime] = None) -> dict:
    changed = pages.change_items(conn, now)
    stats = topic_stats(conn)
    return {
        "generated_at": _now(now).strftime(ISO),
        "counts": counts(conn, stats["total"]),
        "attention": attention(conn, cfg, now),
        "changes": {"total": len(changed), "items": changed[:CHANGES_LIMIT]},
        "work": work(conn, now),
        "weekly": weekly(conn, now),
        "sources": sources(conn, now),
        "week_topics": week_topics(conn, cfg, now),
        "fact_types": fact_types(conn),
        "topics": stats,
        "sync": sync_state(conn, cfg),
    }
```

- [ ] **Step 4: Убедиться, что тест проходит**

Run: `/usr/bin/python3 -m unittest tests.test_views -v 2>&1 | tail -6`
Expected: `OK`. Если `test_task_without_mentions_for_long_goes_to_stale` падает из-за порога, проверь `cfg["knowledge"]["stale_days"]` (по умолчанию 30): факту в тесте 88 дней.

- [ ] **Step 5: Коммит**

```bash
git add brain/views.py tests/test_views.py
git commit -m "feat: данные главного экрана для панели-приложения

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 4: Поиск, карточка записи и смена статуса для JSON

**Files:**
- Modify: `brain/views.py`
- Test: `tests/test_views.py`

**Interfaces:**
- Consumes: `search.search(..., atom_type=)` и ключ `atom` (задача 2), `facts.reopen` (задача 1), `facts.set_status`, `search.get_record`, `render.source_name`, `topics.build`, `dashboard.PREVIEW_CHARS`.
- Produces:
  - `views.search(conn, cfg, query, atom_type=None, days=None, source=None, limit=8, offset=0, now=None) -> {"total": int, "capped": bool, "items": [{"id", "title", "source", "source_title", "project", "updated_at", "atom"}]}`; `ValueError` при неизвестном типе.
  - `views.record(conn, cfg, rid, similar=None) -> Optional[dict]` с ключами `id, source, source_title, title, project ({"key","name"} или None), location, started_at, updated_at, summary, questions, keywords, atoms, facts, similar, preview, body_len`.
  - `views.Similar()` с методом `of(conn, cfg, rid) -> List[dict]`.
  - `views.set_status(conn, fact_id, status) -> str`; `status` из `done, cancelled, wrong, dropped, active`.
  - `views.ATOM_TYPES`.

- [ ] **Step 1: Написать падающие тесты**

В `tests/test_views.py` перед `if __name__`:

```python
class SearchViewTests(unittest.TestCase):
    def setUp(self):
        self.cfg, self.conn = fresh_db()
        self.ids, self.a, self.b = seed(self.conn)

    def test_search_returns_items_for_the_panel(self):
        found = views.search(self.conn, self.cfg, "субтитры", now=NOW)
        self.assertEqual((found["total"], found["capped"]), (1, False))
        self.assertEqual(found["items"], [{
            "id": self.a, "title": "Субтитры для рилса", "source": "codex", "source_title": "Codex",
            "project": "club-landing", "updated_at": "2026-11-27T10:00:00Z",
            "atom": {"type": "decision", "text": "Субтитры вшиваем через ffmpeg"}}])

    def test_search_filters_and_pages(self):
        self.assertEqual(views.search(self.conn, self.cfg, "шрифт", atom_type="fact", now=NOW)["items"][0]["id"], self.b)
        self.assertEqual(views.search(self.conn, self.cfg, "шрифт", source="github", now=NOW)["total"], 0)
        both = views.search(self.conn, self.cfg, "рилс", now=NOW)
        self.assertEqual(both["total"], 2)
        page = views.search(self.conn, self.cfg, "рилс", limit=1, offset=1, now=NOW)
        self.assertEqual((page["total"], [i["id"] for i in page["items"]]), (2, [both["items"][1]["id"]]))
        self.assertEqual(views.search(self.conn, self.cfg, "  ", now=NOW), {"total": 0, "capped": False, "items": []})

    def test_search_rejects_unknown_type(self):
        with self.assertRaises(ValueError):
            views.search(self.conn, self.cfg, "рилс", atom_type="nonsense")


class RecordViewTests(unittest.TestCase):
    def setUp(self):
        self.cfg, self.conn = fresh_db()
        self.ids, self.a, self.b = seed(self.conn)

    def test_record_card(self):
        rec = views.record(self.conn, self.cfg, self.a, views.Similar())
        self.assertEqual((rec["id"], rec["title"], rec["source_title"]), (self.a, "Субтитры для рилса", "Codex"))
        self.assertEqual(rec["project"], {"key": "club-landing", "name": "club-landing"})
        self.assertEqual(rec["summary"], "Собрали рилс с субтитрами")
        self.assertEqual(rec["keywords"], ["рилс", "субтитры"])
        self.assertEqual(rec["atoms"], [{"type": "decision", "text": "Субтитры вшиваем через ffmpeg"},
                                        {"type": "todo", "text": "Проверить шрифт на телефоне"}])
        self.assertEqual(rec["facts"], [{"id": self.ids["overdue"], "topic": "Клуб", "type": "task",
                                         "text": "Выложить пост", "status": "active"}])
        self.assertEqual((rec["preview"], rec["body_len"]), ("текст записи", 12))
        self.assertIsInstance(rec["similar"], list)

    def test_missing_record_is_none(self):
        self.assertIsNone(views.record(self.conn, self.cfg, 999))

    def test_similar_is_rebuilt_only_when_records_change(self):
        similar = views.Similar()
        similar.of(self.conn, self.cfg, self.a)
        first = similar.topics
        similar.of(self.conn, self.cfg, self.b)
        self.assertIs(similar.topics, first)
        record(self.conn, "c", "2026-11-28T10:00:00Z", title="Новая запись")
        similar.of(self.conn, self.cfg, self.a)
        self.assertIsNot(similar.topics, first)


class StatusViewTests(unittest.TestCase):
    def setUp(self):
        self.cfg, self.conn = fresh_db()
        self.ids, self.a, self.b = seed(self.conn)

    def test_done_and_back(self):
        views.set_status(self.conn, self.ids["open"], "done")
        self.assertEqual(facts.get_fact(self.conn, self.ids["open"])["status"], "done")
        views.set_status(self.conn, self.ids["open"], "active")
        self.assertEqual(facts.get_fact(self.conn, self.ids["open"])["status"], "active")

    def test_bad_status_is_value_error(self):
        for status in (None, "replaced", "nope"):
            with self.assertRaises(ValueError):
                views.set_status(self.conn, self.ids["open"], status)
```

- [ ] **Step 2: Убедиться, что тесты падают**

Run: `/usr/bin/python3 -m unittest tests.test_views -v 2>&1 | grep -E "ERROR|FAIL" | head`
Expected: ошибки `AttributeError: module 'brain.views' has no attribute 'search'` (и `record`, `Similar`, `set_status`).

- [ ] **Step 3: Реализовать**

В `brain/views.py` заменить блок импортов на:

```python
import sqlite3
import threading
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from . import connectors, context, dashboard, facts, health, pages, projects, render, topics
from . import search as search_mod
from . import status as status_mod
from .timeutil import age_days, parse
```

После констант `WORK_LIMIT, …` добавить:

```python
ATOM_TYPES = ("decision", "todo", "fix", "command", "error", "fact")
SEARCH_CAP = 200   # больше поиск не ранжирует; панель показывает «200+»
SEARCH_PAGE = 50
```

В конец файла добавить:

```python
def search(conn: sqlite3.Connection, cfg: dict, query: str, atom_type: Optional[str] = None,
           days: Optional[int] = None, source: Optional[str] = None, limit: int = 8, offset: int = 0,
           now: Optional[datetime] = None) -> dict:
    """Поиск для панели: тот же search.search, что у MCP, плюс фильтр по типу знания и постраничная выдача."""
    if atom_type and atom_type not in ATOM_TYPES:
        raise ValueError("type: одно из " + ", ".join(ATOM_TYPES))
    if days is not None and days < 1:
        raise ValueError("days: от 1")
    limit, offset = max(1, min(int(limit), SEARCH_PAGE)), max(0, int(offset))
    found = search_mod.search(conn, query, limit=SEARCH_CAP, source=source, days=days, now=now,
                              atom_type=atom_type, **cfg["search"])
    items = [{"id": r["id"], "title": r["title"], "source": r["source"],
              "source_title": render.source_name(r["source"]), "project": projects.project_key(r["project"])[1]
              if projects.project_key(r["project"])[0] else "", "updated_at": r["updated_at"], "atom": r["atom"]}
             for r in found[offset:offset + limit]]
    return {"total": len(found), "capped": len(found) >= SEARCH_CAP, "items": items}


class Similar:
    """Похожие записи. Общий расчёт тем (topics.build) дорогой, поэтому держим его, пока записи не менялись."""

    def __init__(self) -> None:
        self.stamp = None
        self.topics = None
        self.lock = threading.Lock()

    def of(self, conn: sqlite3.Connection, cfg: dict, rid: int) -> List[dict]:
        stamp = tuple(conn.execute("SELECT COUNT(*), MAX(updated_at), MAX(summarized_at) FROM records").fetchone())
        with self.lock:
            if stamp != self.stamp:
                rows = conn.execute("SELECT id, keywords, COALESCE(ai_title, title) FROM records").fetchall()
                self.topics = topics.build(((r[0], r[1], r[2]) for r in rows), stop=cfg.get("topic_stopwords") or ())
                self.stamp = stamp
            near = list(self.topics.neighbors.get(rid, []))
        out = []
        for other, score in near:
            r = conn.execute("SELECT id, source, COALESCE(ai_title, title) AS title, updated_at FROM records "
                             "WHERE id = ?", (other,)).fetchone()
            if r is not None:
                out.append({"id": r["id"], "source": r["source"], "title": r["title"],
                            "updated_at": r["updated_at"], "score": score})
        return out


def record(conn: sqlite3.Connection, cfg: dict, rid: int, similar: Optional[Similar] = None) -> Optional[dict]:
    """Карточка записи: пересказ, знания, факты из неё, похожие записи и начало текста."""
    r = search_mod.get_record(conn, rid)
    if r is None:
        return None
    key, name = projects.project_key(r["project"])
    linked = pages._facts(conn, "f.id IN (SELECT fact_id FROM fact_sources WHERE record_id = ?) "
                                "AND f.status != 'dropped'", (rid,))
    return {
        "id": r["id"], "source": r["source"], "source_title": render.source_name(r["source"]),
        "title": r["ai_title"] or r["title"], "project": {"key": key, "name": name} if key else None,
        "location": r["location"], "started_at": r["started_at"], "updated_at": r["updated_at"],
        "summary": r["summary"],
        "questions": [line.strip() for line in (r["questions"] or "").splitlines() if line.strip()],
        "keywords": [k.strip() for k in (r["keywords"] or "").split(",") if k.strip()],
        "atoms": [{"type": kind, "text": text} for kind, text in context.atoms_of(r["atoms"])],
        "facts": [{"id": f["id"], "topic": f["topic_name"], "type": f["type"], "text": f["text"],
                   "status": f["status"]} for f in linked],
        "similar": similar.of(conn, cfg, rid) if similar is not None else [],
        "preview": r["body"][:dashboard.PREVIEW_CHARS], "body_len": len(r["body"]),
    }


def set_status(conn: sqlite3.Connection, fact_id, status) -> str:
    """Смена статуса из панели: «active» — открыть заново, остальное — как set_status в MCP."""
    if status == "active":
        return facts.reopen(conn, fact_id)
    return facts.set_status(conn, fact_id, status)
```

- [ ] **Step 4: Убедиться, что тесты проходят**

Run: `/usr/bin/python3 -m unittest discover -s tests 2>&1 | tail -4`
Expected: `OK`.

- [ ] **Step 5: Коммит**

```bash
git add brain/views.py tests/test_views.py
git commit -m "feat: поиск, карточка записи и смена статуса для панели

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 5: HTTP-сервер — доступ, маршруты, статика

**Files:**
- Create: `brain/server.py`
- Create: `tests/test_server.py`

**Interfaces:**
- Consumes: `views.home`, `views.sync_state`, `views.search`, `views.record`, `views.set_status`, `views.Similar` (задачи 3–4); `db.connect`; `dashboard.build`.
- Produces:
  - `server.make_server(cfg, port=8787, token=None, dist=DIST, dev=False) -> (ThreadingHTTPServer, App)`; `port=0` — любой свободный порт; у `App` есть `port`, `token`.
  - `server.open_url(port, token) -> str`.
  - Константы `server.DIST`, `server.DEFAULT_PORT = 8787`, `server.COOKIE = "brain_token"`.
  - Маршруты: `GET /api/ping` (без входа), `GET /api/home`, `GET /api/status`, `GET /api/search`, `GET /api/records/<id>`, `POST /api/facts/<id>/status`, `GET /?t=<токен>` (вход), `GET /legacy/…` (старая панель), остальное — статика из `dist`.

- [ ] **Step 1: Написать падающие тесты**

Создать `tests/test_server.py`:

```python
"""Тесты сервера панели: /usr/bin/python3 -m unittest tests.test_server (из корня проекта)."""
from __future__ import annotations

import http.client
import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_views import make_cfg, seed  # noqa: E402
from brain import db, facts, projects, server  # noqa: E402


class ServerCase(unittest.TestCase):
    dev = False

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.cfg = make_cfg(self.tmp)
        projects.configure(self.cfg)
        conn = db.connect(self.cfg["db_path"])
        self.ids, self.a, self.b = seed(conn)
        conn.close()
        self.dist = self.tmp / "dist"
        self.dist.mkdir()
        (self.dist / "index.html").write_text("<!doctype html><title>приложение</title>", encoding="utf-8")
        (self.dist / "app.js").write_text("console.log(1)", encoding="utf-8")
        self.httpd, self.app = server.make_server(self.cfg, port=0, token="secret", dist=self.dist, dev=self.dev)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)
        self.base = f"http://127.0.0.1:{self.app.port}"

    def call(self, path, method="GET", body=None, cookie=True, headers=None):
        """(код, тело как JSON или текст, заголовки)."""
        h = {"Cookie": "brain_token=secret"} if cookie else {}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            h.update({"Content-Type": "application/json", "Origin": self.base})
        h.update(headers or {})
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                status, raw, got = r.status, r.read(), r.headers
        except urllib.error.HTTPError as e:
            status, raw, got = e.code, e.read(), e.headers
        text = raw.decode("utf-8")
        try:
            return status, json.loads(text), got
        except ValueError:
            return status, text, got


class AccessTests(ServerCase):
    def test_api_without_cookie_is_401_and_ping_is_open(self):
        status, body, _ = self.call("/api/home", cookie=False)
        self.assertEqual(status, 401)
        self.assertIn("error", body)
        self.assertEqual(self.call("/api/home", headers={"Cookie": "brain_token=wrong"})[0], 401)
        self.assertEqual(self.call("/api/ping", cookie=False)[:2], (200, {"ok": True, "app": "brain"}))

    def test_foreign_host_is_403(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.app.port, timeout=5)
        conn.request("GET", "/api/ping", headers={"Host": "evil.example"})
        self.assertEqual(conn.getresponse().status, 403)
        conn.close()

    def test_login_sets_cookie_and_redirects(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.app.port, timeout=5)
        conn.request("GET", "/?t=secret")
        r = conn.getresponse()
        cookie = r.getheader("Set-Cookie")
        self.assertEqual((r.status, r.getheader("Location")), (303, "/"))
        self.assertIn("brain_token=secret", cookie)
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)
        conn.close()
        self.assertEqual(self.call("/?t=wrong", cookie=False)[0], 401)

    def test_write_needs_own_origin_and_json(self):
        path = f"/api/facts/{self.ids['open']}/status"
        self.assertEqual(self.call(path, "POST", {"status": "done"}, headers={"Origin": "http://evil.example"})[0], 403)
        self.assertEqual(self.call(path, "POST", {"status": "done"}, headers={"Content-Type": "text/plain"})[0], 415)
        self.assertEqual(self.call(path, "POST", {"status": "done"}, cookie=False)[0], 401)
        conn = db.connect(self.cfg["db_path"])
        self.assertEqual(facts.get_fact(conn, self.ids["open"])["status"], "active")
        conn.close()

    def test_no_cors_headers(self):
        _, _, headers = self.call("/api/home")
        self.assertIsNone(headers.get("Access-Control-Allow-Origin"))


class ApiTests(ServerCase):
    def test_home_shape(self):
        status, body, headers = self.call("/api/home")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Content-Type"), "application/json; charset=utf-8")
        self.assertEqual(set(body), {"generated_at", "counts", "attention", "changes", "work", "weekly", "sources",
                                     "week_topics", "fact_types", "topics", "sync"})
        self.assertEqual([f["text"] for f in body["attention"]["overdue"]], ["Выложить пост"])

    def test_status_and_search(self):
        self.assertEqual(self.call("/api/status")[1]["state"], "none")
        status, body, _ = self.call("/api/search?q=%D1%81%D1%83%D0%B1%D1%82%D0%B8%D1%82%D1%80%D1%8B&type=todo")
        self.assertEqual((status, body["total"], body["items"][0]["atom"]["type"]), (200, 1, "todo"))
        self.assertEqual(self.call("/api/search?q=x&type=nonsense")[0], 400)
        self.assertEqual(self.call("/api/search?q=x&days=abc")[0], 400)

    def test_record_and_missing(self):
        status, body, _ = self.call(f"/api/records/{self.a}")
        self.assertEqual((status, body["title"]), (200, "Субтитры для рилса"))
        self.assertEqual(self.call("/api/records/999")[0], 404)
        self.assertEqual(self.call("/api/nothing")[0], 404)

    def test_done_and_back(self):
        path = f"/api/facts/{self.ids['open']}/status"
        status, body, _ = self.call(path, "POST", {"status": "done"})
        self.assertEqual((status, body["ok"]), (200, True))
        self.assertEqual([f["id"] for f in self.call("/api/home")[1]["attention"]["open"]], [])
        self.assertEqual(self.call(path, "POST", {"status": "active"})[0], 200)
        conn = db.connect(self.cfg["db_path"])
        self.assertEqual(facts.get_fact(conn, self.ids["open"])["status"], "active")
        conn.close()
        self.assertEqual(self.call(path, "POST", {"status": "nope"})[0], 400)
        self.assertEqual(self.call("/api/facts/999/status", "POST", {"status": "done"})[0], 400)


class StaticTests(ServerCase):
    def test_static_files_and_app_fallback(self):
        status, body, headers = self.call("/", cookie=False)
        self.assertEqual(status, 200)
        self.assertIn("приложение", body)
        self.assertEqual(headers.get("Content-Type"), "text/html; charset=utf-8")
        self.assertEqual(self.call("/app.js", cookie=False)[1], "console.log(1)")
        self.assertIn("приложение", self.call("/some/page", cookie=False)[1])
        self.assertIn("приложение", self.call("/../../etc/passwd", cookie=False)[1])

    def test_legacy_panel_needs_login_and_is_built(self):
        self.assertEqual(self.call("/legacy/", cookie=False)[0], 401)
        status, body, _ = self.call("/legacy/")
        self.assertEqual(status, 200)
        self.assertIn("<title>Второй мозг</title>", body)


class DevTests(ServerCase):
    dev = True

    def test_dev_lets_vite_in_without_cookie(self):
        self.assertEqual(self.call("/api/home", cookie=False)[0], 200)
        conn = http.client.HTTPConnection("127.0.0.1", self.app.port, timeout=5)
        conn.request("GET", "/api/home", headers={"Host": "localhost:5173"})
        self.assertEqual(conn.getresponse().status, 200)
        conn.close()
        path = f"/api/facts/{self.ids['open']}/status"
        self.assertEqual(self.call(path, "POST", {"status": "done"}, headers={"Origin": "http://localhost:5173"})[0], 200)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Убедиться, что тесты падают**

Run: `/usr/bin/python3 -m unittest tests.test_server -v 2>&1 | tail -3`
Expected: `ImportError: cannot import name 'server' from 'brain'`.

- [ ] **Step 3: Реализовать `brain/server.py`**

```python
"""Локальный сервер панели: JSON API и собранный интерфейс из brain/app/dist.

Слушает только 127.0.0.1. Видит всю базу и умеет писать, поэтому пускает по токену запуска (кука),
проверяет Host и Origin и не отдаёт заголовков CORS.
Спека: docs/superpowers/specs/2026-12-01-dashboard-app-design.md.
"""
from __future__ import annotations

import json
import mimetypes
import re
import secrets
import sqlite3
import threading
import time
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Optional, Tuple
from urllib.parse import parse_qs, urlsplit

from . import dashboard, db, views

DIST = Path(__file__).resolve().parent / "app" / "dist"
DEFAULT_PORT = 8787
PORT_TRIES = 20
COOKIE = "brain_token"
DEV_HOSTS = ("localhost:5173", "127.0.0.1:5173")   # Vite при разработке интерфейса
LEGACY_MAX_AGE = 15 * 60                            # старую панель пересобираем не чаще
WRITE_WAIT_MS = 5000
MAX_BODY = 64 * 1024


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


class App:
    """Состояние одного запуска сервера: настройки, токен, порт, кеш похожих записей."""

    def __init__(self, cfg: dict, token: Optional[str] = None, dist: Path = DIST, dev: bool = False):
        self.cfg = cfg
        self.token = token or secrets.token_urlsafe(24)
        self.dist = Path(dist)
        self.dev = dev
        self.port = 0
        self.similar = views.Similar()
        self.legacy_lock = threading.Lock()

    def connect(self) -> sqlite3.Connection:
        """Соединение на запрос. Запись ждёт занятую базу недолго: дальше сервер ответит 503."""
        conn = db.connect(self.cfg["db_path"])
        conn.execute(f"PRAGMA busy_timeout = {WRITE_WAIT_MS}")
        return conn

    def hosts(self) -> Tuple[str, ...]:
        own = (f"127.0.0.1:{self.port}", f"localhost:{self.port}")
        return own + DEV_HOSTS if self.dev else own

    def legacy(self) -> Path:
        """Старая панель (brain dashboard): собираем при первом обращении и когда снимок устарел."""
        out = Path(self.cfg["db_path"]).expanduser().parent / "dashboard.html"
        with self.legacy_lock:
            if not out.exists() or time.time() - out.stat().st_mtime > LEGACY_MAX_AGE:
                conn = self.connect()
                try:
                    out = dashboard.build(conn, self.cfg)
                finally:
                    conn.close()
        return out


def _int(value: str, name: str) -> Optional[int]:
    if value == "":
        return None
    try:
        return int(value)
    except ValueError:
        raise ApiError(400, f"{name}: нужно целое число")


class Handler(BaseHTTPRequestHandler):
    server_version = "brain"
    app: App  # задаётся в make_server

    def log_message(self, fmt, *args) -> None:  # в терминале и логе значка тишина
        pass

    def do_GET(self) -> None:
        self.route("GET")

    def do_POST(self) -> None:
        self.route("POST")

    def route(self, method: str) -> None:
        try:
            if (self.headers.get("Host") or "").lower() not in self.app.hosts():
                raise ApiError(403, "Чужой адрес")
            url = urlsplit(self.path)
            query = parse_qs(url.query)
            if url.path == "/api/ping":
                self.send_json(200, {"ok": True, "app": "brain"})
            elif url.path.startswith("/api/"):
                self.check_token()
                if method == "POST":
                    self.check_write()
                self.send_json(200, self.api(method, url.path, query))
            elif method != "GET":
                raise ApiError(405, "Метод не поддерживается")
            elif url.path == "/" and "t" in query:
                self.login(query["t"][0])
            elif url.path == "/legacy" or url.path.startswith("/legacy/"):
                self.check_token()
                self.send_file(self.app.legacy(), "text/html; charset=utf-8")
            else:
                self.static(url.path)
        except ApiError as exc:
            self.send_json(exc.status, {"error": exc.message})
        except ValueError as exc:  # неверные параметры: тип знания, статус, номер факта
            self.send_json(400, {"error": str(exc)})
        except sqlite3.OperationalError as exc:
            busy = "locked" in str(exc) or "busy" in str(exc)
            self.send_json(503 if busy else 500, {"error": "База занята, попробуй ещё раз" if busy else str(exc)})
        except Exception as exc:  # noqa: BLE001 — один запрос не должен ронять сервер
            self.send_json(500, {"error": f"Внутренняя ошибка: {exc}"})

    # ---- доступ
    def check_token(self) -> None:
        if self.app.dev:
            return
        try:
            cookie = SimpleCookie(self.headers.get("Cookie") or "")
        except CookieError:
            cookie = SimpleCookie()
        got = cookie[COOKIE].value if COOKIE in cookie else ""
        if not secrets.compare_digest(got.encode("utf-8"), self.app.token.encode("utf-8")):
            raise ApiError(401, "Нужен вход: открой базу из значка в меню или командой brain serve --open")

    def check_write(self) -> None:
        if (self.headers.get("Origin") or "") not in tuple("http://" + h for h in self.app.hosts()):
            raise ApiError(403, "Запись только со страницы панели")
        if (self.headers.get("Content-Type") or "").split(";")[0].strip().lower() != "application/json":
            raise ApiError(415, "Нужен Content-Type: application/json")

    def login(self, token: str) -> None:
        if not secrets.compare_digest(token.encode("utf-8"), self.app.token.encode("utf-8")):
            raise ApiError(401, "Ссылка устарела: открой базу заново")
        self.send_response(303)
        self.send_header("Location", "/")
        self.send_header("Set-Cookie", f"{COOKIE}={self.app.token}; Path=/; HttpOnly; SameSite=Strict")
        self.send_header("Content-Length", "0")
        self.end_headers()

    # ---- API
    def api(self, method: str, path: str, query: dict) -> dict:
        def q(name: str) -> str:
            return (query.get(name) or [""])[0]

        conn = self.app.connect()
        try:
            if method == "GET" and path == "/api/home":
                return views.home(conn, self.app.cfg)
            if method == "GET" and path == "/api/status":
                return views.sync_state(conn, self.app.cfg)
            if method == "GET" and path == "/api/search":
                return views.search(conn, self.app.cfg, q("q"), atom_type=q("type") or None,
                                    days=_int(q("days"), "days"), source=q("source") or None,
                                    limit=_int(q("limit"), "limit") or 8, offset=_int(q("offset"), "offset") or 0)
            m = re.fullmatch(r"/api/records/(\d+)", path)
            if method == "GET" and m:
                rec = views.record(conn, self.app.cfg, int(m.group(1)), self.app.similar)
                if rec is None:
                    raise ApiError(404, "Такой записи нет")
                return rec
            m = re.fullmatch(r"/api/facts/(\d+)/status", path)
            if method == "POST" and m:
                return {"ok": True, "message": views.set_status(conn, int(m.group(1)), self.read_json().get("status"))}
            raise ApiError(404, "Нет такого адреса")
        finally:
            conn.close()

    def read_json(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length <= 0 or length > MAX_BODY:
            raise ApiError(400, "Пустой или слишком большой запрос")
        try:
            data = json.loads(self.rfile.read(length).decode("utf-8"))
        except ValueError:
            raise ApiError(400, "Тело запроса — не JSON")
        if not isinstance(data, dict):
            raise ApiError(400, "Тело запроса — не объект")
        return data

    # ---- ответы
    def send_json(self, status: int, data: dict) -> None:
        self.send_bytes(status, json.dumps(data, ensure_ascii=False).encode("utf-8"),
                        "application/json; charset=utf-8", "no-store")

    def send_file(self, file: Path, ctype: str) -> None:
        self.send_bytes(200, file.read_bytes(), ctype, "no-cache")

    def send_bytes(self, status: int, body: bytes, ctype: str, cache: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def static(self, path: str) -> None:
        """Файл из dist; любой другой путь — само приложение (index.html)."""
        root = self.app.dist.resolve()
        file = (root / path.lstrip("/")).resolve()
        if root not in file.parents or not file.is_file():
            file = root / "index.html"
        ctype = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json", "image/svg+xml"):
            ctype += "; charset=utf-8"
        self.send_file(file, ctype)


def make_server(cfg: dict, port: int = DEFAULT_PORT, token: Optional[str] = None, dist: Path = DIST,
                dev: bool = False) -> Tuple[ThreadingHTTPServer, App]:
    """Сервер на 127.0.0.1. port=0 — любой свободный; иначе этот порт или один из следующих PORT_TRIES."""
    app = App(cfg, token, dist, dev)
    handler = type("BrainHandler", (Handler,), {"app": app})
    last: Optional[OSError] = None
    httpd = None
    for candidate in ([0] if port == 0 else range(port, port + PORT_TRIES)):
        try:
            httpd = ThreadingHTTPServer(("127.0.0.1", candidate), handler)
            break
        except OSError as exc:
            last = exc
    if httpd is None:
        raise last or OSError("нет свободного порта")
    httpd.daemon_threads = True
    app.port = httpd.server_address[1]
    return httpd, app


def open_url(port: int, token: str) -> str:
    return f"http://127.0.0.1:{port}/?t={token}"
```

- [ ] **Step 4: Убедиться, что тесты проходят**

Run: `/usr/bin/python3 -m unittest tests.test_server -v 2>&1 | tail -6`
Expected: `OK`, 12 тестов. `test_legacy_panel_needs_login_and_is_built` собирает старую панель из `brain/web/` — это несколько секунд.

- [ ] **Step 5: Коммит**

```bash
git add brain/server.py tests/test_server.py
git commit -m "feat: локальный сервер панели — доступ по токену, API и статика

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 6: Команда `brain serve`

**Files:**
- Modify: `brain/server.py` (в конец файла)
- Modify: `brain/cli.py` (`cmd_dashboard` — рядом новая функция; `build_parser`)
- Test: `tests/test_server.py`

**Interfaces:**
- Consumes: `make_server`, `open_url`, `DIST`, `DEFAULT_PORT` (задача 5).
- Produces: `server.state_path(cfg) -> Path` (`data/server.json`), `server.read_state(cfg) -> Optional[dict]` (`{"pid", "port", "token"}` живого сервера), `server.write_state(cfg, port, token) -> Path`, `server.serve(cfg, port=8787, open_browser=False, dev=False, dist=DIST) -> int`. Команда `brain serve [--open] [--port N] [--dev]`.

- [ ] **Step 1: Написать падающие тесты**

В `tests/test_server.py` добавить импорты `import io`, `import os`, `import stat`, `from contextlib import redirect_stderr, redirect_stdout`, `from unittest import mock`, в импорт `brain` — `cli`, и классы перед `if __name__`:

```python
class StateTests(ServerCase):
    def test_state_file_points_to_live_server_and_is_private(self):
        path = server.write_state(self.cfg, self.app.port, self.app.token)
        self.assertEqual(path, self.tmp / "server.json")
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        self.assertEqual(server.read_state(self.cfg), {"pid": os.getpid(), "port": self.app.port, "token": "secret"})

    def test_dead_or_missing_state_is_none(self):
        self.assertIsNone(server.read_state(self.cfg))
        server.state_path(self.cfg).write_text(json.dumps({"pid": os.getpid(), "port": 1, "token": "x"}))
        self.assertIsNone(server.read_state(self.cfg))   # процесс жив, но порт не отвечает
        server.state_path(self.cfg).write_text("не json")
        self.assertIsNone(server.read_state(self.cfg))

    def test_serve_reuses_running_server_and_only_opens_browser(self):
        server.write_state(self.cfg, self.app.port, self.app.token)
        with mock.patch("brain.server.subprocess.run") as run, redirect_stdout(io.StringIO()):
            code = server.serve(self.cfg, open_browser=True)
        self.assertEqual(code, 0)
        run.assert_called_once_with(["/usr/bin/open", f"http://127.0.0.1:{self.app.port}/?t=secret"], check=False)

    def test_serve_without_built_app_explains_how_to_build(self):
        err = io.StringIO()
        with redirect_stderr(err):
            code = server.serve(self.cfg, dist=self.tmp / "nothing")
        self.assertEqual(code, 1)
        self.assertIn("npm run build", err.getvalue())


class CliTests(unittest.TestCase):
    def test_serve_command_passes_options(self):
        with mock.patch("brain.server.serve", return_value=0) as serve, \
                mock.patch("brain.cli.config.load", return_value={"db_path": "x"}):
            self.assertEqual(cli.main(["serve", "--open", "--port", "9000", "--dev"]), 0)
        serve.assert_called_once_with({"db_path": "x"}, port=9000, open_browser=True, dev=True)
```

- [ ] **Step 2: Убедиться, что тесты падают**

Run: `/usr/bin/python3 -m unittest tests.test_server.StateTests tests.test_server.CliTests -v 2>&1 | tail -4`
Expected: `AttributeError: module 'brain.server' has no attribute 'write_state'` и ошибка разбора аргумента `serve`.

- [ ] **Step 3: Реализовать запуск в `brain/server.py`**

В блок импортов добавить `import os`, `import signal`, `import subprocess`, `import sys`, `import urllib.request`. В конец файла:

```python
def state_path(cfg: dict) -> Path:
    return Path(cfg["db_path"]).expanduser().parent / "server.json"


def write_state(cfg: dict, port: int, token: str) -> Path:
    """Где живёт сервер — для повторного brain serve --open. В файле токен, поэтому права 600."""
    path = state_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps({"pid": os.getpid(), "port": port, "token": token}), encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)
    return path


def read_state(cfg: dict) -> Optional[dict]:
    """Живой сервер по server.json: процесс существует и на его порту отвечает наш /api/ping."""
    try:
        st = json.loads(state_path(cfg).read_text(encoding="utf-8"))
        pid, port, token = int(st["pid"]), int(st["port"]), str(st["token"])
        os.kill(pid, 0)
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/ping", timeout=1) as r:
            if json.loads(r.read().decode("utf-8")).get("app") != "brain":
                return None
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return {"pid": pid, "port": port, "token": token}


def serve(cfg: dict, port: int = DEFAULT_PORT, open_browser: bool = False, dev: bool = False,
          dist: Path = DIST) -> int:
    """brain serve: поднять сервер и работать до Ctrl+C. Если сервер уже есть — только открыть браузер."""
    running = read_state(cfg)
    if running:
        print(f"Сервер уже работает: http://127.0.0.1:{running['port']}/")
        if open_browser:
            subprocess.run(["/usr/bin/open", open_url(running["port"], running["token"])], check=False)
        return 0
    if not (Path(dist) / "index.html").is_file():
        print("Нет собранного интерфейса (brain/app/dist). Собери: cd brain/app && npm ci && npm run build",
              file=sys.stderr)
        return 1
    httpd, app = make_server(cfg, port, dist=dist, dev=dev)
    path = write_state(cfg, app.port, app.token)
    url = open_url(app.port, app.token)
    print(f"Панель: {url}\nОстановить: Ctrl+C", flush=True)
    if open_browser:
        subprocess.run(["/usr/bin/open", url], check=False)

    def stop(*_args) -> None:  # значок меню завершает сервер сигналом TERM
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        try:
            path.unlink()
        except OSError:
            pass
    return 0
```

- [ ] **Step 4: Добавить команду в `brain/cli.py`**

После функции `cmd_dashboard` добавить:

```python
def cmd_serve(args, cfg) -> int:
    from . import server
    return server.serve(cfg, port=args.port, open_browser=args.open, dev=args.dev)
```

В `build_parser` после блока парсера `dashboard` (перед `s = sub.add_parser("mcp", …)`) добавить:

```python
    s = sub.add_parser("serve", help="запустить панель-приложение: локальный сервер и интерфейс в браузере")
    s.add_argument("--open", action="store_true", help="открыть панель в браузере")
    s.add_argument("--port", type=int, default=8787, help="порт; если занят — следующий свободный")
    s.add_argument("--dev", action="store_true",
                   help="разработка интерфейса: пускать Vite с localhost:5173 без токена")
    s.set_defaults(func=cmd_serve)
```

В комментарии второй строки `bin/brain` дописать `| serve`:

```sh
# brain sync | search "запрос" | show ID | status | summarize | mcp | serve
```

- [ ] **Step 5: Убедиться, что тесты проходят**

Run: `/usr/bin/python3 -m unittest discover -s tests 2>&1 | tail -4`
Expected: `OK`.

- [ ] **Step 6: Проверить руками, что без сборки команда объясняет, что делать**

Run: `bin/brain serve; echo "код $?"`
Expected: строка «Нет собранного интерфейса (brain/app/dist). Собери: …» и `код 1` (папки `brain/app/dist` ещё нет).

- [ ] **Step 7: Коммит**

```bash
git add brain/server.py brain/cli.py bin/brain tests/test_server.py
git commit -m "feat: команда brain serve — запуск панели и повторное открытие

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 7: Каркас интерфейса — сборка, стили, шапка, показатели

**Files:**
- Create: `brain/app/package.json`, `brain/app/tsconfig.json`, `brain/app/vite.config.ts`, `brain/app/index.html`
- Create: `brain/app/src/main.tsx`, `brain/app/src/App.tsx`, `brain/app/src/api.ts`, `brain/app/src/format.ts`
- Create: `brain/app/src/styles/tokens.css`, `brain/app/src/styles/app.css`
- Create: `brain/app/src/components/Icon.tsx`, `TopBar.tsx`, `StatStrip.tsx`
- Create (сборкой): `brain/app/dist/`, `brain/app/package-lock.json`

**Interfaces:**
- Consumes: API из задач 5–6.
- Produces: типы `Home`, `Fact`, `Change`, `Source`, `Sync`, `SearchItem`, `SearchResult`, `RecordCard`, класс `ApiError`, объект `api` (`home`, `status`, `search`, `record`, `setStatus`) в `src/api.ts`; `n`, `plural`, `words`, `dm`, `hm`, тип `Forms`, `sourceColor` в `src/format.ts`; компоненты `Icon`, `TopBar`, `StatStrip`; тип `AttTab = "overdue" | "open" | "stale" | "priorities"` и тип `Step = "sources" | "records" | "facts" | "topics"` в `src/App.tsx`.

- [ ] **Step 1: Файлы сборки**

`brain/app/package.json`:

```json
{
  "name": "brain-app",
  "private": true,
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "tsc --noEmit && vite build",
    "test:smoke": "node tests/smoke.mjs"
  },
  "dependencies": {
    "react": "19.3.1",
    "react-dom": "19.3.1"
  },
  "devDependencies": {
    "@types/react": "19.3.3",
    "@types/react-dom": "19.3.0",
    "@vitejs/plugin-react": "6.3.0",
    "playwright": "1.65.1",
    "typescript": "7.0.2",
    "vite": "8.4.0"
  }
}
```

`brain/app/tsconfig.json`:

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "lib": ["ES2022", "DOM", "DOM.Iterable"],
    "module": "ESNext",
    "moduleResolution": "bundler",
    "jsx": "react-jsx",
    "strict": true,
    "noUnusedLocals": true,
    "noUnusedParameters": true,
    "noEmit": true,
    "skipLibCheck": true,
    "isolatedModules": true,
    "types": ["vite/client"]
  },
  "include": ["src"]
}
```

`brain/app/vite.config.ts`:

```ts
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Сборка лежит в репозитории (brain/app/dist): имена файлов без хеша, чтобы дифф был читаемым.
export default defineConfig({
  plugins: [react()],
  build: {
    outDir: "dist",
    emptyOutDir: true,
    rollupOptions: { output: { entryFileNames: "app.js", chunkFileNames: "[name].js", assetFileNames: "[name][extname]" } },
  },
  // npm run dev вместе с `brain serve --dev`: запросы к API уходят на сервер панели.
  server: { port: 5173, proxy: { "/api": "http://127.0.0.1:8787", "/legacy": "http://127.0.0.1:8787" } },
});
```

`brain/app/index.html`:

```html
<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Второй мозг</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Golos+Text:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&family=Spectral:ital,wght@0,300;0,400;0,500;1,300;1,400&display=swap" rel="stylesheet">
</head>
<body>
<div id="root"></div>
<script type="module" src="/src/main.tsx"></script>
</body>
</html>
```

- [ ] **Step 2: Стили — токены дизайн-системы и стили макета**

Токены копируются из дизайн-системы версии 1.1.0:

```bash
mkdir -p brain/app/src/styles brain/app/src/components
cp /Users/vladilen/Documents/dev/vladilen-design-system/exports/tokens.css brain/app/src/styles/tokens.css
grep -c -- "--glass" brain/app/src/styles/tokens.css
```

Expected: `21` (семь переменных стекла в трёх блоках темы). Если `0` — в дизайн-системе не собрана версия 1.1.0: выполнить там `node build.mjs`.

`app.css` собирается из утверждённого макета (`data/mockups/src/home2.tpl.html`, в git не попадает, лежит только на этой машине). Запустить из корня проекта:

```bash
/usr/bin/python3 - <<'EOF'
from pathlib import Path

src = Path("/Users/vladilen/brain/data/mockups/src/home2.tpl.html").read_text(encoding="utf-8")
css = src[src.index("<style>") + 7:src.index("</style>")]
body = css[css.index("*, *::before, *::after { box-sizing: border-box; }"):]
# Граф на главном экране не показывается: его стили придут на этапе 3.
graph = body.index("/* Граф */")
body = body[:graph] + body[body.index("/* Складной блок"):]
head = '''/* Панель-приложение. Значения — из дизайн-системы (tokens.css); ниже короткие имена для них.
   Матовое стекло и «обои» — исключение системы 1.1.0 для продуктовых панелей. */
:root {
  --bg: var(--color-bg); --surface: var(--color-surface); --sunken: var(--color-surface-sunken);
  --line: var(--color-line); --line-strong: var(--color-line-strong);
  --ink: var(--color-ink); --ink-muted: var(--color-ink-muted); --ink-subtle: var(--color-ink-subtle);
  --accent: var(--color-accent); --accent-soft: var(--color-accent-soft); --accent-text: var(--color-accent-text);
  --success: var(--color-success); --success-soft: var(--color-success-soft);
  --warning: var(--color-warning); --warning-soft: var(--color-warning-soft);
  --danger: var(--color-danger); --danger-soft: var(--color-danger-soft);
  --r-s: var(--radius-md); --r-m: var(--radius-lg); --r-l: 14px;
  --hair: var(--glass-hairline); --frost: var(--glass-frost); --wallpaper: var(--glass-wallpaper);
  --shadow: var(--shadow-1); --shadow-pop: var(--shadow-3);
  /* Цвета источников и типов фактов: палитры графиков в системе пока нет, значения из brain/web/style.css. */
  --s1: #7C3AED; --s2: #16a070; --s3: #eb6834; --s4: #2a78d6; --s5: #e87ba4; --s6: #eda100; --s7: #008b9a;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) { --s1: #8e72f2; --s2: #199e70; --s3: #d95926; --s4: #3987e5; --s5: #d55181; --s6: #c98500; --s7: #36b7c5; }
}
:root[data-theme="dark"] { --s1: #8e72f2; --s2: #199e70; --s3: #d95926; --s4: #3987e5; --s5: #d55181; --s6: #c98500; --s7: #36b7c5; }

'''
tail = '''
/* Столбцы графика сжимаются на узком экране: подписи недель не распирают карточку */
.chart div { min-width: 0; }

/* Ссылки на старую панель в шапке */
a.tablink { display: inline-flex; align-items: center; gap: 4px; height: 32px; padding: 0 12px; border-radius: var(--r-s); font-weight: 500; font-size: 14px; color: var(--ink-muted); text-decoration: none; }
a.tablink:hover { background: var(--glass); color: var(--ink); }
a.tablink .icon { width: 12px; height: 12px; }

/* Сообщение об ошибке и заготовки на время загрузки */
.banner { margin: 16px 0 0; padding: 10px 14px; border-radius: var(--r-m); background: var(--danger-soft); color: var(--danger); font-size: 14px; }
.skel { border-radius: var(--r-l); background: var(--glass); border: 1px solid var(--glass-edge); }
.empty { padding: 18px 0 6px; color: var(--ink-muted); font-size: 14.5px; }

/* Уведомление с действием */
.toast { display: flex; align-items: center; gap: 12px; }
.toast button { border: 0; background: none; padding: 0; font-weight: 500; color: inherit; text-decoration: underline; }

/* Карточка записи */
.scrim { position: fixed; inset: 0; z-index: 30; background: rgba(14, 11, 20, .32); }
.rp { position: fixed; top: 0; right: 0; bottom: 0; z-index: 31; width: min(560px, 100vw); overflow-y: auto; padding: 20px 24px 32px; background: var(--glass-strong); border-left: 1px solid var(--glass-edge); -webkit-backdrop-filter: var(--frost); backdrop-filter: var(--frost); box-shadow: var(--shadow-pop); }
.rp-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }
.rp h2 { font: 400 24px/1.25 var(--font-display); letter-spacing: -.005em; }
.rp h3 { margin: 20px 0 8px; font: 500 12px var(--font-mono); letter-spacing: .07em; text-transform: uppercase; color: var(--ink-subtle); }
.rp p { font-size: 14.5px; }
.rp li { padding: 7px 0; border-top: 1px solid var(--hair); font-size: 14.5px; }
.rp li:first-child { border-top: 0; }
.rp pre { margin: 0; padding: 12px; border-radius: var(--r-m); background: var(--hair); font: 400 13px/1.6 var(--font-mono); white-space: pre-wrap; overflow-wrap: anywhere; }
.rp .ty { font: 500 11px var(--font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--ink-subtle); margin-right: 6px; }
.rp .sim { display: block; width: 100%; padding: 0; border: 0; background: none; text-align: left; color: var(--accent-text); font-size: 14.5px; }
.rp .sim:hover { text-decoration: underline; }
'''
out = Path("brain/app/src/styles/app.css")
out.write_text(head + body.rstrip() + "\n" + tail, encoding="utf-8")
print(len(out.read_text(encoding="utf-8").splitlines()), "строк")
EOF
grep -c "position: fixed" brain/app/src/styles/app.css; grep -c "\.g \.n" brain/app/src/styles/app.css
```

Expected: около 265 строк; `position: fixed` встречается 4 раза (обои, уведомление, затемнение, карточка записи); `.g .n` — `0` раз (стили графа вырезаны).

- [ ] **Step 3: `src/format.ts`**

```ts
// Числа, склонения и даты по-русски.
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
```

- [ ] **Step 4: `src/api.ts`**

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
};
export type Home = {
  generated_at: string;
  counts: { sources_on: number; sources_all: number; records: number; knowledge: number; facts: number; topics: number };
  attention: { overdue: Fact[]; open: Fact[]; stale: Fact[]; priorities: Fact[] };
  changes: { total: number; items: Change[] };
  work: { records: number; projects: number; items: { key: string; name: string; count: number; last_title: string }[] };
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
  setStatus: (id: number, status: "done" | "active") =>
    request<{ ok: boolean; message: string }>(`/api/facts/${id}/status`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ status }),
    }),
};
```

- [ ] **Step 5: `src/components/Icon.tsx`**

```tsx
// Линейные значки 1,5px со скруглёнными концами (правило дизайн-системы до появления своего набора).
const PATHS = {
  search: <><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></>,
  check: <path d="m5 12.5 4.5 4.5L19 7.5" />,
  chev: <path d="m9 6 6 6-6 6" />,
  out: <><path d="M7 17 17 7" /><path d="M9 7h8v8" /></>,
  x: <path d="M6 6l12 12M18 6 6 18" />,
};

export function Icon({ name, className = "" }: { name: keyof typeof PATHS; className?: string }) {
  return <svg className={`icon ${className}`.trim()} viewBox="0 0 24 24" aria-hidden="true">{PATHS[name]}</svg>;
}
```

- [ ] **Step 6: `src/components/TopBar.tsx`**

```tsx
import { useEffect, useState } from "react";
import type { Sync } from "../api";
import { dm, hm, plural } from "../format";
import { Icon } from "./Icon";

// «Проекты», «Граф» и «База» на этапе 1 открывают старую панель в новой вкладке.
const LEGACY: [string, string][] = [["Проекты", "/legacy/#projects"], ["Граф", "/legacy/#graph"], ["База", "/legacy/#records"]];
const THEME_KEY = "brain.theme";

function syncLabel(sync: Sync): string {
  if (sync.state === "sync" || sync.state === "summarize") return "Идёт синхронизация";
  if (!sync.finished_at) return "Синхронизации ещё не было";
  return `${dm(sync.finished_at)}, ${hm(sync.finished_at)}`;
}

export function TopBar({ sync, onSync }: { sync: Sync | null; onSync: () => void }) {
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
          <button type="button" aria-current="page">Сегодня</button>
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

- [ ] **Step 7: `src/components/StatStrip.tsx`**

```tsx
import type { Home } from "../api";
import type { AttTab } from "../App";
import { n, plural } from "../format";

export function StatStrip({ home, tab, onTab, onWeek }: {
  home: Home; tab: AttTab; onTab: (tab: AttTab) => void; onWeek: () => void;
}) {
  const a = home.attention;
  const stats: { id: AttTab | "week"; value: number; label: string; bad?: boolean }[] = [
    { id: "overdue", value: a.overdue.length, bad: a.overdue.length > 0,
      label: plural(a.overdue.length, ["задача просрочена", "задачи просрочены", "задач просрочено"]) },
    { id: "open", value: a.open.length, label: "в работе" },
    { id: "priorities", value: a.priorities.length, label: plural(a.priorities.length, ["приоритет", "приоритета", "приоритетов"]) },
    { id: "week", value: home.changes.total,
      label: `${plural(home.changes.total, ["изменение", "изменения", "изменений"])} за неделю` },
  ];
  return (
    <div className="stats glass rise" id="stats">
      {stats.map((s) => (
        <button key={s.id} type="button" className={s.bad ? "bad" : ""} aria-pressed={s.id === tab}
          onClick={() => (s.id === "week" ? onWeek() : onTab(s.id))}>
          <strong>{n(s.value)}</strong><span>{s.label}</span>
        </button>
      ))}
    </div>
  );
}
```

- [ ] **Step 8: `src/App.tsx` и `src/main.tsx` — каркас с шапкой и показателями**

`brain/app/src/App.tsx`:

```tsx
import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError, type Home } from "./api";
import { StatStrip } from "./components/StatStrip";
import { TopBar } from "./components/TopBar";

export type AttTab = "overdue" | "open" | "stale" | "priorities";
export type Step = "sources" | "records" | "facts" | "topics";

const message = (e: unknown) => (e instanceof ApiError ? e.message : "Не получилось загрузить данные");

function Skeleton() {
  return (
    <div aria-busy="true" aria-label="Загрузка">
      <div className="skel" style={{ height: 180, marginTop: 44 }} />
      <div className="skel" style={{ height: 56, marginTop: 28 }} />
      <div className="skel" style={{ height: 320, marginTop: 28 }} />
    </div>
  );
}

export function App() {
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

  useEffect(() => { void load(); }, [load]);

  // Сервер недоступен — пробуем снова раз в 5 секунд.
  useEffect(() => {
    if (!error) return;
    const id = setInterval(() => { void load(); }, 5000);
    return () => clearInterval(id);
  }, [error, load]);

  // Раз в 30 секунд сверяем состояние синхронизации; закончилась новая — перечитываем экран.
  const finished = home?.sync.finished_at ?? null;
  useEffect(() => {
    if (error) return;
    const id = setInterval(async () => {
      try {
        const sync = await api.status();
        if (sync.finished_at !== finished) void load();
        else setHome((h) => h && { ...h, sync });
      } catch (e) {
        setError(message(e));
      }
    }, 30000);
    return () => clearInterval(id);
  }, [error, finished, load]);

  return (
    <>
      <TopBar sync={home?.sync ?? null} onSync={() => undefined} />
      <main className="wrap">
        {error && <p className="banner" role="alert">{error}</p>}
        {home ? (
          <StatStrip home={home} tab={tab} onTab={setTab} onWeek={() => undefined} />
        ) : (
          !error && <Skeleton />
        )}
      </main>
    </>
  );
}
```

`brain/app/src/main.tsx`:

```tsx
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import "./styles/tokens.css";
import "./styles/app.css";

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
```

- [ ] **Step 9: Установить зависимости и собрать**

```bash
cd brain/app
perl -e 'alarm shift; exec @ARGV' 300 npm install --no-audit --no-fund
perl -e 'alarm shift; exec @ARGV' 120 npm run build
ls dist
```

Expected: `tsc` без ошибок, строка `✓ built in …`, в `dist` три файла: `app.js`, `index.css`, `index.html`. В корне появился `package-lock.json`.

- [ ] **Step 10: Проверить в браузере**

```bash
cd /Users/vladilen/brain && bin/brain serve --open
```

Expected: в браузере открывается страница без токена в адресе; шапка со стеклом, «Сегодня» выделено, три ссылки с стрелкой, метка синхронизации; под шапкой строка из четырёх показателей с настоящими числами. Клик по «в работе» подчёркивает этот показатель. `Ctrl+C` в терминале останавливает сервер, `data/server.json` исчезает.

- [ ] **Step 11: Коммит**

```bash
git add brain/app/package.json brain/app/package-lock.json brain/app/tsconfig.json brain/app/vite.config.ts brain/app/index.html brain/app/src brain/app/dist
git commit -m "feat: каркас панели-приложения — сборка, стили, шапка и показатели

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 8: Задачи, изменения, активность и «Как это устроено»

**Files:**
- Create: `brain/app/src/components/AttentionCard.tsx`, `ChangesCard.tsx`, `Activity.tsx`, `HowItWorks.tsx`, `Toast.tsx`
- Modify: `brain/app/src/App.tsx`
- Modify (сборкой): `brain/app/dist/`

**Interfaces:**
- Consumes: типы и `api` из `src/api.ts`, `format.ts`, `Icon`, `AttTab`, `Step` (задача 7).
- Produces: компоненты `AttentionCard({ attention, tab, onTab, onDone })`, `ChangesCard({ changes })`, `Activity({ home })`, `HowItWorks({ home, open, step, onChange })`, `Toast({ text, action?, onClose })`; тип `ToastState = { text: string; action?: { label: string; run: () => void } }` в `Toast.tsx`.

- [ ] **Step 1: `src/components/Toast.tsx`**

```tsx
import { useEffect } from "react";

export type ToastState = { text: string; action?: { label: string; run: () => void } };

// Одно короткое сообщение о результате действия. С действием («Вернуть») висит 6 секунд, без него — 4.
export function Toast({ text, action, onClose }: ToastState & { onClose: () => void }) {
  useEffect(() => {
    const id = setTimeout(onClose, action ? 6000 : 4000);
    return () => clearTimeout(id);
  }, [text, action, onClose]);

  return (
    <div className="toast" role="status">
      <span>{text}</span>
      {action && <button type="button" onClick={() => { action.run(); onClose(); }}>{action.label}</button>}
    </div>
  );
}
```

- [ ] **Step 2: `src/components/AttentionCard.tsx`**

```tsx
import { useEffect, useState } from "react";
import type { Fact, Home } from "../api";
import type { AttTab } from "../App";
import { dm } from "../format";
import { Icon } from "./Icon";

const TABS: [AttTab, string][] = [["overdue", "Просрочено"], ["open", "В работе"], ["stale", "Без движения"], ["priorities", "Приоритеты"]];
const EMPTY: Record<AttTab, string> = {
  overdue: "Просроченного нет.", open: "Открытых задач нет.", stale: "Залежавшихся задач нет.", priorities: "Приоритеты не заданы.",
};
const LIMIT = 4;

function Due({ fact }: { fact: Fact }) {
  if (!fact.due) return null;
  return fact.overdue_days
    ? <span className="pill bad">срок {dm(fact.due)}, на {fact.overdue_days} дн.</span>
    : <span className="pill">срок {dm(fact.due)}</span>;
}

export function AttentionCard({ attention, tab, onTab, onDone }: {
  attention: Home["attention"]; tab: AttTab; onTab: (tab: AttTab) => void; onDone: (fact: Fact) => void;
}) {
  const [all, setAll] = useState(false);
  useEffect(() => setAll(false), [tab]);

  const list = attention[tab];
  const shown = all ? list : list.slice(0, LIMIT);
  // «Без движения» показываем, только если там что-то есть.
  const tabs = TABS.filter(([id]) => id !== "stale" || attention.stale.length > 0);

  return (
    <div className="card glass" id="attention">
      <div className="card-head">
        <h3>Требует внимания</h3>
        <div className="seg" role="group" aria-label="Что показать">
          {tabs.map(([id, name]) => (
            <button key={id} type="button" aria-pressed={id === tab} onClick={() => onTab(id)}>
              {name}<span className="num">{attention[id].length}</span>
            </button>
          ))}
        </div>
      </div>
      <div id="att-list">
        {shown.length === 0 && <p className="empty">{EMPTY[tab]}</p>}
        {shown.map((fact) => (
          <div className="item" key={fact.id}>
            <div>
              <p>{fact.text}</p>
              <div className="meta">
                <span className="topic">{fact.topic}</span>
                <Due fact={fact} />
                {tab !== "priorities" && <span>висит {fact.age_days} дн.</span>}
              </div>
            </div>
            {tab !== "priorities" && (
              <button className="check" type="button" data-done={fact.id} aria-label="Готово" title="Готово" onClick={() => onDone(fact)}>
                <Icon name="check" />
              </button>
            )}
          </div>
        ))}
        {list.length > shown.length && (
          <button className="more" type="button" onClick={() => setAll(true)}>Показать ещё {list.length - shown.length}</button>
        )}
      </div>
    </div>
  );
}
```

- [ ] **Step 3: `src/components/ChangesCard.tsx`**

```tsx
import { useState } from "react";
import type { Change, Home } from "../api";
import { words } from "../format";

const KIND: Record<Change["kind"], [string, string]> = {
  decision: ["решение", "soft"], done: ["выполнено", "ok"], cancelled: ["отменено", ""], replaced: ["уточнение", ""],
};
const LIMIT = 4;

export function ChangesCard({ changes }: { changes: Home["changes"] }) {
  const [all, setAll] = useState(false);
  const shown = all ? changes.items : changes.items.slice(0, LIMIT);
  const hidden = changes.total - changes.items.length; // сервер отдаёт первые 20

  return (
    <div className="card glass" id="changes">
      <div className="card-head">
        <h3>Что изменилось за неделю</h3>
        <span className="hint">{words(changes.total, ["изменение", "изменения", "изменений"])} в фактах</span>
      </div>
      <div id="ch-list">
        {shown.length === 0 && <p className="empty">За неделю факты не менялись.</p>}
        {shown.map((c) => (
          <div className="item" key={`${c.kind}-${c.id}`}>
            <div>
              <p>{c.text}</p>
              <div className="meta">
                <span className={`pill ${KIND[c.kind][1]}`.trim()}>{KIND[c.kind][0]}</span>
                <span className="topic">{c.topic}</span>
                {c.old_text && <span>было: {c.old_text}</span>}
              </div>
            </div>
          </div>
        ))}
        {!all && changes.items.length > LIMIT && (
          <button className="more" type="button" onClick={() => setAll(true)}>Показать ещё {changes.items.length - LIMIT}</button>
        )}
        {all && hidden > 0 && <p className="empty">И ещё {hidden} — на страницах тем.</p>}
      </div>
    </div>
  );
}
```

- [ ] **Step 4: `src/components/Activity.tsx`**

```tsx
import type { Home } from "../api";
import { dm, n } from "../format";

export function WeeklyChart({ weekly, id }: { weekly: Home["weekly"]; id?: string }) {
  const max = Math.max(1, ...weekly.map((w) => w.count));
  return (
    <div className="chart" id={id} role="img" aria-label="Записи по неделям">
      {weekly.map((w, i) => (
        <div key={w.week} className={i === weekly.length - 1 ? "now" : ""}>
          <b>{w.count}</b>
          <i style={{ height: `${Math.round((w.count / max) * 100)}%` }} />
          <span>{dm(w.week)}</span>
        </div>
      ))}
    </div>
  );
}

export function Activity({ home }: { home: Home }) {
  const max = Math.max(1, ...home.work.items.map((p) => p.count));
  const total = home.weekly.reduce((sum, w) => sum + w.count, 0);
  return (
    <div className="section rise">
      <div className="sec-head"><h2>Активность</h2></div>
      <div className="grid cols-2">
        <div className="card glass">
          <div className="card-head"><h3>Где шла работа</h3><span className="hint">записей за 7 дней</span></div>
          <div id="proj-list">
            {home.work.items.length === 0 && <p className="empty">За неделю записей по проектам нет.</p>}
            {home.work.items.map((p) => (
              <div className="proj" key={p.key}>
                <div><b>{p.name}</b><span>{p.last_title}</span></div>
                <div className="bar"><i style={{ width: `${Math.round((p.count / max) * 100)}%` }} /></div>
                <span className="num">{p.count}</span>
              </div>
            ))}
          </div>
        </div>
        <div className="card glass">
          <div className="card-head"><h3>Записи по неделям</h3><span className="hint">{n(total)} за 12 недель</span></div>
          <WeeklyChart weekly={home.weekly} id="wk-chart" />
        </div>
      </div>
    </div>
  );
}
```

- [ ] **Step 5: `src/components/HowItWorks.tsx`**

```tsx
import { useEffect, useRef, type ReactNode } from "react";
import type { Home } from "../api";
import type { Step } from "../App";
import { n, plural, words, type Forms } from "../format";
import { Icon } from "./Icon";

export type HowState = { open: boolean; step: Step | null };

const TYPE_COLOR = ["--s1", "--s2", "--s3", "--s4", "--s6", "--s5"];
const FORMS: Record<Step, Forms> = {
  sources: ["источник", "источника", "источников"], records: ["запись", "записи", "записей"],
  facts: ["факт", "факта", "фактов"], topics: ["тема", "темы", "тем"],
};
const dotClass = (s: Home["sources"][number]) => `dot ${s.error ? "err" : s.records ? "" : "off"}`.trim();

function sourceNote(s: Home["sources"][number]): string {
  if (s.error) return "ошибка синхронизации";
  if (!s.records) return "не подключён";
  return s.week ? `+${s.week} за неделю` : `тихо ${s.silent_days ?? "?"} дн.`;
}

function Bars({ rows }: { rows: { key: string; name: ReactNode; value: number; note: string; err?: boolean }[] }) {
  const max = Math.max(1, ...rows.map((r) => r.value));
  return (
    <ul>
      {rows.map((r) => (
        <li className="brow" key={r.key}>
          <span className="name">{r.name}</span>
          <div className="bar"><i style={{ width: `${Math.round((r.value / max) * 100)}%` }} /></div>
          <span className="num">{n(r.value)}</span>
          <span className={`note${r.err ? " err" : ""}`}>{r.note}</span>
        </li>
      ))}
    </ul>
  );
}

function Detail({ home, step }: { home: Home; step: Step }) {
  const c = home.counts;
  if (step === "sources") {
    return (
      <>
        <h4>Источники</h4>
        <p>База сама забирает новое из подключённых источников. Здесь видно, сколько записей дал каждый и всё ли в порядке.</p>
        <Bars rows={home.sources.map((s) => ({
          key: s.source, name: <><span className={dotClass(s)} />{s.title}</>, value: s.records, note: sourceNote(s), err: !!s.error,
        }))} />
      </>
    );
  }
  if (step === "records") {
    return (
      <>
        <h4>Записи и знания</h4>
        <p>Запись — один разговор, письмо, страница или ролик с коротким пересказом. Из {words(c.records, ["записи", "записей", "записей"])} модель
          извлекла {words(c.knowledge, ["знание", "знания", "знаний"])}: решения, задачи, команды, ошибки. По ним и работает поиск наверху.</p>
      </>
    );
  }
  if (step === "facts") {
    return (
      <>
        <h4>Факты по типам</h4>
        <p>Факт — короткое утверждение, которое верно сейчас. Когда что-то меняется, старый факт заменяется новым, а не копится рядом.</p>
        <div className="split-big">
          {home.fact_types.map((t, i) => <i key={t.type} style={{ flex: t.count, background: `var(${TYPE_COLOR[i % 6]})` }} />)}
        </div>
        <ul className="legend">
          {home.fact_types.map((t, i) => (
            <li key={t.type}><i style={{ background: `var(${TYPE_COLOR[i % 6]})` }} />{t.title}<span className="num">{n(t.count)}</span></li>
          ))}
        </ul>
      </>
    );
  }
  return (
    <>
      <h4>Самые наполненные темы</h4>
      <p>Тема — проект, человек или область. У каждой своя страница с актуальными фактами и задачами.</p>
      <Bars rows={home.topics.top.map((t) => ({ key: t.name, name: t.name, value: t.total, note: words(t.total, FORMS.facts) }))} />
    </>
  );
}

export function HowItWorks({ home, open, step, onChange }: {
  home: Home; open: boolean; step: Step | null; onChange: (state: HowState) => void;
}) {
  const ref = useRef<HTMLDetailsElement>(null);
  // Открыли снаружи (клик по метке синхронизации) — подводим блок в поле зрения.
  useEffect(() => {
    if (open && step) ref.current?.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [open, step]);

  const c = home.counts;
  const wmax = Math.max(1, ...home.weekly.map((w) => w.count));
  const chain: [Step, number][] = [["sources", c.sources_on], ["records", c.records], ["facts", c.facts], ["topics", c.topics]];
  const steps: { id: Step; label: string; value: string; text: string; mini: ReactNode }[] = [
    { id: "sources", label: "Источники", value: `${c.sources_on} из ${c.sources_all}`,
      text: "Откуда берётся: разговоры с ИИ, почта, GitHub, Notion, YouTube, Telegram",
      mini: <div className="mini dots">{home.sources.map((s) => <span key={s.source} className={dotClass(s)} />)}</div> },
    { id: "records", label: "Записи", value: n(c.records), text: "Каждый разговор, письмо или страница — одна запись с пересказом",
      mini: <div className="mini bars">{home.weekly.map((w) => <i key={w.week} style={{ height: `${Math.max(8, Math.round((w.count / wmax) * 100))}%` }} />)}</div> },
    { id: "facts", label: "Факты", value: n(c.facts), text: "Что из этого верно сейчас: состояние дел, решения, задачи",
      mini: <div className="mini split">{home.fact_types.map((t, i) => <i key={t.type} style={{ flex: t.count, background: `var(${TYPE_COLOR[i % 6]})` }} />)}</div> },
    { id: "topics", label: "Темы", value: n(c.topics), text: "Факты разложены по проектам, людям и областям",
      mini: <div className="mini text">{words(home.topics.kinds.project ?? 0, ["проект", "проекта", "проектов"])} · {words(home.topics.kinds.person ?? 0, ["человек", "человека", "человек"])}</div> },
  ];

  return (
    <div className="section rise">
      <div className="sec-head"><h2>Как это устроено</h2></div>
      <details className="card glass fold" id="how" ref={ref} open={open}
        onToggle={(e) => { if (e.currentTarget.open !== open) onChange({ open: e.currentTarget.open, step }); }}>
        <summary>
          <Icon name="chev" className="chev" />
          <div className="chain" id="chain">
            {chain.map(([id, value], i) => (
              <span key={id}>{i > 0 && <span className="ar">→ </span>}<b>{n(value)}</b>{plural(value, FORMS[id])}</span>
            ))}
          </div>
          <span className="hint">ИИ получает тот же срез</span>
        </summary>
        <div className="fold-body">
          <div className="flow" id="flow">
            {steps.map((s) => (
              <button key={s.id} className="step" type="button" data-step={s.id} aria-expanded={s.id === step}
                onClick={() => onChange({ open: true, step: s.id === step ? null : s.id })}>
                <span className="lab">{s.label}</span><strong>{s.value}</strong><p>{s.text}</p>{s.mini}
              </button>
            ))}
          </div>
          {step && <div className="detail" id="detail"><Detail home={home} step={step} /></div>}
        </div>
      </details>
    </div>
  );
}
```

- [ ] **Step 6: Собрать экран в `src/App.tsx`**

Заменить импорты в начале файла на:

```tsx
import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError, type Fact, type Home } from "./api";
import { Activity } from "./components/Activity";
import { AttentionCard } from "./components/AttentionCard";
import { ChangesCard } from "./components/ChangesCard";
import { HowItWorks, type HowState } from "./components/HowItWorks";
import { StatStrip } from "./components/StatStrip";
import { Toast, type ToastState } from "./components/Toast";
import { TopBar } from "./components/TopBar";
```

В компоненте `App` после строки `const picked = useRef(false);` добавить:

```tsx
  const [how, setHow] = useState<HowState>({ open: false, step: null });
  const [toast, setToast] = useState<ToastState | null>(null);
  const closeToast = useCallback(() => setToast(null), []);
```

Перед `return` добавить:

```tsx
  // «Готово»: задача сразу уходит из списка; не получилось — возвращаем и говорим об этом.
  const closeTask = async (fact: Fact) => {
    const without = (list: Fact[]) => list.filter((f) => f.id !== fact.id);
    setHome((h) => h && {
      ...h, attention: { ...h.attention, overdue: without(h.attention.overdue), open: without(h.attention.open), stale: without(h.attention.stale) },
    });
    try {
      await api.setStatus(fact.id, "done");
      setToast({
        text: "Задача закрыта",
        action: {
          label: "Вернуть",
          run: () => {
            api.setStatus(fact.id, "active").catch((e) => setToast({ text: `Не получилось вернуть задачу: ${message(e)}` })).finally(() => void load());
          },
        },
      });
    } catch (e) {
      setToast({ text: `Не получилось закрыть задачу: ${message(e)}` });
      void load();
    }
  };
  const toChanges = () => document.getElementById("changes")?.scrollIntoView({ behavior: "smooth", block: "center" });
```

Заменить `return (…)` целиком на:

```tsx
  return (
    <>
      <TopBar sync={home?.sync ?? null} onSync={() => setHow({ open: true, step: "sources" })} />
      <main className="wrap">
        {error && <p className="banner" role="alert">{error}</p>}
        {home ? (
          <>
            <StatStrip home={home} tab={tab} onTab={setTab} onWeek={toChanges} />
            <div className="section rise">
              <div className="sec-head"><h2>Сейчас</h2></div>
              <div className="grid cols-2-1">
                <AttentionCard attention={home.attention} tab={tab} onTab={setTab} onDone={closeTask} />
                <ChangesCard changes={home.changes} />
              </div>
            </div>
            <Activity home={home} />
            <HowItWorks home={home} open={how.open} step={how.step} onChange={setHow} />
            <footer />
          </>
        ) : (
          !error && <Skeleton />
        )}
      </main>
      {toast && <Toast {...toast} onClose={closeToast} />}
    </>
  );
```

- [ ] **Step 7: Собрать и проверить в браузере**

```bash
cd brain/app && perl -e 'alarm shift; exec @ARGV' 120 npm run build && cd ../.. && bin/brain serve --open
```

Expected, по порядку:
1. Сборка без ошибок типов.
2. На экране блоки «Сейчас», «Активность», «Как это устроено» с настоящими данными.
3. Клик по галочке у задачи: задача исчезает, внизу «Задача закрыта · Вернуть». Клик «Вернуть» возвращает её в список.
4. Клик по метке синхронизации раскрывает «Как это устроено» на шаге «Источники» и подводит его в поле зрения.
5. `bin/brain fact status <№ любой тестовой задачи> done` в другом терминале после «Вернуть» не нужен: проверь `bin/brain topic "<тема задачи>"` — задача снова в открытых.

Остановить сервер: `Ctrl+C`.

- [ ] **Step 8: Коммит**

```bash
git add brain/app/src brain/app/dist
git commit -m "feat: главный экран — задачи с «Готово», изменения, активность, устройство базы

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 9: Поиск и карточка записи

**Files:**
- Create: `brain/app/src/components/SearchHero.tsx`, `brain/app/src/components/RecordPanel.tsx`
- Modify: `brain/app/src/App.tsx`
- Modify (сборкой): `brain/app/dist/`

**Interfaces:**
- Consumes: `api.search`, `api.record`, типы `Home`, `SearchItem`, `SearchResult`, `RecordCard`, `Atom`; `format.ts`; `Icon`.
- Produces: `SearchHero({ home, onOpen })`, `RecordPanel({ id, sources, onClose, onOpen })`.

- [ ] **Step 1: `src/components/SearchHero.tsx`**

```tsx
import { useEffect, useRef, useState, type ReactNode } from "react";
import { api, type Home, type SearchResult } from "../api";
import { dm, n, RECORDS, sourceColor, words } from "../format";
import { Icon } from "./Icon";

const TYPES: [string, string][] = [["", "Всё"], ["decision", "Решения"], ["todo", "Задачи"], ["fix", "Исправления"],
  ["command", "Команды"], ["error", "Ошибки"], ["fact", "Факты"]];
const DAYS: [number, string][] = [[0, "Любое время"], [7, "Неделя"], [30, "Месяц"], [365, "Год"]];
export const TYPE_WORD: Record<string, string> = {
  decision: "решение", todo: "задача", fix: "исправление", command: "команда", error: "ошибка", fact: "факт",
};
const DELAY = 150;

// Подсветка: те же усечённые формы слов, по которым ищет сервер (search.query_terms).
function highlight(text: string, query: string): ReactNode {
  const terms = query.toLowerCase().split(/[^\p{L}\p{N}]+/u).filter((w) => w.length >= 3)
    .map((w) => (w.length >= 6 ? w.slice(0, -2) : w.length >= 4 ? w.slice(0, -1) : w));
  if (!terms.length) return text;
  const re = new RegExp(`(${terms.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|")})[\\p{L}\\p{N}-]*`, "giu");
  const out: ReactNode[] = [];
  let last = 0;
  for (const m of text.matchAll(re)) {
    const at = m.index ?? 0;
    out.push(text.slice(last, at), <mark key={at}>{m[0]}</mark>);
    last = at + m[0].length;
  }
  out.push(text.slice(last));
  return out;
}

export function SearchHero({ home, onOpen }: { home: Home; onOpen: (id: number) => void }) {
  const [q, setQ] = useState("");
  const [type, setType] = useState("");
  const [days, setDays] = useState(0);
  const [source, setSource] = useState("");
  const [open, setOpen] = useState(false);
  const [found, setFound] = useState<SearchResult | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const [cur, setCur] = useState(-1);
  const input = useRef<HTMLInputElement>(null);
  const box = useRef<HTMLDivElement>(null);
  const text = q.trim();

  // Запрос уходит через 150 мс после последнего нажатия; ответ на устаревший запрос отменяется.
  useEffect(() => {
    if (!text) { setFound(null); setFailed(null); return; }
    const ctl = new AbortController();
    const timer = setTimeout(() => {
      api.search({ q: text, type, days, source }, ctl.signal)
        .then((r) => { setFound(r); setFailed(null); setCur(-1); })
        .catch((e: Error) => { if (e.name !== "AbortError") setFailed(e.message); });
    }, DELAY);
    return () => { clearTimeout(timer); ctl.abort(); };
  }, [text, type, days, source]);

  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      const typing = document.activeElement instanceof HTMLInputElement || document.activeElement instanceof HTMLTextAreaElement;
      if ((e.key === "/" && !typing) || (e.key.toLowerCase() === "k" && (e.metaKey || e.ctrlKey))) {
        e.preventDefault();
        input.current?.focus();
      }
      if (e.key === "Escape") { setOpen(false); input.current?.blur(); }
    };
    const outside = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("keydown", key);
    document.addEventListener("mousedown", outside);
    return () => { document.removeEventListener("keydown", key); document.removeEventListener("mousedown", outside); };
  }, []);

  const items = found?.items ?? [];
  const pick = (id: number) => { setOpen(false); onOpen(id); };
  const onKey = (e: React.KeyboardEvent) => {
    if (!items.length) return;
    if (e.key === "ArrowDown") { e.preventDefault(); setCur((cur + 1) % items.length); }
    if (e.key === "ArrowUp") { e.preventDefault(); setCur((cur - 1 + items.length) % items.length); }
    if (e.key === "Enter") pick(items[Math.max(cur, 0)].id);
  };
  const connected = home.sources.filter((s) => s.records > 0);
  const c = home.counts;

  return (
    <div className="hero rise">
      <h1>Что вспомнить?</h1>
      <p className="sub">
        {words(c.records, RECORDS)} из {words(c.sources_on, ["источника", "источников", "источников"])}: разговоры с ИИ, почта, GitHub, Notion, YouTube, Telegram
      </p>
      <div className="finder" id="finder" role="search" ref={box}>
        <Icon name="search" />
        <input id="q" ref={input} type="search" autoComplete="off" placeholder="Например: рилс субтитры" aria-label="Поиск по базе"
          value={q} onChange={(e) => { setQ(e.target.value); setOpen(true); }} onFocus={() => setOpen(true)} onKeyDown={onKey} />
        <kbd>/</kbd>
        {open && text && (
          <div className="panel" id="panel">
            <div className="sf" id="sf">
              <div>{TYPES.map(([v, name]) => <button key={v} type="button" data-f="type" data-v={v} aria-pressed={type === v} onClick={() => setType(v)}>{name}</button>)}</div>
              <div>{DAYS.map(([v, name]) => <button key={v} type="button" data-f="days" data-v={v} aria-pressed={days === v} onClick={() => setDays(v)}>{name}</button>)}</div>
              <div>
                <button type="button" data-f="source" data-v="" aria-pressed={source === ""} onClick={() => setSource("")}>Все источники</button>
                {connected.map((s) => (
                  <button key={s.source} type="button" data-f="source" data-v={s.source} aria-pressed={source === s.source} onClick={() => setSource(s.source)}>
                    <i style={{ background: sourceColor(home.sources, s.source) }} />{s.title}
                  </button>
                ))}
              </div>
            </div>
            <ul className="res" id="res">
              {failed && <li className="none">{failed}</li>}
              {!failed && found && items.length === 0 && <li className="none">Ничего не нашлось. Попробуй убрать фильтры или изменить запрос.</li>}
              {!failed && items.map((r, i) => (
                <li key={r.id}>
                  <button type="button" data-id={r.id} className={i === cur ? "cur" : ""} onClick={() => pick(r.id)}>
                    <b><i style={{ background: sourceColor(home.sources, r.source) }} /><span>{highlight(r.title, text)}</span></b>
                    {r.atom && <p><span className="ty">{TYPE_WORD[r.atom.type] ?? r.atom.type}</span>{highlight(r.atom.text, text)}</p>}
                    <small>{r.source_title}{r.project && ` · ${r.project}`} · {dm(r.updated_at)}</small>
                  </button>
                </li>
              ))}
            </ul>
            <div className="pfoot">
              <span id="pcount">
                {found && found.total > items.length ? `показано ${items.length} из ${n(found.total)}${found.capped ? "+" : ""}` : found && found.total ? words(found.total, RECORDS) : ""}
              </span>
              <span>↑↓ выбрать · Enter открыть · Esc закрыть</span>
            </div>
          </div>
        )}
      </div>
      {home.week_topics.length > 0 && (
        <div className="quick" id="quick">
          <span>Темы недели</span>
          {home.week_topics.map((t) => (
            <button key={t} type="button" onClick={() => { setQ(t); setOpen(true); input.current?.focus(); }}>{t}</button>
          ))}
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 2: `src/components/RecordPanel.tsx`**

```tsx
import { useEffect, useState } from "react";
import { api, type RecordCard } from "../api";
import { dm, n, sourceColor } from "../format";
import { Icon } from "./Icon";
import { TYPE_WORD } from "./SearchHero";

const STATUS: Record<string, string> = { active: "", replaced: "заменён", done: "выполнено", cancelled: "отменено", wrong: "ошибка" };

// Карточка записи боковой панелью: пересказ, знания, факты из неё, похожие записи и начало текста.
export function RecordPanel({ id, sources, onClose, onOpen }: {
  id: number; sources: { source: string }[]; onClose: () => void; onOpen: (id: number) => void;
}) {
  const [rec, setRec] = useState<RecordCard | null>(null);
  const [failed, setFailed] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    setRec(null);
    setFailed(null);
    api.record(id).then((r) => { if (alive) setRec(r); }).catch((e: Error) => { if (alive) setFailed(e.message); });
    return () => { alive = false; };
  }, [id]);

  useEffect(() => {
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    document.addEventListener("keydown", key);
    return () => document.removeEventListener("keydown", key);
  }, [onClose]);

  return (
    <>
      <div className="scrim" onClick={onClose} />
      <aside className="rp" role="dialog" aria-modal="true" aria-label="Карточка записи">
        <div className="rp-head">
          <div>
            {rec && (
              <div className="meta">
                <span className="dot" style={{ background: sourceColor(sources, rec.source) }} />
                <span>{rec.source_title}</span>
                {rec.project && <span className="topic">{rec.project.name}</span>}
                <span>{dm(rec.updated_at)}</span>
              </div>
            )}
            <h2>{rec ? rec.title : failed ? "Запись не открылась" : "Загрузка…"}</h2>
          </div>
          <button className="check" type="button" aria-label="Закрыть" title="Закрыть (Esc)" onClick={onClose}><Icon name="x" /></button>
        </div>
        {failed && <p className="banner">{failed}</p>}
        {rec && (
          <>
            {rec.summary && (<><h3>Кратко</h3><p>{rec.summary}</p></>)}
            {rec.atoms.length > 0 && (
              <>
                <h3>Знания · {rec.atoms.length}</h3>
                <ul>{rec.atoms.map((a, i) => <li key={i}><span className="ty">{TYPE_WORD[a.type] ?? (a.type || "знание")}</span>{a.text}</li>)}</ul>
              </>
            )}
            {rec.facts.length > 0 && (
              <>
                <h3>Факты из этой записи</h3>
                <ul>{rec.facts.map((f) => <li key={f.id}><span className="ty">{f.topic}</span>{f.text}{STATUS[f.status] && <span className="hint"> — {STATUS[f.status]}</span>}</li>)}</ul>
              </>
            )}
            {rec.questions.length > 0 && (<><h3>Как это будут искать</h3><ul>{rec.questions.map((q) => <li key={q}>{q}</li>)}</ul></>)}
            {rec.similar.length > 0 && (
              <>
                <h3>Похожие записи</h3>
                <ul>{rec.similar.map((s) => <li key={s.id}><button className="sim" type="button" onClick={() => onOpen(s.id)}>{s.title}</button></li>)}</ul>
              </>
            )}
            <h3>Начало записи · {n(rec.body_len)} знаков</h3>
            <pre>{rec.preview}{rec.body_len > rec.preview.length && "…"}</pre>
          </>
        )}
      </aside>
    </>
  );
}
```

- [ ] **Step 3: Подключить в `src/App.tsx`**

В импорты добавить:

```tsx
import { RecordPanel } from "./components/RecordPanel";
import { SearchHero } from "./components/SearchHero";
```

Перед `export function App()` добавить:

```tsx
// Карточка записи живёт в адресе: #record/123 — её можно открыть по ссылке и закрыть кнопкой «Назад».
const readHash = (): number | null => {
  const m = /^#record\/(\d+)$/.exec(location.hash);
  return m ? Number(m[1]) : null;
};
```

В компоненте `App` после строки с `closeToast` добавить:

```tsx
  const [recordId, setRecordId] = useState<number | null>(readHash);
  useEffect(() => {
    const onHash = () => setRecordId(readHash());
    addEventListener("hashchange", onHash);
    return () => removeEventListener("hashchange", onHash);
  }, []);
  const openRecord = useCallback((id: number) => { location.hash = `record/${id}`; }, []);
  const closeRecord = useCallback(() => {
    history.replaceState(null, "", location.pathname + location.search);
    setRecordId(null);
  }, []);
```

В разметке перед `<StatStrip …/>` добавить строку:

```tsx
            <SearchHero home={home} onOpen={openRecord} />
```

и перед `{toast && …}` добавить:

```tsx
      {recordId !== null && <RecordPanel id={recordId} sources={home?.sources ?? []} onClose={closeRecord} onOpen={openRecord} />}
```

В компоненте `Skeleton` высоты и отступы уже рассчитаны под поиск сверху — менять не нужно.

- [ ] **Step 4: Собрать и проверить в браузере**

```bash
cd brain/app && perl -e 'alarm shift; exec @ARGV' 120 npm run build && cd ../.. && bin/brain serve --open
```

Expected:
1. Сверху «Что вспомнить?», поле поиска, темы недели.
2. Клавиша `/` ставит курсор в поле. Ввод «рилс субтитры» открывает панель с тремя рядами фильтров и результатами; совпадения подсвечены.
3. Фильтр «Решения» оставляет записи с решениями и показывает решение под названием. «Неделя» и выбор источника сужают выдачу.
4. Стрелки двигают выделение, Enter открывает карточку записи справа; в адресе появляется `#record/<id>`.
5. В карточке: пересказ, знания, начало записи. Esc и клик по затемнению закрывают её.
6. Клик по теме недели подставляет её в поиск.

Остановить сервер: `Ctrl+C`.

- [ ] **Step 5: Коммит**

```bash
git add brain/app/src brain/app/dist
git commit -m "feat: поиск с фильтрами и карточка записи в панели-приложении

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 10: Значок меню открывает панель-приложение

**Files:**
- Modify: `menubar/BrainBar.swift` (функция `openDashboard`, строки 445–456; класс `BrainBar`)

**Interfaces:**
- Consumes: команда `brain serve --open` (задача 6): если сервер жив — открывает браузер и завершается, иначе поднимает сервер и работает, пока её не остановят.
- Produces: свойство `serverProcess: Process?` у `BrainBar`; при выходе из значка сервер получает сигнал TERM.

- [ ] **Step 1: Заменить `openDashboard` и завершать сервер при выходе**

В классе `BrainBar` рядом с остальными свойствами (после `var modelWindow: ModelSettingsWindow?`) добавить:

```swift
    /// Сервер панели, запущенный из значка. Живёт, пока работает значок.
    var serverProcess: Process?
```

Заменить функцию `openDashboard` вместе с её комментарием на:

```swift
    /// Панель-приложение: `brain serve --open` поднимает локальный сервер и открывает браузер.
    /// Если сервер уже работает (наш или из терминала), команда только открывает браузер и сразу выходит.
    @objc func openDashboard() {
        actionError = nil
        let process = Process()
        process.executableURL = URL(fileURLWithPath: brainDir + "/bin/brain")
        process.arguments = ["serve", "--open"]
        process.standardOutput = FileHandle.nullDevice
        process.terminationHandler = { [weak self] finished in
            // Код 1 — сервер не стартовал (например, интерфейс не собран). Сигнал TERM при выходе ошибкой не считаем.
            guard finished.terminationReason == .exit, finished.terminationStatus != 0 else { return }
            DispatchQueue.main.async {
                self?.actionError = "Не удалось открыть базу"
                self?.refresh()
            }
        }
        do { try process.run() } catch {
            actionError = "Не удалось открыть базу"
            refresh()
            return
        }
        if serverProcess?.isRunning != true { serverProcess = process }
    }

    func applicationWillTerminate(_ notification: Notification) {
        if let server = serverProcess, server.isRunning { server.terminate() }
    }
```

- [ ] **Step 2: Убедиться, что значок собирается и его тесты проходят**

Run: `/usr/bin/python3 -m unittest tests.test_menubar -v 2>&1 | tail -4`
Expected: `OK` (6 тестов; сборка Swift идёт в `setUpClass`). Ошибка компиляции покажется как `CalledProcessError` в `setUpClass` — тогда прочитать `stderr` командой:

```bash
xcrun swiftc -swift-version 5 -parse-as-library -o "$TMPDIR/brainbar-check" menubar/BrainBar.swift menubar/MenuViews.swift menubar/ModelSettings.swift
```

- [ ] **Step 3: Проверить руками**

```bash
menubar/build.sh
```

Затем в значке меню выбрать «Открыть базу» (`⌘O`).
Expected: открывается новая панель; `cat data/server.json` показывает pid и порт. Повторный выбор «Открыть базу» открывает ту же панель в новой вкладке, второй сервер не появляется: `ps -axo pid,command | grep "brain.cli serve" | grep -v grep` — одна строка. После «Выйти» в значке процесса нет.

- [ ] **Step 4: Коммит**

```bash
git add menubar/BrainBar.swift
git commit -m "feat: «Открыть базу» в значке запускает панель-приложение

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 11: Сквозная проверка в браузере и README

**Files:**
- Create: `tests/app_fixture.py`
- Create: `brain/app/tests/smoke.mjs`
- Modify: `README.md` (раздел «Панель базы» и раздел «Тесты»)

**Interfaces:**
- Consumes: `make_cfg`, `record`, `card` из `tests/test_views.py`; `server.make_server`, `server.open_url`; идентификаторы разметки `#stats`, `#q`, `#res [data-id]`, `[data-f][data-v]`, `#att-list [data-done]`, `.toast`, `.rp h2`.
- Produces: `npm run test:smoke` в `brain/app`.

- [ ] **Step 1: Тестовая база и сервер для браузера — `tests/app_fixture.py`**

```python
"""Тестовая база без личных данных и сервер панели для сквозной проверки в браузере.

Запуск: app_fixture.py <папка>. Первой строкой печатает JSON с адресом входа и работает, пока не остановят.
"""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_views import card, make_cfg, record
from brain import db, facts, projects, server

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
cfg = make_cfg(out)
projects.configure(cfg)
conn = db.connect(cfg["db_path"])
now = datetime.now(timezone.utc).replace(microsecond=0)


def iso(delta_days: int) -> str:
    return (now - timedelta(days=delta_days)).strftime("%Y-%m-%dT%H:%M:%SZ")


a = record(conn, "a", iso(1), title="Субтитры для рилса", project="~/dev/club-landing")
card(conn, a, "[decision] Субтитры вшиваем через ffmpeg\n[todo] Проверить шрифт на телефоне",
     "Собрали рилс с субтитрами", "рилс, субтитры")
b = record(conn, "b", iso(2), title="Шрифты лендинга", project="~/dev/club-landing")
card(conn, b, "[fact] Шрифт Golos", "Выбрали шрифт", "шрифт, рилс")
club = facts.get_or_create_topic(conn, "Клуб", "project")
facts.add_fact(conn, club["id"], "task", "Выложить пост", iso(8), "model",
               due=(now - timedelta(days=3)).date().isoformat(), record_id=a)
facts.add_fact(conn, club["id"], "task", "Проверить шрифт", iso(2), "model")
facts.add_fact(conn, club["id"], "priority", "Запуск модуля", iso(1), "model")
facts.add_fact(conn, club["id"], "decision", "Пишем без ё", iso(1), "model")
conn.commit()
conn.close()

httpd, app = server.make_server(cfg, port=0)
print(json.dumps({"url": server.open_url(app.port, app.token)}), flush=True)
httpd.serve_forever()
```

- [ ] **Step 2: Сценарий — `brain/app/tests/smoke.mjs`**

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
  assert.match(page.url(), /#record\/\d+$/);
  await page.keyboard.press("Escape");
  await page.locator(".rp").waitFor({ state: "detached" });

  // «Готово» убирает задачу, «Вернуть» возвращает.
  await page.locator("#att-list [data-done]").first().click();
  await page.locator(".toast", { hasText: "Задача закрыта" }).waitFor();
  assert.doesNotMatch(await page.locator("#att-list").innerText(), /Выложить пост/);
  await page.locator(".toast button").click();
  await page.locator("#att-list", { hasText: "Выложить пост" }).waitFor();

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

- [ ] **Step 3: Запустить сквозную проверку**

```bash
cd brain/app && perl -e 'alarm shift; exec @ARGV' 180 npm run test:smoke
```

Expected: строка `ok`, код возврата 0. Нужен установленный Google Chrome; другой канал — через `BROWSER_CHANNEL`. Если проверка падает на шаге интерфейса — исправить компонент, пересобрать (`npm run build`) и запустить снова: сервер отдаёт файлы из `dist`.

- [ ] **Step 4: README**

В `README.md` в начало раздела `## Панель базы` (сразу после заголовка, перед абзацем про `bin/brain dashboard --open`) вставить:

```markdown
### Панель-приложение (новая)

`bin/brain serve --open` (или «Открыть базу» в значке) поднимает локальный сервер и открывает главный экран
в браузере: поиск с фильтрами по типу знания, периоду и источнику; просроченное, задачи в работе и приоритеты;
изменения в фактах за неделю; активность по проектам и неделям. Данные живые: экран читает базу в момент
запроса и обновляется после синхронизации. Кнопка «Готово» закрывает задачу, «Вернуть» открывает её заново.

- Сервер слушает только `127.0.0.1` (порт 8787 или следующий свободный) и пускает по токену запуска:
  `--open` открывает ссылку с токеном, дальше работает кука. Адрес и токен живого сервера — в
  `data/server.json` (права 600). Автозапуска нет: сервер живёт, пока работает значок или команда в терминале.
- «Проекты», «Граф» и «База» пока открывают прежнюю панель (`/legacy/`), описанную ниже.
- Код: `brain/server.py` (сервер), `brain/views.py` (данные для JSON — те же выборки, что у страниц для ИИ),
  `brain/app/` (интерфейс на React и Vite). Собранный интерфейс лежит в `brain/app/dist/`: для запуска
  Node.js не нужен.
- Разработка интерфейса: в одном терминале `bin/brain serve --dev`, в другом `cd brain/app && npm ci && npm run dev`,
  открыть `http://localhost:5173`. Флаг `--dev` пускает Vite без токена — только на время разработки.
  После правок: `npm run build` и коммит `brain/app/dist/`.
- Спека: `docs/superpowers/specs/2026-12-01-dashboard-app-design.md`.

### Прежняя панель (снимок)
```

В разделе `## Тесты` после блока с командой `unittest` добавить:

```markdown
Сквозная проверка панели-приложения в браузере на тестовой базе (нужны Node.js и Google Chrome):

```bash
cd brain/app && npm ci && npm run test:smoke
```
```

- [ ] **Step 5: Все проверки разом**

```bash
/usr/bin/python3 -m unittest discover -s tests 2>&1 | tail -3
cd brain/app && perl -e 'alarm shift; exec @ARGV' 120 npm run build && git -C ../.. status --short brain/app/dist
```

Expected: `OK`; сборка без ошибок; `git status` по `brain/app/dist` пуст — закоммиченная сборка совпадает с исходниками.

- [ ] **Step 6: Ручная проверка по спецификации**

На настоящей базе (`bin/brain serve --open`) пройти список и отметить каждое:

- светлая и тёмная тема (кнопка «Тема»): текст читается, стекло на месте;
- ширина 375px (режим телефона в инструментах разработчика): колонки сложились, горизонтальной прокрутки нет;
- сравнение с макетом `data/mockups/home-v3.html`: порядок блоков и вид совпадают;
- остановить сервер при открытой странице: через несколько секунд появляется «Сервер остановлен. Открой базу из значка в меню»; после нового `bin/brain serve --open` старая вкладка просит войти заново, новая работает;
- «Проекты», «Граф», «База» открывают прежнюю панель на нужной вкладке.

- [ ] **Step 7: Коммит**

```bash
git add tests/app_fixture.py brain/app/tests/smoke.mjs README.md
git commit -m "test: сквозная проверка панели-приложения; docs: brain serve в README

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

## Что остаётся после этапа 1

Из раздела «Открыто» спецификации, в план не входит:

- «Где шла работа» считает по папкам и репозиториям, а не по темам фактов.
- Скругление стеклянных карточек 14px против шкалы дизайн-системы (10 и 16).
- Этапы 2–5: проекты и темы, граф, база с подключением источников, удаление прежней панели.
