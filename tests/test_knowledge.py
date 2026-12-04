"""Тесты ядра знаний: /usr/bin/python3 -m unittest tests.test_knowledge (из корня проекта)."""
from __future__ import annotations

import contextlib
import copy
import io
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pathlib as _pathlib, sys as _sys  # noqa: E401
_sys.path.insert(0, str(_pathlib.Path(__file__).resolve().parent))  # и для `-m unittest tests.test_X`
import _pin_security  # noqa: F401,E402 — BRAIN_SECURITY не указывает на настоящую связку ключей
from brain import cli, config, consolidate, db, facts, mcp_server, pages, summarize  # noqa: E402
from brain import sync as sync_mod  # noqa: E402
from brain.connectors.base import Record  # noqa: E402

NOW = datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc)


def make_cfg(tmp: Path) -> dict:
    cfg = copy.deepcopy(config.DEFAULTS)
    cfg["db_path"] = str(tmp / "brain.db")
    cfg["llm"].update(base_url="http://llm.invalid/v1", model="m", min_chars=0)
    cfg.setdefault("knowledge", {})["enabled"] = True
    return cfg


def fresh_db():
    cfg = make_cfg(Path(tempfile.mkdtemp()))
    return cfg, db.connect(cfg["db_path"])


def record(conn, ext, updated, body="текст записи", title="Запись", project=None) -> int:
    db.upsert(conn, Record("codex", ext, title, body, updated, project=project))
    conn.commit()
    return conn.execute("SELECT id FROM records WHERE external_id = ?", (ext,)).fetchone()[0]


class TopicTests(unittest.TestCase):
    def setUp(self):
        self.cfg, self.conn = fresh_db()

    def test_topic_is_found_by_any_alias_ignoring_case_and_yo(self):
        t = facts.get_or_create_topic(self.conn, "Клуб Незаменимые", "project")
        facts.add_alias(self.conn, t["id"], "Клуб")
        self.assertEqual(facts.find_topic(self.conn, "  клуб   незаменимые ")["id"], t["id"])
        self.assertEqual(facts.get_or_create_topic(self.conn, "КЛУБ", "area")["id"], t["id"])
        self.assertEqual(facts.normalize("Ёлка  Новая"), "елкановая")

    def test_normalize_ignores_punctuation_and_repo_owner(self):
        self.assertEqual(facts.normalize("Simple Claw"), facts.normalize("simpleclaw"))
        self.assertEqual(facts.normalize("vladilenm/club_landing"), facts.normalize("club-landing"))
        self.assertEqual(facts.normalize("Клуб «Незаменимые»"), "клубнезаменимые")

    def test_self_topic_is_single(self):
        me = facts.get_or_create_topic(self.conn, "я", "self")
        again = facts.get_or_create_topic(self.conn, "Владилен", "self")
        self.assertEqual(me["id"], again["id"])
        self.assertEqual(facts.find_topic(self.conn, "владилен")["id"], me["id"])

    def test_unknown_kind_becomes_area(self):
        self.assertEqual(facts.get_or_create_topic(self.conn, "Финансы", "что-то")["kind"], "area")

    def test_topics_prompt_lists_names_and_aliases(self):
        self.assertEqual(facts.topics_prompt(self.conn), "Известных тем пока нет.")
        t = facts.get_or_create_topic(self.conn, "Клуб", "project")
        facts.add_alias(self.conn, t["id"], "Незаменимые")
        self.assertIn("- Клуб (project; синонимы: ", facts.topics_prompt(self.conn))
        self.assertIn("незаменимые", facts.topics_prompt(self.conn))


class TopicTreeTests(unittest.TestCase):
    def setUp(self):
        self.cfg, self.conn = fresh_db()
        self.club = facts.get_or_create_topic(self.conn, "Клуб Незаменимые", "project")
        self.landing = facts.get_or_create_topic(self.conn, "Лендинг клуба", "project", parent="клуб незаменимые")
        self.bf = facts.get_or_create_topic(self.conn, "Black Friday 2026", "project", parent="Лендинг клуба")
        self.other = facts.get_or_create_topic(self.conn, "Simple Claw", "project")
        self.conn.commit()

    def test_parent_is_set_on_creation_and_missing_parent_is_created(self):
        self.assertEqual(self.landing["parent_id"], self.club["id"])
        bot = facts.get_or_create_topic(self.conn, "Бот", "project", parent="Платформа")
        platform = facts.find_topic(self.conn, "платформа")
        self.assertEqual((bot["parent_id"], platform["kind"], platform["parent_id"]), (platform["id"], "project", None))
        # Существующей теме родитель не меняется; родитель-тип или сама тема — не родитель.
        again = facts.get_or_create_topic(self.conn, "Лендинг клуба", "project", parent="Simple Claw")
        self.assertEqual(again["parent_id"], self.club["id"])
        self.assertIsNone(facts.get_or_create_topic(self.conn, "Финансы", "area", parent="project")["parent_id"])

    def test_root_subtree_family(self):
        self.assertEqual(facts.root_of(self.conn, self.bf["id"]), self.club["id"])
        self.assertEqual(facts.subtree_ids(self.conn, self.landing["id"]), [self.landing["id"], self.bf["id"]])
        self.assertEqual(set(facts.family_ids(self.conn, self.bf["id"])),
                         {self.club["id"], self.landing["id"], self.bf["id"]})
        self.assertEqual(facts.family_ids(self.conn, self.other["id"]), [self.other["id"]])

    def test_set_parent_rename_and_cycle(self):
        self.assertIn("часть «Клуб Незаменимые»", facts.set_parent(self.conn, "simple claw", "Клуб Незаменимые"))
        self.assertEqual(facts.root_of(self.conn, self.other["id"]), self.club["id"])
        with self.assertRaises(ValueError):
            facts.set_parent(self.conn, "Клуб Незаменимые", "Black Friday 2026")
        self.assertIn("самостоятельная", facts.set_parent(self.conn, "simple claw", "-"))
        self.assertIn("переименована", facts.rename_topic(self.conn, "Лендинг клуба", "Сайт клуба"))
        self.assertEqual(facts.find_topic(self.conn, "лендинг клуба")["name"], "Сайт клуба")
        with self.assertRaises(ValueError):
            facts.rename_topic(self.conn, "Сайт клуба", "Simple Claw")

    def test_tree_in_list_and_prompt(self):
        names = [(t["name"], t["depth"]) for t in facts.list_topics(self.conn)]
        self.assertEqual(names, [("Simple Claw", 0), ("Клуб Незаменимые", 0), ("Лендинг клуба", 1),
                                 ("Black Friday 2026", 2)])
        self.assertIn("\n  - Лендинг клуба (project", facts.topics_prompt(self.conn))
        self.assertIn("\n    - Black Friday 2026 (project", facts.topics_prompt(self.conn))

    def test_merge_moves_children(self):
        facts.merge_topics(self.conn, "Лендинг клуба", "Клуб Незаменимые")
        self.assertEqual(facts.find_topic(self.conn, "black friday 2026")["parent_id"], self.club["id"])
        # Влить родителя в его же часть: часть встаёт на место родителя.
        facts.merge_topics(self.conn, "Клуб Незаменимые", "Black Friday 2026")
        self.assertIsNone(facts.find_topic(self.conn, "black friday 2026")["parent_id"])

    def test_set_kind_and_single_self(self):
        self.assertIn("теперь self", facts.set_kind(self.conn, "Simple Claw", "self"))
        with self.assertRaises(ValueError) as err:
            facts.set_kind(self.conn, "Лендинг клуба", "self")
        self.assertIn("слей их", str(err.exception))
        with self.assertRaises(ValueError):
            facts.set_kind(self.conn, "Лендинг клуба", "planet")
        facts.set_kind(self.conn, "Black Friday 2026", "area")
        self.assertEqual(facts.find_topic(self.conn, "black friday 2026")["kind"], "area")

    def test_owner_person_topic_becomes_self(self):
        person = facts.get_or_create_topic(self.conn, "Владилен Минин", "person")
        me = facts.ensure_owner(self.conn, "Владилен Минин")
        self.assertEqual((me["id"], me["kind"]), (person["id"], "self"))
        self.assertEqual(facts.find_topic(self.conn, "я")["id"], person["id"])
        # Есть «я» под другим именем — имя владельца становится её синонимом.
        cfg, conn = fresh_db()
        me = facts.get_or_create_topic(conn, "Я", "self")
        facts.ensure_owner(conn, "Владилен")
        self.assertEqual(facts.find_topic(conn, "владилен")["id"], me["id"])
        prompt = facts.topics_prompt(conn, "Владилен")
        self.assertTrue(prompt.startswith("Владелец базы — Владилен."))
        self.assertIsNone(facts.ensure_owner(conn, "  "))

    def test_move_fact(self):
        fid = facts.add_fact(self.conn, self.club["id"], "state", "Расходы Владимира 38 500 ₽",
                             "2026-11-26T00:00:00Z", "model")
        self.conn.commit()
        msg = facts.move_fact(self.conn, fid, "Владимир", "person")
        self.assertIn("перенесён из «Клуб Незаменимые» в «Владимир»", msg)
        self.assertEqual(facts.get_fact(self.conn, fid)["topic_id"], facts.find_topic(self.conn, "владимир")["id"])
        self.assertEqual(facts.find_topic(self.conn, "владимир")["kind"], "person")
        self.assertEqual(facts.search_facts(self.conn, "расходы владимира")[0]["topic_name"], "Владимир")
        with self.assertRaises(ValueError):
            facts.move_fact(self.conn, 999, "Клуб")

    def test_candidate_parent_is_cleaned(self):
        out = facts.clean_candidates([
            {"text": "Акция до 4 декабря", "type": "state", "topic": "BF 2026", "parent": "Клуб"},
            {"text": "Цена", "type": "state", "topic": "Клуб", "parent": "клуб"},
            {"text": "Цена", "type": "state", "topic": "Клуб", "parent": "state"}])
        self.assertEqual([c["parent"] for c in out], ["Клуб", None, None])


