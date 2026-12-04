# Установка одной командой и настройка в панели — план реализации

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** участник клуба ставит второй мозг одной командой, а настройку (модель, источники, подключение к нейронкам, автозапуск, слой знаний) проходит на экране «Настройка» в панели — без терминала после первой команды и без секретов в чате с агентом.

**Architecture:** серверная основа переносится из закрытого PR #3 (`secret_store`, запись конфига по частям, контракт настройки коннектора, `autostart`, `install.sh`, `bin/brain` через ссылку); консольный мастер `brain setup` убирается. Новый модуль `brain/setup_views.py` отдаёт состояние экрана и принимает шаги по адресам `/api/setup*`; ключ модели уходит в связку ключей (`brain-llm`). В приложении `brain/app` — маршрут `#setup` со страницей `SetupPage` из пяти шагов; пока настройка не пройдена, любой адрес ведёт туда. `install.sh` в конце собирает BrainBar и запускает `brain serve --open`.

**Tech Stack:** Python 3.9 (только стандартная библиотека), SQLite, `security` и `launchctl` macOS; React 19, Vite 8, TypeScript 7 (strict), компоненты `glisse` 1.0.2; Playwright для сквозной проверки; `sh` для установщика.

**Спецификация:** `docs/superpowers/specs/2026-12-03-setup-in-panel-design.md`. Макет: `data/mockups/setup-v1.html`.

## Global Constraints

- Python — `/usr/bin/python3` (3.9), только стандартная библиотека; тесты: `/usr/bin/python3 -m unittest discover -s tests`. Отдельный файл тестов: `/usr/bin/python3 -m unittest discover -s tests -p <файл>` (запуск по имени модуля `tests.x` ломается на импорте `test_brain`).
- Только macOS. `BRAIN_HOME` (по умолчанию `~/brain`) не может быть внутри `~/Documents`, `~/Desktop`, `~/Downloads`.
- Секреты никогда не возвращаются в ответах и не пишутся в лог. В `security` секрет идёт через stdin (`security -i`), не в аргументах процесса.
- Новые адреса — та же защита, что у остальных: кука запуска, POST — только с проверкой `Origin`.
- Настройка нужна, когда `not config_path().exists() or raw.get("setup", {}).get("done") is False`. У существующих установок (`config.json` есть, ключа `setup` нет) настройка не нужна.
- Ключ модели — в связке ключей: сервис `brain-llm`, аккаунт — адрес провайдера. Старый ключ в `config.json` продолжает читаться.
- Провайдер по умолчанию — SimpleClaw `https://simple-claw.ru/v1`, модель `gpt-6-luna` (предложено, см. «Открыто»).
- Слой знаний по умолчанию выключен и включается переключателем «бета».
- Метка автозапуска — `local.brain.sync`; `autostart.enable()` снимает старый агент `com.vladilen.brain-sync`.
- `detect()` всех источников при каждом `GET /api/setup` — параллельно, общий лимит 3 секунды; не успевший получает `detect: null`.
- Все надписи интерфейса по-русски; стиль — стекло Glisse, как остальные разделы.
- `brain/app/dist/` в git: после правок интерфейса — `npm run build` и коммит `dist/`.
- Сквозная проверка не ходит в сеть и в настоящую связку ключей (провайдер модели, `security`, Telegram, `launchctl` и синхронизация подменены).
- Ручная проверка — установка в отдельную папку (`BRAIN_HOME`) с `BRAIN_REPO` на локальный репозиторий; `~/brain`, настоящая база и автозапуск не трогаются.
- Коммиты заканчиваются строкой `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Ветка — `feat/knowledge-core`; в `main` и в удалённый репозиторий не отправлять.

## Отступления от спеки

- **«Настройка · шаг N из 5» и «Настройки» живут в боковом меню, а не в шапке.** После этапа Glisse у панели нет шапки с вкладками: навигация — боковое меню `Shell`. Пока настройка не пройдена, меню прячет поиск и разделы и показывает строку шага (`#sbstep`). Потом в меню группа «Система → Настройки» (`#setup`).
- **Состояние автозапуска** — текст `autostart.status()` («автозапуск включён: каждые 15 минут, журнал: …»), без «последний запуск».
- **`model.providers`** в ответе — объекты `{name, base_url, model, custom, requires_key, has_key}`, а не пары: экрану нужны признаки ключа.
- **Источник без полей** (Claude Code, Codex, Kimi) в «Настройках» сохраняется сразу по переключателю; с полями — по «Проверить».

## Карта файлов

| Файл | Что делает |
|---|---|
| `brain/secret_store.py`, `brain/autostart.py`, `brain/connectors/*.py`, `brain/config.py`, `install.sh`, `bin/brain`, `menubar/*`, `docs/sources.md`, `docs/development.md`, `tests/test_setup.py`, `tests/test_install.py` | приходят из PR #3 (Task 1) |
| `brain/wizard.py`, `brain/ui.py` | удаляются: мастер в терминале заменяется экраном (Task 2) |
| `brain/cli.py` | без команды `setup` |
| `brain/base_views.py` | «Синхронизировать» через `autostart.LABEL`; `sync_running(cfg)` |
| `brain/llm_settings.py`, `brain/summarize.py` | ключ модели в связке ключей `brain-llm` |
| `brain/setup_views.py` (новый) | состояние экрана и шаги: модель, источник, проверка, автозапуск, слой знаний, «Готово» |
| `brain/server.py` | адреса `/api/setup*`, `setup_needed` в `/api/status` |
| `brain/app/src/api.ts`, `src/route.ts` | типы и вызовы `/api/setup*`, маршрут `#setup` |
| `brain/app/src/components/SetupParts.tsx` (новый) | шаг-карточка, метка шага, «Скопировать», результат проверки, сохранённый секрет |
| `brain/app/src/components/ModelStep.tsx` (новый) | шаг 1: SimpleClaw, ключ, «Проверить», другой провайдер |
| `brain/app/src/components/SourcesStep.tsx` (новый) | шаг 2: карточки источников с полями и проверкой |
| `brain/app/src/pages/SetupPage.tsx` (новый) | экран целиком, шаги 3–5, плашка «Готово — забрать данные» |
| `brain/app/src/styles/setup.css` (новый), `src/main.tsx` | стили экрана |
| `brain/app/src/App.tsx`, `src/components/Shell.tsx` | переход на `#setup` на первом запуске, строка шага и «Настройки» в меню |
| `tests/app_fixture.py`, `brain/app/tests/smoke.mjs` | режим первого запуска и сквозной сценарий настройки |
| `install.sh` | последний шаг: BrainBar и `brain serve --open` |
| `README.md`, `SETUP.md` (новый), `docs/development.md`, `docs/sources.md` | README для участника, инструкция агенту, техническое — в `docs/` |

---

### Task 1: Основа из PR #3

Закрытый PR `vladilenm/modern-second-brain#3` (ветка `refs/pull/3/head`) несёт серверную часть установки. Переносятся 12 коммитов кода, без двух коммитов со спекой и планом PR (`6a35c2c`, `8753e26`).

**Files:**
- Create (из PR): `brain/secret_store.py`, `brain/autostart.py`, `brain/wizard.py`, `brain/ui.py`, `install.sh`, `docs/development.md`, `docs/sources.md`, `tests/test_setup.py`, `tests/test_install.py`
- Modify (из PR): `brain/config.py`, `brain/cli.py`, `brain/connectors/*.py`, `brain/llm_settings.py`, `bin/brain`, `menubar/BrainBar.swift`, `menubar/Info.plist`, `menubar/build.sh`, `tests/test_brain.py`, `tests/test_mail.py`, `tests/test_notion.py`
- Delete (из PR): `brain/keychain.py`, `launchd/com.vladilen.brain-sync.plist`

**Interfaces:**
- Produces:
  - `secret_store.get(service, account) -> str`, `exists(service, account) -> bool`, `put(service, account, secret) -> None`, `add_command(service, account) -> str`; ошибки — `RuntimeError` (связка ключей) и `ValueError` (недопустимый секрет).
  - `config.read_raw() -> dict`, `config.write_raw(raw)` (атомарно, права 600), `config.save_sources(changes: Dict[str, dict])`, `config.config_path() -> Path`, `config.ROOT`.
  - `connectors.base.Field(key, label, kind, help, required, account_from)`; у класса коннектора `setup_fields`, `setup_help`, `detect() -> Optional[str]`, `check() -> str` (ошибка — `RuntimeError`); `connectors.ALL: Dict[str, type]`.
  - `autostart.LABEL = "local.brain.sync"`, `LEGACY_LABELS`, `LOG`, `enable(root) -> str`, `disable() -> str`, `enabled() -> bool`, `status() -> str`.
  - Команды `brain autostart on|off|status`, `brain update`, (временно) `brain setup`.

- [ ] **Step 1: Забрать ветку PR**

```bash
git fetch origin refs/pull/3/head:refs/remotes/origin/pr-3
git log --oneline --reverse 8753e26..a454663
```

Expected: 12 коммитов, от `a376d91 refactor: секреты через secret_store …` до `a454663 fix: brain из папки с другой копией проекта берёт свою установку`.

- [ ] **Step 2: Перенести коммиты**

```bash
git cherry-pick -x 8753e26..a454663
```

Перенос останавливается трижды.

**Конфликт 1** — на `75af70b` (мастер), `brain/cli.py`, первая строка файла. Заменить весь блок от `<<<<<<<` до `>>>>>>>` одной строкой:

```python
"""Командная строка: brain sync | search | recent | project | overview | topic | topics | knowledge | fact | show | status | summarize | mcp | serve | autostart | update."""
```

```bash
git add brain/cli.py && GIT_EDITOR=true git cherry-pick --continue
```

**Конфликт 2** — на `fadb36b` (установщик), `bin/brain`. Файл целиком:

