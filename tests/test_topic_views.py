"""Тесты раздела «Проекты»: /usr/bin/python3 -m unittest tests.test_topic_views (из корня проекта)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_views import NOW, fresh_db, seed  # noqa: E402
import pathlib as _pathlib, sys as _sys  # noqa: E401
_sys.path.insert(0, str(_pathlib.Path(__file__).resolve().parent))  # и для `-m unittest tests.test_X`
import _pin_security  # noqa: F401,E402 — BRAIN_SECURITY не указывает на настоящую связку ключей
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