class FactStoreTests(unittest.TestCase):
    def setUp(self):
        self.cfg, self.conn = fresh_db()
        self.topic = facts.get_or_create_topic(self.conn, "Клуб", "project")

    def add(self, text, when, type_="state"):
        return facts.add_fact(self.conn, self.topic["id"], type_, text, when, "model")

    def test_add_fact_links_source_and_is_searchable_while_active(self):
        rid = record(self.conn, "r1", "2026-11-01T00:00:00Z")
        fid = facts.add_fact(self.conn, self.topic["id"], "state", "Цена клуба 5000",
                             "2026-11-01T00:00:00Z", "model", record_id=rid)
        sources = [r[0] for r in self.conn.execute("SELECT record_id FROM fact_sources WHERE fact_id = ?", (fid,))]
        self.assertEqual(sources, [rid])
        hits = lambda: [r[0] for r in self.conn.execute("SELECT rowid FROM facts_fts WHERE facts_fts MATCH '\"цена\"'")]
        self.assertEqual(hits(), [fid])
        facts.change_status(self.conn, fid, "done", closed_at="2026-11-02T00:00:00Z")
        self.assertEqual(hits(), [])
        row = facts.get_fact(self.conn, fid)
        self.assertEqual((row["status"], row["closed_at"]), ("done", "2026-11-02T00:00:00Z"))

    def test_add_source_keeps_latest_mention(self):
        fid = self.add("Ревью лендинга", "2026-11-05T00:00:00Z", "task")
        facts.add_source(self.conn, fid, record(self.conn, "a", "2026-11-03T00:00:00Z"), "2026-11-03T00:00:00Z")
        self.assertEqual(facts.get_fact(self.conn, fid)["last_mentioned_at"], "2026-11-05T00:00:00Z")
        facts.add_source(self.conn, fid, record(self.conn, "b", "2026-11-09T00:00:00Z"), "2026-11-09T00:00:00Z")
        self.assertEqual(facts.get_fact(self.conn, fid)["last_mentioned_at"], "2026-11-09T00:00:00Z")

    def test_current_follows_replacement_chain(self):
        a = self.add("Цена 3000", "2026-10-01T00:00:00Z")
        b = self.add("Цена 5000", "2026-11-01T00:00:00Z")
        c = self.add("Цена 7000", "2026-11-20T00:00:00Z")
        facts.change_status(self.conn, a, "replaced", replaced_by=b)
        facts.change_status(self.conn, b, "replaced", replaced_by=c)
        self.assertEqual(facts.current(self.conn, a)["id"], c)
        self.assertIsNone(facts.current(self.conn, 999))

    def test_conflict_note(self):
        fid = self.add("Цена 7000", "2026-11-20T00:00:00Z")
        facts.set_conflict(self.conn, fid, "возможно, устарело")
        self.assertEqual(facts.get_fact(self.conn, fid)["conflict_note"], "возможно, устарело")

    def test_merge_moves_facts_and_keeps_old_name_as_alias(self):
        dup = facts.get_or_create_topic(self.conn, "Незаменимые", "project")
        fid = facts.add_fact(self.conn, dup["id"], "decision", "Уходим в автоматизацию", "2026-11-01T00:00:00Z", "model")
        msg = facts.merge_topics(self.conn, "Незаменимые", "Клуб")
        self.assertIn("фактов перенесено 1", msg)
        self.assertEqual(facts.get_fact(self.conn, fid)["topic_id"], self.topic["id"])
        self.assertEqual(facts.find_topic(self.conn, "незаменимые")["id"], self.topic["id"])
        self.assertEqual(self.conn.execute("SELECT topic FROM facts_fts WHERE rowid = ?", (fid,)).fetchone()[0], "Клуб")
        with self.assertRaises(ValueError):
            facts.merge_topics(self.conn, "нет такой", "Клуб")
        with self.assertRaises(ValueError):
            facts.merge_topics(self.conn, "Клуб", "незаменимые")


