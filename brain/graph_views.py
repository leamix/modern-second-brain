"""Раздел «Граф» панели-приложения: темы фактов и записи вокруг них — структурой для JSON.

Центр графа — верхняя тема, к которой запись относят факты и привязанные папки (как на странице темы).
Записи без темы собраны в серые центры по источнику. Связи записей по ключевым словам — из views.Similar.
Спека: docs/superpowers/specs/2026-12-02-dashboard-graph-design.md.
"""
from __future__ import annotations

import sqlite3
from collections import Counter, defaultdict
from typing import Dict, Iterable, List, Sequence, Tuple

from . import connectors, topic_views
from .views import Similar

HUB_LINKS = 6     # у центра остаются связи «похожие записи» только с самыми сильными соседями
MIN_SIMILAR = 2   # связь только по похожим записям рисуем, если таких пар не меньше


def hub_links(rec_hubs: Dict[int, Sequence[int]], pairs: Iterable[Tuple[int, int, float]]) -> List[List[int]]:
    """[[центр, центр, общие записи, похожие записи]]: общие — запись в обоих центрах, похожие — пары
    записей из разных центров. Общие остаются всегда; связь только по похожим — если она среди HUB_LINKS
    сильнейших у одного из концов и пар не меньше MIN_SIMILAR. Сила — общие × 5 + похожие."""
    shared: Counter = Counter()
    similar: Counter = Counter()
    for hs in rec_hubs.values():
        for i, a in enumerate(hs):
            for b in hs[i + 1:]:
                shared[(min(a, b), max(a, b))] += 1
    for a, b, _w in pairs:
        for ha in rec_hubs.get(a, ()):
            for hb in rec_hubs.get(b, ()):
                if ha != hb:
                    similar[(min(ha, hb), max(ha, hb))] += 1
    strength = {p: shared[p] * 5 + similar[p] for p in set(shared) | set(similar)}
    per: Dict[int, List[Tuple[int, Tuple[int, int]]]] = defaultdict(list)
    for p, s in strength.items():
        per[p[0]].append((-s, p))
        per[p[1]].append((-s, p))
    top = {p for lst in per.values() for _, p in sorted(lst)[:HUB_LINKS]}
    return [[a, b, shared[(a, b)], similar[(a, b)]] for a, b in sorted(strength)
            if shared[(a, b)] or ((a, b) in top and similar[(a, b)] >= MIN_SIMILAR)]


def graph(conn: sqlite3.Connection, cfg: dict, similar: Similar) -> dict:
    """Центры, связи между ними, записи и пары похожих записей. Записи и центры — компактными массивами:
    на базе в 4 тысячи записей ответ около 600 КБ."""
    pairs = similar.refresh(conn, cfg).pairs
    rows = conn.execute("""SELECT id, source, COALESCE(ai_title, title) AS title, substr(updated_at, 1, 10) AS day
                           FROM records ORDER BY updated_at DESC, id DESC""").fetchall()
    tree, total, _children = topic_views._tree(conn)
    kinds = {t["name"]: t["kind"] for t in tree}
    active = {t["name"]: total[t["id"]] for t in tree}
    of = topic_views.record_topics(conn)

    registry = connectors.registry()
    order = [m["source"] for m in registry]
    titles = {m["source"]: m["title"] for m in registry}
    present = {r["source"] for r in rows}
    sources = sorted(present, key=lambda s: (order.index(s) if s in order else len(order), s))
    src = {s: i for i, s in enumerate(sources)}

    keys_of = {r["id"]: ["t:" + name for name in of.get(r["id"], [])] or ["s:" + r["source"]] for r in rows}
    stat: Dict[str, dict] = {}
    for r in rows:
        for key in keys_of[r["id"]]:
            h = stat.setdefault(key, {"records": 0, "by_source": Counter(), "last": ""})
            h["records"] += 1
            h["by_source"][src[r["source"]]] += 1
            h["last"] = max(h["last"], r["day"] or "")
    # Темы — первыми и крупными вперёд, серые центры — за ними.
    keys = sorted(stat, key=lambda k: (k.startswith("s:"), -stat[k]["records"], k))
    index = {k: i for i, k in enumerate(keys)}
    hubs = []
    for key in keys:
        name, topic, h = key[2:], key.startswith("t:"), stat[key]
        hubs.append({"key": key, "label": name if topic else f"{titles.get(name, name)} без темы",
                     "kind": kinds.get(name, "project") if topic else "source",
                     "records": h["records"], "facts": active.get(name, 0) if topic else 0, "last": h["last"],
                     "by_source": [[i, n] for i, n in h["by_source"].most_common()]})
    rec_hubs = {rid: [index[k] for k in ks] for rid, ks in keys_of.items()}
    return {
        "sources": [{"source": s, "title": titles.get(s, s)} for s in sources],
        "hubs": hubs,
        "hub_links": hub_links(rec_hubs, pairs),
        "records": [[r["id"], r["title"] or "Без названия", src[r["source"]], r["day"] or "", rec_hubs[r["id"]]]
                    for r in rows],
        "pairs": [[a, b, round(w, 2)] for a, b, w in pairs if a in rec_hubs and b in rec_hubs],
    }