````sh
#!/bin/sh
# brain serve | sync | search "запрос" | recent | project | show ID | status | mcp — все команды: brain --help
# Работает и через ссылку (~/.local/bin/brain): идём по ссылкам до настоящего файла. readlink -f в старом macOS нет.
SELF="$0"
while [ -L "$SELF" ]; do
    LINK="$(readlink "$SELF")"
    case "$LINK" in
        /*) SELF="$LINK" ;;
        *) SELF="$(dirname "$SELF")/$LINK" ;;
    esac
done
DIR="$(cd "$(dirname "$SELF")/.." && pwd)"
# Не `python3 -m brain.cli`: он ставит текущую папку первой в sys.path, и запуск из папки с другой копией
# проекта взял бы её код и её config.json. Папка этой установки идёт раньше текущей.
exec /usr/bin/python3 -c 'import sys; sys.path.insert(0, sys.argv.pop(1)); from brain.cli import main; sys.exit(main())' "$DIR" "$@"
````

```bash
git add bin/brain && GIT_EDITOR=true git cherry-pick --continue
```

**Конфликт 3** — на `eead39f` (README), `README.md`. README пока остаётся нынешний (его перепишет Task 6), `docs/development.md` и `docs/sources.md` из коммита остаются:

```bash
git checkout --ours README.md && git add README.md && GIT_EDITOR=true git cherry-pick --continue
```

Expected: `git status` чистый, последний коммит — `fix: brain из папки с другой копией проекта берёт свою установку`.

- [ ] **Step 3: Тесты после переноса**

Run: `/usr/bin/python3 -m unittest discover -s tests`
Expected: `Ran 401 tests`, `FAILED (failures=1)` — только `test_no_personal_paths (test_install.RepoHygieneTests)`: в нынешнем README пути `/Users/vladilen`. Его чинит Task 2.

Коммитов в этой задаче нет: перенос уже создал 12 коммитов с пометкой `(cherry picked from commit …)`.

---

### Task 2: Без консольного мастера

Мастер `brain setup` на `curses` заменяется экраном в панели; кнопка «Синхронизировать» в панели берёт метку агента из `autostart`.

**Files:**
- Delete: `brain/wizard.py`, `brain/ui.py`
- Modify: `brain/cli.py` (без `cmd_setup` и подкоманды `setup`), `brain/connectors/base.py` (комментарий), `brain/base_views.py` (метка `autostart.LABEL`, текст ошибки), `README.md` (MCP и автозапуск без личных путей)
- Test: `tests/test_setup.py`, `tests/test_base_views.py`, `tests/test_install.py`

**Interfaces:**
- Consumes: `autostart.LABEL` (Task 1).
- Produces: `base_views.start_sync(cfg)` запускает `launchctl kickstart gui/<uid>/local.brain.sync`; когда агента нет — `SyncError("Фоновая синхронизация выключена. Включи её в Настройках или запусти в терминале: brain sync")`.

- [ ] **Step 1: Поправить тесты**

`tests/test_base_views.py` — синхронизация через метку автозапуска:

````diff
diff --git a/tests/test_base_views.py b/tests/test_base_views.py
index bac6a9d..1210e17 100644
--- a/tests/test_base_views.py
+++ b/tests/test_base_views.py
@@ -141,8 +141,8 @@ class StartSyncTests(BaseCase):
 
         self.assertEqual(base_views.start_sync(self.cfg, run=ok), "Синхронизация запущена")
         self.assertEqual(calls[0][:2], ["/bin/launchctl", "kickstart"])
-        self.assertTrue(calls[0][2].endswith("/" + base_views.SYNC_AGENT))
-        with self.assertRaisesRegex(base_views.SyncError, "не установлена"):
+        self.assertTrue(calls[0][2].endswith("/local.brain.sync"))  # та же задача, что включает autostart
+        with self.assertRaisesRegex(base_views.SyncError, "Фоновая синхронизация выключена"):
             base_views.start_sync(self.cfg, run=lambda cmd, **kw: subprocess.CompletedProcess(cmd, 113, "", "нет"))
         status_mod.status_path(self.cfg).write_text(json.dumps({"state": "sync", "pid": os.getpid()}))
         with self.assertRaisesRegex(base_views.SyncError, "уже идёт"):
````

`tests/test_install.py` — у команды есть `autostart`, а `setup` больше нет:

````diff
diff --git a/tests/test_install.py b/tests/test_install.py
index 9a09ae7..0c9a5f7 100644
--- a/tests/test_install.py
+++ b/tests/test_install.py
@@ -93,7 +93,7 @@ class LauncherTests(unittest.TestCase):
         result = subprocess.run([str(tmp / "bin" / "brain"), "--help"], capture_output=True, text=True, timeout=30,
                                 cwd=tmp)
         self.assertEqual(result.returncode, 0, result.stderr)
-        self.assertIn("setup", result.stdout)
+        self.assertIn("autostart", result.stdout)
 
     def test_brain_ignores_other_copy_in_current_folder(self):
         """Запуск из папки с другой копией проекта не должен брать её код и её config.json."""
@@ -105,7 +105,7 @@ class LauncherTests(unittest.TestCase):
                                 cwd=tmp)
         self.assertEqual(result.returncode, 0, result.stderr)
         self.assertNotIn("ЧУЖАЯ КОПИЯ", result.stdout)
-        self.assertIn("setup", result.stdout)
+        self.assertIn("autostart", result.stdout)
 
 
 if __name__ == "__main__":
````

`tests/test_setup.py` — без тестов мастера и текстового ввода:

````diff
diff --git a/tests/test_setup.py b/tests/test_setup.py
index b9cc1fa..cebaf3a 100644
--- a/tests/test_setup.py
+++ b/tests/test_setup.py
@@ -1,7 +1,6 @@
-"""Мастер настройки и всё, на чём он стоит: секреты, запись конфига, ввод, автозапуск, команды CLI."""
+"""Основа настройки: секреты, запись конфига, контракт коннектора, автозапуск, команды CLI."""
 from __future__ import annotations
 
-import curses
 import io
 import json
 import os
@@ -16,7 +15,7 @@ from unittest import mock
 ROOT = Path(__file__).resolve().parent.parent
 sys.path.insert(0, str(ROOT))
 
-from brain import autostart, cli, config, connectors, secret_store, ui, wizard  # noqa: E402
+from brain import autostart, cli, config, connectors, secret_store  # noqa: E402
 from brain.connectors.base import Connector, Field  # noqa: E402
 from brain.connectors.chatgpt_export import ChatGPTExportConnector  # noqa: E402
 from brain.connectors.claude_code import ClaudeCodeConnector  # noqa: E402
@@ -135,60 +134,6 @@ class SetupContractTests(unittest.TestCase):
         self.assertEqual(Connector(self.cfg).check(), "настройка не требуется")
 
 
-def text_ui(*lines, secrets=()):
-    answers = iter(secrets)
-    out = io.StringIO()
-    return ui.TextUi(io.StringIO("".join(line + "\n" for line in lines)), out, secret=lambda _: next(answers)), out
-
-
-class TextUiTests(unittest.TestCase):
-    def test_ask_keeps_default_on_enter(self):
-        term, _ = text_ui("", "новое")
-        self.assertEqual(term.ask("Адрес", default="a@b.c"), "a@b.c")
-        self.assertEqual(term.ask("Адрес", default="a@b.c"), "новое")
-
-    def test_confirm_understands_russian_and_english(self):
-        term, out = text_ui("", "н", "y", "может", "да")
-        self.assertTrue(term.confirm("Включить?", True))
-        self.assertFalse(term.confirm("Включить?", True))
-        self.assertTrue(term.confirm("Включить?", False))
-        self.assertTrue(term.confirm("Включить?", False))
-        self.assertIn("Ответь «д» или «н»", out.getvalue())
-
-    def test_choose_returns_index(self):
-        term, _ = text_ui("7", "2", "")
-        self.assertEqual(term.choose("Что?", ["а", "б", "в"]), 1)
-        self.assertEqual(term.choose("Что?", ["а", "б", "в"], default=2), 2)
-
-    def test_checklist_toggles_numbers_until_enter(self):
-        term, out = text_ui("2 3", "3", "")
-        chosen = term.checklist("Источники", [("A", "найдено"), ("B", ""), ("C", "")], {0})
-        self.assertEqual(chosen, [0, 1])
-        self.assertIn("[x]  1. A", out.getvalue())
-
-    def test_secret_goes_through_secret_reader(self):
-        term, out = text_ui(secrets=["  tok-1 "])
-        self.assertEqual(term.ask_secret("Токен"), "tok-1")
-        self.assertNotIn("tok-1", out.getvalue())
-
-    def test_end_of_input_stops(self):
-        term, _ = text_ui()
-        with self.assertRaises(EOFError):
-            term.ask("Адрес")
-
-
-class ChecklistTests(unittest.TestCase):
-    def test_keys_move_toggle_and_finish(self):
-        state = ui.Checklist([("A", ""), ("B", "x")], {0})
-        self.assertFalse(state.press(curses.KEY_DOWN))
-        self.assertFalse(state.press(ord(" ")))
-        self.assertEqual(state.checked, {0, 1})
-        self.assertFalse(state.press(curses.KEY_DOWN))  # по кругу наверх
-        self.assertEqual(state.pos, 0)
-        self.assertTrue(state.press(10))
-        self.assertEqual(state.lines()[0], "> [x] A")
-
-
 class AutostartTests(unittest.TestCase):
     def setUp(self):
         self.tmp = Path(tempfile.mkdtemp())
@@ -249,136 +194,3 @@ class CliCommandTests(unittest.TestCase):
         with mock.patch.object(autostart, "enabled", return_value=False), redirect_stdout(out):
             self.assertEqual(cli.main(["autostart", "status"]), 0)
         self.assertIn("выключен", out.getvalue())
-
-
-class FakeFiles(Connector):
-    name = source = "fake_files"
-    title = "Файлы"
-
-    def detect(self):
-        return "3 разговора"
-
-    def check(self):
-        return "3 разговора"
-
-
-class FakeToken(Connector):
-    name = source = "fake_token"
-    title = "Сервис"
-    setup_help = "Возьми токен на example.com"
-    secret_service = "brain-fake"
-    setup_fields = (Field("channels", "Каналы", kind="list", required=True), Field("token", "Токен", kind="secret"))
-    results: list = []  # что вернёт check по очереди: строка — успех, исключение — ошибка
-
-    def check(self):
-        result = FakeToken.results.pop(0)
-        if isinstance(result, Exception):
-            raise result
-        return result
-
-
-class FakeActions:
-    def __init__(self):
-        self.calls = []
-
-    def enable_autostart(self):
-        self.calls.append("autostart")
-        return "включён"
-
-    def disable_autostart(self):
-        self.calls.append("autostart off")
-        return "выключен"
-
-    def autostart_enabled(self):
-        return False
-
-    def build_menubar(self):
-        self.calls.append("menubar")
-
-    def first_sync(self):
-        self.calls.append("sync")
-
-
-class WizardTests(unittest.TestCase):
-    def setUp(self):
-        self.dir = Path(tempfile.mkdtemp())
-        self.path = self.dir / "config.json"
-        self.secrets = {}
-        for patcher in (
-            mock.patch.dict(os.environ, {"BRAIN_CONFIG": str(self.path), "BRAIN_LLM_API_KEY": "",
-                                         "BRAIN_DB": str(self.dir / "brain.db")}),
-            mock.patch.dict(connectors.ALL, {"fake_files": FakeFiles, "fake_token": FakeToken}, clear=True),
-            mock.patch.object(wizard.secret_store, "exists", lambda s, a: (s, a) in self.secrets),
-            mock.patch.object(wizard.secret_store, "put",
-                              lambda s, a, v: self.secrets.__setitem__((s, a), secret_store.check_secret(v))),
-        ):
-            patcher.start()
-            self.addCleanup(patcher.stop)
-        FakeToken.results = []
-        self.actions = FakeActions()
-
-    def stored(self):
-        return json.loads(self.path.read_text())["sources"]
-
-    def test_first_run_full_pass(self):
-        FakeToken.results = [RuntimeError("нет доступа"), "ок"]
-        term, out = text_ui(
-            "2", "",          # список: включить «Сервис», дальше
-            "a, b",           # каналы
-            "1",              # проверка упала → попробовать снова
-            "",               # каналы — Enter оставляет «a, b»
-            "н",              # токен уже сохранён — не заменять
-            "",               # модель: пропустить (по умолчанию)
-            "", "", "н",      # автозапуск — да, значок — нет, забрать сейчас — нет
-            secrets=["tok-123"])
-        self.assertEqual(wizard.run(term, actions=self.actions), 0)
-        self.assertEqual(self.stored(), {"fake_files": {"enabled": True},
-                                         "fake_token": {"channels": ["a", "b"], "enabled": True}})
-        self.assertEqual(self.secrets, {("brain-fake", "default"): "tok-123"})
-        self.assertEqual(self.actions.calls, ["autostart"])
-        text = out.getvalue()
-        self.assertIn("Возьми токен на example.com", text)
-        self.assertIn("✗ нет доступа", text)
-        self.assertIn("✓ ок", text)
-        self.assertIn("claude mcp add -s user brain --", text)
-        self.assertNotIn("tok-123", text)
-
-    def test_unchecked_and_skipped_sources_are_disabled(self):
-        self.path.write_text(json.dumps({"sources": {"fake_files": {"enabled": True}, "fake_token": {"enabled": True}}}))
-        FakeToken.results = [RuntimeError("нет доступа")]
-        term, _ = text_ui("1", "", "x", "2", "", "н", "", "н", secrets=["tok"])
-        wizard.run(term, actions=self.actions)
-        self.assertEqual(self.stored()["fake_files"], {"enabled": False})
-        self.assertEqual(self.stored()["fake_token"], {"enabled": False})
-
-    def test_force_enable_after_failed_check(self):
-        FakeToken.results = [RuntimeError("нет сети")]
-        term, _ = text_ui("x", "3", secrets=["tok"])
-        self.assertEqual(wizard.run(term, only="fake_token", actions=self.actions), 0)
-        self.assertEqual(self.stored()["fake_token"], {"channels": ["x"], "enabled": True})
-
-    def test_required_field_is_asked_again(self):
-        FakeToken.results = ["ок"]
-        term, out = text_ui("", "y", secrets=["tok"])
-        wizard.run(term, only="fake_token", actions=self.actions)
-        self.assertIn("Без этого источник не заработает", out.getvalue())
-        self.assertEqual(self.stored()["fake_token"]["channels"], ["y"])
-
-    def test_bad_secret_is_asked_again(self):
-        FakeToken.results = ["ок"]
-        term, out = text_ui("x", secrets=["пароль", "tok"])
-        wizard.run(term, only="fake_token", actions=self.actions)
-        self.assertIn("не подошло", out.getvalue())
-        self.assertEqual(self.secrets, {("brain-fake", "default"): "tok"})
-
-    def test_unknown_source(self):
-        term, out = text_ui()
-        self.assertEqual(wizard.run(term, only="nope", actions=self.actions), 1)
-        self.assertIn("fake_files", out.getvalue())
-
-    def test_split_list(self):
-        self.assertEqual(wizard.split_list(" a, b ,,c\nd "), ["a", "b", "c", "d"])
-
-
-if __name__ == "__main__":
-    unittest.main()
````

- [ ] **Step 2: Убедиться, что тесты падают**

Run: `/usr/bin/python3 -m unittest discover -s tests`
Expected: `FAILED (failures=2)` — `test_kickstart_and_its_errors (test_base_views.StartSyncTests)` (метка всё ещё `com.vladilen.brain-sync`) и `test_no_personal_paths (test_install.RepoHygieneTests)`.

- [ ] **Step 3: Убрать мастер**

```bash
git rm brain/wizard.py brain/ui.py
```

`brain/cli.py`:

````diff
diff --git a/brain/cli.py b/brain/cli.py
index 22ed681..0e150bb 100644
--- a/brain/cli.py
+++ b/brain/cli.py
@@ -258,15 +258,6 @@ def cmd_update(args, cfg) -> int:
     return 0
 
 
-def cmd_setup(args, cfg) -> int:
-    from . import ui, wizard
-    try:
-        return wizard.run(ui.make_ui(), only=args.source)
-    except (KeyboardInterrupt, EOFError):
-        print("\nНастройка прервана. Пройденные шаги сохранены; продолжить — brain setup.")
-        return 130
-
-
 def build_parser() -> argparse.ArgumentParser:
     p = argparse.ArgumentParser(prog="brain", description="Второй мозг: поиск по прошлой работе — "
                                                           "разговорам с ИИ и подключённым источникам")
@@ -355,10 +346,6 @@ def build_parser() -> argparse.ArgumentParser:
     s.add_argument("action", choices=("show", "models", "save"))
     s.set_defaults(func=cmd_model)
 
-    s = sub.add_parser("setup", help="мастер настройки: источники, модель, автозапуск")
-    s.add_argument("source", nargs="?", help="настроить один источник: " + ", ".join(connectors.ALL))
-    s.set_defaults(func=cmd_setup)
-
     s = sub.add_parser("autostart", help="фоновая синхронизация каждые 15 минут: on, off, status")
     s.add_argument("action", choices=("on", "off", "status"))
     s.set_defaults(func=cmd_autostart)
````

`brain/connectors/base.py`:

````diff
diff --git a/brain/connectors/base.py b/brain/connectors/base.py
index 12098d1..cbeb618 100644
--- a/brain/connectors/base.py
+++ b/brain/connectors/base.py
@@ -60,7 +60,7 @@ class Connector:
     about = ""       # что лежит в источнике — для описания MCP-сервера
     empty_hint = ""  # что сделать, если записей пока нет; панель показывает это вместо пустой строки
     default_every_minutes = 0  # 0 — в каждом прогоне sync
-    # Настройка в мастере (brain setup): что спросить, где взять ключ, как найти и проверить источник.
+    # Настройка в панели (экран «Настройка»): что спросить, где взять ключ, как найти и проверить источник.
     setup_fields: Tuple[Field, ...] = ()
     setup_help = ""
     secret_service = ""  # сервис в связке ключей, если у источника есть секрет
````

- [ ] **Step 4: Синхронизация из панели через `autostart`**

`brain/base_views.py`:

````diff
diff --git a/brain/base_views.py b/brain/base_views.py
index fcbbe0c..1a39cf1 100644
--- a/brain/base_views.py
+++ b/brain/base_views.py
@@ -12,19 +12,18 @@ import subprocess
 from datetime import datetime, timedelta, timezone
 from typing import Callable, Dict, List, Optional, Tuple
 
-from . import connectors, context, dashboard, health, projects, render, summarize, topic_views
+from . import autostart, connectors, context, dashboard, health, projects, render, summarize, topic_views
 from . import status as status_mod
 from .views import ATOM_TYPES
 
 PAGE, PAGE_MAX, MD_LIMIT = 40, 100, 200
 STATUSES = ("card", "wait", "err")
-SYNC_AGENT = "com.vladilen.brain-sync"   # задача расписания из launchd/; её же запускает значок меню
 WORD = re.compile(r"\w+", re.U)
 CARD = "r.summarized_hash IS NOT NULL AND r.summarized_hash = r.content_hash"
 
 
 class SyncError(Exception):
-    """Синхронизацию нельзя запустить: уже идёт или задача расписания не установлена."""
+    """Синхронизацию нельзя запустить: уже идёт или фоновая синхронизация выключена."""
 
 
 def _words(q: str) -> List[str]:
@@ -186,15 +185,15 @@ def sources(conn: sqlite3.Connection, cfg: dict, now: Optional[datetime] = None)
 
 
 def start_sync(cfg: dict, run: Callable = subprocess.run) -> str:
-    """Запуск синхронизации из панели — той же задачей расписания, что значок: launchd не даст запустить вторую."""
+    """Запуск синхронизации из панели — той же задачей autostart, что значок: launchd не даст запустить вторую."""
     st = status_mod.read(status_mod.status_path(cfg))
     if st.get("state") in ("sync", "summarize") and dashboard._alive(st.get("pid")):
         raise SyncError("Синхронизация уже идёт")
     try:
-        done = run(["/bin/launchctl", "kickstart", f"gui/{os.getuid()}/{SYNC_AGENT}"],
+        done = run(["/bin/launchctl", "kickstart", f"gui/{os.getuid()}/{autostart.LABEL}"],
                    capture_output=True, text=True, timeout=10)
     except (OSError, subprocess.TimeoutExpired):
         done = None
     if done is None or done.returncode != 0:
-        raise SyncError("Синхронизация по расписанию не установлена. Запусти в терминале: brain sync")
+        raise SyncError("Фоновая синхронизация выключена. Включи её в Настройках или запусти в терминале: brain sync")
     return "Синхронизация запущена"
````

- [ ] **Step 5: README без личных путей**

````diff
diff --git a/README.md b/README.md
index c375e4b..982e9a8 100644
--- a/README.md
+++ b/README.md
@@ -363,9 +363,9 @@ bin/brain search "текст заметки" --source notion
 Подключён для всех проектов Claude Code и в Codex:
 
 ```bash
-claude mcp add -s user brain -- /Users/vladilen/brain/bin/brain mcp
+claude mcp add -s user brain -- ~/brain/bin/brain mcp
 claude mcp remove brain -s user   # отключить в Claude Code
-codex mcp add brain -- /Users/vladilen/brain/bin/brain mcp
+codex mcp add brain -- ~/brain/bin/brain mcp
 codex mcp remove brain            # отключить в Codex
 ```
 
@@ -403,11 +403,10 @@ codex mcp remove brain            # отключить в Codex
 в защищённые папки (Документы, Рабочий стол, Загрузки) — там агент падает с «Operation not permitted».
 
 ```bash
-cp launchd/com.vladilen.brain-sync.plist ~/Library/LaunchAgents/
-launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.vladilen.brain-sync.plist   # включить
-launchctl bootout gui/$(id -u)/com.vladilen.brain-sync                                    # выключить
-rm ~/Library/LaunchAgents/com.vladilen.brain-sync.plist                                   # убрать совсем
-launchctl kickstart gui/$(id -u)/com.vladilen.brain-sync                                  # прогнать сейчас
+brain autostart on       # включить (задача local.brain.sync в ~/Library/LaunchAgents)
+brain autostart off      # выключить и убрать
+brain autostart status   # включена ли
+launchctl kickstart gui/$(id -u)/local.brain.sync   # прогнать сейчас
 ```
 
 ## Значок в строке меню
````

- [ ] **Step 6: Весь набор тестов**

Run: `/usr/bin/python3 -m unittest discover -s tests`
Expected: `Ran 387 tests`, `OK`.

- [ ] **Step 7: Commit**

```bash
git add -A brain/cli.py brain/connectors/base.py brain/base_views.py README.md tests/test_setup.py tests/test_base_views.py tests/test_install.py
git commit -m "refactor: без консольного мастера — настройка переезжает в панель; синхронизация из панели через autostart

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

(`git rm` уже добавил удаление `brain/wizard.py` и `brain/ui.py`.)

---

### Task 3: Ключ модели в связке ключей

**Files:**
- Modify: `brain/secret_store.py` (путь к `security` из `BRAIN_SECURITY` — для тестов и сквозной проверки)
- Modify: `brain/llm_settings.py` (`KEY_SERVICE`, чтение и запись ключа, `has_key`)
- Modify: `brain/summarize.py` (ключ через `llm_settings.api_key`)
- Test: `tests/test_llm_settings.py` (класс `KeychainKeyTests`)

**Interfaces:**
- Consumes: `secret_store.get/exists/put` (Task 1).
- Produces:
  - `llm_settings.KEY_SERVICE = "brain-llm"`.
  - `llm_settings.api_key(settings: dict) -> str` — по порядку: переменная окружения (если `use_env_key`), `settings["api_key"]` из `config.json`, связка ключей `brain-llm` / адрес провайдера; ошибка связки — пустая строка.
  - `llm_settings.has_key(settings: dict, url: str) -> bool`; `describe()` отдаёт `has_api_key` через него.
  - `llm_settings.save(payload)`: непустой `api_key` уходит в связку ключей, в `config.json` пишется `"api_key": ""`; если связка отказала (`RuntimeError`/`ValueError`) — ключ остаётся в `config.json` (права 600).

- [ ] **Step 1: Написать тесты**

````diff
diff --git a/tests/test_llm_settings.py b/tests/test_llm_settings.py
index 2a18bad..8a870b6 100644
--- a/tests/test_llm_settings.py
+++ b/tests/test_llm_settings.py
@@ -19,7 +19,9 @@ class ModelSettingsTests(unittest.TestCase):
         temp = tempfile.TemporaryDirectory()
         self.addCleanup(temp.cleanup)
         self.path = Path(temp.name) / "config.json"
-        env = patch.dict(os.environ, {"BRAIN_CONFIG": str(self.path), "BRAIN_LLM_API_KEY": ""})
+        # Связка ключей «недоступна»: ключи остаются в config.json, как у установок до связки ключей.
+        env = patch.dict(os.environ, {"BRAIN_CONFIG": str(self.path), "BRAIN_LLM_API_KEY": "",
+                                      "BRAIN_SECURITY": "/usr/bin/false"})
         env.start(); self.addCleanup(env.stop)
         self.raw = {"search": {"recency_weight": 0.7}, "llm": {
             "base_url": "https://simple-claw.ru/v1", "model": "old-model", "api_key": "first-secret",
@@ -162,5 +164,83 @@ class ModelSettingsTests(unittest.TestCase):
         self.assertEqual(len(requests), 2)  # redirect не последовал в /v1/models
 
 
+class KeychainKeyTests(unittest.TestCase):
+    """Ключ модели в связке ключей (brain-llm, аккаунт — адрес провайдера); старый ключ в config.json читается."""
+    URL = "https://simple-claw.ru/v1"
+
+    def setUp(self):
+        temp = tempfile.TemporaryDirectory()
+        self.addCleanup(temp.cleanup)
+        self.path = Path(temp.name) / "config.json"
+        env = patch.dict(os.environ, {"BRAIN_CONFIG": str(self.path), "BRAIN_LLM_API_KEY": ""})
+        env.start(); self.addCleanup(env.stop)
+        self.keychain = {}
+
+        def put(service, account, secret, command=None):
+            self.keychain[(service, account)] = secret
+
+        def get(service, account, command=None):
+            if (service, account) not in self.keychain:
+                raise RuntimeError("нет пароля в связке ключей")
+            return self.keychain[(service, account)]
+
+        for name, fake in (("put", put), ("get", get), ("exists", lambda s, a, command=None: (s, a) in self.keychain)):
+            patcher = patch.object(llm_settings.secret_store, name, fake)
+            patcher.start(); self.addCleanup(patcher.stop)
+
+    def write(self, llm):
+        self.path.write_text(json.dumps({"llm": llm}))
+
+    def test_typed_key_goes_to_keychain_not_config(self):
+        self.write({})
+        result = llm_settings.save({"base_url": self.URL, "model": "gpt-6-luna", "api_key": "sk-new"})
+        self.assertEqual(self.keychain, {("brain-llm", self.URL): "sk-new"})
+        self.assertNotIn("sk-new", self.path.read_text())
+        self.assertTrue(result["providers"][0]["has_api_key"])
+        self.assertEqual(llm_settings.api_key(config.load()["llm"]), "sk-new")
+
+    def test_old_key_in_config_still_works(self):
+        self.write({"base_url": self.URL, "model": "m", "api_key": "sk-old"})
+        self.assertEqual(llm_settings.api_key(config.load()["llm"]), "sk-old")
+        self.assertTrue(llm_settings.describe()["providers"][0]["has_api_key"])
+
+    def test_new_key_replaces_old_one_from_config(self):
+        self.write({"base_url": self.URL, "model": "m", "api_key": "sk-old"})
+        llm_settings.save({"base_url": self.URL, "model": "m", "api_key": "sk-new"})
+        self.assertNotIn("sk-old", self.path.read_text())
+        self.assertEqual(llm_settings.api_key(config.load()["llm"]), "sk-new")
+
+    def test_keychain_refusal_keeps_key_in_config(self):
+        self.write({})
+        with patch.object(llm_settings.secret_store, "put", side_effect=RuntimeError("отказ")):
+            llm_settings.save({"base_url": self.URL, "model": "m", "api_key": "sk-new"})
+        self.assertEqual(json.loads(self.path.read_text())["llm"]["api_key"], "sk-new")
+        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
+
+    def test_summarize_sends_keychain_key(self):
+        self.write({})
+        llm_settings.save({"base_url": self.URL, "model": "m", "api_key": "sk-new"})
+        seen = {}
+
+        class Response:
+            def __enter__(self):
+                return self
+
+            def __exit__(self, *args):
+                return False
+
+            def read(self):
+                return json.dumps({"choices": [{"message": {"content": "ok"}}]}).encode()
+
+        def urlopen(request, timeout=None):
+            seen["auth"] = request.get_header("Authorization")
+            return Response()
+
+        from brain import summarize
+        with patch.object(summarize.urllib.request, "urlopen", urlopen):
+            self.assertEqual(summarize.chat(config.load()["llm"], "s", "u"), "ok")
+        self.assertEqual(seen["auth"], "Bearer sk-new")
+
+
 if __name__ == "__main__":
     unittest.main()
````

- [ ] **Step 2: Убедиться, что тесты падают**

Run: `/usr/bin/python3 -m unittest discover -s tests -p test_llm_settings.py`
Expected: `FAILED (errors=5)` — во всех `KeychainKeyTests` `AttributeError: module 'brain.llm_settings' has no attribute 'secret_store'`.

- [ ] **Step 3: `security` из окружения**

`brain/secret_store.py`:

````diff
diff --git a/brain/secret_store.py b/brain/secret_store.py
index e526985..18f9f47 100644
--- a/brain/secret_store.py
+++ b/brain/secret_store.py
@@ -1,10 +1,12 @@
 """Секреты источников: пароли приложений, токены и ключи API.
 
 В config.json их не храним. На macOS — связка ключей через /usr/bin/security: коннекторы читают секрет
-на каждый прогон, мастер настройки записывает. Бэкенд для другой ОС — те же функции.
+на каждый прогон, экран «Настройка» записывает. Бэкенд для другой ОС — те же функции.
+BRAIN_SECURITY подменяет программу связки ключей в тестах и в сквозном сценарии панели.
 """
 from __future__ import annotations
 
+import os
 import subprocess
 from typing import List, Optional
 
@@ -17,6 +19,10 @@ def add_command(service: str, account: str) -> str:
     return f"security add-generic-password -s {service} -a {account} -w"
 
 
+def _security() -> str:
+    return os.environ.get("BRAIN_SECURITY") or SECURITY
+
+
 def _run(cmd: List[str], stdin: Optional[str] = None) -> subprocess.CompletedProcess:
     try:
         return subprocess.run(cmd, input=stdin, capture_output=True, text=True, timeout=TIMEOUT)
@@ -25,7 +31,7 @@ def _run(cmd: List[str], stdin: Optional[str] = None) -> subprocess.CompletedPro
 
 
 def get(service: str, account: str, command: Optional[List[str]] = None) -> str:
-    out = _run(command or [SECURITY, "find-generic-password", "-s", service, "-a", account, "-w"])
+    out = _run(command or [_security(), "find-generic-password", "-s", service, "-a", account, "-w"])
     secret = out.stdout.rstrip("\n")
     if out.returncode != 0 or not secret:
         raise RuntimeError(f"нет пароля в связке ключей — выполни `{add_command(service, account)}`")
@@ -34,7 +40,7 @@ def get(service: str, account: str, command: Optional[List[str]] = None) -> str:
 
 def exists(service: str, account: str, command: Optional[List[str]] = None) -> bool:
     """Есть ли запись; сам секрет при этом не читается."""
-    return _run(command or [SECURITY, "find-generic-password", "-s", service, "-a", account]).returncode == 0
+    return _run(command or [_security(), "find-generic-password", "-s", service, "-a", account]).returncode == 0
 
 
 def check_secret(secret: str) -> str:
@@ -55,7 +61,7 @@ def put(service: str, account: str, secret: str, command: Optional[List[str]] =
     """Записать или заменить. Секрет идёт через stdin `security -i`, а не аргументом: его не видно в ps."""
     secret = check_secret(secret)
     line = f"add-generic-password -U -s {_quote(service)} -a {_quote(account)} -w {_quote(secret)}\n"
-    out = _run(command or [SECURITY, "-i"], stdin=line)
+    out = _run(command or [_security(), "-i"], stdin=line)
     problem = out.stderr.strip()
     if out.returncode != 0 or problem:
         raise RuntimeError(f"связка ключей не приняла запись ({problem or out.returncode})")
````

- [ ] **Step 4: Ключ в связке ключей**

`brain/llm_settings.py`:

````diff
diff --git a/brain/llm_settings.py b/brain/llm_settings.py
index 707675b..993ecfc 100644
--- a/brain/llm_settings.py
+++ b/brain/llm_settings.py
@@ -1,4 +1,8 @@
-"""Настройки модели для CLI и BrainBar. Секреты никогда не входят в ответ интерфейсу."""
+"""Настройки модели для CLI, панели и BrainBar. Секреты никогда не входят в ответ интерфейсу.
+
+Ключ модели лежит в связке ключей (сервис brain-llm, аккаунт — адрес провайдера). Ключ в config.json
+от установок до связки ключей читается по-прежнему; новый ключ его заменяет.
+"""
 from __future__ import annotations
 
 import copy
@@ -8,7 +12,7 @@ import urllib.error
 import urllib.parse
 import urllib.request
 
-from . import config
+from . import config, secret_store
 
 PROVIDERS = (
     ("SimpleClaw", "https://simple-claw.ru/v1", True),
@@ -17,6 +21,7 @@ PROVIDERS = (
     ("Ollama", "http://localhost:11434/v1", False),
 )
 PROFILE_FIELDS = ("model", "api_key", "json_mode", "use_env_key")
+KEY_SERVICE = "brain-llm"
 
 
 def endpoint(value: str) -> str:
@@ -79,9 +84,25 @@ def profile(raw: dict, url: str) -> dict:
 
 
 def api_key(settings: dict) -> str:
+    """Ключ для запроса: из окружения, из config.json (старые установки), иначе из связки ключей."""
     if settings.get("use_env_key") and os.environ.get("BRAIN_LLM_API_KEY"):
         return os.environ["BRAIN_LLM_API_KEY"]
-    return settings.get("api_key", "")
+    if settings.get("api_key"):
+        return settings["api_key"]
+    try:
+        return secret_store.get(KEY_SERVICE, endpoint(settings.get("base_url", ""))) if settings.get("base_url") else ""
+    except (RuntimeError, ValueError):
+        return ""
+
+
+def has_key(settings: dict, url: str) -> bool:
+    """Есть ли ключ, не читая сам секрет из связки ключей."""
+    if (settings.get("use_env_key") and os.environ.get("BRAIN_LLM_API_KEY")) or settings.get("api_key"):
+        return True
+    try:
+        return secret_store.exists(KEY_SERVICE, url)
+    except RuntimeError:
+        return False
 
 
 def describe(raw: dict = None) -> dict:
@@ -97,7 +118,7 @@ def describe(raw: dict = None) -> dict:
         saved = profile(raw, url)
         providers.append({
             "name": provider_name(url), "base_url": url, "model": saved.get("model", ""),
-            "json_mode": saved.get("json_mode", True), "has_api_key": bool(api_key(saved)),
+            "json_mode": saved.get("json_mode", True), "has_api_key": has_key(saved, url),
             "key_from_env": bool(saved.get("use_env_key") and os.environ.get("BRAIN_LLM_API_KEY")),
             "custom": url not in [base for _, base, _ in PROVIDERS],
             "requires_key": any(url == base and required for _, base, required in PROVIDERS),
@@ -174,6 +195,12 @@ def save(payload: dict) -> dict:
         raise ValueError("Выбери модель из списка или введи её название.")
     if any(chosen["base_url"] == base and required for _, base, required in PROVIDERS) and not api_key(chosen):
         raise ValueError("Для этого провайдера нужен API-ключ.")
+    if "api_key" in payload and chosen.get("api_key"):
+        try:
+            secret_store.put(KEY_SERVICE, chosen["base_url"], chosen["api_key"])
+            chosen["api_key"] = ""  # ключ в связке ключей; старый ключ из config.json уходит
+        except (RuntimeError, ValueError):
+            pass  # связка ключей недоступна: ключ остаётся в config.json с правами 600
     llm = raw.setdefault("llm", {})
     profiles = llm.setdefault("profiles", {})
     old_url = endpoint(llm["base_url"]) if llm.get("base_url") else ""
````

`brain/summarize.py`:

````diff
diff --git a/brain/summarize.py b/brain/summarize.py
index 4ad0028..8540682 100644
--- a/brain/summarize.py
+++ b/brain/summarize.py
@@ -13,7 +13,7 @@ import urllib.error
 import urllib.request
 from typing import Callable, Optional, Tuple
 
-from . import connectors, db, facts, projects
+from . import connectors, db, facts, llm_settings, projects
 from .timeutil import age_days, now_iso
 
 # Каркас один на все типы записей: карточка того же формата, поиск и MCP от типа не зависят.
@@ -169,8 +169,9 @@ def chat(llm: dict, system: str, user: str) -> str:
     if llm.get("json_mode"):
         payload["response_format"] = {"type": "json_object"}
     headers = {"Content-Type": "application/json"}
-    if llm.get("api_key"):
-        headers["Authorization"] = f"Bearer {llm['api_key']}"
+    secret = llm_settings.api_key(llm)  # config.json или связка ключей
+    if secret:
+        headers["Authorization"] = f"Bearer {secret}"
     req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers)
     try:
         with urllib.request.urlopen(req, timeout=float(llm.get("timeout", 180))) as resp:
````

- [ ] **Step 5: Тесты проходят**

Run: `/usr/bin/python3 -m unittest discover -s tests -p test_llm_settings.py`
Expected: `Ran 13 tests`, `OK`.

Run: `/usr/bin/python3 -m unittest discover -s tests`
Expected: `Ran 392 tests`, `OK`.

- [ ] **Step 6: Commit**

```bash
git add brain/secret_store.py brain/llm_settings.py brain/summarize.py tests/test_llm_settings.py
git commit -m "feat: ключ модели в связке ключей (brain-llm); ключ из config.json читается по-прежнему

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 4: Адреса экрана «Настройка»

**Files:**
- Create: `brain/setup_views.py`
- Create: `tests/test_setup_views.py`
- Modify: `brain/base_views.py` (выделить `sync_running(cfg)`)
- Modify: `brain/server.py` (ветка `/api/setup*` до открытия базы, `setup_needed` в `/api/status`)
- Test: `tests/test_server.py` (класс `SetupApiTests`)

**Interfaces:**
- Consumes: `config.read_raw/write_raw/save_sources/config_path/load`, `connectors.ALL` с `setup_fields`/`detect()`/`check()`, `secret_store.put/exists/add_command`, `autostart.enable/disable/enabled/status/LOG` (Task 1); `llm_settings.save/describe/models` (Task 3); `base_views.start_sync(cfg)`, `base_views.SyncError` (Task 2).
- Produces (`brain/setup_views.py`):
  - `SIMPLECLAW = "https://simple-claw.ru/v1"`, `DEFAULT_MODEL = "gpt-6-luna"`, `DETECT_TIMEOUT = 3.0`.
  - `needed(raw: Optional[dict] = None) -> bool`.
  - `state() -> dict` — ответ `GET /api/setup`: `needed`, `done`, `model` (`provider`, `base_url`, `model`, `has_key`, `configured`, `providers: [{name, base_url, model, custom, requires_key, has_key}]`), `sources` (`[{source, title, enabled, detect, need, help, fields: [{key, label, kind, help, required, value | saved}]}]`), `mcp` (`command`, `claude_code`, `codex`, `claude_desktop`), `autostart` (`on`, `status`), `knowledge` (`enabled`, `owner`).
  - `save_model(payload) -> {"model": …, "check": {"ok", "text"}}`; `save_source(name, payload) -> source_state + {"check"}`, payload `{enabled, fields?, secrets?, force?}`; `check_source(name) -> {"ok", "text"}`; `set_autostart({on}) -> {on, status, message}`; `save_knowledge({enabled, owner}) -> {enabled, owner}`; `finish({sources, autostart}) -> {ok, message, autostart}` (`autostart` — причина, если не включился, иначе `""`).
  - Ошибки ввода — `ValueError` (адрес отвечает 400), отказ связки ключей или `launchctl` — `RuntimeError` (409).
  - `base_views.sync_running(cfg) -> bool`.
  - Адреса: `GET /api/setup`, `POST /api/setup/model`, `POST /api/setup/sources/<имя>`, `POST /api/setup/sources/<имя>/check`, `POST /api/setup/autostart`, `POST /api/setup/knowledge`, `POST /api/setup/finish`; в `GET /api/status` — `setup_needed: bool`.

- [ ] **Step 1: Написать тесты состояния и шагов**

Создать `tests/test_setup_views.py`:

````python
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
        self.assertEqual(result["check"]["command"], "security add-generic-password -s brain-mail -a me@example.com -w")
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


if __name__ == "__main__":
    unittest.main()
````

- [ ] **Step 2: Написать тесты адресов**

````diff
diff --git a/tests/test_server.py b/tests/test_server.py
index 8f1c58d..83ab213 100644
--- a/tests/test_server.py
+++ b/tests/test_server.py
@@ -23,7 +23,7 @@ sys.path.insert(0, str(ROOT))
 sys.path.insert(0, str(Path(__file__).resolve().parent))
 
 from test_views import make_cfg, seed  # noqa: E402
-from brain import base_views, cli, db, facts, projects, server  # noqa: E402
+from brain import base_views, cli, db, facts, projects, server, setup_views  # noqa: E402
 
 
 class ServerCase(unittest.TestCase):
@@ -229,6 +229,54 @@ class BaseApiTests(ServerCase):
         self.assertEqual(self.call("/api/sync", "POST", {}, headers={"Origin": "http://evil.example"})[0], 403)
 
 
+class SetupApiTests(ServerCase):
+    def setUp(self):
+        super().setUp()
+        # После сохранения шага сервер перечитывает config.json: здесь — временный, с той же базой.
+        env = mock.patch.dict(os.environ, {"BRAIN_CONFIG": str(self.tmp / "config.json"),
+                                           "BRAIN_DB": self.cfg["db_path"]})
+        env.start()
+        self.addCleanup(env.stop)
+
+    def test_needs_cookie_and_own_origin(self):
+        self.assertEqual(self.call("/api/setup", cookie=False)[0], 401)
+        for path in ("/api/setup/model", "/api/setup/sources/telegram", "/api/setup/sources/telegram/check",
+                     "/api/setup/autostart", "/api/setup/knowledge", "/api/setup/finish"):
+            with self.subTest(path=path):
+                self.assertEqual(self.call(path, "POST", {}, cookie=False)[0], 401)
+                self.assertEqual(self.call(path, "POST", {}, headers={"Origin": "http://evil.example"})[0], 403)
+
+    def test_routes(self):
+        with mock.patch.object(setup_views, "state", return_value={"needed": True}):
+            self.assertEqual(self.call("/api/setup")[1], {"needed": True})
+        with mock.patch.object(setup_views, "save_source", return_value={"check": None}) as save:
+            self.assertEqual(self.call("/api/setup/sources/telegram", "POST", {"enabled": False})[0], 200)
+        save.assert_called_once_with("telegram", {"enabled": False})
+        with mock.patch.object(setup_views, "check_source", return_value={"ok": True, "text": "ok"}) as check:
+            self.assertEqual(self.call("/api/setup/sources/telegram/check", "POST", {})[1]["text"], "ok")
+        check.assert_called_once_with("telegram")
+        with mock.patch.object(setup_views, "save_knowledge", return_value={"enabled": True, "owner": "Я"}):
+            self.assertEqual(self.call("/api/setup/knowledge", "POST", {"enabled": True})[1]["owner"], "Я")
+        self.assertEqual(self.call("/api/setup/nope", "POST", {})[0], 404)
+
+    def test_errors(self):
+        status, body, _ = self.call("/api/setup/sources/nope", "POST", {"enabled": True})
+        self.assertEqual((status, body["error"]), (400, "Нет источника «nope»"))
+        with mock.patch.object(setup_views.autostart, "enable", side_effect=RuntimeError("Bootstrap failed: 5")):
+            status, body, _ = self.call("/api/setup/autostart", "POST", {"on": True})
+        self.assertEqual((status, body["error"]), (409, "Bootstrap failed: 5"))
+
+    def test_saved_step_reloads_settings(self):
+        self.call("/api/setup/knowledge", "POST", {"enabled": False, "owner": "Иван"})
+        self.assertEqual(self.app.cfg["knowledge"]["owner"], "Иван")
+        self.assertEqual(self.app.cfg["db_path"], self.cfg["db_path"])
+
+    def test_status_says_whether_setup_is_needed(self):
+        self.assertTrue(self.call("/api/status")[1]["setup_needed"])
+        (self.tmp / "config.json").write_text("{}")
+        self.assertFalse(self.call("/api/status")[1]["setup_needed"])
+
+
 class GraphApiTests(ServerCase):
     def test_graph(self):
         self.assertEqual(self.call("/api/graph", cookie=False)[0], 401)
````

- [ ] **Step 3: Убедиться, что тесты падают**

Run: `/usr/bin/python3 -m unittest discover -s tests -p test_setup_views.py`
Expected: `ImportError: cannot import name 'setup_views' from 'brain'`.

Run: `/usr/bin/python3 -m unittest discover -s tests -p test_server.py`
Expected: та же ошибка импорта.

- [ ] **Step 4: `sync_running` в `base_views`**

````diff
diff --git a/brain/base_views.py b/brain/base_views.py
index 1a39cf1..6177379 100644
--- a/brain/base_views.py
+++ b/brain/base_views.py
@@ -184,10 +184,15 @@ def sources(conn: sqlite3.Connection, cfg: dict, now: Optional[datetime] = None)
     return {"items": items, "pending": summarize.pending_count(conn), "batch_limit": int(cfg["llm"].get("batch_limit", 40))}
 
 
+def sync_running(cfg: dict) -> bool:
+    """Идёт ли синхронизация или пересказ: по status.json и живому процессу."""
+    st = status_mod.read(status_mod.status_path(cfg))
+    return st.get("state") in ("sync", "summarize") and dashboard._alive(st.get("pid"))
+
+
 def start_sync(cfg: dict, run: Callable = subprocess.run) -> str:
     """Запуск синхронизации из панели — той же задачей autostart, что значок: launchd не даст запустить вторую."""
-    st = status_mod.read(status_mod.status_path(cfg))
-    if st.get("state") in ("sync", "summarize") and dashboard._alive(st.get("pid")):
+    if sync_running(cfg):
         raise SyncError("Синхронизация уже идёт")
     try:
         done = run(["/bin/launchctl", "kickstart", f"gui/{os.getuid()}/{autostart.LABEL}"],
````

- [ ] **Step 5: Написать `brain/setup_views.py`**

````python
"""Экран «Настройка» панели: модель, источники, подключение к нейронкам, автозапуск, слой знаний.

Знает только общий контракт коннектора (setup_fields, setup_help, secret_ref, detect, check), поэтому новый
источник попадает на экран сам. Секреты уходят в связку ключей и не возвращаются в ответах.
Спека: docs/superpowers/specs/2026-12-03-setup-in-panel-design.md.
"""
from __future__ import annotations

import copy
import json
import shlex
import subprocess
from concurrent.futures import ThreadPoolExecutor, wait
from pathlib import Path
from typing import Callable, Dict, List, Optional

from . import autostart, base_views, config, connectors, llm_settings, secret_store

SIMPLECLAW = "https://simple-claw.ru/v1"
DEFAULT_MODEL = "gpt-6-luna"
DETECT_TIMEOUT = 3.0  # общий лимит на поиск источников: не успевший получает detect: null


def split_list(value) -> List[str]:
    """Список из поля: строка через запятую или перенос, либо уже список строк."""
    if isinstance(value, list):
        value = ",".join(str(part) for part in value)
    if not isinstance(value, str):
        raise ValueError("Поле-список — строка или список строк.")
    return [part.strip() for part in value.replace("\n", ",").split(",") if part.strip()]


def needed(raw: Optional[dict] = None) -> bool:
    """Настройка нужна, если config.json нет или в нём setup.done = false. Старые установки без ключа setup — нет."""
    if not config.config_path().exists():
        return True
    raw = config.read_raw() if raw is None else raw
    return raw.get("setup", {}).get("done") is False


def _begin() -> None:
    """Первое сохранение любого шага создаёт config.json с setup.done = false: экран держится до «Готово»."""
    if not config.config_path().exists():
        config.write_raw({"setup": {"done": False}})


def _cls(name: str):
    if name not in connectors.ALL:
        raise ValueError(f"Нет источника «{name}»")
    return connectors.ALL[name]


def _lower(label: str) -> str:
    """«Пароль приложения» → «пароль приложения»; аббревиатуры («API-токен») не трогает."""
    return label if label[1:2].isupper() else label[:1].lower() + label[1:]


def _need(cls) -> str:
    """Что нужно сделать, если источник не найден на компьютере."""
    secret = next((f for f in cls.setup_fields if f.kind == "secret"), None)
    if secret:
        return "нужен " + _lower(secret.label)
    required = next((f for f in cls.setup_fields if f.required), None)
    if required:
        return "укажи: " + _lower(required.label)
    return "нужна подготовка" if cls.setup_help else "не найдено"


def _detect_all(cfg: dict) -> Dict[str, Optional[str]]:
    """detect() всех источников параллельно: медленный не задерживает экран дольше DETECT_TIMEOUT."""
    def one(cls):
        try:
            return cls(cfg).detect()
        except Exception:  # noqa: BLE001 — поиск только подсказка
            return None

    pool = ThreadPoolExecutor(max_workers=len(connectors.ALL))
    futures = {name: pool.submit(one, cls) for name, cls in connectors.ALL.items()}
    wait(futures.values(), timeout=DETECT_TIMEOUT)
    pool.shutdown(wait=False)
    return {name: (f.result() if f.done() else None) for name, f in futures.items()}


def _saved(conn, field) -> bool:
    service, account = conn.secret_ref(field)
    if not account:
        return False
    try:
        return secret_store.exists(service, account)
    except RuntimeError:
        return False


def source_state(name: str, cfg: dict, raw: dict, detect: Optional[str], first_run: bool) -> dict:
    cls = connectors.ALL[name]
    conn = cls(cfg)
    settings = cfg["sources"].get(name, {})
    chosen = "enabled" in raw.get("sources", {}).get(name, {})
    fields = []
    for field in cls.setup_fields:
        item = {"key": field.key, "label": field.label, "kind": field.kind, "help": field.help,
                "required": field.required}
        if field.kind == "secret":
            item["saved"] = _saved(conn, field)
        elif field.kind == "list":
            item["value"] = [str(v) for v in settings.get(field.key) or []]
        else:
            item["value"] = str(settings.get(field.key) or "")
        fields.append(item)
    # Первый раз включено найденное на компьютере; выбранное человеком и настройки потом — из конфига.
    enabled = bool(detect) if first_run and not chosen else bool(settings.get("enabled"))
    return {"source": name, "title": cls.title, "enabled": enabled, "detect": detect, "need": _need(cls),
            "help": cls.setup_help, "fields": fields}


def model_state() -> dict:
    info = llm_settings.describe()
    url = info["current"]["base_url"] or SIMPLECLAW
    entry = next(p for p in info["providers"] if p["base_url"] == url)
    return {
        "provider": entry["name"], "base_url": url,
        "model": entry["model"] or (DEFAULT_MODEL if url == SIMPLECLAW else ""),
        "has_key": entry["has_api_key"], "configured": bool(info["current"]["model"]),
        "providers": [{"name": p["name"], "base_url": p["base_url"], "model": p["model"], "custom": p["custom"],
                       "requires_key": p["requires_key"], "has_key": p["has_api_key"]} for p in info["providers"]],
    }


def mcp_state() -> dict:
    command = str(config.ROOT / "bin" / "brain")
    quoted = shlex.quote(command)
    desktop = {"mcpServers": {"brain": {"command": command, "args": ["mcp"]}}}
    return {"command": command, "claude_code": f"claude mcp add -s user brain -- {quoted} mcp",
            "codex": f"codex mcp add brain -- {quoted} mcp",
            "claude_desktop": json.dumps(desktop, ensure_ascii=False, indent=2)}


def autostart_state() -> dict:
    try:
        return {"on": autostart.enabled(), "status": autostart.status()}
    except RuntimeError as exc:
        return {"on": False, "status": str(exc)}


def state() -> dict:
    """GET /api/setup: всё для экрана. Ничего не записывает."""
    raw = config.read_raw()
    cfg = config.load()
    first_run = needed(raw)
    found = _detect_all(cfg)
    knowledge = cfg.get("knowledge", {})
    return {
        "needed": first_run,
        "done": raw.get("setup", {}).get("done") is True,
        "model": model_state(),
        "sources": [source_state(name, cfg, raw, found[name], first_run) for name in connectors.ALL],
        "mcp": mcp_state(),
        "autostart": autostart_state(),
        "knowledge": {"enabled": bool(knowledge.get("enabled")), "owner": str(knowledge.get("owner") or "")},
    }


def save_model(payload: dict) -> dict:
    """{base_url, model, api_key?}: сохранить (ключ — в связку ключей), затем проверить списком моделей."""
    _begin()
    llm_settings.save(payload)
    url = llm_settings.endpoint(payload.get("base_url", ""))
    model = str(payload.get("model") or "").strip()
    try:
        found = llm_settings.models({"base_url": url})["models"]
        if model in found:
            check = {"ok": True, "text": f"ключ работает · модель {model} есть у провайдера"}
        else:
            check = {"ok": True, "text": f"ключ работает, но модели {model} нет в списке провайдера"}
    except (RuntimeError, ValueError) as exc:
        check = {"ok": False, "text": str(exc)}
    return {"model": model_state(), "check": check}


def _values(cls, payload: dict, enabled: bool) -> dict:
    fields = payload.get("fields") or {}
    if not isinstance(fields, dict):
        raise ValueError("fields — объект {поле: значение}.")
    values = {}
    for field in cls.setup_fields:
        if field.kind == "secret" or field.key not in fields:
            continue
        value = split_list(fields[field.key]) if field.kind == "list" else str(fields[field.key] or "").strip()
        values[field.key] = value
    if enabled:
        settings = config.load()["sources"].get(cls.name, {})
        for field in cls.setup_fields:
            if field.required and field.kind != "secret" and not values.get(field.key, settings.get(field.key)):
                raise ValueError(f"Заполни поле «{field.label}».")
    return values


def _check(conn) -> dict:
    try:
        return {"ok": True, "text": conn.check()}
    except Exception as exc:  # noqa: BLE001 — причину называет коннектор
        return {"ok": False, "text": str(exc)}


def save_source(name: str, payload: dict) -> dict:
    """{enabled, fields, secrets, force?}: сохранить поля, секреты — в связку ключей, проверить подключение.

    Не прошёл проверку — источник остаётся выключенным; force включает без проверки («Включить всё равно»).
    """
    cls = _cls(name)
    enabled = bool(payload.get("enabled"))
    values = _values(cls, payload, enabled)
    secrets = payload.get("secrets") or {}
    if not isinstance(secrets, dict):
        raise ValueError("secrets — объект {поле: значение}.")
    _begin()
    trial = copy.deepcopy(config.load())
    trial["sources"].setdefault(name, {}).update(values)
    conn = cls(trial)
    check = None
    for field in cls.setup_fields:
        secret = secrets.get(field.key)
        if field.kind != "secret" or not secret:
            continue
        service, account = conn.secret_ref(field)
        try:
            secret_store.put(service, account, str(secret))
        except ValueError as exc:
            check = {"ok": False, "text": f"{field.label}: {exc}"}
        except RuntimeError as exc:
            check = {"ok": False, "text": str(exc), "command": secret_store.add_command(service, account)}
    if enabled and check is None and not payload.get("force"):
        check = _check(conn)
    on = enabled and (bool(payload.get("force")) or (check is None or check["ok"]))
    config.save_sources({name: dict(values, enabled=on)})
    raw = config.read_raw()
    cfg = config.load()
    return {"source": source_state(name, cfg, raw, _detect_all(cfg)[name], False), "check": check}


def check_source(name: str) -> dict:
    """«Проверить» без сохранения."""
    return _check(_cls(name)(config.load()))


def set_autostart(payload: dict) -> dict:
    """{on}: сразу включить или выключить фоновую синхронизацию. Отказ launchd — RuntimeError с причиной."""
    message = autostart.enable(config.ROOT) if payload.get("on") else autostart.disable()
    return dict(autostart_state(), message=message)


def save_knowledge(payload: dict) -> dict:
    """{enabled, owner}: слой знаний (бета) и имя владельца базы, как его пишут в записях."""
    owner = payload.get("owner", "")
    if not isinstance(owner, str) or len(owner) > 100:
        raise ValueError("owner — строка до 100 знаков.")
    _begin()
    raw = config.read_raw()
    raw.setdefault("knowledge", {}).update(enabled=bool(payload.get("enabled")), owner=owner.strip())
    config.write_raw(raw)
    return {"enabled": raw["knowledge"]["enabled"], "owner": raw["knowledge"]["owner"]}


def spawn_sync() -> None:
    """Первая синхронизация без автозапуска: отдельный процесс с тем же журналом, что у launchd."""
    log_path = Path(autostart.LOG)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with open(log_path, "a", encoding="utf-8") as log:
        subprocess.Popen([str(config.ROOT / "bin" / "brain"), "sync"], stdin=subprocess.DEVNULL, stdout=log,
                         stderr=subprocess.STDOUT, start_new_session=True)


def finish(payload: dict, start_sync: Optional[Callable] = None, spawn: Optional[Callable] = None) -> dict:
    """«Готово — забрать данные»: выбранные источники, автозапуск, setup.done = true и первая синхронизация."""
    chosen = payload.get("sources") or {}
    if not isinstance(chosen, dict) or any(name not in connectors.ALL for name in chosen):
        raise ValueError("sources — объект {источник: true|false} из известных источников.")
    _begin()
    config.save_sources({name: {"enabled": bool(on)} for name, on in chosen.items()})
    problem = None
    try:
        if payload.get("autostart") and not autostart.enabled():
            autostart.enable(config.ROOT)
        elif not payload.get("autostart") and autostart.enabled():
            autostart.disable()
    except RuntimeError as exc:
        problem = str(exc)  # остальное работает: синхронизацию запустим отдельным процессом
    raw = config.read_raw()
    raw["setup"] = {"done": True}
    config.write_raw(raw)
    cfg = config.load()
    try:
        message = (start_sync or base_views.start_sync)(cfg)
    except base_views.SyncError as exc:
        if base_views.sync_running(cfg):
            message = str(exc)
        else:
            (spawn or spawn_sync)()
            message = "Синхронизация запущена"
    return {"ok": True, "message": message, "autostart": problem}
````

- [ ] **Step 6: Подключить адреса в сервере**

````diff
diff --git a/brain/server.py b/brain/server.py
index 2a94851..c18e13a 100644
--- a/brain/server.py
+++ b/brain/server.py
@@ -24,7 +24,7 @@ from pathlib import Path
 from typing import Optional, Tuple
 from urllib.parse import parse_qs, unquote, urlsplit
 
-from . import base_views, dashboard, db, folders, graph_views, topic_views, views
+from . import base_views, config, dashboard, db, folders, graph_views, setup_views, topic_views, views
 
 DIST = Path(__file__).resolve().parent / "app" / "dist"
 DEFAULT_PORT = 8787
@@ -164,6 +164,8 @@ class Handler(BaseHTTPRequestHandler):
         def q(name: str) -> str:
             return (query.get(name) or [""])[0]
 
+        if path == "/api/setup" or path.startswith("/api/setup/"):
+            return self.api_setup(method, path)
         conn = self.app.connect()
         try:
             if method == "GET" and path == "/api/home":
@@ -171,7 +173,7 @@ class Handler(BaseHTTPRequestHandler):
             if method == "GET" and path == "/api/status":
                 # Интерфейс спрашивает раз в 30 секунд: заодно пересчитываем темы, если прошла синхронизация.
                 self.app.similar.warm(self.app.connect, self.app.cfg)
-                return views.sync_state(conn, self.app.cfg)
+                return dict(views.sync_state(conn, self.app.cfg), setup_needed=setup_views.needed())
             if method == "GET" and path == "/api/search":
                 return views.search(conn, self.app.cfg, q("q"), atom_type=q("type") or None,
                                     days=_int(q("days"), "days"), source=q("source") or None,
@@ -199,6 +201,28 @@ class Handler(BaseHTTPRequestHandler):
         finally:
             conn.close()
 
+    # Экран «Настройка». Источник в адресе — ключ из connectors.ALL.
+    def api_setup(self, method: str, path: str) -> dict:
+        if method == "GET" and path == "/api/setup":
+            return setup_views.state()
+        m = re.fullmatch(r"/api/setup/sources/([a-z_]+)(/check)?", path)
+        if method != "POST" or not (m or path in ("/api/setup/model", "/api/setup/autostart",
+                                                  "/api/setup/knowledge", "/api/setup/finish")):
+            raise ApiError(404, "Нет такого адреса")
+        try:
+            if m and m.group(2):
+                result = setup_views.check_source(m.group(1))
+            elif m:
+                result = setup_views.save_source(m.group(1), self.read_json())
+            else:
+                step = {"/api/setup/model": setup_views.save_model, "/api/setup/autostart": setup_views.set_autostart,
+                        "/api/setup/knowledge": setup_views.save_knowledge, "/api/setup/finish": setup_views.finish}
+                result = step[path](self.read_json())
+        except RuntimeError as exc:  # launchd или связка ключей отказали: причину показать в карточке шага
+            raise ApiError(409, str(exc))
+        self.app.cfg = config.load()  # источники, модель и слой знаний поменялись — без перезапуска сервера
+        return result
+
     # Раздел «Проекты»: темы, их правка и привязка папок. Имя темы и ключ папки в адресе — encodeURIComponent.
     TOPIC_EDITS = {"rename": (topic_views.rename_topic, "name"), "parent": (topic_views.set_parent, "parent"),
                    "kind": (topic_views.set_kind, "kind"), "merge": (topic_views.merge, "into")}
````

- [ ] **Step 7: Тесты проходят**

Run: `/usr/bin/python3 -m unittest discover -s tests -p test_setup_views.py`
Expected: `Ran 15 tests`, `OK`.

Run: `/usr/bin/python3 -m unittest discover -s tests`
Expected: `Ran 412 tests`, `OK`.

- [ ] **Step 8: Commit**

```bash
git add brain/setup_views.py brain/base_views.py brain/server.py tests/test_setup_views.py tests/test_server.py
git commit -m "feat: адреса экрана «Настройка» — /api/setup, модель, источники, автозапуск, слой знаний, завершение

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 5: Экран «Настройка» в панели

**Files:**
- Modify: `tests/app_fixture.py` (режим `setup` — первый запуск с подменами), `brain/app/tests/smoke.mjs` (сценарий первого запуска)
- Modify: `brain/app/src/api.ts`, `brain/app/src/route.ts`
- Create: `brain/app/src/components/SetupParts.tsx`, `brain/app/src/components/ModelStep.tsx`, `brain/app/src/components/SourcesStep.tsx`, `brain/app/src/pages/SetupPage.tsx`, `brain/app/src/styles/setup.css`
- Modify: `brain/app/src/main.tsx`, `brain/app/src/components/Shell.tsx`, `brain/app/src/App.tsx`
- Modify: `brain/app/dist/*` (сборка)

**Interfaces:**
- Consumes: адреса и форма ответа `GET /api/setup` (Task 4); `setup_needed` в `/api/status`.
- Produces:
  - `api.ts`: типы `Check`, `SetupField`, `SetupSource`, `SetupProvider`, `SetupModel`, `SetupState`, `SourcePayload`; `Sync.setup_needed: boolean`; вызовы `api.setup()`, `api.setupModel({base_url, model, api_key?})`, `api.setupSource(name, SourcePayload)`, `api.setupAutostart(on)`, `api.setupKnowledge({enabled, owner})`, `api.setupFinish({sources, autostart})`.
  - `route.ts`: страница `{ page: "setup" }` ↔ `#setup`.
  - `SetupParts.tsx`: `type StepMark = "done" | "skip" | "need" | "opt"`, `SetupStep`, `CopyButton`, `CheckResult`, `SavedSecret`.
  - `ModelStep.tsx`: `SIMPLECLAW`, `modelReady(model: SetupModel): boolean`, `ModelStep({model, mark, onSaved(model, check)})`.
  - `SourcesStep.tsx`: `ready(s: SetupSource): boolean`, `SourcesStep({sources, on, first, onSaved, onToggle})`.
  - `SetupPage({notify, onStep(step), onDone})`.
  - Селекторы для проверки: `#mkey`, `#mcheck`, `#murl`, `#mname`, `[data-src=<источник>]`, `#f-<источник>-<поле>`, `#mcpcode`, `#autostate`, `#owner`, `#finish`, `#sbstep`.
  - `tests/app_fixture.py <папка> setup` — первый запуск: `config.json` с `setup.done = false`, ключ модели принимается только `sk-test`, связка ключей, Telegram, `launchctl` и синхронизация подменены.

- [ ] **Step 1: Режим первого запуска в тестовой базе**

````diff
diff --git a/tests/app_fixture.py b/tests/app_fixture.py
index c13fb97..a2123d0 100644
--- a/tests/app_fixture.py
+++ b/tests/app_fixture.py
@@ -1,20 +1,71 @@
 """Тестовая база без личных данных и сервер панели для сквозной проверки в браузере.
 
-Запуск: app_fixture.py <папка>. Первой строкой печатает JSON с адресом входа и работает, пока не остановят.
+Запуск: app_fixture.py <папка> [setup]. Первой строкой печатает JSON с адресом входа и работает, пока не остановят.
+С setup — первый запуск: настройка не пройдена, связка ключей, провайдер модели, Telegram, launchd
+и синхронизация подменены, в сеть и в настоящую связку ключей проверка не ходит.
 """
 import json
+import os
 import sys
 from datetime import datetime, timedelta, timezone
 from pathlib import Path
 
 sys.path.insert(0, str(Path(__file__).resolve().parent))
 from test_views import card, make_cfg, record
-from brain import db, facts, projects, server
+from brain import base_views, config, db, facts, llm_settings, projects, secret_store, server, setup_views
 from brain.connectors.base import Record
+from brain.connectors.github import GitHubConnector
+from brain.connectors.telegram import TelegramConnector
 
 out = Path(sys.argv[1])
 out.mkdir(parents=True, exist_ok=True)
-cfg = make_cfg(out)
+os.environ["BRAIN_CONFIG"] = str(out / "config.json")
+
+
+def fake_first_run() -> None:
+    """Подмены для сценария первого запуска; всё живёт в этом процессе, рядом с сервером."""
+    (out / "claude" / "p").mkdir(parents=True, exist_ok=True)
+    (out / "claude" / "p" / "a.jsonl").write_text("{}\n")
+    config.write_raw({"setup": {"done": False}, "db_path": str(out / "brain.db"), "inbox": str(out / "inbox"),
+                      "sources": {"claude_code": {"roots": [str(out / "claude")]},
+                                  "codex": {"roots": [str(out / "codex")]},
+                                  "kimi": {"roots": [str(out / "kimi")]}}})
+    keychain = {}
+    secret_store.put = lambda service, account, secret, command=None: keychain.update(
+        {(service, account): secret_store.check_secret(secret)})
+    secret_store.exists = lambda service, account, command=None: (service, account) in keychain
+
+    def get(service, account, command=None):
+        if (service, account) not in keychain:
+            raise RuntimeError("нет пароля в связке ключей")
+        return keychain[(service, account)]
+
+    secret_store.get = get
+
+    def models(payload):  # провайдер «принимает» только ключ sk-test, и только из связки ключей
+        settings = llm_settings.candidate(payload, llm_settings.read_raw())
+        if llm_settings.api_key(settings) != "sk-test":
+            raise RuntimeError("Провайдер вернул HTTP 401. Проверь API-ключ.")
+        return {"models": ["gpt-6-luna"]}
+
+    llm_settings.models = models
+    GitHubConnector.detect = lambda self: None
+    TelegramConnector.page = lambda self, channel, before: {"posts": [1], "title": "Мой канал"}
+    autostart = {"on": False}
+    setup_views.autostart.enabled = lambda: autostart["on"]
+    setup_views.autostart.status = lambda: "автозапуск включён" if autostart["on"] else "автозапуск выключен"
+    setup_views.autostart.enable = lambda root=None: autostart.update(on=True) or "синхронизация каждые 15 минут"
+    setup_views.autostart.disable = lambda: autostart.update(on=False) or "автозапуск выключен"
+    base_views.start_sync = lambda cfg: "Синхронизация запущена"
+    setup_views.spawn_sync = lambda: None
+
+
+if sys.argv[2:] == ["setup"]:
+    fake_first_run()
+    cfg = config.load()
+else:
+    (out / "config.json").write_text("{}")  # настройка пройдена: панель открывается сразу
+    cfg = make_cfg(out)
 projects.configure(cfg)
 conn = db.connect(cfg["db_path"])
 now = datetime.now(timezone.utc).replace(microsecond=0)
````

- [ ] **Step 2: Сценарий первого запуска**

````diff
diff --git a/brain/app/tests/smoke.mjs b/brain/app/tests/smoke.mjs
index f424eda..cf0592c 100644
--- a/brain/app/tests/smoke.mjs
+++ b/brain/app/tests/smoke.mjs
@@ -1,8 +1,8 @@
 // Сквозная проверка панели на тестовой базе: вход, показатели, поиск с фильтром, карточка записи, «Готово» и «Вернуть»,
-// «Проекты», «База» и «Граф».
+// «Проекты», «База», «Граф» и первый запуск с экраном «Настройка».
 import assert from "node:assert/strict";
 import { spawn } from "node:child_process";
-import { mkdtemp, rm } from "node:fs/promises";
+import { mkdtemp, readFile, rm } from "node:fs/promises";
 import { tmpdir } from "node:os";
 import { dirname, join, resolve } from "node:path";
 import { createInterface } from "node:readline";
@@ -10,14 +10,21 @@ import { fileURLToPath } from "node:url";
 import { chromium } from "playwright";
 
 const root = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
-const out = await mkdtemp(join(tmpdir(), "brain-app-test-"));
-const server = spawn(process.env.PYTHON || "/usr/bin/python3", [join(root, "tests/app_fixture.py"), out],
-  { cwd: root, stdio: ["ignore", "pipe", "inherit"] });
-const firstLine = await new Promise((ok, fail) => {
-  createInterface({ input: server.stdout }).once("line", ok);
-  server.once("exit", (code) => fail(new Error(`сервер завершился с кодом ${code}`)));
-});
-const { url } = JSON.parse(firstLine);
+// Тестовый сервер панели в своей папке; mode "setup" — первый запуск с подменёнными связкой ключей и провайдером.
+async function start(mode) {
+  const dir = await mkdtemp(join(tmpdir(), "brain-app-test-"));
+  const proc = spawn(process.env.PYTHON || "/usr/bin/python3", [join(root, "tests/app_fixture.py"), dir, ...mode],
+    { cwd: root, stdio: ["ignore", "pipe", "inherit"] });
+  const line = await new Promise((ok, fail) => {
+    createInterface({ input: proc.stdout }).once("line", ok);
+    proc.once("exit", (code) => fail(new Error(`сервер завершился с кодом ${code}`)));
+  });
+  return { dir, proc, url: JSON.parse(line).url };
+}
+
+const main = await start([]);
+const firstRun = await start(["setup"]);
+const { url } = main;
 const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || "chrome", headless: true });
 const failures = [];
 
@@ -27,7 +34,7 @@ try {
   await ctx.route(/^https:\/\/fonts\./, (route) => route.fulfill({ contentType: "text/css", body: "" }));
   const page = await ctx.newPage();
   page.on("pageerror", (error) => failures.push(error.stack));
-  // 409 сценарий вызывает сам (синхронизация «не установлена»): браузер пишет такой ответ в консоль как ошибку.
+  // 409 сценарий вызывает сам (фоновая синхронизация выключена): браузер пишет такой ответ в консоль как ошибку.
   page.on("console", (message) => {
     if (message.type() === "error" && !/status of 409/.test(message.text())) failures.push(message.text());
   });
@@ -108,10 +115,10 @@ try {
   assert.match(decodeURIComponent(page.url()), /#base\?q=субтитры&type=todo$/);
   await page.route("**/api/sync", (route) => route.fulfill({
     status: 409, contentType: "application/json",