def card(items) -> str:
    return json.dumps({"title": "Карточка", "summary": "Кратко", "questions": [], "keywords": [],
                       "atoms": [], "facts": items}, ensure_ascii=False)


class ExtractionTests(unittest.TestCase):
    def setUp(self):
        self.cfg, self.conn = fresh_db()

    def summarize_with(self, *answers):
        with mock.patch.object(summarize, "chat", side_effect=list(answers)) as chat:
            summarize.summarize_pending(self.conn, self.cfg, log=lambda *_: None)
        return chat

    def test_clean_candidates(self):
        raw = [
            {"text": " Цена клуба  7000 ", "type": "state", "topic": "Клуб", "topic_kind": "project",
             "said_by": "me", "due": ""},
            {"text": "Подрядчик решил делать на Tilda", "type": "decision", "topic": "Сайт", "said_by": "other"},
            {"text": "Без типа", "type": "мысль", "topic": "Клуб"},
            {"text": "", "type": "idea", "topic": "Клуб"},
            {"text": "Сдать сценарий", "type": "task", "topic": "Видео", "topic_kind": "странный", "due": "2026-12-01"},
            "строка вместо объекта",
            {"text": "Тема перепутана с типом", "type": "state", "topic": "State"},
        ]
        out = facts.clean_candidates(raw)
        self.assertEqual([c["text"] for c in out], ["Цена клуба 7000", "Подрядчик решил делать на Tilda", "Сдать сценарий"])
        self.assertEqual(out[1]["type"], "state")  # чужое решение — не моё решение
        self.assertEqual((out[2]["topic_kind"], out[2]["due"]), ("area", "2026-12-01"))
        self.assertIsNone(out[0]["due"])
        self.assertEqual(facts.clean_candidates("не список"), [])

    def test_fresh_record_queues_candidates_with_its_date(self):
        from brain.timeutil import now_iso
        updated = now_iso()
        rid = record(self.conn, "r1", updated)
        facts.get_or_create_topic(self.conn, "Клуб", "project")
        self.conn.commit()
        chat = self.summarize_with(card([{"text": "Цена клуба 7000", "type": "state", "topic": "Клуб",
                                          "topic_kind": "project"}]))
        system, user = chat.call_args[0][1], chat.call_args[0][2]
        self.assertIn('"facts"', system)
        self.assertIn("Известные темы (с отступом — части темы выше):\n- Клуб", user)
        row = self.conn.execute("SELECT * FROM fact_candidates").fetchone()
        self.assertEqual((row["record_id"], row["valid_from"], row["status"], row["text"]),
                         (rid, updated, "pending", "Цена клуба 7000"))

    def test_topic_is_created_at_once_and_next_record_sees_it(self):
        from brain.timeutil import now_iso
        record(self.conn, "r1", now_iso())
        record(self.conn, "r2", now_iso())
        chat = self.summarize_with(
            card([{"text": "Цена 7000", "type": "state", "topic": "Simple Claw", "topic_kind": "project"}]),
            card([{"text": "Канал обновлений", "type": "decision", "topic": "SimpleClaw", "topic_kind": "project"}]))
        self.assertIn("- Simple Claw (project", chat.call_args_list[1][0][2])
        self.assertEqual([t["name"] for t in facts.list_topics(self.conn)], ["Simple Claw"])

    def test_service_folders_are_not_shown_as_projects(self):
        from brain.timeutil import now_iso
        record(self.conn, "r1", now_iso(), project="~/Documents/Codex/2026-11-27/new-chat")
        record(self.conn, "r2", now_iso(), project="~/Documents/dev/club-landing")
        chat = self.summarize_with(card([]), card([]))
        inputs = [c[0][2] for c in chat.call_args_list]
        self.assertTrue(any("Проект: —\n" in text for text in inputs), inputs)
        self.assertTrue(any("Проект: club-landing\n" in text for text in inputs), inputs)

    def test_owner_goes_into_prompt_and_self_topic(self):
        self.cfg["knowledge"]["owner"] = "Владилен Минин"
        facts.get_or_create_topic(self.conn, "Владилен Минин", "person")
        self.conn.commit()
        record(self.conn, "o1", "2026-11-27T10:00:00Z")
        chat = self.summarize_with(card([]))
        self.assertIn("Владелец базы — Владилен Минин.", chat.call_args[0][2])
        self.assertEqual(facts.find_topic(self.conn, "я")["kind"], "self")

    def test_disabled_knowledge_keeps_old_prompt_and_queue(self):
        from brain.timeutil import now_iso
        self.cfg["knowledge"]["enabled"] = False
        record(self.conn, "r1", now_iso())
        chat = self.summarize_with(card([{"text": "Цена 100", "type": "state", "topic": "Клуб"}]))
        self.assertNotIn('"facts"', chat.call_args[0][1])
        self.assertNotIn("Известн", chat.call_args[0][2])
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM fact_candidates").fetchone()[0], 0)

    def test_old_record_gives_no_candidates(self):
        record(self.conn, "old", "2020-01-01T00:00:00Z")
        self.summarize_with(card([{"text": "Цена 100", "type": "state", "topic": "Клуб"}]))
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM fact_candidates").fetchone()[0], 0)

    def test_resummarized_record_replaces_pending_candidates(self):
        from brain.timeutil import now_iso
        rid = record(self.conn, "r1", now_iso())
        facts.queue_candidates(self.conn, rid, now_iso(), [dict(text="старое", type="idea", topic="Клуб",
                                                                topic_kind="project", said_by="me", due=None)])
        self.conn.commit()
        self.summarize_with(card([{"text": "новое", "type": "idea", "topic": "Клуб"}]))
        self.assertEqual([r[0] for r in self.conn.execute("SELECT text FROM fact_candidates")], ["новое"])

    def test_backfill_marks_summarized_records(self):
        from brain.timeutil import now_iso
        rid = record(self.conn, "r1", now_iso())
        record(self.conn, "old", "2020-01-01T00:00:00Z")
        self.summarize_with(card([]), card([]))
        self.assertEqual(summarize.pending_count(self.conn), 0)
        self.assertEqual(facts.mark_for_extraction(self.conn, days=14), 1)
        self.assertEqual(summarize.pending_count(self.conn), 1)
        self.assertEqual(facts.mark_for_extraction(self.conn, ids=[rid]), 1)


def ops(*items) -> str:
    return json.dumps({"ops": list(items)})


