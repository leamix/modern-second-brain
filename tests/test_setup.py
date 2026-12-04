"""Основа настройки: секреты, запись конфига, контракт коннектора, автозапуск, команды CLI."""
from __future__ import annotations

import io
import json
import os
import plistlib
import signal
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pathlib as _pathlib, sys as _sys  # noqa: E401
_sys.path.insert(0, str(_pathlib.Path(__file__).resolve().parent))  # и для `-m unittest tests.test_X`
import _pin_security  # noqa: F401,E402 — BRAIN_SECURITY не указывает на настоящую связку ключей
from brain import autostart, cli, config, connectors, secret_store, server  # noqa: E402
from brain.connectors.base import Connector, Field  # noqa: E402
from brain.connectors.chatgpt_export import ChatGPTExportConnector  # noqa: E402
from brain.connectors.claude_code import ClaudeCodeConnector  # noqa: E402
from test_brain import make_cfg, write_jsonl  # noqa: E402


def fake_command(tmp: Path, body: str) -> Path:
    """Исполняемый sh-скрипт вместо системной программы."""
    path = tmp / "fake"
    path.write_text("#!/bin/sh\n" + body)
    path.chmod(0o755)
    return path


class SecretStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def test_put_sends_secret_through_stdin_not_arguments(self):
        fake = fake_command(self.tmp, f'echo "$@" > "{self.tmp}/args"\ncat > "{self.tmp}/stdin"\n')
        secret_store.put("brain-x", "me@x.ru", 'p"a\\ss', command=[str(fake), "-i"])
        self.assertEqual((self.tmp / "args").read_text().strip(), "-i")
        self.assertEqual((self.tmp / "stdin").read_text(),
                         'add-generic-password -U -s "brain-x" -a "me@x.ru" -w "p\\"a\\\\ss"\n')

    def test_put_rejects_empty_and_non_ascii(self):
        for bad in ("", "   ", "пароль", "a\nb"):
            with self.assertRaises(ValueError):
                secret_store.put("brain-x", "me", bad, command=["/usr/bin/false"])

    def test_put_reports_keychain_refusal(self):
        fake = fake_command(self.tmp, 'cat >/dev/null\necho "User interaction is not allowed." >&2\nexit 1\n')
        with self.assertRaises(RuntimeError) as ctx:
            secret_store.put("brain-x", "me", "token", command=[str(fake)])
        self.assertIn("not allowed", str(ctx.exception))

    def test_refusal_message_never_contains_the_secret(self):
        fake = fake_command(self.tmp, 'cat >/dev/null\necho "rejected: sekret-token-123" >&2\nexit 1\n')
        with self.assertRaises(RuntimeError) as ctx:
            secret_store.put("brain-x", "me", "sekret-token-123", command=[str(fake)])
        self.assertNotIn("sekret-token-123", str(ctx.exception))
        self.assertIn("rejected: ***", str(ctx.exception))

    def test_refusal_message_masks_escaped_secret_form(self):
        secret = 'p\\"x'            # p \ " x
        escaped = 'p\\\\\\"x'      # как в строке команды security -i: p \\ \" x
        fake = fake_command(self.tmp, f"cat >/dev/null\nprintf '%s\\n' 'bad: {escaped} / {secret}' >&2\nexit 1\n")
        with self.assertRaises(RuntimeError) as ctx:
            secret_store.put("brain-x", "me", secret, command=[str(fake)])
        self.assertEqual(str(ctx.exception), "связка ключей не приняла запись (bad: *** / ***)")

    def test_add_command_quotes_and_updates_existing(self):
        self.assertEqual(secret_store.add_command("brain-mail", "me@x.ru"),
                         "security add-generic-password -U -s brain-mail -a me@x.ru -w")
        self.assertEqual(secret_store.add_command("a b", "it's"),
                         "security add-generic-password -U -s 'a b' -a 'it'\"'\"'s' -w")

    def test_get_and_exists(self):
        self.assertEqual(secret_store.get("brain-x", "me", [sys.executable, "-c", "print('t-1')"]), "t-1")
        self.assertTrue(secret_store.exists("brain-x", "me", [sys.executable, "-c", "pass"]))
        self.assertFalse(secret_store.exists("brain-x", "me", [sys.executable, "-c", "raise SystemExit(44)"]))

    def test_missing_secret_explains_how_to_add(self):
        with self.assertRaises(RuntimeError) as ctx:
            secret_store.get("brain-mail", "me@x.ru", [sys.executable, "-c", "raise SystemExit(44)"])
        self.assertIn("security add-generic-password -U -s brain-mail -a me@x.ru -w", str(ctx.exception))


class ConfigWriteTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.path = self.dir / "config.json"
        env = mock.patch.dict(os.environ, {"BRAIN_CONFIG": str(self.path)})
        env.start()
        self.addCleanup(env.stop)

    def test_save_sources_keeps_everything_else(self):
        self.path.write_text(json.dumps({"llm": {"model": "m"},
                                         "sources": {"gmail": {"address": "a@b.c", "every_minutes": 5}}}))
        config.save_sources({"gmail": {"enabled": True}, "telegram": {"channels": ["x"], "enabled": True}})
        stored = json.loads(self.path.read_text())
        self.assertEqual(stored["llm"], {"model": "m"})
        self.assertEqual(stored["sources"]["gmail"], {"address": "a@b.c", "every_minutes": 5, "enabled": True})
        self.assertEqual(stored["sources"]["telegram"], {"channels": ["x"], "enabled": True})
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual([p.name for p in self.dir.iterdir()], ["config.json"])  # временных файлов не осталось

    def test_missing_file_is_created_and_read_raw_is_empty_before(self):
        self.assertEqual(config.read_raw(), {})
        config.save_sources({"kimi": {"enabled": False}})
        self.assertEqual(config.read_raw(), {"sources": {"kimi": {"enabled": False}}})

    def test_read_raw_rejects_non_object(self):
        self.path.write_text("[]")
        with self.assertRaises(ValueError):
            config.read_raw()


class SetupContractTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.cfg = make_cfg(self.tmp)

    def test_file_source_counts_conversations(self):
        conn = ClaudeCodeConnector(self.cfg)
        self.assertIsNone(conn.detect())
        with self.assertRaises(RuntimeError) as ctx:
            conn.check()
        self.assertIn("ничего не найдено", str(ctx.exception))
        for name in ("a", "b"):
            write_jsonl(self.tmp / "claude" / "proj" / f"{name}.jsonl", [{"type": "user"}])
        self.assertEqual(conn.detect(), "2 разговора")
        self.assertEqual(conn.check(), "2 разговора")

    def test_chatgpt_counts_archives_in_inbox(self):
        conn = ChatGPTExportConnector(self.cfg)
        self.assertIsNone(conn.detect())
        (self.tmp / "inbox").mkdir()
        (self.tmp / "inbox" / "export.zip").write_bytes(b"")
        self.assertEqual(conn.detect(), "1 архив")
        self.assertIn("Export data", conn.setup_help)

    def test_secret_ref_defaults_and_account_from_field(self):
        class Fake(Connector):
            name = "fake"
            secret_service = "brain-fake"
        token = Field("token", "Токен", kind="secret")
        mail = Field("password", "Пароль", kind="secret", account_from="address")
        self.cfg["sources"]["fake"] = {"address": "me@x.ru"}
        self.assertEqual(Fake(self.cfg).secret_ref(token), ("brain-fake", "default"))
        self.assertEqual(Fake(self.cfg).secret_ref(mail), ("brain-fake", "me@x.ru"))
        self.cfg["sources"]["fake"].update(keychain_service="other", keychain_account="work")
        self.assertEqual(Fake(self.cfg).secret_ref(token), ("other", "work"))

    def test_plain_connector_needs_no_setup(self):
        self.assertIsNone(Connector(self.cfg).detect())
        self.assertEqual(Connector(self.cfg).check(), "настройка не требуется")


class AutostartTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.calls = self.tmp / "calls"
        fake = fake_command(self.tmp, f'echo "$@" >> "{self.calls}"\n[ "$1" = print ] && exit "${{FAKE_PRINT_RC:-1}}"\nexit 0\n')
        for name, value in (("LAUNCHCTL", str(fake)), ("AGENTS", self.tmp / "agents"), ("LOG", self.tmp / "logs" / "sync.log"),
                            ("RETRY_DELAY", 0)):
            patcher = mock.patch.object(autostart, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def log(self):
        return self.calls.read_text().splitlines() if self.calls.exists() else []

    def test_enable_writes_plist_with_this_installation_paths(self):
        autostart.enable(Path("/opt/brain"))
        data = plistlib.loads((self.tmp / "agents" / "local.brain.sync.plist").read_bytes())
        self.assertEqual(data["Label"], "local.brain.sync")
        self.assertEqual(data["ProgramArguments"], ["/opt/brain/bin/brain", "sync"])
        self.assertEqual(data["StandardOutPath"], str(self.tmp / "logs" / "sync.log"))
        self.assertEqual([d["Minute"] for d in data["StartCalendarInterval"]], [0, 15, 30, 45])
        uid = os.getuid()
        self.assertIn(f"bootstrap gui/{uid} {self.tmp}/agents/local.brain.sync.plist", self.log())

    def test_existing_agent_is_reused_and_other_installation_is_preserved(self):
        agents = self.tmp / "agents"
        agents.mkdir(parents=True)
        own = agents / "example.brain-sync.plist"
        other = agents / "other.brain-sync.plist"
        own.write_bytes(plistlib.dumps({"Label": own.stem, "ProgramArguments": ["/opt/brain/bin/brain", "sync"]}))
        other.write_bytes(plistlib.dumps({"Label": other.stem, "ProgramArguments": ["/other/bin/brain", "sync"]}))
        autostart.enable(Path("/opt/brain"))
        self.assertTrue(other.exists())
        self.assertFalse((agents / "local.brain.sync.plist").exists())
        self.assertIn(f"bootstrap gui/{os.getuid()} {own}", self.log())

    def test_default_label_belonging_to_other_checkout_is_not_replaced(self):
        agents = self.tmp / "agents"
        agents.mkdir(parents=True)
        existing = agents / "local.brain.sync.plist"
        content = plistlib.dumps({"Label": existing.stem, "ProgramArguments": ["/other/bin/brain", "sync"]})
        existing.write_bytes(content)
        with self.assertRaises(RuntimeError):
            autostart.enable(Path("/opt/brain"))
        self.assertEqual(existing.read_bytes(), content)
        self.assertEqual(self.log(), [])

    def test_disable_and_status(self):
        autostart.enable(config.ROOT)
        autostart.disable()
        self.assertFalse((self.tmp / "agents" / "local.brain.sync.plist").exists())
        self.assertEqual(autostart.status(), "автозапуск выключен")
        with mock.patch.dict(os.environ, {"FAKE_PRINT_RC": "0"}):
            self.assertTrue(autostart.enabled())
            self.assertIn("каждые 15 минут", autostart.status())

    def test_failed_restart_restores_existing_agent_file(self):
        agents = self.tmp / "agents"
        agents.mkdir(parents=True)
        path = agents / "example.brain-sync.plist"
        previous = plistlib.dumps({"Label": path.stem, "ProgramArguments": ["/opt/brain/bin/brain", "sync"]})
        path.write_bytes(previous)
        refuse = fake_command(self.tmp, '[ "$1" = bootstrap ] && exit 5\nexit 0\n')
        with mock.patch.object(autostart, "LAUNCHCTL", str(refuse)):
            with self.assertRaises(RuntimeError):
                autostart.enable(Path("/opt/brain"))
        self.assertEqual(path.read_bytes(), previous)

    def test_enable_reports_launchd_refusal(self):
        refuse = fake_command(self.tmp, '[ "$1" = bootstrap ] && { echo "Bootstrap failed: 5" >&2; exit 5; }\nexit 0\n')
        with mock.patch.object(autostart, "LAUNCHCTL", str(refuse)):
            with self.assertRaises(RuntimeError) as ctx:
                autostart.enable(Path("/opt/brain"))
        self.assertIn("brain autostart on", str(ctx.exception))


    def test_enable_retries_bootstrap_after_transient_failure(self):
        counter = self.tmp / "tries"
        flaky = fake_command(self.tmp, f'echo "$@" >> "{self.calls}"\n[ "$1" = bootstrap ] && {{ echo x >> "{counter}"; '
                                       f'[ "$(wc -l < "{counter}")" -lt 3 ] && {{ echo "Bootstrap failed: 5" >&2; exit 5; }}; }}\nexit 0\n')
        with mock.patch.object(autostart, "LAUNCHCTL", str(flaky)):
            autostart.enable(Path("/opt/brain"))
        self.assertEqual(len([l for l in self.log() if l.startswith("bootstrap")]), 3)

    def test_failed_bootstrap_keeps_legacy_agent(self):
        legacy = self.tmp / "agents" / "com.vladilen.brain-sync.plist"
        legacy.parent.mkdir(parents=True)
        legacy.write_text("старый")
        refuse = fake_command(self.tmp, f'echo "$@" >> "{self.calls}"\n[ "$1" = bootstrap ] && {{ echo "Bootstrap failed: 5" >&2; exit 5; }}\nexit 0\n')
        with mock.patch.object(autostart, "LAUNCHCTL", str(refuse)):
            with self.assertRaises(RuntimeError) as ctx:
                autostart.enable(Path("/opt/brain"))
        self.assertTrue(legacy.exists())  # без нового агента старый не трогаем
        self.assertFalse((self.tmp / "agents" / "local.brain.sync.plist").exists())  # и новый не оставляем
        self.assertIn("brain autostart on", str(ctx.exception))
        self.assertEqual(len([l for l in self.log() if l.startswith("bootstrap")]), 3)


class CliCommandTests(unittest.TestCase):
    def test_update_needs_git_checkout(self):
        out = io.StringIO()
        with mock.patch.object(config, "ROOT", Path(tempfile.mkdtemp())), redirect_stdout(out):
            self.assertEqual(cli.main(["update"]), 1)
        self.assertIn("не через git", out.getvalue())

    def run_update(self, enabled=True, enable_error=None, running=None):
        """brain update на подменённых git, launchd и server.json: ни один настоящий процесс не затрагивается."""
        root = Path(tempfile.mkdtemp())
        (root / ".git").mkdir()
        out = io.StringIO()
        done = mock.Mock(returncode=0, stdout="Already up to date.", stderr="")
        with mock.patch.object(config, "ROOT", root), mock.patch("subprocess.run", return_value=done), \
                mock.patch.object(autostart, "enabled", return_value=enabled), \
                mock.patch.object(autostart, "enable", side_effect=enable_error) as enable, \
                mock.patch.object(server, "read_state", return_value=running), \
                mock.patch("os.kill") as kill, redirect_stdout(out):
            code = cli.main(["update"])
        return code, out.getvalue(), enable, kill

    def test_update_stops_server_running_old_code(self):
        code, text, _, kill = self.run_update(running={"pid": 424242, "port": 8787, "token": "t"})
        self.assertEqual(code, 0)
        kill.assert_called_once_with(424242, signal.SIGTERM)
        self.assertIn("brain serve --open", text)

    def test_update_without_running_server_signals_nobody(self):
        code, _, _, kill = self.run_update(running=None)
        self.assertEqual(code, 0)
        kill.assert_not_called()

    def test_update_reports_autostart_failure_without_traceback(self):
        code, text, _, kill = self.run_update(enable_error=RuntimeError("Bootstrap failed: 5"),
                                              running={"pid": 424242, "port": 8787, "token": "t"})
        self.assertEqual(code, 1)
        self.assertIn("Bootstrap failed: 5", text)
        self.assertIn("brain autostart on", text)
        kill.assert_called_once()  # панель всё равно останавливаем: код уже новый

    def test_autostart_status_command(self):
        out = io.StringIO()
        with mock.patch.object(autostart, "enabled", return_value=False), redirect_stdout(out):
            self.assertEqual(cli.main(["autostart", "status"]), 0)
        self.assertIn("выключен", out.getvalue())
