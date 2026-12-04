"""Тесты привязки папок к темам: /usr/bin/python3 -m unittest tests.test_folders (из корня проекта)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_views import fresh_db, record  # noqa: E402
import pathlib as _pathlib, sys as _sys  # noqa: E401
_sys.path.insert(0, str(_pathlib.Path(__file__).resolve().parent))  # и для `-m unittest tests.test_X`
import _pin_security  # noqa: F401,E402 — BRAIN_SECURITY не указывает на настоящую связку ключей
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