-    body: JSON.stringify({ error: "Синхронизация по расписанию не установлена. Запусти в терминале: brain sync" }),
+    body: JSON.stringify({ error: "Фоновая синхронизация выключена. Включи её в Настройках или запусти в терминале: brain sync" }),
   }));
   await page.locator("#syncbtn").click();
-  await page.locator(".toast", { hasText: "не установлена" }).waitFor();
+  await page.locator(".toast", { hasText: "Фоновая синхронизация выключена" }).waitFor();
   assert.equal(await page.locator("#syncbtn").isEnabled(), true);
 
   // «Граф»: карта, тема из поиска раскрывает записи, запись и «Назад», карточка, «Все записи», фильтр источника.
@@ -165,10 +172,62 @@ try {
   await page.locator("#feed .rcard").first().waitFor();
   assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 375);
 
+  // Первый запуск: вместо разделов — «Настройка», ключ модели уходит в связку ключей, Claude Code найден,
+  // Telegram с каналом проверяется, «Готово» ведёт в «Базу», дальше экран открывается как «Настройки».
+  const setupCtx = await browser.newContext({ viewport: { width: 1280, height: 900 } });
+  await setupCtx.route(/^https:\/\/fonts\./, (route) => route.fulfill({ contentType: "text/css", body: "" }));
+  const sp = await setupCtx.newPage();
+  sp.on("pageerror", (error) => failures.push(error.stack));
+  await sp.goto(firstRun.url);
+  await sp.locator("h1", { hasText: "Настроим второй мозг" }).waitFor();
+  assert.match(sp.url(), /#setup$/);
+  assert.match(await sp.locator("#sbstep").innerText(), /шаг 1 из 5/);
+  assert.equal(await sp.locator(".lg-sidebar-menu-button").count(), 0, "разделы спрятаны до конца настройки");
+  await sp.goto(new URL(firstRun.url).origin + "/#base");
+  await sp.waitForURL(/#setup$/);
+
+  await sp.locator("#mkey").fill("sk-wrong");
+  await sp.locator("#mcheck").click();
+  await sp.locator("#s-model .su-res.bad", { hasText: "HTTP 401" }).waitFor();
+  await sp.locator("#s-model .su-saved button", { hasText: "Заменить" }).click();
+  await sp.locator("#mkey").fill("sk-test");
+  await sp.locator("#mcheck").click();
+  await sp.locator("#s-model .su-res.ok", { hasText: "ключ работает" }).waitFor();
+  await sp.locator("#s-model .pill.ok", { hasText: "готово" }).waitFor();
+
+  await sp.locator('[data-src="claude_code"] .d.found', { hasText: "1 разговор" }).waitFor();
+  assert.equal(await sp.locator('[data-src="claude_code"] [role=switch]').getAttribute("aria-checked"), "true");
+  await sp.locator('[data-src="telegram"] [role=switch]').click();
+  await sp.locator("#f-telegram-channels").fill("@mychannel");
+  await sp.locator('[data-src="telegram"] button', { hasText: "Проверить" }).click();
+  await sp.locator('[data-src="telegram"] .su-res.ok', { hasText: "Мой канал" }).waitFor();
+  assert.match(await sp.locator("#sbstep").innerText(), /всё готово/);
+  assert.match(await sp.locator(".su-finish .sum").innerText(), /2 источника · модель готова/);
+  const saved = await readFile(join(firstRun.dir, "config.json"), "utf8");
+  assert.doesNotMatch(saved, /sk-test|sk-wrong/, "ключ не попал в config.json");
+
+  await sp.setViewportSize({ width: 375, height: 812 });
+  assert.equal(await sp.evaluate(() => document.documentElement.scrollWidth), 375);
+  await sp.setViewportSize({ width: 1280, height: 900 });
+
+  await sp.locator("#finish").click();
+  await sp.waitForURL(/#base$/);
+  await sp.locator(".toast", { hasText: "Синхронизация запущена" }).waitFor();
+  const done = JSON.parse(await readFile(join(firstRun.dir, "config.json"), "utf8"));
+  assert.deepEqual(done.setup, { done: true });
+  assert.equal(done.sources.telegram.enabled, true);
+  assert.equal(done.sources.codex.enabled, false);
+  await sp.locator(".lg-sidebar-menu-button", { hasText: "Настройки" }).click();
+  await sp.locator("h1", { hasText: /^Настройки$/ }).waitFor();
+  assert.equal(await sp.locator('[data-src="telegram"] [role=switch]').getAttribute("aria-checked"), "true");
+  assert.equal(await sp.locator(".su-finish").count(), 0, "в «Настройках» плашки «Готово» нет");
+
   assert.deepEqual(failures, []);
   console.log("ok");
 } finally {
   await browser.close();
-  server.kill();
-  await rm(out, { recursive: true, force: true });
+  for (const run of [main, firstRun]) {
+    run.proc.kill();
+    await rm(run.dir, { recursive: true, force: true });
+  }
 }
````

- [ ] **Step 3: Убедиться, что сценарий падает**

Run: `cd brain/app && npm run test:smoke`
Expected: `TimeoutError: locator.waitFor: Timeout 30000ms exceeded` на ожидании `h1` «Настроим второй мозг».

- [ ] **Step 4: Типы и вызовы API, маршрут**

`brain/app/src/api.ts`:

````diff
diff --git a/brain/app/src/api.ts b/brain/app/src/api.ts
index dc0d545..b54cafd 100644
--- a/brain/app/src/api.ts
+++ b/brain/app/src/api.ts
@@ -17,6 +17,7 @@ export type Sync = {
   progress: { done: number; total: number; current: string | null } | null;
   errors: { source: string; error: string }[];
   sources: string[];
+  setup_needed: boolean;
 };
 export type Home = {
   generated_at: string;
@@ -100,6 +101,31 @@ export type GraphData = {
   pairs: [number, number, number][];                       // id, id, сходство
 };
 
+// Экран «Настройка» (brain/setup_views.py). Секреты сервер не возвращает: только «сохранён» или нет.
+export type Check = { ok: boolean; text: string; command?: string };
+export type SetupField = {
+  key: string; label: string; kind: "text" | "list" | "secret"; help: string; required: boolean;
+  value?: string | string[]; saved?: boolean;
+};
+export type SetupSource = {
+  source: string; title: string; enabled: boolean; detect: string | null; need: string; help: string; fields: SetupField[];
+};
+export type SetupProvider = {
+  name: string; base_url: string; model: string; custom: boolean; requires_key: boolean; has_key: boolean;
+};
+export type SetupModel = {
+  provider: string; base_url: string; model: string; has_key: boolean; configured: boolean; providers: SetupProvider[];
+};
+export type SetupState = {
+  needed: boolean; done: boolean; model: SetupModel; sources: SetupSource[];
+  mcp: { command: string; claude_code: string; codex: string; claude_desktop: string };
+  autostart: { on: boolean; status: string };
+  knowledge: { enabled: boolean; owner: string };
+};
+export type SourcePayload = {
+  enabled: boolean; fields?: Record<string, string>; secrets?: Record<string, string>; force?: boolean;
+};
+
 export class ApiError extends Error {
   status: number;
   constructor(status: number, message: string) {
@@ -156,6 +182,16 @@ export const api = {
   sources: () => request<Sources>("/api/sources"),
   startSync: () => post<{ ok: boolean; message: string }>("/api/sync", {}),
   graph: () => request<GraphData>("/api/graph"),
+  setup: () => request<SetupState>("/api/setup"),
+  setupModel: (body: { base_url: string; model: string; api_key?: string }) =>
+    post<{ model: SetupModel; check: Check }>("/api/setup/model", body),
+  setupSource: (name: string, body: SourcePayload) =>
+    post<{ source: SetupSource; check: Check | null }>(`/api/setup/sources/${name}`, body),
+  setupAutostart: (on: boolean) => post<{ on: boolean; status: string; message: string }>("/api/setup/autostart", { on }),
+  setupKnowledge: (body: { enabled: boolean; owner: string }) =>
+    post<{ enabled: boolean; owner: string }>("/api/setup/knowledge", body),
+  setupFinish: (body: { sources: Record<string, boolean>; autostart: boolean }) =>
+    post<{ ok: boolean; message: string; autostart: string | null }>("/api/setup/finish", body),
 };
 
 function feedQuery(f: BaseFilters, extra: Record<string, number> = {}): string {
````

`brain/app/src/route.ts`:

````diff
diff --git a/brain/app/src/route.ts b/brain/app/src/route.ts
index 59ad3a9..31ec1ae 100644
--- a/brain/app/src/route.ts
+++ b/brain/app/src/route.ts
@@ -1,5 +1,6 @@
 // Адрес страницы — в хеше: пусто или #?q=… — «Сегодня», #projects — список тем, #topic/<имя> — тема,
 // #base?type=…&topic=… — «База» с фильтрами ленты, #graph?mode=all&node=t:<тема>&days=31&off=notion — «Граф».
+// #setup — «Настройка» (первый запуск и «Настройки» потом).
 // ?record=<id> открывает карточку записи поверх любой страницы.
 export type BaseFilters = { q: string; topic: string; days: number; type: string; source: string; status: string };
 export const NO_FILTERS: BaseFilters = { q: "", topic: "", days: 0, type: "", source: "", status: "" };
@@ -8,7 +9,7 @@ export type GraphState = { mode: "map" | "all"; node: string; days: number; off:
 export const GRAPH_DAYS = [365, 91, 31];
 export type Page =
   | { page: "home"; q: string } | { page: "projects" } | { page: "topic"; name: string }
-  | { page: "base"; filters: BaseFilters } | { page: "graph"; graph: GraphState };
+  | { page: "base"; filters: BaseFilters } | { page: "graph"; graph: GraphState } | { page: "setup" };
 export type Route = Page & { record: number | null };
 
 export function parseHash(hash: string): Route {
@@ -20,6 +21,7 @@ export function parseHash(hash: string): Route {
   const params = new URLSearchParams(cut < 0 ? "" : raw.slice(cut + 1));
   const record = /^\d+$/.test(params.get("record") ?? "") ? Number(params.get("record")) : null;
   if (path === "projects") return { page: "projects", record };
+  if (path === "setup") return { page: "setup", record };
   if (path === "base") {
     const get = (k: string) => params.get(k) ?? "";
     const days = Number(get("days"));
@@ -54,7 +56,7 @@ export function toHash(page: Page, record: number | null = null): string {
     if (g.off.length) params.set("off", g.off.join(","));
   }
   if (record !== null) params.set("record", String(record));
-  const path = page.page === "projects" ? "projects" : page.page === "topic" ? `topic/${encodeURIComponent(page.name)}`
+  const path = page.page === "projects" || page.page === "setup" ? page.page : page.page === "topic" ? `topic/${encodeURIComponent(page.name)}`
     : page.page === "base" ? "base" : page.page === "graph" ? "graph" : "";
   const query = params.toString();
   return `#${path}${query ? `?${query}` : ""}`;
@@ -66,6 +68,7 @@ export function pageOf(route: Route): Page {
   if (route.page === "topic") return { page: "topic", name: route.name };
   if (route.page === "base") return { page: "base", filters: route.filters };
   if (route.page === "graph") return { page: "graph", graph: route.graph };
+  if (route.page === "setup") return { page: "setup" };
   return { page: "projects" };
 }
 
````

- [ ] **Step 5: Общие части шагов**

Создать `brain/app/src/components/SetupParts.tsx`:

````tsx
// Общие части экрана «Настройка»: карточка шага, результат проверки, сохранённый секрет, «Скопировать».
import { useState, type ReactNode } from "react";
import type { Check } from "../api";

export type StepMark = "done" | "skip" | "need" | "opt";
const MARKS: Record<StepMark, [string, string]> = {
  done: ["готово", "ok"], skip: ["пропущено", ""], need: ["нужно действие", "soft"], opt: ["по желанию", ""],
};

export function SetupStep({ n, id, title, mark, lead, children }: {
  n: number; id: string; title: ReactNode; mark: StepMark; lead?: string; children: ReactNode;
}) {
  const [label, tone] = MARKS[mark];
  return (
    <section className={`su-step glass${mark === "done" ? " done" : ""}`} id={id}>
      <div className="su-head">
        <span className="su-n">{n}</span>
        <h2>{title}</h2>
        <span className={`pill ${tone}`}>{label}</span>
      </div>
      {lead && <p className="su-lead">{lead}</p>}
      <div className="su-body">{children}</div>
    </section>
  );
}

export function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  const copy = () => {
    navigator.clipboard.writeText(text).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1400);
    }).catch(() => undefined);
  };
  return <button className="btn sm" type="button" onClick={copy}>{copied ? "Скопировано" : "Скопировать"}</button>;
}

// «✓ …» или «✕ причина»; у ошибки связки ключей — ручная команда, у ошибки проверки — действия.
export function CheckResult({ check, actions }: { check: Check | null; actions?: ReactNode }) {
  if (!check) return null;
  return (
    <div className={`su-res ${check.ok ? "ok" : "bad"}`} role="status">
      <div className="su-res-line">
        <span>{check.ok ? "✓" : "✕"} {check.text}</span>
        {!check.ok && actions && <span className="su-acts">{actions}</span>}
      </div>
      {check.command && (
        <div className="su-cmd"><code>{check.command}</code><CopyButton text={check.command} /></div>
      )}
    </div>
  );
}

export function SavedSecret({ text, onReplace }: { text: string; onReplace: () => void }) {
  return (
    <div className="su-saved grow">
      <span>🔒 {text}</span>
      <button type="button" onClick={onReplace}>Заменить</button>
    </div>
  );
}
````

- [ ] **Step 6: Шаг «Модель»**

Создать `brain/app/src/components/ModelStep.tsx`:

````tsx
// Шаг 1 «Модель для пересказов»: SimpleClaw по умолчанию, ключ — в связку ключей, проверка списком моделей.
import { useState } from "react";
import { api, type Check, type SetupModel } from "../api";
import { CheckResult, SavedSecret, SetupStep, type StepMark } from "./SetupParts";

export const SIMPLECLAW = "https://simple-claw.ru/v1";
const DEFAULT_MODEL = "gpt-6-luna";
const OWN = "own"; // «Свой адрес»: OpenAI-совместимый API

// Модель выбрана, и ключ есть там, где провайдер без него не работает.
export function modelReady(model: SetupModel): boolean {
  const current = model.providers.find((p) => p.base_url === model.base_url);
  return model.configured && (model.has_key || !current?.requires_key);
}

// mark считает страница: ключ сохранён, но проверка не прошла — шаг ещё не готов.
export function ModelStep({ model, mark, onSaved }: {
  model: SetupModel; mark: StepMark; onSaved: (model: SetupModel, check: Check) => void;
}) {
  const builtins = model.providers.filter((p) => !p.custom);
  const startsBuiltin = builtins.some((p) => p.base_url === model.base_url);
  const [choice, setChoice] = useState(startsBuiltin ? model.base_url : OWN);
  const [ownUrl, setOwnUrl] = useState(startsBuiltin ? "" : model.base_url);
  const [name, setName] = useState(model.model);
  const [key, setKey] = useState("");
  const [replace, setReplace] = useState(false);
  const [check, setCheck] = useState<Check | null>(null);
  const [busy, setBusy] = useState(false);

  const url = choice === OWN ? ownUrl.trim() : choice;
  const provider = model.providers.find((p) => p.base_url === url);
  const requiresKey = provider?.requires_key ?? false;
  const hasKey = provider?.has_key ?? false;
  const showInput = !hasKey || replace;
  const simple = url === SIMPLECLAW;

  const pick = (value: string) => {
    setChoice(value);
    const next = model.providers.find((p) => p.base_url === value);
    setName(next?.model || (value === SIMPLECLAW ? DEFAULT_MODEL : ""));
    setKey("");
    setReplace(false);
    setCheck(null);
  };
  const save = async () => {
    setBusy(true);
    setCheck(null);
    try {
      const secret = key.trim();
      const result = await api.setupModel({ base_url: url, model: name.trim(), ...(secret ? { api_key: secret } : {}) });
      setCheck(result.check);
      setKey("");
      setReplace(false);
      onSaved(result.model, result.check);
    } catch (e) {
      setCheck({ ok: false, text: (e as Error).message });
    } finally {
      setBusy(false);
    }
  };
  const canSave = !busy && !!url && !!name.trim() && (!requiresKey || hasKey || !!key.trim());

  return (
    <SetupStep n={1} id="s-model" title="Модель для пересказов" mark={mark}
      lead="Модель пересказывает записи: название, суть, ключевые слова. Без неё поиск идёт по сырому тексту, а граф — без связей.">
      {simple && (
        <div className="su-provider">
          <b>SimpleClaw</b><span>доступ к моделям за рубли и без VPN</span><span className="hint">модель {name || "—"}</span>
        </div>
      )}
      <div className="su-field">
        <label htmlFor="mkey">Ключ API {provider?.name ?? "провайдера"}{requiresKey ? "" : " · необязательно"}</label>
        <div className="su-row">
          {showInput ? (
            <input id="mkey" className="su-inp mono grow" type="password" autoComplete="off" value={key}
              placeholder={simple ? "sk-…" : ""} onChange={(e) => setKey(e.target.value)} />
          ) : (
            <SavedSecret text="ключ сохранён в связке ключей" onReplace={() => setReplace(true)} />
          )}
          <button className="btn" id="mcheck" type="button" disabled={!canSave} onClick={save}>
            {busy ? "Проверяю…" : "Проверить"}
          </button>
        </div>
        {simple && (
          <small><a className="su-link" href="https://simple-claw.ru" target="_blank" rel="noreferrer">Где взять ключ</a></small>
        )}
      </div>
      <CheckResult check={check} />
      <div className="su-privacy">
        <span aria-hidden="true">ⓘ</span>
        {simple ? (
          <div>
            Текст записей — твоя переписка, письма, разговоры с ИИ — уходит на пересказ в SimpleClaw, а оттуда внешним
            поставщикам моделей.
            <details>
              <summary>Что именно и куда</summary>
              <ul>
                <li>Отправляется только текст записи и просьба пересказать; база остаётся на этом компьютере.</li>
                <li>Запросы SimpleClaw идут через сервер в Эстонии к поставщикам моделей.</li>
                <li>Без модели поиск работает по сырому тексту — этот шаг можно пропустить.</li>
              </ul>
            </details>
          </div>
        ) : (
          <div>Текст записей уходит на пересказ провайдеру {provider?.name ?? "по этому адресу"}; база остаётся на этом компьютере.</div>
        )}
      </div>
      <details className="su-more" open={!simple}>
        <summary>Другой провайдер</summary>
        <div className="seg su-seg" role="group" aria-label="Провайдер">
          {builtins.map((p) => (
            <button key={p.base_url} type="button" aria-pressed={choice === p.base_url} onClick={() => pick(p.base_url)}>{p.name}</button>
          ))}
          <button type="button" aria-pressed={choice === OWN} onClick={() => pick(OWN)}>Свой адрес</button>
        </div>
        {choice === OWN && (
          <div className="su-field">
            <label htmlFor="murl">Адрес API</label>
            <input id="murl" className="su-inp mono" value={ownUrl} placeholder="http://localhost:1234/v1"
              onChange={(e) => setOwnUrl(e.target.value)} />
          </div>
        )}
        <div className="su-field">
          <label htmlFor="mname">Модель</label>
          <input id="mname" className="su-inp mono" value={name} onChange={(e) => setName(e.target.value)} />
        </div>
      </details>
    </SetupStep>
  );
}
````

- [ ] **Step 7: Шаг «Источники»**

Создать `brain/app/src/components/SourcesStep.tsx`:

````tsx
// Шаг 2 «Источники»: карточка на источник — переключатель, что найдено на компьютере, поля и проверка.
// Первый запуск: переключатели копятся до «Готово», источник с полями сохраняется «Проверить».
// «Настройки» потом: каждое изменение сохраняется сразу.
import { useState } from "react";
import { Switch } from "glisse";
import { api, type Check, type SetupField, type SetupSource, type SourcePayload } from "../api";
import { plural } from "../format";
import { CheckResult, SavedSecret, SetupStep } from "./SetupParts";

const hasBody = (s: SetupSource) => s.fields.length > 0 || !!s.help;
const filled = (f: SetupField) => (Array.isArray(f.value) ? f.value.length > 0 : !!f.value);

// Источник можно забирать: обязательные поля заполнены и секреты лежат в связке ключей.
export function ready(s: SetupSource): boolean {
  return s.fields.every((f) => (f.kind === "secret" ? !!f.saved : !f.required || filled(f)));
}

function SourceCard({ source, on, first, onToggle, onSaved }: {
  source: SetupSource; on: boolean; first: boolean;
  onToggle: (on: boolean) => void; onSaved: (source: SetupSource) => void;
}) {
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState<Record<string, string>>(() => Object.fromEntries(source.fields
    .filter((f) => f.kind !== "secret")
    .map((f) => [f.key, Array.isArray(f.value) ? f.value.join(", ") : f.value ?? ""])));
  const [secrets, setSecrets] = useState<Record<string, string>>({});
  const [replace, setReplace] = useState<Record<string, boolean>>({});
  const [check, setCheck] = useState<Check | null>(null);
  const [busy, setBusy] = useState(false);
  const body = hasBody(source);

  const send = async (payload: SourcePayload) => {
    setBusy(true);
    try {
      const result = await api.setupSource(source.source, payload);
      setCheck(result.check);
      setSecrets({});
      setReplace({});
      onSaved(result.source);
    } catch (e) {
      setCheck({ ok: false, text: (e as Error).message });
    } finally {
      setBusy(false);
    }
  };
  const verify = (force = false) => {
    const typed = Object.fromEntries(Object.entries(secrets).filter(([, v]) => v.trim()));
    void send({ enabled: true, fields: draft, secrets: typed, force });
  };
  const toggle = (next: boolean) => {
    onToggle(next);
    setOpen(next && body);
    setCheck(null);
    // Источник без полей в «Настройках» включается и проверяется сразу; выключение сохраняется всегда сразу.
    if (!first && (!next || source.fields.length === 0)) void send({ enabled: next });
  };

  const status = source.detect
    ? <span className="d found">{source.detect}</span>
    : <span className={`d${source.need === "не найдено" ? "" : " need"}`}>{source.need === "не найдено" ? "не найдено на этом Mac" : source.need}</span>;

  return (
    <div className={`su-src${on ? " on" : ""}${open ? " open" : ""}`} data-src={source.source}>
      <div className="su-src-head">
        <Switch aria-label={source.title} checked={on} onCheckedChange={toggle} />
        <div><div className="t">{source.title}</div>{status}</div>
        <span className="sp" />
        {on && body && !open && (
          <button className="btn ghost sm" type="button" onClick={() => setOpen(true)}>
            {check?.ok ? "✓ проверено" : ready(source) || source.fields.length === 0 ? "Подробнее" : "Настроить"}
          </button>
        )}
      </div>
      {open && (
        <div className="su-src-body">
          {source.help && <p className="su-howto">{source.help}</p>}
          {source.fields.map((f) => {
            const id = `f-${source.source}-${f.key}`;
            if (f.kind === "secret") {
              return (
                <div className="su-field" key={f.key}>
                  <label htmlFor={id}>{f.label}</label>
                  {f.saved && !replace[f.key] ? (
                    <SavedSecret text="сохранён в связке ключей" onReplace={() => setReplace({ ...replace, [f.key]: true })} />
                  ) : (
                    <input id={id} className="su-inp mono" type="password" autoComplete="off" value={secrets[f.key] ?? ""}
                      onChange={(e) => setSecrets({ ...secrets, [f.key]: e.target.value })} />
                  )}
                  {f.help && <small>{f.help}</small>}
                </div>
              );
            }
            return (
              <div className="su-field" key={f.key}>
                <label htmlFor={id}>{f.label}{f.required ? "" : " · необязательно"}</label>
                <input id={id} className={`su-inp${f.kind === "list" ? " mono" : ""}`} value={draft[f.key] ?? ""}
                  onChange={(e) => setDraft({ ...draft, [f.key]: e.target.value })} />
                {f.help && <small>{f.help}</small>}
              </div>
            );
          })}
          <div className="su-row">
            {(source.fields.length > 0 || !first) && (
              <button className="btn" type="button" disabled={busy} onClick={() => verify()}>{busy ? "Проверяю…" : "Проверить"}</button>
            )}
            <button className="btn ghost" type="button" onClick={() => setOpen(false)}>Свернуть</button>
          </div>
          <CheckResult check={check} actions={<>
            <button type="button" onClick={() => verify()}>Повторить</button>
            <button type="button" onClick={() => verify(true)}>Включить всё равно</button>
          </>} />
        </div>
      )}
    </div>
  );
}

export function SourcesStep({ sources, on, first, onToggle, onSaved }: {
  sources: SetupSource[]; on: Record<string, boolean>; first: boolean;
  onToggle: (name: string, on: boolean) => void; onSaved: (source: SetupSource) => void;
}) {
  const count = sources.filter((s) => on[s.source] && ready(s)).length;
  return (
    <SetupStep n={2} id="s-src" title="Источники" mark={count > 0 ? "done" : "need"}
      lead="Откуда собирать историю. Найденное на этом Mac уже отмечено. Выключить источник можно в любой момент — собранные записи останутся.">
      <p className="su-count hint">{count ? `${count} ${plural(count, ["источник включён", "источника включено", "источников включено"])}` : "Пока ничего не включено"}</p>
      <div className="su-srcs">
        {sources.map((s) => (
          <SourceCard key={s.source} source={s} on={!!on[s.source]} first={first}
            onToggle={(next) => onToggle(s.source, next)} onSaved={onSaved} />
        ))}
      </div>
    </SetupStep>
  );
}
````

- [ ] **Step 8: Страница «Настройка»**

Создать `brain/app/src/pages/SetupPage.tsx`:

````tsx
// «Настройка»: первый запуск (пять шагов и «Готово — забрать данные») и «Настройки» потом (сохраняется сразу).
// Спека: docs/superpowers/specs/2026-12-03-setup-in-panel-design.md, макет data/mockups/setup-v1.html.
import { useCallback, useEffect, useState } from "react";
import { Switch } from "glisse";
import { api, type Check, type SetupSource, type SetupState } from "../api";
import type { ToastState } from "../components/Toast";
import { ModelStep, modelReady } from "../components/ModelStep";
import { CheckResult, CopyButton, SetupStep, type StepMark } from "../components/SetupParts";
import { SourcesStep, ready } from "../components/SourcesStep";
import { plural } from "../format";

const MCP_TABS = [["claude_code", "Claude Code"], ["codex", "Codex"], ["claude_desktop", "Claude Desktop"]] as const;
type McpTab = (typeof MCP_TABS)[number][0];

export function SetupPage({ notify, onStep, onDone }: {
  notify: (toast: ToastState) => void; onStep: (step: number) => void; onDone: () => void;
}) {
  const [state, setState] = useState<SetupState | null>(null);
  const [error, setError] = useState("");
  const [on, setOn] = useState<Record<string, boolean>>({});
  const [auto, setAuto] = useState(true);
  const [autoCheck, setAutoCheck] = useState<Check | null>(null);
  const [tab, setTab] = useState<McpTab>("claude_code");
  const [owner, setOwner] = useState("");
  const [modelCheck, setModelCheck] = useState<Check | null>(null);
  const [finishing, setFinishing] = useState(false);

  const load = useCallback(() => {
    setError("");
    api.setup().then((s) => {
      setState(s);
      setOn(Object.fromEntries(s.sources.map((x) => [x.source, x.enabled])));
      setAuto(s.needed ? true : s.autostart.on); // на первом запуске автозапуск предложен включённым
      setOwner(s.knowledge.owner);
    }).catch((e: Error) => setError(e.message));
  }, []);
  useEffect(() => { load(); }, [load]);

  const first = state?.needed ?? false;
  const count = state ? state.sources.filter((s) => on[s.source] && ready(s)).length : 0;
  const modelOk = !!state && modelReady(state.model) && modelCheck?.ok !== false;
  const marks: StepMark[] = state ? [
    modelOk ? "done" : "need",
    count > 0 ? "done" : "need",
    "opt",
    auto ? "done" : "skip",
    state.knowledge.enabled ? "done" : "opt",
  ] : [];
  const step = marks.indexOf("need") + 1;
  useEffect(() => { onStep(step); }, [step, onStep]);

  if (!state) {
    return (
      <div className="setup">
        {error ? (
          <div className="su-error glass" role="alert">
            <p>Сервер панели не отвечает: {error}</p>
            <button className="btn" type="button" onClick={load}>Повторить</button>
          </div>
        ) : <p className="hint">Загружаю настройки…</p>}
      </div>
    );
  }

  const saveSource = (source: SetupSource) => {
    setState({ ...state, sources: state.sources.map((s) => (s.source === source.source ? source : s)) });
    setOn((prev) => ({ ...prev, [source.source]: source.enabled }));
  };
  const toggleAuto = async (next: boolean) => {
    setAuto(next);
    setAutoCheck(null);
    if (first) return; // на первом запуске — по «Готово»
    try {
      const result = await api.setupAutostart(next);
      setState({ ...state, autostart: { on: result.on, status: result.status } });
      setAuto(result.on);
    } catch (e) {
      setAuto(!next);
      setAutoCheck({ ok: false, text: (e as Error).message });
    }
  };
  const saveKnowledge = (enabled: boolean, name: string) => {
    api.setupKnowledge({ enabled, owner: name })
      .then((knowledge) => setState((s) => (s ? { ...s, knowledge } : s)))
      .catch((e: Error) => notify({ text: e.message }));
  };
  const finish = async () => {
    setFinishing(true);
    try {
      const result = await api.setupFinish({
        sources: Object.fromEntries(state.sources.map((s) => [s.source, !!on[s.source] && ready(s)])),
        autostart: auto,
      });
      notify({ text: result.autostart ? `Автозапуск не включился: ${result.autostart}` : result.message });
      onDone();
    } catch (e) {
      notify({ text: (e as Error).message });
      setFinishing(false);
    }
  };

  return (
    <div className="setup">
      <header className="phead rise">
        <p className="crumbs">{first ? "Первый запуск" : "Настройки"}</p>
        <h1>{first ? "Настроим второй мозг" : "Настройки"}</h1>
        <p className="lede">
          {first
            ? "Пять шагов, каждый можно пропустить и вернуться позже. Ключи и пароли вводятся только здесь: страница открыта на твоём компьютере, секреты сразу уходят в связку ключей macOS — в файлы и чаты они не попадают."
            : "Изменения сохраняются сразу. Секреты хранятся в связке ключей macOS и сюда не возвращаются — их можно только заменить."}
        </p>
      </header>

      <div className="su-steps">
        <ModelStep model={state.model} mark={marks[0]} onSaved={(model, check) => {
          setState({ ...state, model });
          setModelCheck(check);
        }} />
        <SourcesStep sources={state.sources} on={on} first={first} onSaved={saveSource}
          onToggle={(name, next) => setOn((prev) => ({ ...prev, [name]: next }))} />

        <SetupStep n={3} id="s-mcp" title="Подключить к нейронкам" mark="opt"
          lead="Чтобы Claude и Codex искали по твоей истории и знали, что верно сейчас. Скопируй команду в терминал или настройки программы и перезапусти её.">
          <div className="seg su-seg" role="group" aria-label="Программа">
            {MCP_TABS.map(([id, label]) => (
              <button key={id} type="button" aria-pressed={tab === id} onClick={() => setTab(id)}>{label}</button>
            ))}
          </div>
          <div className="su-code" id="mcpcode"><pre>{state.mcp[tab]}</pre><CopyButton text={state.mcp[tab]} /></div>
          <p className="hint su-note">
            {tab === "claude_desktop"
              ? "Вставь в ~/Library/Application Support/Claude/claude_desktop_config.json и перезапусти Claude Desktop."
              : "Выполни в терминале и перезапусти программу: инструменты читаются при запуске."}
          </p>
        </SetupStep>

        <SetupStep n={4} id="s-auto" title="Автозапуск" mark={marks[3]}>
          <label className="su-row su-switch">
            <Switch aria-label="Автозапуск" checked={auto} onCheckedChange={(next) => { void toggleAuto(next); }} />
            <span>Синхронизировать каждые 15 минут в фоне</span>
          </label>
          <p className="hint su-note" id="autostate">
            {first ? "Включится, когда нажмёшь «Готово». Работает, пока Mac не спит; панель открывать не нужно." : state.autostart.status}
          </p>
          <CheckResult check={autoCheck} />
        </SetupStep>

        <SetupStep n={5} id="s-know" title={<>Слой знаний <span className="pill soft">бета</span></>} mark={marks[4]}
          lead="Модель вытаскивает из записей факты — решения, задачи, договорённости — и сводит их по темам. Из них строятся «Проекты» и темы на графе, а нейронки узнают, что верно сейчас.">
          <label className="su-row su-switch">
            <Switch aria-label="Слой знаний" checked={state.knowledge.enabled}
              onCheckedChange={(next) => saveKnowledge(next, owner)} />
            <span>Включить слой знаний</span>
          </label>
          <div className="su-field su-indent">
            <label htmlFor="owner">Как тебя зовут в записях</label>
            <input id="owner" className="su-inp" value={owner} disabled={!state.knowledge.enabled} placeholder="Например, Иван Петров"
              onChange={(e) => setOwner(e.target.value)}
              onBlur={() => { if (owner !== state.knowledge.owner) saveKnowledge(true, owner); }} />
            <small>Факты о тебе пойдут в тему «я», а не в тему-человека.</small>
          </div>
          <div className="su-warn su-indent">
            Бета: одна тема иногда дробится на несколько, а факты могут устаревать. Пересказ фактов расходует ключ модели
            примерно вдвое больше.
          </div>
        </SetupStep>
      </div>

      {first && (
        <div className="su-finish">
          <div className="in glass">
            <div className="sum">
              {count > 0 ? (
                <>
                  <b>{count} {plural(count, ["источник", "источника", "источников"])}</b>
                  {" · "}{modelOk ? "модель готова" : "без модели"}
                  {" · "}{auto ? "автозапуск включится" : "без автозапуска"}
                  <span className="long"><br />Первый прогон почты и GitHub за 2 года долгий — пользоваться панелью можно сразу.</span>
                </>
              ) : "Включи хотя бы один источник, чтобы забрать данные."}
            </div>
            <button className="btn primary" type="button" id="finish" disabled={!count || finishing} onClick={finish}>
              {finishing ? "Забираю…" : "Готово — забрать данные"}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
````

- [ ] **Step 9: Стили**

Создать `brain/app/src/styles/setup.css`:

````css
/* Экран «Настройка» (макет data/mockups/setup-v1.html). Классы с приставкой su-: .res и .step уже заняты. */
.setup { max-width: 820px; margin: 0 auto; padding: 0 0 140px; }
.setup .phead { padding: 36px 0 18px; }
.su-steps { display: grid; gap: 14px; }
.su-step { padding: 20px 22px; border-radius: var(--r-l); }
.su-head { display: flex; align-items: center; gap: 12px; }
.su-n { flex: none; display: grid; place-items: center; width: 26px; height: 26px; border-radius: 50%; background: var(--hair); font: 500 12px var(--font-mono); color: var(--ink-muted); }
.su-step.done .su-n { background: var(--success-soft); color: var(--success); }
.su-head h2 { flex: 1; display: flex; align-items: center; gap: 8px; font: 600 17px/1.3 var(--font-body); letter-spacing: -.01em; }
.su-lead { margin: 8px 0 0 38px; font-size: 14px; color: var(--ink-muted); max-width: 64ch; }
.su-body { margin-top: 14px; }
.su-row { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
.su-switch { cursor: pointer; }
.su-note { margin: 8px 0 0 48px; }
.su-indent { margin-left: 48px; }
.grow { flex: 1; min-width: 0; }
.su-field { display: grid; gap: 6px; margin: 12px 0; }
.su-field > label { font-size: 13px; font-weight: 500; color: var(--ink-muted); }
.su-field small { font-size: 12.5px; color: var(--ink-subtle); }
.su-inp { height: 36px; min-width: 0; padding: 0 12px; border: 1px solid var(--glass-edge); border-radius: var(--r-m); background: var(--glass-strong); font: 400 14px var(--font-body); color: var(--ink); }
.su-inp.mono { font-family: var(--font-mono); font-size: 13px; }
.su-inp:focus { outline: none; border-color: var(--accent); box-shadow: 0 0 0 3px var(--accent-soft); }
.su-inp:disabled { opacity: .5; }
.su-link { color: var(--accent-text); }
.btn.ghost { background: none; box-shadow: none; }
.su-res { margin-top: 10px; padding: 9px 12px; border-radius: var(--r-m); font-size: 13.5px; }
.su-res.ok { background: var(--success-soft); color: var(--success); }
.su-res.bad { background: var(--danger-soft); color: var(--danger); }
.su-res-line { display: flex; flex-wrap: wrap; align-items: flex-start; gap: 8px; }
.su-acts { margin-left: auto; display: flex; gap: 10px; }
.su-acts button { border: 0; background: none; padding: 0; font: 500 13px var(--font-body); color: inherit; text-decoration: underline; cursor: pointer; }
.su-cmd { display: flex; align-items: center; gap: 8px; margin-top: 8px; }
.su-cmd code { flex: 1; min-width: 0; font: 400 12.5px var(--font-mono); color: var(--ink); overflow-wrap: anywhere; }
.su-provider { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 12px; padding: 12px 14px; border-radius: var(--r-m); background: var(--accent-soft); }
.su-provider b { font-weight: 600; }
.su-provider .hint { margin-left: auto; }
.su-privacy { display: flex; gap: 10px; margin-top: 12px; padding: 10px 12px; border-radius: var(--r-m); background: var(--hair); font-size: 13.5px; color: var(--ink-muted); }
.su-privacy details { margin-top: 6px; }
.su-privacy summary, .su-more > summary { cursor: pointer; font-weight: 500; }
.su-privacy summary { color: var(--ink); }
.su-privacy ul { margin: 6px 0 0; padding-left: 18px; }
.su-more { margin-top: 12px; }
.su-more > summary { font-size: 13.5px; color: var(--ink-muted); }
.su-more > summary:hover { color: var(--ink); }
.su-seg { display: inline-flex; flex-wrap: wrap; margin: 10px 0 2px; }
.su-count { margin: -4px 0 10px; }
.su-srcs { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
.su-src { padding: 12px 14px; border-radius: var(--r-m); background: var(--glass); box-shadow: inset 0 0 0 .5px var(--glass-edge); }
.su-src.on { background: var(--glass-strong); }
.su-src.open { grid-column: 1 / -1; }
.su-src-head { display: flex; align-items: center; gap: 10px; }
.su-src-head .t { font-weight: 600; font-size: 14.5px; }
.su-src-head .d { display: block; font-size: 12.5px; color: var(--ink-subtle); }
.su-src-head .d.found { color: var(--success); }
.su-src-head .d.need { color: var(--accent-text); }
.su-src-head .sp { flex: 1; }
.su-src-body { margin-top: 12px; padding-top: 12px; border-top: 1px solid var(--hair); }
.su-howto { margin: 0 0 4px; padding: 10px 12px; border-radius: var(--r-m); background: var(--hair); font-size: 13.5px; color: var(--ink-muted); }
.su-saved { display: inline-flex; align-items: center; gap: 8px; min-height: 36px; padding: 0 12px; border-radius: var(--r-m); background: var(--hair); font-size: 13.5px; color: var(--ink-muted); }
.su-saved button { border: 0; background: none; padding: 0; font: 500 13.5px var(--font-body); color: var(--accent-text); cursor: pointer; }
.su-code { display: flex; align-items: flex-start; gap: 10px; margin-top: 10px; padding: 12px 14px; border-radius: var(--r-m); background: var(--hair); }
.su-code pre { flex: 1; min-width: 0; margin: 0; font: 400 12.5px/1.55 var(--font-mono); color: var(--ink); white-space: pre-wrap; overflow-wrap: anywhere; }
.su-warn { margin-top: 12px; padding: 10px 12px; border-radius: var(--r-m); background: var(--warning-soft, var(--hair)); font-size: 13.5px; color: var(--ink-muted); }
.su-error { display: flex; align-items: center; gap: 14px; margin-top: 36px; padding: 16px 18px; border-radius: var(--r-l); }
.su-error p { flex: 1; }
/* Нижняя плашка первого запуска */
.su-finish { position: fixed; left: var(--lg-sidebar-width, 0px); right: 0; bottom: 16px; z-index: 20; padding: 0 16px; pointer-events: none; }
.su-finish .in { pointer-events: auto; max-width: 820px; margin: 0 auto; display: flex; align-items: center; gap: 14px; padding: 12px 14px 12px 18px; border-radius: var(--r-l); box-shadow: var(--shadow-pop); }
.su-finish .sum { flex: 1; font-size: 13.5px; color: var(--ink-muted); }
.su-finish .sum b { color: var(--ink); font-weight: 600; }
/* Сайдбар во время первого запуска */
.sb-step { padding: 10px 8px; font-size: 13.5px; color: var(--ink-muted); }
.sb-step b { color: var(--ink); font-weight: 600; }

@media (max-width: 760px) {
  .setup { padding: 0 0 150px; }
  .su-srcs { grid-template-columns: 1fr; }
  .su-lead, .su-note, .su-indent { margin-left: 0; }
  .su-finish { left: 0; bottom: 0; padding: 0; }
  .su-finish .in { border-radius: var(--r-l) var(--r-l) 0 0; flex-wrap: wrap; gap: 10px; }
  .su-finish .sum { flex-basis: 100%; }
  .su-finish .sum .long { display: none; }
  .su-finish .btn { flex: 1; justify-content: center; }
}
````

`brain/app/src/main.tsx`:

````diff
diff --git a/brain/app/src/main.tsx b/brain/app/src/main.tsx
index 51cf789..7696b7c 100644
--- a/brain/app/src/main.tsx
+++ b/brain/app/src/main.tsx
@@ -4,5 +4,6 @@ import { App } from "./App";
 import "./styles/tokens.css";
 import "./styles/app.css";
 import "./styles/glisse.css";
+import "./styles/setup.css";
 
 createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
````

- [ ] **Step 10: Меню и переход на первом запуске**

`brain/app/src/components/Shell.tsx`:

````diff
diff --git a/brain/app/src/components/Shell.tsx b/brain/app/src/components/Shell.tsx
index f43f517..c1b48ff 100644
--- a/brain/app/src/components/Shell.tsx
+++ b/brain/app/src/components/Shell.tsx
@@ -21,6 +21,7 @@ const ICONS: Record<string, ReactNode> = {
   home: <><circle cx="12" cy="12" r="8.5" /><path d="M12 7.5V12l3 2" /></>,
   projects: <><rect x="3.5" y="5" width="17" height="14" rx="2.5" /><path d="M3.5 9.5h17" /></>,
   base: <><ellipse cx="12" cy="6.5" rx="7.5" ry="3" /><path d="M4.5 6.5v11c0 1.66 3.36 3 7.5 3s7.5-1.34 7.5-3v-11" /><path d="M4.5 12c0 1.66 3.36 3 7.5 3s7.5-1.34 7.5-3" /></>,
+  setup: <><path d="M4 7h10M18 7h2M4 17h4M12 17h8" /><circle cx="16" cy="7" r="2" /><circle cx="10" cy="17" r="2" /></>,
   graph: <><circle cx="6" cy="7" r="2.2" /><circle cx="18" cy="6" r="2.2" /><circle cx="12" cy="17.5" r="2.2" /><path d="m8 7.8 8-1.3M7.2 8.9l3.7 6.6M16.9 7.9l-3.8 7.7" /></>,
 };
 const icon = (name: string) => (
@@ -30,10 +31,12 @@ const icon = (name: string) => (
 const SECTIONS: { label: string; items: { value: string; title: string; hash: string }[] }[] = [
   { label: "Обзор", items: [{ value: "home", title: "Сегодня", hash: "#" }, { value: "projects", title: "Проекты", hash: "#projects" }] },
   { label: "Архив", items: [{ value: "base", title: "База", hash: "#base" }, { value: "graph", title: "Граф", hash: "#graph" }] },
+  { label: "Система", items: [{ value: "setup", title: "Настройки", hash: "#setup" }] },
 ];
 
-export function Shell({ sync, page, onSync, children }: {
-  sync: Sync | null; page: Route["page"]; onSync: () => void; children: ReactNode;
+// setupStep — пока идёт первая настройка: вместо разделов «Настройка · шаг N из 5» (0 — всё готово).
+export function Shell({ sync, page, onSync, setupStep, children }: {
+  sync: Sync | null; page: Route["page"]; onSync: () => void; setupStep: number | null; children: ReactNode;
 }) {
   // По умолчанию тёмная: стекло Glisse рассчитано на неё.
   const [theme, setTheme] = useState<string>(() => localStorage.getItem(THEME_KEY) ?? "dark");
@@ -63,12 +66,17 @@ export function Shell({ sync, page, onSync, children }: {
             <span className="sb-ver num">brain</span>
             <SidebarTrigger />
           </div>
-          <form onSubmit={search}>
-            <SearchField aria-label="Поиск по архиву" placeholder="Поиск" value={q} onValueChange={setQ} />
-          </form>
+          {setupStep === null && (
+            <form onSubmit={search}>
+              <SearchField aria-label="Поиск по архиву" placeholder="Поиск" value={q} onValueChange={setQ} />
+            </form>
+          )}
         </SidebarHeader>
         <SidebarContent>
-          {SECTIONS.map((section) => (
+          {setupStep !== null && (
+            <p className="sb-step" id="sbstep">Настройка · <b>{setupStep ? `шаг ${setupStep} из 5` : "всё готово"}</b></p>
+          )}
+          {setupStep === null && SECTIONS.map((section) => (
             <SidebarGroup key={section.label}>
               <SidebarGroupLabel>{section.label}</SidebarGroupLabel>
               <SidebarGroupContent>
````

`brain/app/src/App.tsx`:

````diff
diff --git a/brain/app/src/App.tsx b/brain/app/src/App.tsx
index 4a99319..a381311 100644
--- a/brain/app/src/App.tsx
+++ b/brain/app/src/App.tsx
@@ -8,6 +8,7 @@ import { HomePage } from "./pages/HomePage";
 import { ProjectsPage } from "./pages/ProjectsPage";
 import { TopicPage } from "./pages/TopicPage";
 import { BasePage } from "./pages/BasePage";
+import { SetupPage } from "./pages/SetupPage";
 import { go, pageOf, parseHash, toHash, type Route } from "./route";
 
 // Граф с Three.js — отдельный файл сборки: грузится при первом открытии раздела.
@@ -21,6 +22,7 @@ export function App() {
   const [sync, setSync] = useState<Sync | null>(null);
   const [how, setHow] = useState<HowState>({ open: false, step: null });
   const [toast, setToast] = useState<ToastState | null>(null);
+  const [setupStep, setSetupStep] = useState(0);
   const closeToast = useCallback(() => setToast(null), []);
 
   useEffect(() => {
@@ -41,6 +43,14 @@ export function App() {
     return () => { alive = false; clearInterval(id); };
   }, []);
 
+  // Пока настройка не пройдена, любой адрес ведёт на «Настройку».
+  const needed = sync?.setup_needed ?? false;
+  useEffect(() => { if (needed && route.page !== "setup") go("#setup"); }, [needed, route.page]);
+  // «Готово»: сначала новое состояние (настройка больше не нужна), потом «База» с прогрессом синхронизации.
+  const setupDone = useCallback(() => {
+    api.status().then(setSync).catch(() => undefined).finally(() => go("#base"));
+  }, []);
+
   const page = pageOf(route);
   const openRecord = (id: number) => go(toHash(page, id));
   const closeRecord = () => {
@@ -52,12 +62,13 @@ export function App() {
 
   return (
     <>
-      <Shell sync={sync} page={route.page} onSync={toSources}>
+      <Shell sync={sync} page={route.page} onSync={toSources} setupStep={needed ? setupStep : null}>
       <main className={route.page === "graph" ? "gmain" : "wrap"}>
         {route.page === "home" && (
           <HomePage sync={sync} query={route.q} how={how} onHow={setHow} notify={setToast} openRecord={openRecord} />
         )}
         {route.page === "projects" && <ProjectsPage />}
+        {route.page === "setup" && <SetupPage notify={setToast} onStep={setSetupStep} onDone={setupDone} />}
         {route.page === "base" && <BasePage filters={route.filters} notify={setToast} openRecord={openRecord} />}
         {route.page === "graph" && (
           <Suspense fallback={<p className="gmsg hint">Загружаю граф…</p>}>
````

- [ ] **Step 11: Сборка**

```bash
cd brain/app && npm run build
```

Expected: `tsc` без ошибок, `vite build` пишет `dist/`; в `git status` изменены `brain/app/dist/app.js` и `brain/app/dist/index.css`.

- [ ] **Step 12: Сценарий проходит**

Run: `cd brain/app && npm run test:smoke`
Expected: последняя строка `ok`.

Run: `/usr/bin/python3 -m unittest discover -s tests`
Expected: `Ran 412 tests`, `OK`.

- [ ] **Step 13: Commit**

```bash
git add brain/app/src brain/app/dist brain/app/tests/smoke.mjs tests/app_fixture.py
git commit -m "feat: экран «Настройка» в панели — пять шагов, первый запуск и «Настройки», сквозной сценарий

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 6: Установщик открывает настройку; документация

**Files:**
- Modify: `install.sh` (последний шаг)
- Test: `tests/test_install.py`
- Create: `SETUP.md`
- Modify: `README.md` (целиком — для участника), `docs/development.md` (целиком — техническое из прежнего README), `docs/sources.md`

**Interfaces:**
- Consumes: `menubar/build.sh` (Task 1), `brain serve --open`.
- Produces: `install.sh` без `BRAIN_NO_SETUP` собирает BrainBar (ошибка сборки — предупреждение, установка продолжается), открывает `~/Applications/BrainBar.app` и запускает `brain serve --open` в фоне с журналом `~/Library/Logs/brain-serve.log`; с `BRAIN_NO_SETUP=1` — только подсказка `… bin/brain serve --open`.

- [ ] **Step 1: Написать тесты установщика и документации**

````diff
diff --git a/tests/test_install.py b/tests/test_install.py
index 0c9a5f7..735176c 100644
--- a/tests/test_install.py
+++ b/tests/test_install.py
@@ -6,6 +6,7 @@ import shutil
 import subprocess
 import sys
 import tempfile
+import time
 import unittest
 from pathlib import Path
 
@@ -29,9 +30,11 @@ class InstallTests(unittest.TestCase):
         subprocess.run(GIT + ["-C", str(self.repo), "add", "."], check=True)
         subprocess.run(GIT + ["-C", str(self.repo), "commit", "-qm", "init"], check=True)
 
-    def install(self, target=None):
-        env = dict(os.environ, HOME=str(self.home), BRAIN_REPO=str(self.repo), BRAIN_NO_TTY="1", BRAIN_NO_SETUP="1",
+    def install(self, target=None, open_panel=False):
+        env = dict(os.environ, HOME=str(self.home), BRAIN_REPO=str(self.repo), BRAIN_NO_TTY="1",
                    BRAIN_HOME=str(target or self.home / "brain"), BRAIN_BIN_DIR=str(self.home / ".local" / "bin"))
+        if not open_panel:
+            env["BRAIN_NO_SETUP"] = "1"
         return subprocess.run(["sh", str(ROOT / "install.sh")], env=env, capture_output=True, text=True, timeout=60)
 
     def test_fresh_install_then_update(self):
@@ -48,6 +51,38 @@ class InstallTests(unittest.TestCase):
         self.assertEqual(second.returncode, 0, second.stderr)
         self.assertIn("Обновляю", second.stdout)
 
+    def test_last_step_builds_menubar_and_opens_setup_in_browser(self):
+        # Заглушки: сборка значка отмечает себя, brain записывает свои аргументы — сервер панели в фоне.
+        (self.repo / "menubar").mkdir()
+        build = self.repo / "menubar" / "build.sh"
+        build.write_text('#!/bin/sh\ntouch "$HOME/menubar-built"\n')
+        build.chmod(0o755)
+        (self.repo / "bin" / "brain").write_text('#!/bin/sh\necho "$@" > "$HOME/brain-args"\n')
+        (self.repo / "bin" / "brain").chmod(0o755)
+        subprocess.run(GIT + ["-C", str(self.repo), "add", "."], check=True)
+        subprocess.run(GIT + ["-C", str(self.repo), "commit", "-qm", "stubs"], check=True)
+        result = self.install(open_panel=True)
+        self.assertEqual(result.returncode, 0, result.stderr)
+        self.assertTrue((self.home / "menubar-built").exists())
+        args = self.home / "brain-args"
+        for _ in range(50):  # сервер панели запускается в фоне
+            if args.exists():
+                break
+            time.sleep(0.1)
+        self.assertEqual(args.read_text().strip(), "serve --open")
+        self.assertIn("настройку в браузере", result.stdout)
+
+    def test_menubar_failure_does_not_stop_install(self):
+        (self.repo / "menubar").mkdir()
+        build = self.repo / "menubar" / "build.sh"
+        build.write_text("#!/bin/sh\nexit 1\n")
+        build.chmod(0o755)
+        subprocess.run(GIT + ["-C", str(self.repo), "add", "."], check=True)
+        subprocess.run(GIT + ["-C", str(self.repo), "commit", "-qm", "broken build"], check=True)
+        result = self.install(open_panel=True)
+        self.assertEqual(result.returncode, 0, result.stderr)
+        self.assertIn("Значок собрать не получилось", result.stdout)
+
     def test_refuses_foreign_folder(self):
         (self.home / "brain").mkdir()
         (self.home / "brain" / "мои-файлы.txt").write_text("не трогать")
@@ -70,11 +105,20 @@ class InstallTests(unittest.TestCase):
 class RepoHygieneTests(unittest.TestCase):
     """В том, что ставится людям, нет путей и меток автора. Прежнюю метку знает только autostart.py — чтобы снять её."""
     PATTERNS = ("/Users/vladilen", "com.vladilen")
+    DOCS = ("README.md", "SETUP.md", "docs/sources.md", "docs/development.md")
+
+    def shipped(self):
+        return subprocess.run(["git", "-C", str(ROOT), "ls-files", "bin", "brain", "menubar", "install.sh",
+                               "config.example.json", *self.DOCS],
+                              capture_output=True, text=True, check=True).stdout.split()
+
+    def test_docs_point_to_panel_not_old_wizard(self):
+        found = [name for name in self.DOCS if "brain setup" in (ROOT / name).read_text(encoding="utf-8")]
+        self.assertEqual(found, [])
+        self.assertIn("Никогда не проси ключи, пароли и токены в чате", (ROOT / "SETUP.md").read_text(encoding="utf-8"))
 
     def test_no_personal_paths(self):
-        files = subprocess.run(["git", "-C", str(ROOT), "ls-files", "bin", "brain", "menubar", "install.sh",
-                                "config.example.json", "README.md", "docs/sources.md", "docs/development.md"],
-                               capture_output=True, text=True, check=True).stdout.split()
+        files = self.shipped()
         found = []
         for name in files:
             if name in ("brain/autostart.py", "brain/web/graph-vendor.js"):
````

- [ ] **Step 2: Убедиться, что тесты падают**

Run: `/usr/bin/python3 -m unittest discover -s tests -p test_install.py`
Expected: `FAILED (failures=2, errors=1)` — `test_last_step_builds_menubar_and_opens_setup_in_browser`, `test_menubar_failure_does_not_stop_install` и `FileNotFoundError` на `SETUP.md` в `test_docs_point_to_panel_not_old_wizard`.

- [ ] **Step 3: Последний шаг установщика**

````diff
diff --git a/install.sh b/install.sh
index 8904e49..fe2b327 100755
--- a/install.sh
+++ b/install.sh
@@ -2,7 +2,8 @@
 # Установка второго мозга одной командой:
 #   curl -fsSL https://raw.githubusercontent.com/vladilenm/modern-second-brain/main/install.sh | sh
 # Повторный запуск обновляет код; данные (data/, config.json, inbox/) не трогаются.
-# BRAIN_HOME — куда ставить (~/brain), BRAIN_REF — ветка (main).
+# В конце собирает значок BrainBar и открывает в браузере экран «Настройка».
+# BRAIN_HOME — куда ставить (~/brain), BRAIN_REF — ветка (main), BRAIN_NO_SETUP=1 — без значка и браузера.
 set -eu
 
 REPO="${BRAIN_REPO:-https://github.com/vladilenm/modern-second-brain.git}"
@@ -66,7 +67,23 @@ case ":$PATH:" in
 esac
 
 say "Установлено: $TARGET"
-if [ -z "${BRAIN_NO_SETUP:-}" ] && tty_ok; then
-    exec "$TARGET/bin/brain" setup </dev/tty >/dev/tty
+if [ -n "${BRAIN_NO_SETUP:-}" ]; then
+    say "Дальше: $TARGET/bin/brain serve --open — откроет настройку в браузере"
+    exit 0
 fi
-say "Дальше: $TARGET/bin/brain setup"
+
+# Значок в строке меню: из него панель открывается потом («Открыть базу»). Не собрался — установка идёт дальше.
+APP="$HOME/Applications/BrainBar.app"
+say "Собираю значок в строке меню (около минуты)…"
+if "$TARGET/menubar/build.sh" >/dev/null 2>&1; then
+    [ -d "$APP" ] && open "$APP" 2>/dev/null || true
+    say "Значок в строке меню готов: «Открыть базу» открывает панель."
+else
+    say "Значок собрать не получилось — панель открывается командой: brain serve --open"
+fi
+
+# Сервер панели — в фоне, чтобы терминал (и агент, который ставит по SETUP.md) не ждал. Дальше — в браузере.
+LOG="$HOME/Library/Logs/brain-serve.log"
+mkdir -p "$(dirname "$LOG")"
+nohup "$TARGET/bin/brain" serve --open >>"$LOG" 2>&1 &
+say "Открываю настройку в браузере. Если не открылась: $TARGET/bin/brain serve --open"
````

- [ ] **Step 4: `SETUP.md` для агента**

Создать `SETUP.md`:

````markdown
# Установка второго мозга — для Claude Code и Codex

Ты помогаешь человеку поставить второй мозг на его Mac. Сделай так:

1. Проверь, что это macOS: `uname -s` выводит `Darwin`. Если нет — скажи, что пока поддерживается только macOS, и остановись.
2. Выполни одну команду:

   ```bash
   curl -fsSL https://raw.githubusercontent.com/vladilenm/modern-second-brain/main/install.sh | sh
   ```

   Если установщик просит Command Line Tools — попроси человека выполнить `xcode-select --install`,
   дождаться конца установки и скажи, что запустишь команду снова.
3. Установщик сам откроет в браузере экран «Настройка». Скажи человеку: «Открылась настройка в браузере —
   пройди пять шагов: модель, источники, подключение к нейронкам, автозапуск, слой знаний. Ключи и пароли
   вводи только там». Если браузер не открылся — выполни `~/brain/bin/brain serve --open`.
4. Когда человек скажет, что закончил, выполни команду из шага «Подключить к нейронкам» для своей программы:

   ```bash
   claude mcp add -s user brain -- ~/brain/bin/brain mcp
   ```

   (для Codex — `codex mcp add brain -- ~/brain/bin/brain mcp`) и попроси перезапустить программу.

Правила:

- **Никогда не проси ключи, пароли и токены в чате** и не вводи их сам: ни ключ модели, ни пароли приложений
  почты, ни токены Notion и YouTube. Они вводятся только на экране «Настройка» и уходят в связку ключей macOS.
  Если человек прислал секрет в чат — не используй его и предложи отозвать и создать новый.
- Не правь `~/brain/config.json` руками и не клади секреты командой `security` — для этого есть панель.
- Не ставь в `~/Documents`, `~/Desktop` или `~/Downloads`: macOS не пускает туда фоновую синхронизацию.
- Обновление потом — `brain update`, удаление — по разделу «Обновление и удаление» в README.
````

- [ ] **Step 5: README для участника**

Заменить `README.md` целиком:

````markdown
# Второй мозг

Вся история твоей работы — у тебя на компьютере, и нейронки ищут по ней.

Второй мозг собирает в одну локальную базу разговоры с ИИ (Claude Code, Codex, Kimi Code, ChatGPT),
GitHub, почту (Gmail, Яндекс), Notion, свои YouTube- и Telegram-каналы. Claude, Codex и другие агенты
подключаются к базе по MCP: «на чём я остановился в проекте», «как мы тогда решили», «что нового за неделю».
Панель в браузере показывает то же самое: что происходит, проекты, весь архив и граф связей.

## Установка

Нужны macOS и Command Line Tools (если их нет, установщик подскажет `xcode-select --install`).
Выполни в Терминале:

```bash
curl -fsSL https://raw.githubusercontent.com/vladilenm/modern-second-brain/main/install.sh | sh
```

Или попроси Claude Code либо Codex: «Установи второй мозг по SETUP.md из github.com/vladilenm/modern-second-brain».

Установщик скачает проект в `~/brain`, добавит команду `brain`, соберёт значок в строке меню и откроет
в браузере экран «Настройка». Другая папка — `BRAIN_HOME=~/tools/brain` перед `sh`. Документы, Рабочий стол
и Загрузки не подходят: macOS не пускает туда фоновую синхронизацию.

## Настройка — в браузере

Пять шагов, каждый можно пропустить и вернуться потом («Настройки» в боковом меню панели):

1. **Модель для пересказов** — по умолчанию SimpleClaw: вставь ключ и нажми «Проверить». С моделью каждая запись
   получает карточку — суть, решения, задачи, ошибки; без неё поиск идёт по сырому тексту.
2. **Источники** — найденное на этом Mac уже отмечено. Для почты, Notion, YouTube и Telegram панель подскажет,
   где взять пароль приложения, токен или ключ, и проверит подключение.
3. **Подключить к нейронкам** — готовая команда для Claude Code и Codex и настройка для Claude Desktop.
4. **Автозапуск** — синхронизация каждые 15 минут в фоне.
5. **Слой знаний (бета)** — факты из записей по темам: что решено, что висит, что верно сейчас.

«Готово — забрать данные» запускает первую синхронизацию. Первый прогон почты и GitHub за 2 года долгий —
пользоваться панелью можно сразу. Ключи и пароли вводятся только в панели и уходят в связку ключей macOS:
в файлы, историю терминала и чаты с нейронками они не попадают.

Потом панель открывается из значка в строке меню — «Открыть базу» — или командой `brain serve --open`.
Подробно про каждый источник — [docs/sources.md](docs/sources.md).

## Что уходит наружу

- Источники только читаются: второй мозг ничего не пишет в почту, GitHub, Notion и каналы.
- С моделью пересказа текст записей уходит выбранному провайдеру. У SimpleClaw запросы идут через сервер
  в Эстонии к внешним поставщикам моделей. Ollama на своём компьютере — не уходит никуда.
- Больше ничего: ни аналитики, ни облака, ни серверов второго мозга.

## Где всё хранится

| Что | Где |
|---|---|
| База (SQLite с полнотекстовым поиском) | `~/brain/data/brain.db` |
| Настройки | `~/brain/config.json` (права 0600) |
| Архивы ChatGPT | `~/brain/inbox/` |
| Ключ модели, пароли и токены источников | связка ключей macOS: `brain-llm`, `brain-mail`, `brain-notion`, `brain-youtube` |
| Журнал синхронизации | `~/Library/Logs/brain-sync.log` |
| Автозапуск | `~/Library/LaunchAgents/local.brain.sync.plist` |
| Значок в строке меню | `~/Applications/BrainBar.app` |

Резервная копия — скопировать `data/` и `config.json`.

## Что спрашивать у нейронки

Обычными словами — агент сам сходит в базу:

- «На чём я остановился в проекте landing? Введи меня в курс дела.»
- «Как мы решили проблему с вебхуком в боте? Найди тот разговор.»
- «Что нового у меня за неделю по всем проектам?»
- «Найди письмо от подрядчика про сроки и что я ему ответил.»
- «Собери контекст по проекту X для нового разговора.»

То же в терминале:

```bash
brain search "вебхук" --days 30   # поиск
brain recent                      # что нового за 3 дня
brain project                     # проекты; brain project <имя> — карточка
brain status                      # что в базе и живы ли источники
brain sync                        # забрать новое сейчас
```

## Обновление и удаление

```bash
brain update
```

Обновляет код (`git pull`), данные и настройки не трогает. Перезапусти Claude Code, Codex и значок после обновления.

Удалить: выключи автозапуск, потом удали папку, команду и значок.

```bash
brain autostart off
```

```bash
rm -rf ~/brain ~/.local/bin/brain ~/Applications/BrainBar.app
```

Ключи в связке ключей удаляются в «Связке ключей» macOS (поиск по `brain-`).

## Разработка

Как устроено, как добавить источник и как проверять изменения — [docs/development.md](docs/development.md).
````

- [ ] **Step 6: Техническое — в `docs/development.md`**

Заменить `docs/development.md` целиком:

````markdown
# Разработка

Как устроен второй мозг, как добавить источник и как проверять изменения. Для участника — [README](../README.md),
про каждый источник — [sources.md](sources.md).
Только стандартный Python 3.9 (`/usr/bin/python3`), без внешних зависимостей. Из программ — `gh` для GitHub
и `zstd` для сжатых сессий Codex.

## Команды

```bash
brain serve --open             # панель в браузере; первый раз — экран «Настройка»
brain autostart on|off|status  # фоновая синхронизация каждые 15 минут
brain update                   # обновить код (git pull), данные не трогаются
brain sync                 # забрать новое и пересказать очередь
brain sync --no-summarize  # только забрать
brain sync --source github # один источник сейчас, без расписания
brain sync --rescan        # забрать всё заново (после правки коннектора)
brain search "ошибка бота клуба" -n 5
brain search "вебхук" --project club-bot --days 30  # только в проекте и не старше 30 дней
brain recent               # что нового за 3 дня, по проектам (--days, --project, --source)
brain project              # список проектов; brain project club-landing — карточка проекта
brain show 42              # запись целиком (длинные — кусками, --offset)
brain status               # сколько записей, живы ли коннекторы, очередь пересказа
brain summarize --limit 10
brain overview             # что верно сейчас — то же, что видит нейронка
brain topic клуб           # всё по теме вместе с частями
brain topics               # дерево тем; merge <откуда> <куда> — слить дубль, parent <тема> <родитель>,
                               # rename <тема> <имя>, kind <тема> <project|person|area|self>
brain fact move <№> <тема> # перенести факт; brain fact status <№> <done|cancelled|wrong|dropped>
brain fact drop <№> [<№> …]          # убрать шум: не виден ни в обзоре, ни в истории
brain knowledge consolidate          # свести очередь кандидатов сейчас
brain knowledge backfill --days 90   # извлечь факты из уже пересказанных записей (или --ids 1,2,3)
brain mcp                  # MCP-сервер (его запускает Claude сам)
```

## Как устроено

```
brain/connectors/   источники: каждый отвечает «что нового с прошлого раза»
  claude_code.py    ~/.claude/projects/*/*.jsonl (без subagents и служебных сообщений)
  codex.py          ~/.codex/sessions/**/rollout-*.jsonl и сжатые .jsonl.zst (только разговоры с человеком)
  kimi.py           Kimi Code / CLI и встроенная история Kimi Desktop (только основные разговоры)
  chatgpt_export.py архивы экспорта ChatGPT из папки inbox/
  github.py         GitHub через gh: PR и issues с участием пользователя, коммиты по месяцам, README
  mail.py           почта по IMAP: пароль, пачки, курсор; стратегии gmail.py и yandex_mail.py,
                    разбор писем mailparse.py, слой над imaplib mailbox.py
  notion.py         страницы, вложенные заметки и записи баз через REST API Notion
  youtube.py        видео своих каналов: статистика и комментарии через YouTube Data API
  telegram.py       посты своих публичных каналов со страницы t.me/s/<канал>
brain/secret_store.py пароли, токены и ключи (модели и источников) в связке ключей macOS, запись через stdin
brain/autostart.py  фоновая синхронизация: агент launchd local.brain.sync с путями этой установки
brain/setup_views.py экран «Настройка»: модель, источники с проверкой, автозапуск, слой знаний
install.sh          установка и обновление одной командой; в конце — значок и настройка в браузере
brain/sync.py       прогон коннекторов по расписанию: файл перечитывается, только если изменился
                    и в нём 30 минут тишины; API-источник — с сохранённого курсора
brain/db.py         SQLite: records + полнотекстовый индекс FTS5 (trigram)
brain/summarize.py  карточка от дешёвой модели: название, краткое содержание,
                    вопросы для поиска, ключевые слова, атомы (ошибки, команды, решения)
                    и кандидатов в факты, если включён knowledge.enabled
brain/facts.py      ядро знаний: дерево тем с синонимами, факты со статусами и источниками, «запомни»
brain/consolidate.py сведение кандидатов по теме: операции модели, правило времени, факты человека не трогаются
brain/pages.py      страницы для ИИ из фактов: обзор, тема, открытое, идеи
brain/search.py     BM25 с весами (карточка важнее сырого текста) × свежесть
brain/projects.py   ключ проекта (папка и репозиторий с одним именем — один проект), список и поиск по имени
brain/context.py    готовый текст «что нового» и карточки проекта для MCP и терминала
brain/mcp_server.py инструменты для Claude/Codex: архив и слой «Сейчас»
brain/health.py     не молчит ли источник дольше, чем для него обычно
brain/topics.py     темы записей и похожие записи для графа панели
brain/graph_views.py данные раздела «Граф»: центры тем и источников, связи между ними, записи
brain/web/          исходники панели базы (brain dashboard)
data/brain.db       сама база (в git не попадает)
```

## Пересказ (нужна модель)

Модель выбирается на экране «Настройка» (шаг 1) или в BrainBar → «Модель и провайдер…»: любой
OpenAI-совместимый API, по умолчанию SimpleClaw. Ключ уходит в связку ключей macOS (сервис `brain-llm`,
аккаунт — адрес API), в `config.json` — только адрес и модель. Ключ в `config.json` от прежних установок
читается по-прежнему, пока его не заменят; ещё один способ — переменная `BRAIN_LLM_API_KEY`.

Без модели всё работает, но поиск идёт только по сырому тексту записей.
Первый прогон — около 2 млн токенов на всю историю; дальше понемногу.
За один `sync` пересказывается `llm.batch_limit` записей (по умолчанию 40), свежие первыми.
Записи короче `llm.min_chars` (по умолчанию 300 символов — пустой PR, короткий README) модели
не отправляются: они ищутся по своему тексту. Промпт пересказа зависит от типа записи: разговор,
обсуждение, коммиты, документ.

## Ядро знаний (слой «Сейчас»)

Включается на экране «Настройка» (шаг 5, «Слой знаний», бета) или в `config.json`:

```json
"knowledge": {"enabled": true, "owner": "Ваше имя"}
```

`owner` — чья это база: факты о вас идут в тему «я», а не в тему-человека. Спека —
`docs/superpowers/specs/2026-11-28-knowledge-core-design.md`.

1. Пересказ тем же вызовом отдаёт кандидатов в факты (`fact_candidates`) — только для записей не старше
   `knowledge.window_days` (90 дней). Тема создаётся сразу, и следующая запись уже видит её в списке
   «Известные темы». Ключ темы — без регистра, пробелов и знаков, у репозитория `owner/name` — только `name`.
2. `brain sync` после пересказа сводит их по темам (`consolidate.run`): модель видит актуальные факты темы
   и кандидатов и выбирает `add`, `replace`, `close`, `cancel`, `same` или `outdated`. Код не даёт старому
   источнику заменить свежий факт и не трогает факты человека — ставит им пометку о расхождении.
3. Страницы (`pages.py`) — обзор, тема, открытое, идеи — собираются из фактов при каждом запросе, без модели.
   Одни и те же тексты получают MCP, терминал и панель.

Факт никогда не удаляется — только меняет статус: `active`, `replaced`, `done`, `cancelled`, `wrong`
или `dropped`. `dropped` — не факт, а шум (хеш коммита, id формы, тестовая задача): он скрыт и из обзора,
и из истории темы. Темы складываются в дерево (`brain topics parent`): страница темы показывает и её части.
Задача или договорённость без упоминаний дольше `knowledge.stale_days` (30 дней) помечается «давно без движения»,
со сроком в прошлом — попадает в «Просрочено».

Записи, пересказанные до включения, — `brain knowledge backfill --days 90`, затем `brain sync`.
Пересказ с фактами — около 30 секунд на запись (gpt-6-luna через SimpleClaw, ноябрь 2026).

## Новый источник

1. Файл в `brain/connectors/`:
   - файлы на диске — класс от `FileConnector` с методами `files()` и `parse(path) -> [Record]`;
   - источник за API — класс от `ApiConnector` с методом `fetch(cursor)`, который отдаёт `Batch(records, cursor)`.
     Курсор — строка в любом формате, её хранит sync и сдвигает вместе с записанной пачкой.
2. У класса — `name` (ключ в config), `source` (ключ записей), `title` и `about` (как показывать людям и нейронке).
3. Настройка для экрана «Настройка»:
   - `setup_fields` — что спросить: `Field(key, label, kind="text" | "list" | "secret", help, required, account_from)`.
     Секрет не пишется в config: он уходит в связку ключей под `secret_service` и аккаунтом
     `keychain_account` (по умолчанию `default`) или значением поля `account_from`;
   - `setup_help` — где взять ключ или пароль;
   - `detect()` — что уже есть на компьютере одной строкой или `None`, быстро и без сети;
   - `check()` — пробное подключение до 20 секунд: строка об успехе или `RuntimeError` с причиной.
4. Строка в `ALL` в `brain/connectors/__init__.py` и секция в `sources` в `brain/config.py`.

Курсор, дубли, индекс, расписание, пересказ, свежесть и настройка — общие. Списки источников в CLI, MCP,
панели, значке и на экране «Настройка» строятся из реестра сами.

## MCP

Подключён для всех проектов Claude Code и в Codex:

```bash
claude mcp add -s user brain -- ~/brain/bin/brain mcp
claude mcp remove brain -s user   # отключить в Claude Code
codex mcp add brain -- ~/brain/bin/brain mcp
codex mcp remove brain            # отключить в Codex
```

Инструменты:

- `overview` — что верно сейчас: кто ты, приоритеты, проекты, открытые задачи и договорённости,
  что поменялось за неделю;
- `topic` — всё по одной теме (проект, человек, область) вместе с частями и историей изменений;
- `open_items` — что висит и с кем, просроченное отдельно; `ideas` — идеи;
- `remember` — «запомни»: факт со слов человека главнее того, что мозг вывел сам;
- `set_status` — задача сделана (`done`), отменилась (`cancelled`), факт неверен (`wrong`) или это шум (`dropped`).
- `search` — поиск по словам: сначала актуальные факты, потом записи архива; `project` и `days` сужают
  его до проекта и последних дней.
- `get_record` — запись целиком.
- `recent` — что нового за последние дни (по умолчанию 3, до 30): по проектам решения, задачи,
  ошибки и исправления с id записей. До 10 проектов и 5 знаний на проект; с параметром `project` — всё.
- `project` — без имени список проектов, с именем карточка: пути, источники, последние записи,
  решения и задачи. Статус выполнения задач в базе не хранится.

Имя проекта задаётся нестрого: `club-landing`, `club_landing` и путь к папке — один проект.
Если подходит несколько проектов, инструмент вернёт список кандидатов.
`brain recent` и `brain project` печатают тот же текст, что получает нейронка.

Все инструменты, кроме `remember` и `set_status`, помечены как «только чтение» (`readOnlyHint`),
поэтому Codex вызывает их без запроса разрешения. `remember` и `set_status` записывают факт с подписью
клиента (Claude, Codex) и только со слов самого человека. После обновления сервера перезапусти Claude Code и Codex: список
инструментов читается при подключении.

## Автозапуск

`brain sync` через launchd по часам — в :00, :15, :30 и :45 (если Mac спал, пропущенный запуск
выполнится при пробуждении), лог — `~/Library/Logs/brain-sync.log`. Не `StartInterval` и не
`ProcessType: Background`: с ними macOS откладывала запуски на десятки минут.
Проект лежит в `~/brain`, а не в «Документах»: macOS не пускает фоновые задачи launchd
в защищённые папки (Документы, Рабочий стол, Загрузки) — там агент падает с «Operation not permitted».

```bash
brain autostart on       # включить (задача local.brain.sync в ~/Library/LaunchAgents)
brain autostart off      # выключить и убрать
brain autostart status   # включена ли
launchctl kickstart gui/$(id -u)/local.brain.sync   # прогнать сейчас
```

## Значок в строке меню

`~/Applications/BrainBar.app` — мозг в строке меню. Каждые 2 секунды читает `data/status.json`,
который пишут `brain sync` и `brain summarize`:

- без подписи — всё синхронизировано;
- `↻` — забирает новое из источников;
- `12/40` — пересказывает 12-ю запись из 40;
- `!` — прогон упал или прервался, либо синхронизации не было больше 45 минут;
- `?` — синхронизация ещё ни разу не запускалась.

Вверху меню — состояние базы, общее число записей и время запусков. «Открыть базу» (`⌘O`),
«Синхронизировать сейчас» (`⌘R`) и последние карточки доступны сразу. В подменю «Источники» —
таблица записей и готовых карточек; в «Настройках» — модель, автозапуск, журнал и папка проекта.
Во время работы обновляется прогресс, повторный запуск недоступен. Ошибки отдельных источников
тоже отмечаются в значке; при ошибке журнал можно открыть прямо из главного меню.
Выход из BrainBar не останавливает фоновую синхронизацию.

«Настройки → Модель и провайдер…» (`⌘,`) показывает, кто обрабатывает заметки, и позволяет
выбрать SimpleClaw, OpenRouter, OpenAI, Ollama или другой OpenAI-совместимый API.
Список моделей загружается у выбранного провайдера; название также можно ввести вручную.
Для API без поддержки `response_format: json_object` отключи запрос JSON.
После сохранения выбор применяется к следующему запуску. Текущий прогон продолжает использовать
прежнюю модель, а готовые карточки не пересоздаются. Если модели различаются, меню показывает оба выбора.

Последние выбранные модели сохраняются отдельно для каждого адреса API в `config.json`, ключи —
в связке ключей (`brain-llm`, аккаунт — адрес API). Пустое поле ключа сохраняет уже записанный ключ
этого провайдера. Ключ из `BRAIN_LLM_API_KEY` остаётся привязан к исходному профилю и не переносится
на новый адрес; явно введённый ключ имеет приоритет для выбранного профиля.
`brain model show` выводит настройки без секретов. Окно также открывается при повторном запуске BrainBar.

```bash
menubar/build.sh                                            # собрать, установить, перезапустить
menubar/build.sh --build-only                               # только сборка, без установки
~/Applications/BrainBar.app/Contents/MacOS/BrainBar --dump  # текст меню без интерфейса
```

## Панель базы

### Панель-приложение (новая)

`brain serve --open` (или «Открыть базу» в значке) поднимает локальный сервер и открывает главный экран
в браузере: поиск с фильтрами по типу знания, периоду и источнику; просроченное, задачи в работе и приоритеты;
изменения в фактах за неделю; активность по проектам и неделям. Данные живые: экран читает базу в момент
запроса и обновляется после синхронизации. Кнопка «Готово» закрывает задачу, «Вернуть» открывает её заново.

- Сервер слушает только `127.0.0.1` (порт 8787 или следующий свободный) и пускает по токену запуска:
  `--open` открывает ссылку с токеном, дальше работает кука. Адрес и токен живого сервера — в
  `data/server.json` (права 600). Автозапуска нет: сервер живёт, пока работает значок, команда в терминале или запуск из `install.sh`
  (до выхода из системы).
- **Проекты** (`#projects`, `#topic/<имя>`) — темы фактов: проекты, люди, области, тема «о тебе» первой.
  На странице темы — что верно сейчас (состояние, решения, задачи, договорённости, приоритеты, идеи; факты
  частей с пометкой), записи и история. Тему можно переименовать, слить с другой, сделать частью другой,
  сменить вид; факт — перенести в другую тему, пометить ошибкой или шумом. Всё, кроме слияния и «ошибки»,
  отменяется кнопкой «Вернуть». Это те же правки, что `brain topics` и `brain fact`: MCP видит их сразу.
- Записи темы — из её фактов и из привязанных папок (`brain/folders.py`). Папка привязывается сама, если её
  имя совпадает с именем или синонимом темы или если не меньше 60% фактов о её записях (минимум три)
  относятся к одной теме. Ручная привязка и отвязка хранятся в таблице `topic_folders` и главнее правила.
  Записи из Notion, Telegram и почты попадают на страницу темы только через факты; упоминания имени темы
  открывает «Найти упоминания в архиве».
- **База** (`#base`, фильтры в адресе: `#base?type=decision&topic=…`) — весь архив одной лентой: записи по
  дням, у каждой — темы из «Проектов» и знания. Фильтры: слово (все слова — в любом поле записи), тема,
  период, тип знания (решения, задачи, исправления, команды, ошибки, факты — бывшая вкладка «Знания»),
  источник, статус пересказа. «Скопировать как Markdown» отдаёт ленту с фильтрами, до 200 записей.
  Сверху — состояние источников (таблица по ссылке «Подробно») и «Синхронизировать сейчас»: кнопка
  запускает ту же задачу расписания, что значок (`launchctl kickstart`), и показывает прогресс пересказа.
  Метка синхронизации в сайдбаре ведёт сюда. Фоновая синхронизация выключена — кнопка предлагает
  включить её в «Настройках».
- **Настройка** (`#setup`) — пять шагов: модель, источники, подключение к нейронкам, автозапуск, слой знаний.
  Пока `config.json` нет или в нём `setup.done = false`, любой адрес ведёт сюда, а в сайдбаре вместо разделов —
  «Настройка · шаг N из 5». После «Готово — забрать данные» экран открывается из сайдбара как «Настройки»
  и сохраняет изменения сразу. Секреты уходят в связку ключей и в ответах сервера не возвращаются.
  Адреса: `GET /api/setup`, `POST /api/setup/model`, `/api/setup/sources/<имя>` (и `/check`),
  `/api/setup/autostart`, `/api/setup/knowledge`, `/api/setup/finish` (`brain/setup_views.py`).
- **Граф** (`#graph`, в адресе режим, выбранный узел, период и скрытые источники:
  `#graph?mode=all&node=t:<тема>&days=31&off=notion`) — 3D-граф тем и записей. «Карта»: центры — темы из
  «Проектов», записи без темы собраны в серые центры «<Источник> без темы»; связи — общие записи и похожие
  записи (до 6 сильнейших у центра). Клик по центру раскрывает его записи. «Все записи» — каждая запись
  и её центры. Поиск по названиям, фильтры периода и источников, «Вписать», полный экран; панель узла:
  у темы — сводка, «Связана с» и ссылка на тему, у записи — пересказ, похожие записи и «Открыть карточку».
  Раскрытые темы, подписи и раскладка хранятся в браузере (`brain.graph.v2`). Без WebGL граф не строится,
  показывается «3D недоступен в этом браузере». Данные: `GET /api/graph` (`brain/graph_views.py`); Three.js
  и `3d-force-graph` лежат в отдельном `dist/GraphPage.js`, лицензии — в `dist/GraphPage.LICENSE.txt`.
- Код: `brain/server.py` (сервер), `brain/views.py`, `brain/topic_views.py`, `brain/base_views.py` и `brain/graph_views.py` (данные для JSON — те же выборки, что у страниц для ИИ),
  `brain/app/` (интерфейс на React и Vite). Собранный интерфейс лежит в `brain/app/dist/`: для запуска
  Node.js не нужен.
- Разработка интерфейса: в одном терминале `brain serve --dev`, в другом `cd brain/app && npm ci && npm run dev`,
  открыть `http://localhost:5173`. Флаг `--dev` пускает Vite без токена — только на время разработки.
  После правок: `npm run build` и коммит `brain/app/dist/`.
- Спеки: `docs/superpowers/specs/2026-12-01-dashboard-app-design.md`, `docs/superpowers/specs/2026-12-02-dashboard-projects-design.md`,
  `docs/superpowers/specs/2026-12-02-dashboard-base-design.md`, `docs/superpowers/specs/2026-12-02-dashboard-graph-design.md`,
  `docs/superpowers/specs/2026-12-03-setup-in-panel-design.md`.

### Прежняя панель (снимок)

`brain dashboard --open` собирает `data/dashboard.html` и открывает
в браузере. Слева меню с поиском (клавиша `/`) и состоянием синхронизации, у каждой вкладки свой адрес:

- **Сейчас** (`#now`, тема — `#now/t/<имя>`, `#now/open`, `#now/ideas`) — слой фактов: те же тексты, что
  отдают `overview`, `topic`, `open_items` и `ideas` в MCP и терминале (`dashboard._now` берёт их из `pages`).
  Слева дерево тем с числом актуальных фактов вместе с частями, справа страница: имена тем — ссылки,
  «id N» открывает исходную запись, просроченное подсвечено. Шум и заменённые факты не видны, как и в MCP.
  Пустой адрес ведёт сюда, если факты есть; без слоя «Сейчас» — на «Обзор».
  Панель — снимок: фоновый `sync` её не пересобирает, свежие факты появятся после `brain dashboard`.
  Из новой панели снимок открывается по `/legacy/` и пересобирается, если ему больше 15 минут.
- **Обзор** (`#overview`) — записей, проектов, знаний из карточек; «Что нового»; проекты с наибольшим
  числом записей за неделю; записи по неделям по источникам (3 месяца, год, всё время).
  «Что нового» показывает по проектам решения, задачи, ошибки и исправления из записей, изменившихся
  за период: сегодня, 7 дней или с прошлого просмотра. Отметка просмотра хранится в браузере и сдвигается
  только кнопкой «Всё просмотрено». Видны первые 5 проектов, остальные — по кнопке. Команды и факты свёрнуты, записи без знаний идут строкой названий.
  У продолженного разговора показываются все его знания с пометкой «продолжение»: у знаний нет своей даты.
  «Скопировать как Markdown» отдаёт сводку периода целиком.
  «Закреплённые» — записи, отмеченные звёздочкой в карточке записи (или клавишей `S`): быстрый возврат
  и пакет контекста для вставки в нейронку одной кнопкой. Список хранится в браузере.
- **Граф** (`#graph`, `#graph/<id>`, `#graph/p:<ключ>`) — записи вокруг своих проектов и связи между
  похожими записями. Похожесть считается при сборке (`brain/topics.py`): ключевые слова карточек сводятся
  к основе («рилс», «рилса» — одна тема), даты, числа, файлы и пути выкидываются, сходство — косинус
  с весом idf, у каждой записи до 3 своих соседей. Граф объёмный: Three.js и `3d-force-graph`,
  физика `d3-force-3d`, камера OrbitControls, подписи `three-spritetext`. Проект из двух записей
  и больше — крупная сфера с оболочкой; вокруг него располагаются записи цвета своего источника.
  Подписи смотрят на камеру, мелкие узлы остаются различимыми при отдалении.
  - Клик выбирает запись или проект: справа панель с пересказом, темами и похожими записями (у проекта —
    связанные проекты и последние записи), её связи выделяются, остальные остаются фоном.
    Серые линии соединяют записи с проектами, фиолетовые — записи с общими темами. Второй клик открывает
    карточку или страницу проекта. «Только связанные» раскладывает заново одну окрестность: запись,
    её похожие и их похожие.
  - Фильтры по источнику и периоду; поиск подсвечивает совпадения, Enter перелетает к следующему.
  - «Вид»: связи по темам и порог их силы, объёмные области проектов, сколько подписей, разложить заново.
  - Кнопка в углу графа или `F` разворачивают его вместе с фильтрами на весь экран; `Esc` или та же кнопка
    сворачивают. Где браузер так не умеет (iPhone), граф растягивается поверх страницы.
  - Перетаскивание фона вращает камеру, правая кнопка сдвигает; колесо или щипок меняет масштаб.
    На сенсорном экране один палец вращает, два — сдвигают и приближают. Клавиши: `+` `−` `0`,
    стрелки, `Esc` снимает выбор, `Enter` открывает выбранное.
  - Раскладка по трём координатам и настройки вида запоминаются в браузере. Скрытая вкладка
    приостанавливает WebGL; системное уменьшение движения отключает перелёты и видимую симуляцию.
    Если WebGL недоступен, открывается прежний 2D-граф.
- **Проекты** (`#projects`, `#project/<ключ>`) — карточки проектов; на странице проекта — решения и задачи
  из карточек и все записи по месяцам. Папка и репозиторий с одним именем (`~/…/club-landing` и
  `vladilenm/club_landing`) — один проект.
- **Записи** (`#records`) — здоровье источников (синхронизация, ошибки, ещё идут, пропущено) и все записи
  по дням с фильтрами.

По клику на запись — карточка: пересказ, похожие записи, атомы, начало расшифровки, переход на граф.
Это снимок на момент сборки: данные вшиты в страницу, сервер и внешние скрипты не нужны. Исходники страницы —
`brain/web/` (`index.html`, `style.css`, `charts.js`, `graph.js`, `graph-3d.js`, `app.js`),
сборка склеивает их и локальный `graph-vendor.js` в один файл.
В файле то же, что в базе, поэтому он в `data/` (в git не попадает) с правами 600.

Готовый `graph-vendor.js` хранится в репозитории: Node.js не нужен для `brain dashboard`.
Для обновления библиотек: в `brain/web` выполнить `npm ci` и `npm run build`.
Версии закреплены в `package-lock.json`, лицензии — в `graph-vendor.LICENSE.txt`.
`npm run test:graph` проверяет граф в отдельном Chrome на искусственных данных без внешних запросов
(нужны Node.js, Python 3 и установленный Google Chrome; канал можно задать через `BROWSER_CHANNEL`).
`npm run test:news` так же проверяет блок «Что нового» на обзоре.

## Как это работает

Ни Docker, ни сервера базы нет. База — один файл SQLite `data/brain.db`, его читает и пишет тот,
кому он нужен в данный момент:

- `brain sync` раз в 15 минут запускает launchd: процесс забирает новое, пересказывает очередь и завершается;
- MCP-сервер `brain` запускает сам Claude, когда открывается сессия, и закрывает вместе с ней;
- BrainBar — маленькое приложение в строке меню: читает `data/status.json`, запускает команды
  и сохраняет выбор модели через `brain model`.

## Тесты

```bash
/usr/bin/python3 -m unittest discover -s tests
```

Сквозная проверка панели-приложения в браузере на тестовой базе (нужны Node.js и Google Chrome):

```bash
cd brain/app && npm ci && npm run test:smoke
```
````

`docs/sources.md`:

````diff
diff --git a/docs/sources.md b/docs/sources.md
index 75d05ef..6121653 100644
--- a/docs/sources.md
+++ b/docs/sources.md
@@ -1,6 +1,7 @@
 # Источники
 
-Каждый источник включается и настраивается мастером: `brain setup` (все) или `brain setup <имя>` (один).
+Каждый источник включается и настраивается на экране «Настройка» в панели (`brain serve --open`, потом —
+«Настройки» в сайдбаре): переключатель, поля, «Проверить».
 Здесь — что именно забирается, как часто и какие параметры можно поменять в `config.json` руками.
 Значения по умолчанию — в `brain/config.py`, пример — в `config.example.json`.
 
@@ -88,10 +89,10 @@ Gmail и Яндекс.Почта по IMAP. В базу идут только м
    - Gmail: myaccount.google.com/apppasswords (нужна двухэтапная аутентификация).
    - Яндекс: Яндекс ID → «Безопасность» → «Пароли приложений» → «Почта»; в настройках почты
      «Почтовые программы» включить IMAP и пароли приложений.
-2. `brain setup gmail` (или `brain setup yandex_mail`): мастер спросит адрес и пароль приложения,
-   положит пароль в связку ключей и проверит вход.
+2. В «Настройках» включи Gmail (или Яндекс.Почту), впиши адрес и пароль приложения, нажми «Проверить»:
+   пароль уйдёт в связку ключей, вход проверится.
 
-Вручную, без мастера: `security add-generic-password -s brain-mail -a ты@gmail.com -w`
+Вручную, без панели: `security add-generic-password -s brain-mail -a ты@gmail.com -w`
 и в `config.json` — `"sources": {"gmail": {"enabled": true, "address": "ты@gmail.com"}}`.
 
 Яндекс отдаёт заголовки по IMAP медленно и не умеет искать по ним, поэтому треды собираются по своему
@@ -114,7 +115,7 @@ Gmail и Яндекс.Почта по IMAP. В базу идут только м
    Workers не нужен. На Free создавать такие токены может владелец workspace. Токен действует с правами
    пользователя; код Brain только читает страницы. Альтернатива — внутренняя интеграция с правом
    **Read content**, которой нужно открыть корневые страницы через **Connections → Add connection**.
-2. `brain setup notion`: мастер спросит токен, положит его в связку ключей и проверит доступ.
+2. В «Настройках» включи Notion, вставь токен, нажми «Проверить»: токен уйдёт в связку ключей, доступ проверится.
 
 Вручную: `security add-generic-password -U -s brain-notion -a default -w` и в `config.json` —
 `"sources": {"notion": {"enabled": true}}`.
@@ -154,7 +155,7 @@ brain search "текст заметки" --source notion
 
 1. Google Cloud Console → проект → включить «YouTube Data API v3» → «Учётные данные» → создать ключ API
    и ограничить его этим API.
-2. `brain setup youtube`: мастер спросит каналы (`@handle`, ссылка или `UC…`) и ключ, проверит, что каналы находятся.
+2. В «Настройках» включи YouTube, впиши каналы (`@handle`, ссылка или `UC…`) и ключ, нажми «Проверить»: каналы должны найтись.
 
 Вручную: `security add-generic-password -s brain-youtube -a default -w` и в `config.json` —
 `"sources": {"youtube": {"enabled": true, "channels": ["@первый-канал"]}}`.
````

- [ ] **Step 7: Тесты проходят**

Run: `/usr/bin/python3 -m unittest discover -s tests -p test_install.py`
Expected: `Ran 10 tests`, `OK`.

Run: `/usr/bin/python3 -m unittest discover -s tests`
Expected: `Ran 415 tests`, `OK`.

- [ ] **Step 8: Commit**

```bash
git add install.sh SETUP.md README.md docs/development.md docs/sources.md tests/test_install.py
git commit -m "feat: установка открывает настройку в браузере; README для участника, SETUP.md для агента, docs/development.md

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 7: Проверка установки начисто и руками

Коммитов нет. `~/brain`, настоящую базу и автозапуск не трогать.

- [ ] **Step 1: Установка в отдельную папку**

```bash
CHECK=$(mktemp -d)
mkdir -p "$CHECK/bin"
BRAIN_HOME="$CHECK/brain" BRAIN_BIN_DIR="$CHECK/bin" BRAIN_REPO="$PWD" BRAIN_REF=feat/knowledge-core \
  BRAIN_NO_SETUP=1 BRAIN_NO_TTY=1 sh install.sh
"$CHECK/bin/brain" --help | head -3
```

Expected: «Установлено: …/brain», «Дальше: …/bin/brain serve --open — откроет настройку в браузере»; `brain --help` показывает `autostart` и `update`, без `setup`.

- [ ] **Step 2: Панель свежей установки**

```bash
env -u BRAIN_CONFIG -u BRAIN_DB "$CHECK/brain/bin/brain" serve --port 8899
```

Открыть напечатанный адрес. Expected: адрес меняется на `#setup`, заголовок «Настроим второй мозг», в меню «Настройка · шаг 1 из 5»; найденные на этом Mac источники отмечены; `config.json` в `$CHECK/brain` не появился (чтение ничего не пишет). Ничего не сохранять. Остановить сервер (Ctrl+C), удалить папку: `rm -rf "$CHECK"`.

- [ ] **Step 3: Пройти настройку на тестовой базе**

```bash
FX=$(mktemp -d)
/usr/bin/python3 tests/app_fixture.py "$FX" setup
```

Первая строка — JSON с адресом входа. Проверить в браузере:
- переход на `#setup`; неверный ключ модели → «✕ … HTTP 401»; «Заменить», ключ `sk-test` → «ключ работает · модель gpt-6-luna есть у провайдера», метка шага «готово»;
- Claude Code — «1 разговор»; Telegram: включить, `@mychannel`, «Проверить» → «✓ …»; плашка «2 источника · модель готова · автозапуск включится»;
- вкладки Claude Code / Codex / Claude Desktop показывают команду с путём проекта, «Скопировать» работает;
- слой знаний: переключатель включает поле «Как тебя зовут в записях»;
- ширина 375 px — без горизонтальной прокрутки, плашка «Готово» во всю ширину;
- «Готово — забрать данные» → `#base` с сообщением «Синхронизация запущена»; в `$FX/config.json` `setup.done = true` и нет ключа модели;
- в меню «Система → Настройки» открывает экран без плашки «Готово»; сохранённый ключ — «ключ сохранён в связке ключей · Заменить».

Остановить сервер (Ctrl+C), удалить папку: `rm -rf "$FX"`.

---

## Переход у автора (после слияния, с согласия автора)

- `brain autostart on` — снимет `com.vladilen.brain-sync`, поставит `local.brain.sync`. До этого кнопка «Синхронизировать» в панели отвечает «Фоновая синхронизация выключена», а «Настройки» показывают автозапуск выключенным: старый агент продолжает работать, но под старой меткой.
- `menubar/build.sh` — пересобрать BrainBar с ключом `BrainDir` и меткой `local.brain.sync`.
- `config.json`, ключи и база остаются; ключ модели из `config.json` продолжает читаться.
- Экран «Настройка» у автора сам не откроется: в `config.json` нет ключа `setup`. «Настройки» — в меню.

## Открыто

1. Ссылка «Где взять ключ» сейчас ведёт на `https://simple-claw.ru`; нужна ли отдельная страница и условия для участников клуба.
2. Модель по умолчанию — `gpt-6-luna`?
3. `install.sh` и `SETUP.md` ставят ветку `main` с `github.com/vladilenm/modern-second-brain`: перед раздачей ветку нужно влить в `main` и отправить на GitHub.
4. Репозиторий публичный или участники получают доступ иначе (приглашение, архив).
