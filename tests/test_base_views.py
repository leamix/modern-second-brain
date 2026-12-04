"""Тесты раздела «База»: /usr/bin/python3 -m unittest tests.test_base_views (из корня проекта)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_views import NOW, card, fresh_db, record, seed  # noqa: E402
import pathlib as _pathlib, sys as _sys  # noqa: E401
_sys.path.insert(0, str(_pathlib.Path(__file__).resolve().parent))  # и для `-m unittest tests.test_X`
import _pin_security  # noqa: F401,E402 — BRAIN_SECURITY не указывает на настоящую связку ключей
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

    def test_only_enabled_sources_or_with_records(self):
        self.cfg["sources"]["chatgpt_export"]["enabled"] = False
        self.cfg["sources"]["gmail"]["enabled"] = False      # выключен, но записи из почты уже есть
        shown = [s["source"] for s in base_views.sources(self.conn, self.cfg, NOW)["items"]]
        self.assertNotIn("chatgpt", shown)
        self.assertIn("gmail", shown)
        self.assertNotIn("yandex_mail", shown)               # выключен и пуст


class StartSyncTests(BaseCase):
    @mock.patch("brain.autostart.label_for_root", return_value="example.brain-sync")
    def test_kickstart_and_its_errors(self, label):
        calls = []

        def ok(cmd, **kw):
            calls.append(cmd)
            return subprocess.CompletedProcess(cmd, 0, "", "")

        self.assertEqual(base_views.start_sync(self.cfg, run=ok), "Синхронизация запущена")
        self.assertEqual(calls[0][:2], ["/bin/launchctl", "kickstart"])
        self.assertTrue(calls[0][2].endswith("/example.brain-sync"))  # та же задача, что включает autostart
        with self.assertRaisesRegex(base_views.SyncError, "Фоновая синхронизация выключена"):
            base_views.start_sync(self.cfg, run=lambda cmd, **kw: subprocess.CompletedProcess(cmd, 113, "", "нет"))
        status_mod.status_path(self.cfg).write_text(json.dumps({"state": "sync", "pid": os.getpid()}))
        with self.assertRaisesRegex(base_views.SyncError, "уже идёт"):
            base_views.start_sync(self.cfg, run=ok)


if __name__ == "__main__":
    unittest.main()
