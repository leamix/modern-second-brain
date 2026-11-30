"""Локальная история Cursor IDE: SQLite приложения и журналы agent-transcripts."""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import time
from contextlib import closing, nullcontext
from pathlib import Path
from urllib.parse import unquote, urlsplit

from ..timeutil import parse, to_iso
from .base import Batch, BatchConnector, Record, clip, first_line, home_relative, iter_jsonl, render_dialog

QUERY = re.compile(r"<user_query>\s*(.*?)\s*</user_query>", re.S)
CONTEXT = re.compile(
    r"<(timestamp|system_notification|manually_attached_skills|user_info|cursor_rules)\b[^>]*>.*?</\1>",
    re.S,
)
BATCH_SIZE = 50


def json_object(raw) -> dict:
    try:
        value = json.loads(raw)
    except (TypeError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def subagent(doc: dict) -> bool:
    return any(doc.get(key) for key in ("subagentInfo", "isBestOfNSubcomposer", "isSubagent"))


def timestamp(value):
    if isinstance(value, (int, float)) and value > 100_000_000_000:
        value /= 1000
    try:
        date = parse(value)
        return date.timestamp() if date else None
    except (ValueError, OverflowError, OSError):
        return None


def local_path(uri):
    if isinstance(uri, dict):
        if uri.get("scheme") != "file":
            return None
        path = uri.get("fsPath") or uri.get("path")
        return path if isinstance(path, str) and path.startswith("/") else None
    if isinstance(uri, str):
        try:
            parts = urlsplit(uri)
        except ValueError:
            return None
        if parts.scheme == "file" and parts.netloc in ("", "localhost") and parts.path.startswith("/"):
            return unquote(parts.path)
    return None


def composer_project(doc: dict, workspaces: dict, workspace_id=None):
    workspace = doc.get("workspaceIdentifier")
    if not isinstance(workspace, dict):
        return workspaces.get(workspace_id)
    folder = local_path(workspace.get("uri"))
    config_path = local_path(workspace.get("configPath"))
    if folder or config_path:
        return folder or str(Path(config_path).parent)
    return workspaces.get(workspace_id or workspace.get("id"))


def workspace_paths(root: Path) -> dict:
    paths = {}
    for path in root.glob("*/workspace.json"):
        try:
            doc = json_object(path.read_bytes())
        except FileNotFoundError:
            continue
        folder = local_path(doc.get("folder"))
        workspace = local_path(doc.get("workspace"))
        if folder or workspace:
            paths[path.parent.name] = folder or str(Path(workspace).parent)
    return paths


def transcript_paths(roots) -> dict:
    paths = {}
    for root in roots:
        for directory in sorted(Path(root).expanduser().glob("*/agent-transcripts")):
            for entry in sorted(directory.iterdir()):
                if entry.suffix == ".jsonl" and entry.is_file():
                    paths.setdefault(entry.stem, entry)
                elif entry.is_dir():
                    # Cursor кладёт журналы подагентов рядом с основным файлом.
                    main = entry / (entry.name + ".jsonl")
                    if main.is_file():
                        paths.setdefault(entry.name, main)
    return paths


def user_text(text: str) -> str:
    queries = QUERY.findall(text)
    return ("\n\n".join(queries) if queries else CONTEXT.sub("", text)).strip()


def transcript_turns(path: Path) -> list:
    turns = []
    for entry in iter_jsonl(path):
        role = entry.get("role")
        if role not in ("user", "assistant"):
            continue
        content = (entry.get("message") or {}).get("content")
        if isinstance(content, list):
            content = "\n".join(block["text"] for block in content if isinstance(block, dict)
                                and block.get("type") == "text" and isinstance(block.get("text"), str))
        if not isinstance(content, str):
            continue
        text = user_text(content) if role == "user" else content.strip()
        if text:
            turns.append(("Пользователь" if role == "user" else "Cursor", clip(text)))
    return turns


def kv_object(conn, key: str) -> dict:
    row = conn.execute("SELECT value FROM cursorDiskKV WHERE key = ?", (key,)).fetchone()
    return json_object(row[0]) if row else {}


def database_turns(conn, session_id: str, doc: dict) -> tuple:
    turns = []
    missing = False
    headers = doc.get("fullConversationHeadersOnly") or []
    messages = doc.get("conversation") or []
    prefix = f"bubbleId:{session_id}:"
    for item in headers or messages:
        if not isinstance(item, dict):
            continue
        bubble_id = item.get("bubbleId")
        bubble = kv_object(conn, prefix + bubble_id) if headers and isinstance(bubble_id, str) else item
        if not bubble:
            missing = True
            continue
        role = bubble.get("type", item.get("type"))
        text = bubble.get("text")
        if role not in (1, 2) or not isinstance(text, str):
            continue
        text = user_text(text) if role == 1 else text.strip()
        if text:
            turns.append(("Пользователь" if role == 1 else "Cursor", clip(text)))
    return turns, missing


def database_sessions(conn, workspaces: dict, projects: set, known: set):
    if conn is None:
        return
    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    if "cursorDiskKV" not in tables:
        return
    if "composerHeaders" in tables:
        for cid, workspace_id, recency, raw, is_subagent in conn.execute(
            """SELECT composerId, workspaceId, COALESCE(lastUpdatedAt, recency, createdAt), value, isSubagent
               FROM composerHeaders"""
        ):
            known.add(cid)
            header = json_object(raw)
            if is_subagent or subagent(header):
                continue
            project = composer_project(header, workspaces, workspace_id)
            if project:
                projects.add(project)
            yield cid, header, project, timestamp(recency), raw, None
    # До появления composerHeaders и после некоторых миграций встречаются записи только в KV.
    for (key,) in conn.execute("SELECT key FROM cursorDiskKV WHERE key >= 'composerData:' AND key < 'composerData;'"):
        cid = key[len("composerData:"):]
        if cid in known:
            continue
        known.add(cid)
        raw, = conn.execute("SELECT value FROM cursorDiskKV WHERE key = ?", (key,)).fetchone()
        doc = json_object(raw)
        if subagent(doc):
            continue
        project = composer_project(doc, workspaces)
        if project:
            projects.add(project)
        yield cid, doc, project, timestamp(doc.get("lastUpdatedAt") or doc.get("createdAt")), raw, doc


def file_state(path):
    try:
        return path.stat() if path else None
    except FileNotFoundError:
        return None


class CursorConnector(BatchConnector):
    name = "cursor"
    source = "cursor"
    title = "Cursor"
    about = "разговоры в Cursor"
    empty_hint = "Создай разговор в Cursor; для другого профиля укажи sources.cursor.user_dir в config.json."

    def fetch(self, cursor):
        revisions = json.loads(cursor) if cursor else {}
        user_dir = Path(self.settings["user_dir"]).expanduser().absolute()
        db_path = user_dir / "globalStorage" / "state.vscdb"
        db_stat = file_state(db_path)
        cutoff = time.time() - float(self.settings.get("idle_minutes", 30)) * 60
        context = closing(sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True)) if db_stat else nullcontext()
        with context as conn:
            if conn is not None:
                # Один снимок SQLite для заголовков и реплик, включая данные в WAL.
                conn.execute("BEGIN")
            changes = self.changes(conn, db_path, db_stat, user_dir, revisions, cutoff)
            records, processed, waiting = [], 0, 0
            for cid, revision, record in changes:
                if revision is None:
                    waiting += 1
                    continue
                revisions[cid] = revision
                processed += 1
                if record:
                    records.append(record)
                if processed == BATCH_SIZE:
                    yield Batch(records, json.dumps(revisions, separators=(",", ":")), waiting)
                    records, processed, waiting = [], 0, 0
            if processed or waiting:
                yield Batch(records, json.dumps(revisions, separators=(",", ":")), waiting)

    def changes(self, conn, db_path, db_stat, user_dir, revisions, cutoff):
        transcripts = transcript_paths(self.settings.get("transcript_roots", []))
        workspaces = workspace_paths(user_dir / "workspaceStorage")
        projects, known = set(workspaces.values()), set()
        for cid, header, project, updated, raw, doc in database_sessions(conn, workspaces, projects, known):
            path = transcripts.get(cid)
            stat = file_state(path)
            digest = hashlib.sha256(raw.encode() if isinstance(raw, str) else raw or b"").hexdigest()[:24]
            revision = ["db", str(db_path), updated, digest, stat.st_mtime_ns if stat else None,
                        stat.st_size if stat else None, project]
            if revisions.get(cid) == revision:
                continue
            updated = updated or (stat.st_mtime if stat else db_stat.st_mtime)
            if updated > cutoff or (stat and stat.st_mtime > cutoff):
                yield cid, None, None
                continue
            if doc is None:
                doc = kv_object(conn, "composerData:" + cid)
            if subagent(doc):
                yield cid, revision, None
                continue
            turns, missing = database_turns(conn, cid, doc)
            user_count = sum(who == "Пользователь" for who, _ in turns)
            if stat and (missing or not user_count):
                fallback = transcript_turns(path)
                if sum(who == "Пользователь" for who, _ in fallback) >= user_count:
                    turns = fallback
            started = timestamp(doc.get("createdAt") or header.get("createdAt"))
            title = header.get("name") or doc.get("name")
            yield cid, revision, self.record(cid, turns, title, path if stat else db_path,
                                             project or composer_project(doc, workspaces), started, updated)

        slugs = {}
        for project in projects:
            slug = re.sub(r"[^a-zA-Z0-9-]", "-", project).strip("-")
            slugs[slug] = None if slug in slugs else project
        for cid, path in transcripts.items():
            if cid in known:
                continue
            stat = file_state(path)
            if stat is None:
                continue
            directory = path.parent if path.parent.name == "agent-transcripts" else path.parent.parent
            project = slugs.get(directory.parent.name)
            revision = ["transcript", str(path), stat.st_mtime_ns, stat.st_size, project]
            if revisions.get(cid) == revision:
                continue
            if stat.st_mtime > cutoff:
                yield cid, None, None
                continue
            yield cid, revision, self.record(cid, transcript_turns(path), None, path, project, None, stat.st_mtime)

    def record(self, cid, turns, title, path, project, started, updated):
        first_user = next((text for who, text in turns if who == "Пользователь"), None)
        if first_user is None:
            return None
        title = title.strip() if isinstance(title, str) else ""
        return Record(self.source, cid, title or first_line(first_user), render_dialog(turns), to_iso(updated),
                      started_at=to_iso(started), location=home_relative(str(path)), project=home_relative(project))
