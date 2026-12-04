"""Экран «Настройка»: состояние шагов, сохранение модели и источников, секреты, автозапуск, завершение."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pathlib as _pathlib, sys as _sys  # noqa: E401
_sys.path.insert(0, str(_pathlib.Path(__file__).resolve().parent))  # и для `-m unittest tests.test_X`
import _pin_security  # noqa: F401,E402 — BRAIN_SECURITY не указывает на настоящую связку ключей
from brain import base_views, config, connectors, llm_settings, secret_store, setup_views  # noqa: E402
from brain.connectors.github import GitHubConnector  # noqa: E402
from brain.connectors.gmail import GmailConnector  # noqa: E402
from brain.connectors.telegram import TelegramConnector  # noqa: E402


class SetupViewsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.path = self.tmp / "config.json"
        # HOME — временная папка: поиск разговоров (~/.claude, ~/.codex) смотрит в неё, а не в настоящий дом.
        env = mock.patch.dict(os.environ, {"BRAIN_CONFIG": str(self.path), "HOME": str(self.tmp),
                                           "BRAIN_LLM_API_KEY": "", "BRAIN_DB": str(self.tmp / "brain.db")})
        env.start()
        self.addCleanup(env.stop)
        self.keychain = {}

        def put(service, account, secret, command=None):
            self.keychain[(service, account)] = secret_store.check_secret(secret)

        def get(service, account, command=None):
            if (service, account) not in self.keychain:
                raise RuntimeError("нет пароля в связке ключей")
            return self.keychain[(service, account)]

        self.autostart_on = False
        self.calls = []
        patches = [
            mock.patch.object(secret_store, "put", put),
            mock.patch.object(secret_store, "get", get),
            mock.patch.object(secret_store, "exists", lambda s, a, command=None: (s, a) in self.keychain),
            mock.patch.object(GitHubConnector, "detect", lambda self: None),  # без настоящего gh
            mock.patch.object(setup_views.autostart, "enabled", lambda: self.autostart_on),
            mock.patch.object(setup_views.autostart, "status",
                              lambda: "автозапуск включён" if self.autostart_on else "автозапуск выключен"),
            mock.patch.object(setup_views.autostart, "enable", self.enable),
            mock.patch.object(setup_views.autostart, "disable", self.disable),
        ]
        for patcher in patches:
            patcher.start()
            self.addCleanup(patcher.stop)

    def enable(self, root=config.ROOT):
        self.calls.append(("enable", root))
        self.autostart_on = True
        return "синхронизация каждые 15 минут"

    def disable(self):
        self.calls.append(("disable",))
        self.autostart_on = False
        return "автозапуск выключен"

    def stored(self) -> dict:
        return json.loads(self.path.read_text())

    def source(self, state: dict, name: str) -> dict:
        return next(s for s in state["sources"] if s["source"] == name)

    def test_no_config_means_setup_needed(self):
        (self.tmp / ".claude" / "projects" / "p").mkdir(parents=True)
        (self.tmp / ".claude" / "projects" / "p" / "a.jsonl").write_text("{}\n")
        state = setup_views.state()
        self.assertTrue(state["needed"])
        self.assertFalse(state["done"])
        self.assertEqual(state["model"]["provider"], "SimpleClaw")
        self.assertEqual(state["model"]["model"], "gpt-6-luna")
        self.assertFalse(state["model"]["has_key"])
        self.assertEqual([s["source"] for s in state["sources"]], list(connectors.ALL))
        claude = self.source(state, "claude_code")
        self.assertEqual(claude["detect"], "1 разговор")
        self.assertTrue(claude["enabled"])               # первый раз включено найденное
        self.assertFalse(self.source(state, "codex")["enabled"])   # не найдено — выключено
        gmail = self.source(state, "gmail")
        self.assertEqual([f["key"] for f in gmail["fields"]], ["address", "password"])
        self.assertEqual(gmail["fields"][1], {"key": "password", "label": "Пароль приложения", "kind": "secret",
                                              "help": "не пароль от почты, а отдельный пароль приложения",
                                              "required": False, "saved": False})
        self.assertEqual(gmail["need"], "нужен пароль приложения")
        self.assertEqual(self.source(state, "notion")["need"], "нужен API-токен Notion")  # аббревиатура как есть
        self.assertIn("bin/brain mcp", state["mcp"]["claude_code"])
        self.assertEqual(json.loads(state["mcp"]["claude_desktop"])["mcpServers"]["brain"]["args"], ["mcp"])
        self.assertEqual(state["autostart"], {"on": False, "status": "автозапуск выключен"})
        self.assertEqual(state["knowledge"], {"enabled": False, "owner": ""})
        self.assertFalse(self.path.exists())             # чтение ничего не создаёт

    def test_existing_config_without_setup_key_needs_nothing(self):
        self.path.write_text(json.dumps({"llm": {"model": "m"}}))
        self.assertFalse(setup_views.state()["needed"])

    def test_malformed_config_does_not_raise_in_needed(self):
        for text in ("{не json", "[1, 2]", json.dumps({"setup": "oops"}), json.dumps({"setup": None})):
            self.path.write_text(text)
            self.assertFalse(setup_views.needed(), text)

    def test_first_save_starts_setup_until_finish(self):
        setup_views.save_knowledge({"enabled": True, "owner": "Иван"})
        self.assertEqual(self.stored()["setup"], {"done": False})
        self.assertEqual(self.stored()["knowledge"], {"enabled": True, "owner": "Иван"})
        state = setup_views.state()
        self.assertTrue(state["needed"])
        self.assertEqual(state["knowledge"], {"enabled": True, "owner": "Иван"})

    def test_save_model_keeps_key_secret_and_checks_it(self):
        with mock.patch.object(llm_settings, "models", return_value={"models": ["gpt-6-luna", "other"]}):
            result = setup_views.save_model({"base_url": "https://simple-claw.ru/v1", "model": "gpt-6-luna",
                                             "api_key": "sk-secret"})
        self.assertEqual(result["check"], {"ok": True, "text": "ключ работает · модель gpt-6-luna есть у провайдера"})
        self.assertTrue(result["model"]["has_key"])
        self.assertEqual(self.keychain[("brain-llm", "https://simple-claw.ru/v1")], "sk-secret")
        self.assertNotIn("sk-secret", json.dumps(result) + self.path.read_text())
        self.assertEqual(self.stored()["setup"], {"done": False})

    def test_model_key_refused_by_keychain_stays_in_config_with_manual_command(self):
        with mock.patch.object(secret_store, "put", side_effect=RuntimeError("связка ключей не приняла запись (1)")), \
                mock.patch.object(llm_settings, "models", return_value={"models": ["gpt-6-luna"]}):
            result = setup_views.save_model({"base_url": "https://simple-claw.ru/v1", "model": "gpt-6-luna",
                                             "api_key": "sk-secret"})
        check = result["check"]
        self.assertIn(". Связка ключей не приняла ключ (связка ключей не приняла запись (1))", check["text"])
        self.assertIn("config.json", check["text"])
        self.assertIn("сохрани ключ в панели ещё раз", check["text"])
        self.assertNotIn("..", check["text"])
        self.assertEqual(check["command"], "security add-generic-password -U -s brain-llm -a https://simple-claw.ru/v1 -w")
        self.assertTrue(result["model"]["has_key"])  # ключ работает: лежит в config.json
        self.assertNotIn("sk-secret", json.dumps(result))

    def test_model_check_reports_missing_model_and_provider_error(self):
        with mock.patch.object(llm_settings, "models", return_value={"models": ["other"]}):
            result = setup_views.save_model({"base_url": "https://simple-claw.ru/v1", "model": "gpt-6-luna",
                                             "api_key": "sk-secret"})
        self.assertEqual(result["check"], {"ok": True, "text": "ключ работает, но модели gpt-6-luna нет в списке провайдера"})
        error = RuntimeError("Провайдер вернул HTTP 401. Проверь API-ключ.")
        with mock.patch.object(llm_settings, "models", side_effect=error):
            result = setup_views.save_model({"base_url": "https://simple-claw.ru/v1", "model": "gpt-6-luna"})
        self.assertEqual(result["check"], {"ok": False, "text": "Провайдер вернул HTTP 401. Проверь API-ключ."})

    def test_save_mail_puts_password_in_keychain_and_checks(self):
        with mock.patch.object(GmailConnector, "check", lambda self: "вход по IMAP выполнен"):
            result = setup_views.save_source("gmail", {"enabled": True, "fields": {"address": " me@example.com "},
                                                       "secrets": {"password": "abcd efgh"}})
        self.assertEqual(result["check"], {"ok": True, "text": "вход по IMAP выполнен"})
        self.assertEqual(self.keychain[("brain-mail", "me@example.com")], "abcd efgh")
        self.assertEqual(self.stored()["sources"]["gmail"], {"address": "me@example.com", "enabled": True})
        self.assertTrue(result["source"]["enabled"])
        self.assertTrue(result["source"]["fields"][1]["saved"])
        self.assertNotIn("abcd efgh", json.dumps(result) + self.path.read_text())

    def test_failed_check_keeps_source_off_until_forced(self):
        payload = {"enabled": True, "fields": {"channels": "@one, two\nthree"}}
        with mock.patch.object(TelegramConnector, "check", side_effect=RuntimeError("у @one не видно постов")):
            result = setup_views.save_source("telegram", payload)
        self.assertEqual(result["check"], {"ok": False, "text": "у @one не видно постов"})
        self.assertFalse(result["source"]["enabled"])
        self.assertEqual(self.stored()["sources"]["telegram"], {"channels": ["@one", "two", "three"], "enabled": False})
        result = setup_views.save_source("telegram", dict(payload, force=True))
        self.assertIsNone(result["check"])
        self.assertTrue(self.stored()["sources"]["telegram"]["enabled"])

    def test_keychain_refusal_returns_manual_command(self):
        with mock.patch.object(secret_store, "put", side_effect=RuntimeError("связка ключей не приняла запись (1)")):
            result = setup_views.save_source("gmail", {"enabled": True, "fields": {"address": "me@example.com"},
                                                       "secrets": {"password": "abcd"}})
        self.assertFalse(result["check"]["ok"])
        self.assertIn("связка ключей не приняла запись", result["check"]["text"])
        self.assertEqual(result["check"]["command"], "security add-generic-password -U -s brain-mail -a me@example.com -w")
        self.assertFalse(self.stored()["sources"]["gmail"]["enabled"])

    def test_bad_requests(self):
        with self.assertRaisesRegex(ValueError, "Нет источника"):
            setup_views.save_source("nope", {"enabled": True})
        with self.assertRaisesRegex(ValueError, "Свои публичные каналы"):
            setup_views.save_source("telegram", {"enabled": True, "fields": {"channels": " "}})
        with self.assertRaisesRegex(ValueError, "fields"):
            setup_views.save_source("telegram", {"enabled": True, "fields": ["x"]})
        with self.assertRaisesRegex(ValueError, "owner"):
            setup_views.save_knowledge({"enabled": True, "owner": 5})
        self.assertFalse(self.path.exists())

    def test_turning_source_off_needs_no_fields(self):
        result = setup_views.save_source("github", {"enabled": False})
        self.assertIsNone(result["check"])
        self.assertEqual(self.stored()["sources"]["github"], {"enabled": False})

    def test_check_source_only_checks(self):
        with mock.patch.object(TelegramConnector, "check", lambda self: "каналы найдены: Мой"):
            self.assertEqual(setup_views.check_source("telegram"), {"ok": True, "text": "каналы найдены: Мой"})
        self.assertFalse(self.path.exists())

    def test_autostart_toggle(self):
        self.assertEqual(setup_views.set_autostart({"on": True}),
                         {"on": True, "status": "автозапуск включён", "message": "синхронизация каждые 15 минут"})
        self.assertEqual(self.calls, [("enable", config.ROOT)])
        self.assertFalse(setup_views.set_autostart({"on": False})["on"])
        with mock.patch.object(setup_views.autostart, "enable", side_effect=RuntimeError("Bootstrap failed: 5")):
            with self.assertRaisesRegex(RuntimeError, "Bootstrap failed"):
                setup_views.set_autostart({"on": True})

    def test_finish_saves_choice_turns_on_autostart_and_starts_sync(self):
        started = []
        result = setup_views.finish({"sources": {"claude_code": True, "github": False}, "autostart": True},
                                    start_sync=lambda cfg: started.append("kickstart") or "Синхронизация запущена",
                                    spawn=lambda: started.append("spawn"))
        self.assertEqual(result, {"ok": True, "message": "Синхронизация запущена", "autostart": None})
        self.assertEqual(self.stored()["setup"], {"done": True})
        self.assertEqual(self.stored()["sources"], {"claude_code": {"enabled": True}, "github": {"enabled": False}})
        self.assertEqual(self.calls, [("enable", config.ROOT)])
        self.assertEqual(started, ["kickstart"])
        self.assertFalse(setup_views.state()["needed"])

    def test_finish_without_autostart_runs_sync_once(self):
        started = []

        def refuse(cfg):
            raise base_views.SyncError("Фоновая синхронизация выключена")

        result = setup_views.finish({"sources": {"telegram": True}, "autostart": False},
                                    start_sync=refuse, spawn=lambda: started.append("spawn"))
        self.assertEqual(started, ["spawn"])
        self.assertEqual(result["message"], "Синхронизация запущена")
        self.assertEqual(self.calls, [])

    def test_finish_reports_autostart_failure_but_finishes(self):
        with mock.patch.object(setup_views.autostart, "enable", side_effect=RuntimeError("Bootstrap failed: 5")):
            result = setup_views.finish({"sources": {}, "autostart": True},
                                        start_sync=lambda cfg: "Синхронизация запущена", spawn=lambda: None)
        self.assertEqual(result["autostart"], "Bootstrap failed: 5")
        self.assertTrue(self.stored()["setup"]["done"])



class CliModelSetupTests(unittest.TestCase):
    def test_setup_shows_and_preserves_cli_provider(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            path.write_text(json.dumps({"llm": {"provider": "codex_cli", "model": "gpt-test"}}))
            with mock.patch.dict(os.environ, {"BRAIN_CONFIG": str(path)}):
                state = setup_views.model_state()
                self.assertEqual((state["base_url"], state["model"]), ("cli:codex_cli", "gpt-test"))
                result = setup_views.save_model({"base_url": "cli:claude_cli", "model": "sonnet"})
                self.assertEqual(result["model"]["base_url"], "cli:claude_cli")
                self.assertEqual(json.loads(path.read_text())["llm"]["provider"], "claude_cli")

if __name__ == "__main__":
    unittest.main()