class ConsolidateTests(unittest.TestCase):
    def setUp(self):
        self.cfg, self.conn = fresh_db()
        self.topic = facts.get_or_create_topic(self.conn, "Клуб", "project")
        self.conn.commit()

    def queue(self, text, when, type_="state", topic="Клуб"):
        rid = record(self.conn, f"{when}-{text}", when)
        facts.queue_candidates(self.conn, rid, when, [dict(text=text, type=type_, topic=topic, topic_kind="project",
                                                           said_by="me", due=None)])
        self.conn.commit()
        return rid

    def fact(self, text, when, type_="state", author="model"):
        fid = facts.add_fact(self.conn, self.topic["id"], type_, text, when, author)
        self.conn.commit()
        return fid

    def run_with(self, *answers):
        with mock.patch.object(summarize, "chat", side_effect=list(answers)) as chat:
            result = consolidate.run(self.conn, self.cfg, log=lambda *_: None)
        return result, chat

    def last_candidate(self):
        return self.conn.execute("SELECT * FROM fact_candidates ORDER BY id DESC").fetchone()

    def test_add_creates_active_fact_with_source(self):
        rid = self.queue("Цена клуба 5000", "2026-11-01T00:00:00Z")
        result, chat = self.run_with(ops({"candidate": 1, "op": "add"}))
        self.assertEqual(result, (1, 0))
        self.assertIn("1. [state] Цена клуба 5000 — 2026-11-01", chat.call_args[0][2])
        row = self.conn.execute("SELECT * FROM facts").fetchone()
        self.assertEqual((row["text"], row["status"], row["author"]), ("Цена клуба 5000", "active", "model"))
        self.assertEqual(self.conn.execute("SELECT record_id FROM fact_sources").fetchone()[0], rid)
        cand = self.last_candidate()
        self.assertEqual((cand["status"], cand["result"]), ("applied", "add"))

    def test_new_topic_is_created_from_candidate(self):
        self.queue("Канал за 990", "2026-11-01T00:00:00Z", type_="idea", topic="Telegram-канал")
        self.run_with(ops({"candidate": 1, "op": "add"}))
        self.assertIsNotNone(facts.find_topic(self.conn, "telegram-канал"))

    def test_replace(self):
        old = self.fact("Цена клуба 5000", "2026-11-01T00:00:00Z")
        self.queue("Цена клуба 7000", "2026-11-20T00:00:00Z")
        self.run_with(ops({"candidate": 1, "op": "replace", "fact": old}))
        new = self.conn.execute("SELECT * FROM facts WHERE status = 'active'").fetchone()
        self.assertEqual(new["text"], "Цена клуба 7000")
        old_row = facts.get_fact(self.conn, old)
        self.assertEqual((old_row["status"], old_row["replaced_by"], old_row["closed_at"]),
                         ("replaced", new["id"], "2026-11-20T00:00:00Z"))

    def test_older_candidate_never_replaces_newer_fact(self):
        new = self.fact("Цена клуба 7000", "2026-11-20T00:00:00Z")
        self.queue("Цена клуба 5000", "2026-11-01T00:00:00Z")
        self.run_with(ops({"candidate": 1, "op": "replace", "fact": new}))
        self.assertEqual(facts.get_fact(self.conn, new)["status"], "active")
        history = self.conn.execute("SELECT * FROM facts WHERE id != ?", (new,)).fetchone()
        self.assertEqual((history["text"], history["status"], history["replaced_by"]),
                         ("Цена клуба 5000", "replaced", new))
        self.assertEqual(self.last_candidate()["result"], "outdated")

    def test_human_fact_gets_conflict_note_instead_of_change(self):
        human = self.fact("Цена клуба 7000", "2026-11-20T00:00:00Z", author="human")
        self.queue("Цена клуба 9000", "2026-11-25T00:00:00Z")
        self.run_with(ops({"candidate": 1, "op": "replace", "fact": human}))
        row = facts.get_fact(self.conn, human)
        self.assertEqual(row["status"], "active")
        self.assertIn("возможно, устарело: Цена клуба 9000", row["conflict_note"])
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM facts").fetchone()[0], 1)
        self.assertEqual(self.last_candidate()["result"], "conflict")

    def test_target_from_other_topic_becomes_add(self):
        other = facts.get_or_create_topic(self.conn, "Сайт", "project")
        foreign = facts.add_fact(self.conn, other["id"], "state", "Сайт на Tilda", "2026-11-01T00:00:00Z", "model")
        self.conn.commit()
        self.queue("Цена клуба 5000", "2026-11-02T00:00:00Z")
        self.run_with(ops({"candidate": 1, "op": "replace", "fact": foreign}))
        self.assertEqual(facts.get_fact(self.conn, foreign)["status"], "active")
        self.assertEqual(self.last_candidate()["result"], "add")

    def test_fact_of_one_part_closes_task_of_another_part_of_same_tree(self):
        bf = facts.get_or_create_topic(self.conn, "Black Friday 2026", "project", parent="Клуб")
        landing = facts.get_or_create_topic(self.conn, "Лендинг клуба", "project", parent="Клуб")
        task = facts.add_fact(self.conn, bf["id"], "task", "Запушить лендинг акции", "2026-11-25T00:00:00Z", "model")
        self.conn.commit()
        self.queue("Лендинг акции отправлен в main", "2026-11-26T00:00:00Z", topic="Лендинг клуба")
        _, chat = self.run_with(ops({"candidate": 1, "op": "close", "fact": task}))
        prompt = chat.call_args[0][2]
        self.assertIn("Тема: Клуб (project)", prompt)
        self.assertIn(f"№{task} [task] (Black Friday 2026) Запушить лендинг акции", prompt)
        self.assertIn("1. [state] (Лендинг клуба) Лендинг акции отправлен в main", prompt)
        self.assertEqual(facts.get_fact(self.conn, task)["status"], "done")
        self.assertEqual(self.last_candidate()["result"], "close")

    def test_parent_from_candidate_builds_the_tree(self):
        rid = record(self.conn, "bf", "2026-11-26T00:00:00Z")
        facts.queue_candidates(self.conn, rid, "2026-11-26T00:00:00Z", [dict(
            text="Акция до 4 декабря", type="state", topic="Black Friday 2026", topic_kind="project",
            said_by="me", due=None, parent="Клуб")])
        self.conn.commit()
        self.run_with(ops({"candidate": 1, "op": "add"}))
        bf = facts.find_topic(self.conn, "black friday 2026")
        self.assertEqual(bf["parent_id"], self.topic["id"])
        self.assertEqual(self.conn.execute("SELECT topic_id FROM facts").fetchone()[0], bf["id"])

    def test_same_adds_source_without_new_fact(self):
        fid = self.fact("Цена клуба 5000", "2026-11-01T00:00:00Z")
        rid = self.queue("Клуб стоит 5000", "2026-11-10T00:00:00Z")
        self.run_with(ops({"candidate": 1, "op": "same", "fact": fid}))
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM facts").fetchone()[0], 1)
        self.assertEqual(facts.get_fact(self.conn, fid)["last_mentioned_at"], "2026-11-10T00:00:00Z")
        sources = [r[0] for r in self.conn.execute("SELECT record_id FROM fact_sources WHERE fact_id = ?", (fid,))]
        self.assertIn(rid, sources)

    def test_close_and_cancel(self):
        task = self.fact("Ревью лендинга", "2026-11-01T00:00:00Z", type_="task")
        idea = self.fact("Канал за 990", "2026-11-01T00:00:00Z", type_="idea")
        self.queue("Ревью лендинга сделано", "2026-11-10T00:00:00Z", type_="task")
        self.queue("Канал не запускаем", "2026-11-11T00:00:00Z", type_="decision")
        self.run_with(ops({"candidate": 1, "op": "close", "fact": task}, {"candidate": 2, "op": "cancel", "fact": idea}))
        self.assertEqual(facts.get_fact(self.conn, task)["status"], "done")
        cancelled = facts.get_fact(self.conn, idea)
        self.assertEqual((cancelled["status"], cancelled["closed_at"]), ("cancelled", "2026-11-11T00:00:00Z"))

    def test_replacing_already_replaced_fact_goes_to_current(self):
        a = self.fact("Цена 3000", "2026-10-01T00:00:00Z")
        b = self.fact("Цена 5000", "2026-11-01T00:00:00Z")
        facts.change_status(self.conn, a, "replaced", replaced_by=b)
        self.conn.commit()
        self.queue("Цена 7000", "2026-11-20T00:00:00Z")
        self.run_with(ops({"candidate": 1, "op": "replace", "fact": a}))
        self.assertEqual(facts.get_fact(self.conn, b)["status"], "replaced")
        self.assertEqual([r[0] for r in self.conn.execute("SELECT text FROM facts WHERE status = 'active'")], ["Цена 7000"])

    def test_candidates_of_one_batch_can_reference_each_other(self):
        first = self.queue("Result закрывается", "2026-11-26T00:00:00Z")
        second = self.queue("Школа Result закрывается", "2026-11-27T00:00:00Z")
        self.queue("Цена 29 000 ₽", "2026-11-26T12:00:00Z")
        self.queue("Цена 19 000 ₽", "2026-11-27T12:00:00Z")
        _, chat = self.run_with(ops({"candidate": 1, "op": "add"}, {"candidate": 2, "op": "add"},
                                    {"candidate": 3, "op": "same", "fact": "c1"},
                                    {"candidate": 4, "op": "replace", "fact": "c2"}))
        self.assertIn('"fact": "c1"', consolidate.SYSTEM)
        active = [r[0] for r in self.conn.execute("SELECT text FROM facts WHERE status = 'active' ORDER BY id")]
        self.assertEqual(active, ["Result закрывается", "Цена 19 000 ₽"])
        closing = self.conn.execute("SELECT id FROM facts WHERE text = 'Result закрывается'").fetchone()[0]
        sources = [r[0] for r in self.conn.execute("SELECT record_id FROM fact_sources WHERE fact_id = ?", (closing,))]
        self.assertEqual(sorted(sources), sorted([first, second]))

    def test_missing_op_means_add(self):
        self.queue("Канал за 990", "2026-11-01T00:00:00Z", type_="idea")
        self.run_with(ops())
        self.assertEqual(self.last_candidate()["result"], "add")

    def test_unparsable_answer_keeps_queue_and_retries(self):
        self.queue("Цена 5000", "2026-11-01T00:00:00Z")
        result, _ = self.run_with("не json")
        self.assertEqual(result, (0, 1))
        cand = self.last_candidate()
        self.assertEqual(cand["status"], "pending")
        self.assertTrue(cand["error"])
        result, _ = self.run_with(ops({"candidate": 1, "op": "add"}))
        self.assertEqual(result, (1, 0))
        self.assertIsNone(self.last_candidate()["error"])

    def test_not_configured_skips(self):
        self.cfg["llm"]["base_url"] = ""
        self.assertIsNone(consolidate.run(self.conn, self.cfg, log=lambda *_: None))

    def test_topic_limit_takes_oldest_first(self):
        self.cfg["knowledge"]["consolidate_limit"] = 1
        self.queue("Новое", "2026-11-20T00:00:00Z", type_="idea", topic="Б")
        self.queue("Старое", "2026-11-01T00:00:00Z", type_="idea", topic="А")
        _, chat = self.run_with(ops({"candidate": 1, "op": "add"}))
        self.assertEqual(chat.call_count, 1)
        self.assertIn("Старое", chat.call_args[0][2])
        self.assertEqual(consolidate.pending_count(self.conn), 1)

    def test_batches_inside_topic_see_previous_batch(self):
        self.cfg["knowledge"]["batch_size"] = 1
        self.queue("Первое", "2026-11-01T00:00:00Z", type_="idea")
        self.queue("Второе", "2026-11-02T00:00:00Z", type_="idea")
        _, chat = self.run_with(ops({"candidate": 1, "op": "add"}), ops({"candidate": 1, "op": "add"}))
        self.assertEqual(chat.call_count, 2)
        self.assertIn("] Первое", chat.call_args_list[1][0][2])


