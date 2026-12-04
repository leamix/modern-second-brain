"""Тесты раздела «Граф»: /usr/bin/python3 -m unittest tests.test_graph_views (из корня проекта)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_views import card, fresh_db, record, seed  # noqa: E402
import pathlib as _pathlib, sys as _sys  # noqa: E401
_sys.path.insert(0, str(_pathlib.Path(__file__).resolve().parent))  # и для `-m unittest tests.test_X`
import _pin_security  # noqa: F401,E402 — BRAIN_SECURITY не указывает на настоящую связку ключей
from brain import db, facts, graph_views, topics, views  # noqa: E402
from brain.connectors.base import Record  # noqa: E402


class GraphTests(unittest.TestCase):
    """seed: a — «Субтитры для рилса», на неё ссылается факт темы «Клуб»; b — «Шрифты лендинга» без темы.
    Здесь же: a ещё и в теме «Рилсы», c — письмо без темы, d — «Монтаж рилса» без темы, похожая на a и b."""

    def setUp(self):
        self.cfg, self.conn = fresh_db()
        self.ids, self.a, self.b = seed(self.conn)
        db.upsert(self.conn, Record("gmail", "c", "Письмо про аренду", "текст письма", "2026-11-25T10:00:00Z"))
        self.c = self.conn.execute("SELECT id FROM records WHERE external_id = 'c'").fetchone()[0]
        self.d = record(self.conn, "d", "2026-11-24T10:00:00Z", title="Монтаж рилса")
        card(self.conn, self.d, "", "Смонтировали рилс", "рилс, монтаж")
        reels = facts.get_or_create_topic(self.conn, "Рилсы", "area")
        facts.add_fact(self.conn, reels["id"], "decision", "Рилсы по средам", "2026-11-27T10:00:00Z", "model",
                       record_id=self.a)
        self.conn.commit()

    def graph(self):
        return graph_views.graph(self.conn, self.cfg, views.Similar())

    def test_hubs_are_topics_then_sources_without_topic(self):
        g = self.graph()
        self.assertEqual([s["source"] for s in g["sources"]], ["codex", "gmail"])
        self.assertEqual([(h["key"], h["label"], h["kind"], h["records"]) for h in g["hubs"]], [
            ("t:Клуб", "Клуб", "project", 1), ("t:Рилсы", "Рилсы", "area", 1),
            ("s:codex", "Codex без темы", "source", 2), ("s:gmail", "Gmail без темы", "source", 1)])
        club = g["hubs"][0]
        self.assertEqual((club["facts"], club["last"], club["by_source"]), (4, "2026-11-27", [[0, 1]]))
        self.assertEqual(g["hubs"][2]["facts"], 0)

    def test_records_point_to_their_hubs(self):
        g = self.graph()
        rec = {r[0]: r for r in g["records"]}
        self.assertEqual([r[0] for r in g["records"]], [self.a, self.b, self.c, self.d])   # свежие первыми
        self.assertEqual(rec[self.a], [self.a, "Субтитры для рилса", 0, "2026-11-27", [0, 1]])
        self.assertEqual(rec[self.b][4], [2])
        self.assertEqual(rec[self.c][2:], [1, "2026-11-25", [3]])

    def test_folder_linked_to_topic_brings_its_records(self):
        club = facts.get_or_create_topic(self.conn, "Клуб", "project")
        facts.add_alias(self.conn, club["id"], "club-landing")   # папка привязывается к теме по имени
        self.conn.commit()
        g = self.graph()
        self.assertEqual(g["hubs"][0]["records"], 2)
        self.assertEqual({r[0]: r[4] for r in g["records"]}[self.b], [0])

    def test_links_shared_and_similar(self):
        g = self.graph()
        self.assertIn([self.a, self.b, 1.0], g["pairs"])
        self.assertEqual(g["hub_links"], [[0, 1, 1, 0], [0, 2, 0, 2], [1, 2, 0, 2]])

    def test_similar_pairs_come_from_cache(self):
        similar = views.Similar()
        with mock.patch("brain.views.topics.build", wraps=topics.build) as build:
            graph_views.graph(self.conn, self.cfg, similar)
            graph_views.graph(self.conn, self.cfg, similar)
        self.assertEqual(build.call_count, 1)


class HubLinkTests(unittest.TestCase):
    def test_shared_always_similar_needs_two_pairs(self):
        rec_hubs = {1: [0, 1], 2: [2], 3: [3], 4: [3]}
        pairs = [(1, 2, 0.5), (2, 3, 0.5), (2, 4, 0.5)]
        self.assertEqual(graph_views.hub_links(rec_hubs, pairs), [[0, 1, 1, 0], [2, 3, 0, 2]])

    def test_no_self_links(self):
        self.assertEqual(graph_views.hub_links({1: [0], 2: [0]}, [(1, 2, 0.9)]), [])

    def test_weak_similar_link_dropped_when_not_top_at_either_end(self):
        # Центры 0 и 9 похожи на центры 1…7 (по 3 пары) и друг на друга слабее (2 пары):
        # у обоих концов связь 0–9 восьмая по силе — её нет. Связи 0–k и k–9 остаются.
        rec_hubs, pairs, rid = {1: [0], 2: [9]}, [(1, 2, 0.5), (1, 2, 0.5)], 100
        for hub in range(1, 8):
            for _ in range(3):
                rid += 1
                rec_hubs[rid] = [hub]
                pairs += [(1, rid, 0.5), (2, rid, 0.5)]
        kept = {(l[0], l[1]) for l in graph_views.hub_links(rec_hubs, pairs)}
        self.assertNotIn((0, 9), kept)
        self.assertEqual(kept, {(0, k) for k in range(1, 8)} | {(k, 9) for k in range(1, 8)})

if __name__ == "__main__":
    unittest.main()
