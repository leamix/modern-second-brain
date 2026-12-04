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