class PagesTests(unittest.TestCase):
    def setUp(self):
        self.cfg, self.conn = fresh_db()
        self.club = facts.get_or_create_topic(self.conn, "Клуб", "project")
        self.me = facts.get_or_create_topic(self.conn, "Я", "self")

    def add(self, topic, type_, text, when, author="model", **kw):
        fid = facts.add_fact(self.conn, topic["id"], type_, text, when, author, **kw)
        self.conn.commit()
        return fid

    def test_empty_overview_points_to_archive(self):
        self.assertIn("Свод пока пуст", pages.overview(self.conn, self.cfg, now=NOW))

    def test_overview_sections(self):
        self.add(self.me, "state", "Программист с 2012 года", "2026-11-01T00:00:00Z")
        self.add(self.club, "priority", "Серия про второй мозг", "2026-11-25T00:00:00Z")
        old = self.add(self.club, "state", "Цена 5000", "2026-11-01T00:00:00Z")
        new = self.add(self.club, "state", "Цена 7000", "2026-11-26T00:00:00Z")
        facts.change_status(self.conn, old, "replaced", replaced_by=new, closed_at="2026-11-26T00:00:00Z")
        self.add(self.club, "agreement", "Прислать Ивану сценарий", "2026-11-20T00:00:00Z", due="2026-11-30")
        human = self.add(self.club, "decision", "Клуб уходит в автоматизацию", "2026-11-27T00:00:00Z",
                         author="human", client="ChatGPT")
        facts.set_conflict(self.conn, human, "возможно, устарело: другое")
        self.conn.commit()
        text = pages.overview(self.conn, self.cfg, now=NOW)
        for heading in ("## Кто я", "## Приоритеты сейчас", "## Проекты", "## Открытые задачи и договорённости",
                        "## Что поменялось за 7 дней", "## Расхождения"):
            self.assertIn(heading, text)
        self.assertIn("Программист с 2012 года", text)
        self.assertIn("**Клуб** — [№", text)
        self.assertIn("Цена 7000 (было: Цена 5000)", text)
        self.assertIn("срок 2026-11-30, висит 8 дн.", text)
        self.assertIn("ты через ChatGPT", text)
        self.assertIn("⚠ возможно, устарело: другое", text)

    def test_limits_and_stale(self):
        self.cfg["knowledge"]["overview_limits"]["open"] = 2
        for i in range(4):
            self.add(self.club, "task", f"Задача {i}", f"2026-11-2{i}T00:00:00Z")
        self.add(self.club, "task", "Старая задача", "2026-09-01T00:00:00Z")
        text = pages.overview(self.conn, self.cfg, now=NOW)
        self.assertIn("…ещё 2 — open_items", text)
        self.assertNotIn("Старая задача", text)
        stale = pages.open_items_page(self.conn, self.cfg, now=NOW).split("## Давно без движения")[1]
        self.assertIn("Старая задача", stale)

    def test_topic_page_with_history_and_records(self):
        rid = record(self.conn, "r1", "2026-11-26T00:00:00Z", title="Обсуждение цены")
        old = self.add(self.club, "state", "Цена 5000", "2026-11-01T00:00:00Z")
        new = self.add(self.club, "state", "Цена 7000", "2026-11-26T00:00:00Z", record_id=rid)
        facts.change_status(self.conn, old, "replaced", replaced_by=new)
        self.conn.commit()
        text = pages.topic_page(self.conn, self.cfg, "клуб", now=NOW)
        self.assertTrue(text.startswith("# Клуб"))
        self.assertIn("## Состояние", text)
        self.assertIn(f"[№{new}] Цена 7000 — 2026-11-26, id {rid}", text)
        self.assertIn(f"[№{old}] Цена 5000 — 2026-11-01, заменён → №{new}", text)
        self.assertIn(f"[id {rid}] Обсуждение цены — 2026-11-26", text)

    def test_project_tree_on_pages(self):
        landing = facts.get_or_create_topic(self.conn, "Лендинг", "project", parent="Клуб")
        rid = record(self.conn, "r1", "2026-11-20T00:00:00Z")
        rid2 = record(self.conn, "r2", "2026-11-21T00:00:00Z")
        main = self.add(self.club, "state", "Клуб про автоматизацию", "2026-11-01T00:00:00Z", record_id=rid)
        facts.add_source(self.conn, main, rid2, "2026-11-21T00:00:00Z")
        self.add(self.club, "state", "Свежая мелочь", "2026-11-25T00:00:00Z")
        self.add(landing, "task", "Проверить FAQ", "2026-11-26T00:00:00Z")
        self.conn.commit()
        overview = pages.overview(self.conn, self.cfg, now=NOW)
        self.assertIn(f"**Клуб** (части: Лендинг) — [№{main}] Клуб про автоматизацию (2026-11-26)", overview)
        self.assertNotIn("**Лендинг**", overview)
        page = pages.topic_page(self.conn, self.cfg, "клуб", now=NOW)
        self.assertIn("Части: Лендинг", page)
        self.assertIn("] Лендинг: Проверить FAQ", page)
        self.assertIn("Входит в: Клуб", pages.topic_page(self.conn, self.cfg, "лендинг", now=NOW))
        self.assertIn("Проверить FAQ", pages.open_items_page(self.conn, self.cfg, topic="клуб", now=NOW))

    def test_overdue_is_marked_and_shown_first(self):
        self.add(self.club, "task", "Свежая задача", "2026-11-27T00:00:00Z")
        self.add(self.club, "task", "Запустить акцию", "2026-08-01T00:00:00Z", due="2026-11-27")
        self.add(self.club, "agreement", "Прислать сценарий", "2026-11-20T00:00:00Z", due="2026-11-30")
        self.add(self.club, "state", "Акция идёт до 2026-11-01", "2026-10-01T00:00:00Z", due="2026-11-01")
        page = pages.open_items_page(self.conn, self.cfg, now=NOW)
        overdue = page.split("## Просрочено")[1].split("## Открытые")[0]
        self.assertIn("Запустить акцию", overdue)
        self.assertIn("срок 2026-11-27 — просрочено на 1 дн.", overdue)
        self.assertNotIn("Прислать сценарий", overdue)
        self.assertNotIn("Давно без движения", page)  # просроченное не прячется в «давно без движения»
        overview = pages.overview(self.conn, self.cfg, now=NOW)
        self.assertIn("Запустить акцию", overview)
        self.assertNotIn("просрочено на 27", overview)  # у состояния срока «просрочено» не бывает

    def test_unknown_topic_suggests_similar(self):
        self.assertIn("Похожие: Клуб", pages.topic_page(self.conn, self.cfg, "клу", now=NOW))
        self.assertIn("Есть темы:", pages.topic_page(self.conn, self.cfg, "космос", now=NOW))

    def test_open_items_order_and_ideas(self):
        self.add(self.club, "task", "Без срока", "2026-11-01T00:00:00Z")
        self.add(self.club, "agreement", "Со сроком", "2026-11-25T00:00:00Z", due="2026-11-29")
        self.add(self.club, "idea", "Канал за 990", "2026-11-10T00:00:00Z")
        text = pages.open_items_page(self.conn, self.cfg, now=NOW)
        self.assertLess(text.index("Со сроком"), text.index("Без срока"))
        self.assertIn("Канал за 990", pages.ideas_page(self.conn, self.cfg, now=NOW))
        self.assertIn("не найдена", pages.ideas_page(self.conn, self.cfg, topic="космос", now=NOW))


