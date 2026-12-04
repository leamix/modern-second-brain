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

import pathlib as _pathlib, sys as _sys  # noqa: E401
_sys.path.insert(0, str(_pathlib.Path(__file__).resolve().parent))  # и для `-m unittest tests.test_X`
import _pin_security  # noqa: F401,E402 — BRAIN_SECURITY не указывает на настоящую связку ключей
from brain import config, connectors, db, facts, pages, projects, views  # noqa: E402
from brain import search as search_mod  # noqa: E402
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


class HomeTests(unittest.TestCase):
    def setUp(self):
        self.cfg, self.conn = fresh_db()
        self.ids, self.a, self.b = seed(self.conn)
        self.home = views.home(self.conn, self.cfg, NOW)

    def test_counts(self):
        counts = self.home["counts"]
        self.assertEqual((counts["records"], counts["knowledge"], counts["facts"], counts["topics"]), (2, 3, 4, 1))
        self.assertEqual(counts["sources_on"], 1)
        on = [m for m in connectors.registry() if self.cfg["sources"][m["connector"]].get("enabled")]
        self.assertEqual(counts["sources_all"], len(on))   # выключенные и пустые источники не считаем
        self.cfg["sources"]["chatgpt_export"]["enabled"] = False
        self.assertNotIn("chatgpt", [s["source"] for s in views.home(self.conn, self.cfg, NOW)["sources"]])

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
            {"key": "club-landing", "name": "club-landing", "count": 2, "last_title": "Субтитры для рилса",
             "topic": None}]})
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
        sync = dict(self.home["sync"])
        self.assertEqual(sync.pop("sources")[:2], ["claude_code", "codex"])
        self.assertEqual(sync, {"state": "none", "finished_at": None, "progress": None, "errors": []})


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
        self.assertEqual((rec["status"], rec["error"], rec["source_url"]), ("card", None, None))
        self.assertEqual(rec["artifacts"], {"links": [], "files": [], "commands": []})

    def test_record_card_links_source_and_state(self):
        rid = record(self.conn, "c", "2026-11-28T10:00:00Z", body="Читай https://t.me/x/1 и https://example.com/a")
        self.conn.execute("UPDATE records SET location = 'https://t.me/x/1', summary_error = 'таймаут' WHERE id = ?",
                          (rid,))
        self.conn.commit()
        rec = views.record(self.conn, self.cfg, rid)
        self.assertEqual((rec["status"], rec["error"], rec["source_url"]), ("err", "таймаут", "https://t.me/x/1"))
        self.assertEqual([x["url"] for x in rec["artifacts"]["links"]], ["https://example.com/a"])
        self.assertEqual(views.record_body(self.conn, rid), {"body": "Читай https://t.me/x/1 и https://example.com/a"})
        self.assertIsNone(views.record_body(self.conn, 999))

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

    def test_warm_builds_in_background_and_card_reuses_it(self):
        similar = views.Similar()
        thread = similar.warm(lambda: db.connect(self.cfg["db_path"]), self.cfg)
        thread.join(5)
        built = similar.current()
        self.assertIsNotNone(built)
        similar.of(self.conn, self.cfg, self.a)
        self.assertIs(similar.current(), built)

    def test_warm_does_not_start_twice(self):
        similar = views.Similar()
        similar.warming.acquire()  # будто пересчёт уже идёт
        self.assertIsNone(similar.warm(lambda: db.connect(self.cfg["db_path"]), self.cfg))
        similar.warming.release()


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


class WeekTopicsTests(unittest.TestCase):
    """У недельных записей девять тем: общая для всей базы и восемь редких. Общая не должна вытеснять редкие."""

    def setUp(self):
        self.cfg, self.conn = fresh_db()
        for i in range(10):
            rid = record(self.conn, f"old{i}", "2026-10-01T10:00:00Z", title=f"Старая {i}")
            card(self.conn, rid, keywords=f"общее, старое{i}")
        rare = ", ".join(f"тема{k}" for k in range(1, 9))
        for ext in ("w1", "w2"):
            rid = record(self.conn, ext, "2026-11-27T10:00:00Z", title="Неделя")
            card(self.conn, rid, keywords="общее, " + rare)
        self.similar = views.Similar()
        self.similar.refresh(self.conn, self.cfg)

    def test_common_topic_gives_way_to_rare_ones(self):
        week = views.week_topics(self.conn, self.cfg, NOW, self.similar.current())
        self.assertEqual(len(week), 7)
        self.assertTrue(all(t.startswith("тема") for t in week), week)
        # Без готового расчёта тем — простой подсчёт ключевых слов, общая тема в нём есть.
        self.assertIn("общее", views.week_topics(self.conn, self.cfg, NOW))

    def test_home_uses_ready_topics(self):
        self.assertNotIn("общее", views.home(self.conn, self.cfg, NOW, self.similar)["week_topics"])


if __name__ == "__main__":
    unittest.main()
