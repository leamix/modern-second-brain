"""Страницы для ИИ из актуальных фактов: «Обзор», «Тема», «Задачи и договорённости», «Идеи».

Собираются кодом в момент запроса, без модели, и нигде не хранятся. [№N] — номер факта
(его принимают remember и set_status), «id N» — запись архива для get_record.
"""
from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta, timezone
from typing import List, Optional, Sequence

from . import facts
from .timeutil import age_days

TYPE_TITLES = {"state": "Состояние", "decision": "Решения", "task": "Задачи", "agreement": "Договорённости",
               "priority": "Приоритеты", "idea": "Идеи"}
KIND_WORDS = {"project": "проект", "person": "человек или компания", "area": "область", "self": "я"}
STATUS_WORDS = {"replaced": "заменён", "done": "выполнено", "cancelled": "отменено", "wrong": "ошибка"}
OPEN_TYPES = ("task", "agreement")
STALE_TYPES = ("task", "agreement", "priority")
CHANGES_DAYS = 7


def _now(now: Optional[datetime]) -> datetime:
    return now or datetime.now(timezone.utc)


def _since(days: int, now: Optional[datetime]) -> str:
    return (_now(now) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _facts(conn: sqlite3.Connection, where: str, params=(), order: str = "f.valid_from DESC") -> List[sqlite3.Row]:
    return conn.execute(
        "SELECT f.*, t.name AS topic_name, t.kind AS topic_kind FROM facts f JOIN topics t ON t.id = f.topic_id "
        f"WHERE {where} ORDER BY {order}", params).fetchall()


def _in(ids: Sequence[int]) -> str:
    return ", ".join("?" * len(ids))


def overdue_days(f, now: Optional[datetime]) -> int:
    """На сколько дней просрочена открытая задача или договорённость; 0 — не просрочена или срока нет."""
    if f["status"] != "active" or f["type"] not in OPEN_TYPES or not f["due"]:
        return 0
    try:
        due = date.fromisoformat(f["due"])
    except ValueError:
        return 0
    return max((_now(now).date() - due).days, 0)


def origin(conn: sqlite3.Connection, f) -> str:
    if f["author"] == "human":
        return "ты" + (f" через {f['client']}" if f["client"] else "")
    ids = [r[0] for r in conn.execute(
        "SELECT record_id FROM fact_sources WHERE fact_id = ? ORDER BY record_id DESC LIMIT 3", (f["id"],))]
    return ", ".join(f"id {i}" for i in ids) or "источник неизвестен"


def fact_line(conn: sqlite3.Connection, f, now: Optional[datetime] = None, with_topic: bool = False) -> str:
    line = f"[№{f['id']}] " + (f"{f['topic_name']}: " if with_topic else "")
    line += f"{f['text']} — {f['valid_from'][:10]}, {origin(conn, f)}"
    if f["due"]:
        line += f", срок {f['due']}"
        late = overdue_days(f, now)
        if late:
            line += f" — просрочено на {late} дн."
    if f["type"] in OPEN_TYPES and f["status"] == "active":
        line += f", висит {int(age_days(f['valid_from'], _now(now)))} дн."
    if f["conflict_note"]:
        line += f"\n  ⚠ {f['conflict_note']}"
    return line


def is_stale(f, now: Optional[datetime], stale_days: int) -> bool:
    """Давно без упоминаний. Просроченное сюда не попадает: оно всегда на виду."""
    return (f["type"] in STALE_TYPES and not overdue_days(f, now)
            and age_days(f["last_mentioned_at"], _now(now)) > stale_days)


def open_sorted(rows) -> list:
    """Сначала со сроком (ближайший первым), потом без срока — самые старые первыми."""
    return sorted(rows, key=lambda f: (f["due"] is None, f["due"] or "", f["valid_from"]))


def section(title: str, lines: List[str], limit: Optional[int] = None, more: str = "") -> List[str]:
    if not lines:
        return []
    shown = lines if limit is None else lines[:limit]
    out = ["", f"## {title}"] + shown
    if len(lines) > len(shown):
        out.append(f"…ещё {len(lines) - len(shown)} — {more}")
    return out


def not_found(conn: sqlite3.Connection, name: str) -> str:
    similar = facts.similar_topics(conn, name)
    if similar:
        return f"Тема «{name}» не найдена. Похожие: " + ", ".join(t["name"] for t in similar) + "."
    names = [t["name"] for t in facts.list_topics(conn)][:30]
    return f"Тема «{name}» не найдена." + (" Есть темы: " + ", ".join(names) + "." if names else " Тем пока нет.")


def project_lines(conn: sqlite3.Connection) -> List[str]:
    """Верхние проекты с частями. Главный факт — состояние или решение самого проекта, о котором
    больше всего записей, а не просто самое свежее."""
    out = []
    for t in conn.execute("SELECT * FROM topics WHERE parent_id IS NULL OR parent_id NOT IN (SELECT id FROM topics)"):
        tree = facts.subtree_ids(conn, t["id"])
        kinds = {r[0] for r in conn.execute(f"SELECT kind FROM topics WHERE id IN ({_in(tree)})", tree)}
        latest = conn.execute(f"SELECT MAX(valid_from) FROM facts WHERE status = 'active' AND topic_id IN ({_in(tree)})",
                              tree).fetchone()[0]
        if "project" not in kinds or latest is None:
            continue
        head = conn.execute(
            f"""SELECT f.*, (SELECT COUNT(*) FROM fact_sources s WHERE s.fact_id = f.id) AS sources FROM facts f
                WHERE f.topic_id IN ({_in(tree)}) AND f.status = 'active' AND f.type IN ('state', 'decision')
                ORDER BY f.topic_id != ?, sources DESC, f.valid_from DESC LIMIT 1""", (*tree, t["id"])).fetchone()
        parts = [r[0] for r in conn.execute(f"SELECT name FROM topics WHERE parent_id = ? ORDER BY name", (t["id"],))]
        name = f"**{t['name']}**" + (f" (части: {', '.join(parts)})" if parts else "")
        text = f"[№{head['id']}] {head['text']}" if head else "только задачи и идеи — см. topic"
        out.append((latest, f"{name} — {text} ({latest[:10]})"))
    out.sort(key=lambda item: item[0], reverse=True)
    return [line for _, line in out]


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


def overview(conn: sqlite3.Connection, cfg: dict, now: Optional[datetime] = None) -> str:
    knowledge = cfg["knowledge"]
    limits, stale_days = knowledge["overview_limits"], int(knowledge["stale_days"])
    active = _facts(conn, "f.status = 'active'")
    if not active:
        return ("# Обзор\n\nСвод пока пуст: фактов нет. Они появятся после пересказа свежих записей "
                "или когда пользователь попросит что-то запомнить. Пока ищи в архиве: search, recent, project.")
    fresh = [f for f in active if not is_stale(f, now, stale_days)]  # просроченное is_stale не прячет
    me = [f for f in active if f["topic_kind"] == "self"]
    lines = ["# Обзор", "", "Что верно сейчас по делам пользователя. [№N] — номер факта, id N — запись архива "
             "для get_record. Подробнее по теме — topic, всё открытое — open_items, идеи — ideas."]
    lines += section("Кто я", [fact_line(conn, f, now) for f in me], limits["self"],
                     f"topic «{me[0]['topic_name']}»" if me else "")
    lines += section("Приоритеты сейчас", [fact_line(conn, f, now, True) for f in fresh if f["type"] == "priority"],
                     limits["priorities"], "topic по теме")
    lines += section("Проекты", project_lines(conn), limits["projects"], "topic по имени проекта")
    lines += section("Открытые задачи и договорённости",
                     [fact_line(conn, f, now, True) for f in open_sorted(f for f in fresh if f["type"] in OPEN_TYPES)],
                     limits["open"], "open_items")
    lines += section(f"Что поменялось за {CHANGES_DAYS} дней", changes(conn, now), limits["changes"], "topic по теме")
    lines += section("Расхождения — реши сам", [fact_line(conn, f, now, True) for f in active if f["conflict_note"]])
    return "\n".join(lines)


def topic_page(conn: sqlite3.Connection, cfg: dict, name: str, now: Optional[datetime] = None) -> str:
    topic = facts.find_topic(conn, name)
    if topic is None:
        return not_found(conn, name)
    stale_days = int(cfg["knowledge"]["stale_days"])
    tree = facts.subtree_ids(conn, topic["id"])  # страница проекта показывает и его части
    aliases = [r[0] for r in conn.execute("SELECT alias FROM topic_aliases WHERE topic_id = ? ORDER BY alias",
                                          (topic["id"],))]
    lines = [f"# {topic['name']}", f"Вид: {KIND_WORDS.get(topic['kind'], topic['kind'])}; синонимы: {', '.join(aliases)}"]
    parent = facts.get_topic(conn, topic["parent_id"]) if topic["parent_id"] else None
    if parent is not None:
        lines.append(f"Входит в: {parent['name']}")
    parts = [r[0] for r in conn.execute("SELECT name FROM topics WHERE parent_id = ? ORDER BY name", (topic["id"],))]
    if parts:
        lines.append(f"Части: {', '.join(parts)} — их факты ниже с пометкой части")
    active = _facts(conn, f"f.topic_id IN ({_in(tree)}) AND f.status = 'active'", tree)

    def line(f):
        return fact_line(conn, f, now, with_topic=f["topic_id"] != topic["id"])

    for type_ in facts.TYPES:
        rows = [f for f in active if f["type"] == type_]
        if type_ in OPEN_TYPES:
            rows = open_sorted(rows)
        lines += section(TYPE_TITLES[type_], [
            line(f) + (" — давно без движения" if is_stale(f, now, stale_days) else "") for f in rows])
    history = _facts(conn, f"f.topic_id IN ({_in(tree)}) AND f.status NOT IN ('active', 'dropped')", tree,
                     "COALESCE(f.closed_at, f.updated_at) DESC")
    lines += section("История", [
        f"[№{f['id']}] " + (f"{f['topic_name']}: " if f["topic_id"] != topic["id"] else "")
        + f"{f['text']} — {f['valid_from'][:10]}, {STATUS_WORDS.get(f['status'], f['status'])}"
        + (f" → №{f['replaced_by']}" if f["replaced_by"] else "") for f in history], 20, "старше не показано")
    records = conn.execute(
        f"""SELECT DISTINCT r.id, COALESCE(r.ai_title, r.title) AS title, r.updated_at
           FROM fact_sources s JOIN facts f ON f.id = s.fact_id JOIN records r ON r.id = s.record_id
           WHERE f.topic_id IN ({_in(tree)}) ORDER BY r.updated_at DESC LIMIT 5""", tree).fetchall()
    lines += section("Последние записи архива", [f"[id {r['id']}] {r['title']} — {r['updated_at'][:10]}" for r in records])
    if not active and not history:
        lines.append("\nФактов по теме нет.")
    return "\n".join(lines)


def open_items_page(conn: sqlite3.Connection, cfg: dict, topic: Optional[str] = None,
                    now: Optional[datetime] = None) -> str:
    where, params, title = "f.status = 'active' AND f.type IN ('task', 'agreement')", [], "Задачи и договорённости"
    if topic:
        t = facts.find_topic(conn, topic)
        if t is None:
            return not_found(conn, topic)
        tree = facts.subtree_ids(conn, t["id"])
        where += f" AND f.topic_id IN ({_in(tree)})"
        params += tree
        title += f": {t['name']}"
    stale_days = int(cfg["knowledge"]["stale_days"])
    rows = open_sorted(_facts(conn, where, params))
    lines = [f"# {title}"]
    lines += section("Просрочено", [fact_line(conn, f, now, True) for f in rows if overdue_days(f, now)])
    lines += section("Открытые", [fact_line(conn, f, now, True) for f in rows
                                  if not overdue_days(f, now) and not is_stale(f, now, stale_days)])
    lines += section("Давно без движения", [fact_line(conn, f, now, True) for f in rows if is_stale(f, now, stale_days)])
    if len(lines) == 1:
        lines.append("\nОткрытых задач и договорённостей нет.")
    return "\n".join(lines)


def ideas_page(conn: sqlite3.Connection, cfg: dict, topic: Optional[str] = None,
               now: Optional[datetime] = None) -> str:
    where, params = "f.status = 'active' AND f.type = 'idea'", []
    if topic:
        t = facts.find_topic(conn, topic)
        if t is None:
            return not_found(conn, topic)
        tree = facts.subtree_ids(conn, t["id"])
        where += f" AND f.topic_id IN ({_in(tree)})"
        params += tree
    lines, current_topic = ["# Идеи"], None
    for f in _facts(conn, where, params, "t.name, f.valid_from DESC"):
        if f["topic_name"] != current_topic:
            current_topic = f["topic_name"]
            lines += ["", f"## {current_topic}"]
        lines.append(fact_line(conn, f, now))
    if len(lines) == 1:
        lines.append("\nИдей пока нет.")
    return "\n".join(lines)