class CliTests(unittest.TestCase):
    def run_cli(self, cfg, *argv, raw=None):
        path = Path(cfg["db_path"]).parent / "config.json"
        path.write_text(json.dumps(raw or {}), encoding="utf-8")
        out = io.StringIO()
        with mock.patch.dict(os.environ, {"BRAIN_DB": cfg["db_path"], "BRAIN_CONFIG": str(path)}), \
                contextlib.redirect_stdout(out):
            code = cli.main(list(argv))
        return code, out.getvalue()

    def test_overview_topic_topics_and_merge(self):
        cfg, conn = fresh_db()
        club = facts.get_or_create_topic(conn, "Клуб", "project")
        facts.get_or_create_topic(conn, "Незаменимые", "project")
        facts.add_fact(conn, club["id"], "state", "Цена 7000", "2026-11-26T00:00:00Z", "model")
        conn.commit()
        self.assertIn("Цена 7000", self.run_cli(cfg, "overview")[1])
        self.assertTrue(self.run_cli(cfg, "topic", "клуб")[1].startswith("# Клуб"))
        self.assertIn("Незаменимые — project", self.run_cli(cfg, "topics")[1])
        code, out = self.run_cli(cfg, "topics", "merge", "Незаменимые", "Клуб")
        self.assertEqual(code, 0)
        self.assertIn("влита", out)
        self.assertEqual(self.run_cli(cfg, "topics", "merge", "нет", "Клуб")[0], 1)

    def test_topics_parent_and_rename(self):
        cfg, conn = fresh_db()
        facts.get_or_create_topic(conn, "Клуб", "project")
        facts.get_or_create_topic(conn, "club-landing", "project")
        conn.commit()
        self.assertIn("часть «Клуб»", self.run_cli(cfg, "topics", "parent", "club-landing", "клуб")[1])
        self.assertIn("переименована", self.run_cli(cfg, "topics", "rename", "club-landing", "Лендинг клуба")[1])
        listing = self.run_cli(cfg, "topics")[1]
        self.assertIn("Клуб — project", listing)
        self.assertIn("\n    Лендинг клуба — project", listing)
        code, out = self.run_cli(cfg, "topics", "parent", "клуб")
        self.assertEqual(code, 1)
        self.assertIn("нужно два имени", out)

    def test_fact_move_and_status_and_topic_kind(self):
        cfg, conn = fresh_db()
        club = facts.get_or_create_topic(conn, "Клуб", "project")
        fid = facts.add_fact(conn, club["id"], "state", "Расходы Владимира", "2026-11-26T00:00:00Z", "model")
        conn.commit()
        self.assertIn("перенесён", self.run_cli(cfg, "fact", "move", str(fid), "Владимир")[1])
        self.assertIn("теперь person", self.run_cli(cfg, "topics", "kind", "владимир", "person")[1])
        self.assertIn("выполнено", self.run_cli(cfg, "fact", "status", str(fid), "done")[1])
        self.assertEqual(self.run_cli(cfg, "fact", "status", "999", "done")[0], 1)

    def test_fact_drop_hides_noise_everywhere(self):
        cfg, conn = fresh_db()
        club = facts.get_or_create_topic(conn, "Клуб", "project")
        keep = facts.add_fact(conn, club["id"], "state", "Цена клуба 7000", "2026-11-26T00:00:00Z", "model")
        a = facts.add_fact(conn, club["id"], "state", "Изменения запушены коммитом 266a777", "2026-11-26T00:00:00Z", "model")
        b = facts.add_fact(conn, club["id"], "task", "Купить молоко и хлеб", "2026-11-26T00:00:00Z", "model")
        conn.commit()
        code, out = self.run_cli(cfg, "fact", "drop", f"{a},{b}")
        self.assertEqual(code, 0)
        self.assertEqual(out.count("убрано как шум"), 2)
        conn = db.connect(cfg["db_path"])
        page = pages.topic_page(conn, cfg, "клуб")
        self.assertIn("Цена клуба 7000", page)
        self.assertNotIn("266a777", page)
        self.assertNotIn("молоко", page)
        self.assertNotIn("молоко", pages.open_items_page(conn, cfg))
        self.assertEqual(facts.get_fact(conn, keep)["status"], "active")
        self.assertEqual(self.run_cli(cfg, "fact", "move", str(keep))[0], 1)

    def test_dashboard_carries_now_layer(self):
        from brain import dashboard
        cfg, conn = fresh_db()
        self.assertEqual(dashboard._now(conn, cfg), {"enabled": False})
        club = facts.get_or_create_topic(conn, "Клуб", "project")
        facts.get_or_create_topic(conn, "Лендинг", "project", parent="Клуб")
        facts.get_or_create_topic(conn, "Пустая", "area")
        landing = facts.find_topic(conn, "лендинг")
        facts.add_fact(conn, landing["id"], "task", "Проверить FAQ", "2026-11-26T00:00:00Z", "model")
        noise = facts.add_fact(conn, club["id"], "state", "Коммит 266a777", "2026-11-26T00:00:00Z", "model")
        conn.commit()
        facts.set_status(conn, noise, "dropped")
        now = dashboard._now(conn, cfg)
        self.assertTrue(now["enabled"])
        self.assertEqual([(t["name"], t["depth"], t["active"], t["total"]) for t in now["topics"]],
                         [("Клуб", 0, 0, 1), ("Лендинг", 1, 1, 1)])
        self.assertIn("Проверить FAQ", now["pages"]["Клуб"])
        self.assertNotIn("266a777", now["pages"]["Клуб"])
        self.assertIn("Проверить FAQ", now["open"])
        self.assertTrue(now["overview"].startswith("# Обзор"))
        page = dashboard.assemble()
        self.assertIn('data-tab="now"', page)
        self.assertIn("function renderNow", page)

    def test_knowledge_backfill_needs_scope(self):
        cfg, conn = fresh_db()
        rid = record(conn, "r1", "2026-11-26T00:00:00Z")
        conn.execute("UPDATE records SET summarized_hash = content_hash, summarized_at = '2026-11-26T00:00:00Z'")
        conn.commit()
        self.assertEqual(self.run_cli(cfg, "knowledge", "backfill")[0], 1)
        code, out = self.run_cli(cfg, "knowledge", "backfill", "--ids", str(rid))
        self.assertEqual(code, 0)
        self.assertIn("отправлено на пересказ с извлечением фактов: 1", out)

    def test_sync_consolidates_only_when_enabled(self):
        cfg, _ = fresh_db()
        for raw, calls in (({}, 0), ({"knowledge": {"enabled": True}}, 1)):
            with mock.patch.object(sync_mod, "sync", return_value={}), \
                    mock.patch.object(summarize, "summarize_pending", return_value=(0, 0)), \
                    mock.patch.object(consolidate, "run", return_value=(0, 0)) as run:
                self.run_cli(cfg, "sync", raw=raw)
            self.assertEqual(run.call_count, calls, raw)


