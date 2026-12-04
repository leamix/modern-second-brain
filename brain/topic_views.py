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
    from_facts, rids = _records_of(conn, ids, index, links)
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
