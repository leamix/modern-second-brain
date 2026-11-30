import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from brain import config, db, search, sync


START = 1760000000000
LATER = START + 3600000


class CursorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.user = root / "Cursor User"
        self.projects = root / "projects"
        self.project = root / "Мой проект"
        self.cfg = config._merge(config.DEFAULTS, {"sources": {"cursor": {
            "user_dir": str(self.user), "transcript_roots": [str(self.projects)],
        }}})
        self.conn = db.connect(str(root / "brain.db"))
        self.addCleanup(self.conn.close)

    def open_cursor(self, headers=True):
        path = self.user / "globalStorage" / "state.vscdb"
        path.parent.mkdir(parents=True)
        cursor = sqlite3.connect(path)
        self.addCleanup(cursor.close)
        cursor.execute("PRAGMA journal_mode = WAL")
        cursor.execute("CREATE TABLE cursorDiskKV (key TEXT PRIMARY KEY, value BLOB)")
        if headers:
            cursor.execute("""CREATE TABLE composerHeaders (
                composerId TEXT PRIMARY KEY, workspaceId TEXT, createdAt INTEGER, lastUpdatedAt INTEGER,
                isArchived INTEGER, isSubagent INTEGER, recency INTEGER, value TEXT)""")
        return cursor

    def sync(self, now=LATER / 1000, rescan=False):
        with patch("brain.connectors.cursor.time.time", return_value=now):
            return sync.sync(self.cfg, self.conn, only="cursor", rescan=rescan, log=lambda _: None)["cursor"]

    def kv(self, cursor, key, value):
        cursor.execute("INSERT OR REPLACE INTO cursorDiskKV VALUES (?, ?)", (key, json.dumps(value)))

    def transcript(self, cid, user, answer):
        path = self.projects / "workspace" / "agent-transcripts" / cid / f"{cid}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        messages = [
            {"role": "user", "message": {"content": [{"type": "text", "text": user}]}},
            {"role": "assistant", "message": {"content": [
                {"type": "tool_use", "input": {"command": "служебная команда"}},
                {"type": "text", "text": answer},
            ]}},
        ]
        path.write_text("".join(json.dumps(m) + "\n" for m in messages), encoding="utf-8")
        os.utime(path, (START / 1000, START / 1000))
        return path

    def test_sync_reads_wal_and_updates_one_record_per_chat(self):
        cursor = self.open_cursor()
        self.transcript("chat", "дубликат вопроса", "дубликат ответа")
        self.transcript("child", "запрос подагента", "ответ подагента")
        workspace = self.user / "workspaceStorage" / "workspace-id" / "workspace.json"
        workspace.parent.mkdir(parents=True)
        workspace.write_text(json.dumps({"folder": self.project.as_uri()}))
        cursor.executemany("INSERT INTO composerHeaders VALUES (?, 'workspace-id', ?, ?, 1, ?, ?, ?)", [
            ("chat", START, START, 0, START, '{"name":"Архивный чат"}'),
            ("child", START, START, 1, START, "{}"),
        ])
        self.kv(cursor, "composerData:chat", {"createdAt": START, "fullConversationHeadersOnly": [
            {"bubbleId": "question", "type": 1},
            {"bubbleId": "tool", "type": 2},
            {"bubbleId": "answer", "type": 2},
        ]})
        self.kv(cursor, "bubbleId:chat:question", {"type": 1, "text": "Проверь сборку"})
        self.kv(cursor, "bubbleId:chat:tool", {"type": 2, "toolFormerData": {"result": "служебный вывод"}})
        self.kv(cursor, "bubbleId:chat:answer", {"type": 2, "text": "Компиляция завершилась"})
        cursor.commit()

        self.assertEqual(self.sync()["new"], 1)
        [row] = self.conn.execute("SELECT * FROM records").fetchall()
        self.assertEqual(row["title"], "Архивный чат")
        self.assertEqual(row["project"], str(self.project))
        self.assertEqual(row["external_id"], "chat")
        self.assertEqual(row["started_at"], "2025-10-09T08:53:20Z")
        self.assertEqual(row["body"], "Пользователь: Проверь сборку\n\nCursor: Компиляция завершилась")
        self.assertEqual(self.sync()["new"], 0)

        self.kv(cursor, "bubbleId:chat:answer", {"type": 2, "text": "Компиляция завершилась с предупреждением"})
        cursor.execute("UPDATE composerHeaders SET lastUpdatedAt = ? WHERE composerId = 'chat'", (LATER,))
        cursor.commit()
        self.assertEqual(self.sync(), {"new": 0, "changed": 0, "waiting": 1, "errors": 0, "excluded": 0})
        self.assertEqual(self.sync(now=LATER / 1000 + 1801)["changed"], 1)
        [hit] = search.search(self.conn, "предупреждение", source="cursor")
        self.assertEqual(hit["id"], row["id"])
        self.assertEqual(self.sync(now=LATER / 1000 + 1801, rescan=True)["new"], 0)

    def test_falls_back_to_transcript_for_lost_messages(self):
        cursor = self.open_cursor()
        cursor.execute("INSERT INTO composerHeaders VALUES ('restored', '', ?, ?, 0, 0, ?, '{}')",
                       (START, START, START))
        self.kv(cursor, "composerData:restored", {"fullConversationHeadersOnly": [
            {"bubbleId": "missing", "type": 1},
        ]})
        cursor.commit()
        path = self.transcript("restored", "<timestamp>контекст</timestamp><user_query>Почини импорт</user_query>",
                               "Импорт восстановлен")
        (path.parent / "child.jsonl").write_bytes(path.read_bytes())
        self.transcript("transcript-only", "Старый вопрос", "Старый ответ")
        self.assertEqual(self.sync()["new"], 2)
        records = dict(self.conn.execute("SELECT external_id, body FROM records"))
        self.assertEqual(records, {
            "restored": "Пользователь: Почини импорт\n\nCursor: Импорт восстановлен",
            "transcript-only": "Пользователь: Старый вопрос\n\nCursor: Старый ответ",
        })

    def test_reads_legacy_inline_dialogs_and_applies_project_exclusions(self):
        cursor = self.open_cursor(headers=False)
        dialog = [{"type": 1, "text": "Старый диалог"}, {"type": 2, "text": "Ответ"}]
        self.kv(cursor, "composerData:legacy", {
            "createdAt": START, "conversation": dialog,
            "workspaceIdentifier": {"uri": {"scheme": "file", "fsPath": str(self.project)}},
        })
        self.kv(cursor, "composerData:excluded", {
            "createdAt": START, "conversation": dialog,
            "workspaceIdentifier": {"uri": (self.project / "private").as_uri()},
        })
        self.kv(cursor, "composerData:draft", {"createdAt": START, "conversation": [dialog[1]]})
        cursor.commit()
        self.cfg["exclude_projects"] = [str(self.project / "private")]
        self.assertEqual(self.sync(), {"new": 1, "changed": 0, "waiting": 0, "errors": 0, "excluded": 1})
        [row] = self.conn.execute("SELECT title, project FROM records").fetchall()
        self.assertEqual(tuple(row), ("Старый диалог", str(self.project)))