class McpReadTests(unittest.TestCase):
    def setUp(self):
        self.cfg, conn = fresh_db()
        club = facts.get_or_create_topic(conn, "Клуб", "project")
        facts.add_fact(conn, club["id"], "state", "Цена клуба 7000", "2026-11-26T00:00:00Z", "model")
        facts.add_fact(conn, club["id"], "task", "Ревью лендинга", "2026-11-26T00:00:00Z", "model")
        facts.add_fact(conn, club["id"], "idea", "Канал за 990", "2026-11-26T00:00:00Z", "model")
        old = facts.add_fact(conn, club["id"], "state", "Цена клуба 3000", "2026-01-01T00:00:00Z", "model")
        facts.change_status(conn, old, "replaced")
        record(conn, "r1", "2026-11-26T00:00:00Z", body="обсуждали цену клуба", title="Цена клуба")
        conn.close()

    def text(self, name, args=None):
        return mcp_server.call_tool(name, args or {}, self.cfg)["content"][0]["text"]

    def test_page_tools(self):
        self.assertIn("Цена клуба 7000", self.text("overview"))
        self.assertTrue(self.text("topic", {"name": "клуб"}).startswith("# Клуб"))
        self.assertIn("Ревью лендинга", self.text("open_items"))
        self.assertIn("Канал за 990", self.text("ideas", {"topic": "Клуб"}))

    def test_search_shows_active_facts_before_records(self):
        text = self.text("search", {"query": "цена клуба"})
        self.assertTrue(text.startswith("Актуальные факты:\n[№"), text)
        self.assertIn("Записи архива:", text)
        self.assertLess(text.index("Цена клуба 7000"), text.index("Записи архива:"))
        self.assertNotIn("3000", text)

    def test_tools_are_listed_read_only(self):
        tools = {t["name"]: t for t in mcp_server.TOOLS}
        for name in ("overview", "topic", "open_items", "ideas"):
            self.assertTrue(tools[name]["annotations"]["readOnlyHint"], name)
        self.assertIn("overview", mcp_server.INSTRUCTIONS)


class RememberTests(unittest.TestCase):
    def setUp(self):
        self.cfg, self.conn = fresh_db()
        self.club = facts.get_or_create_topic(self.conn, "Клуб", "project")
        self.price = facts.add_fact(self.conn, self.club["id"], "state", "Цена клуба 5000", "2026-11-12T00:00:00Z", "model")
        self.task = facts.add_fact(self.conn, self.club["id"], "task", "Поднять цену", "2026-11-12T00:00:00Z", "model")
        self.conn.commit()

    def test_remember_replaces_and_closes(self):
        msg = facts.remember(self.conn, "Цена клуба — 7000 ₽/мес", "клуб", "state", replaces=[self.price],
                             closes=[self.task], client="ChatGPT", now="2026-11-28T10:00:00Z")
        new = self.conn.execute("SELECT * FROM facts WHERE author = 'human'").fetchone()
        self.assertEqual((new["client"], new["valid_from"], new["topic_id"]),
                         ("ChatGPT", "2026-11-28T10:00:00Z", self.club["id"]))
        self.assertIn(f"Записал №{new['id']} в тему «Клуб»", msg)
        self.assertIn(f"Заменил №{self.price} (Цена клуба 5000, от 2026-11-12)", msg)
        self.assertEqual(facts.get_fact(self.conn, self.price)["replaced_by"], new["id"])
        self.assertEqual(facts.get_fact(self.conn, self.task)["status"], "done")

    def test_remember_creates_topic_and_validates_before_writing(self):
        facts.remember(self.conn, "Прислать сценарий", "Иван", "agreement", topic_kind="person", due="2026-12-01")
        self.assertEqual(facts.find_topic(self.conn, "иван")["kind"], "person")
        for change, needle in (({"type_": "мысль"}, "type"), ({"due": "завтра"}, "due"),
                               ({"replaces": [999]}, "№999"), ({"text": " "}, "text"), ({"topic": ""}, "topic")):
            args = dict(text="Важный факт", topic="Клуб", type_="state")
            args.update(change)
            with self.assertRaises(ValueError) as err:
                facts.remember(self.conn, **args)
            self.assertIn(needle, str(err.exception))
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM facts WHERE text = 'Важный факт'").fetchone()[0], 0)
        with self.assertRaises(ValueError) as err:
            facts.remember(self.conn, "Что-то", "Клуб", "state")
        self.assertIn("два слова", str(err.exception))

    def test_remember_closes_only_inside_its_tree(self):
        other = facts.get_or_create_topic(self.conn, "Simple Claw", "project")
        call = facts.add_fact(self.conn, other["id"], "task", "Созвон с юристом", "2026-11-26T00:00:00Z", "model")
        landing = facts.get_or_create_topic(self.conn, "Лендинг клуба", "project", parent="Клуб")
        self.conn.commit()
        with self.assertRaises(ValueError) as err:
            facts.remember(self.conn, "Лендинг акции опубликован", "Клуб", "state", closes=[call])
        self.assertIn("из темы «Simple Claw»", str(err.exception))
        self.assertEqual(facts.get_fact(self.conn, call)["status"], "active")
        # Часть того же клуба закрывает задачу клуба; новая часть с parent — тоже.
        facts.remember(self.conn, "Цену подняли до 7000", "лендинг клуба", "state", closes=[self.task])
        self.assertEqual(facts.get_fact(self.conn, self.task)["status"], "done")
        facts.remember(self.conn, "Акция до 4 декабря", "Black Friday 2026", "state", parent="Клуб",
                       replaces=[self.price])
        bf = facts.find_topic(self.conn, "black friday 2026")
        self.assertEqual(bf["parent_id"], self.club["id"])
        self.assertEqual(landing["parent_id"], self.club["id"])

    def test_wrong_replacement_brings_back_the_old_fact(self):
        new = facts.add_fact(self.conn, self.club["id"], "state", "Цена клуба 9000", "2026-11-20T00:00:00Z", "model")
        facts.change_status(self.conn, self.price, "replaced", replaced_by=new)
        self.conn.commit()
        msg = facts.set_status(self.conn, new, "wrong")
        self.assertIn(f"Снова актуален №{self.price} (Цена клуба 5000)", msg)
        old = facts.get_fact(self.conn, self.price)
        self.assertEqual((old["status"], old["replaced_by"], old["closed_at"]), ("active", None, None))
        found = [r["id"] for r in facts.search_facts(self.conn, "цена клуба")]
        self.assertIn(self.price, found)
        self.assertNotIn(new, found)

    def test_set_status(self):
        self.assertIn("помечено как ошибка", facts.set_status(self.conn, self.price, "wrong"))
        self.assertEqual(facts.get_fact(self.conn, self.price)["status"], "wrong")
        with self.assertRaises(ValueError):
            facts.set_status(self.conn, self.price, "deleted")
        self.assertIn("Не показывается", facts.set_status(self.conn, self.task, "dropped"))
        with self.assertRaises(ValueError):
            facts.set_status(self.conn, 999, "done")

    def test_mcp_remember_is_signed_with_client(self):
        self.conn.close()
        mcp_server.handle({"method": "initialize", "params": {"clientInfo": {"name": "ChatGPT"}}}, self.cfg)
        reply = mcp_server.call_tool("remember", {"text": "Цена 7000", "topic": "Клуб", "type": "state",
                                                  "replaces": [self.price]}, self.cfg)
        self.assertFalse(reply["isError"], reply)
        conn = db.connect(self.cfg["db_path"])
        self.assertEqual(conn.execute("SELECT client FROM facts WHERE author = 'human'").fetchone()[0], "ChatGPT")
        self.assertTrue(mcp_server.call_tool("set_status", {"id": 999, "status": "done"}, self.cfg)["isError"])
        tools = {t["name"]: t for t in mcp_server.TOOLS}
        for name in ("remember", "set_status"):
            self.assertFalse(tools[name]["annotations"]["readOnlyHint"], name)
        self.assertIn("ТОЛЬКО", tools["remember"]["description"])
        self.assertIn("remember", mcp_server.INSTRUCTIONS)


if __name__ == "__main__":
    unittest.main()
