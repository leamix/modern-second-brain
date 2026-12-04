"""Тесты артефактов записи: /usr/bin/python3 -m unittest tests.test_artifacts (из корня проекта)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pathlib as _pathlib, sys as _sys  # noqa: E401
_sys.path.insert(0, str(_pathlib.Path(__file__).resolve().parent))  # и для `-m unittest tests.test_X`
import _pin_security  # noqa: F401,E402 — BRAIN_SECURITY не указывает на настоящую связку ключей
from brain import artifacts  # noqa: E402


class LinksTests(unittest.TestCase):
    def test_links_trimmed_deduplicated_and_split_into_host_and_path(self):
        body = ("Смотри https://www.example.com/docs/guide/, потом https://example.com/a_(b) и снова "
                "https://www.example.com/docs/guide/. Ещё http://localhost:8787 и https://t.me/vladm/999.")
        links = artifacts.extract(body, [], None)["links"]
        self.assertEqual([x["url"] for x in links],
                         ["https://www.example.com/docs/guide/", "https://example.com/a_(b)", "https://t.me/vladm/999"])
        self.assertEqual((links[0]["host"], links[0]["path"]), ("example.com", "/docs/guide"))

    def test_source_link_is_not_repeated(self):
        body = "Пост https://t.me/vladm/999 и https://github.com/x/y"
        links = artifacts.extract(body, [], "https://t.me/vladm/999")["links"]
        self.assertEqual([x["url"] for x in links], ["https://github.com/x/y"])

    def test_cyrillic_path_is_decoded(self):
        links = artifacts.extract("https://ru.wikipedia.org/wiki/%D0%9C%D0%BE%D0%B7%D0%B3", [], None)["links"]
        self.assertEqual(links[0]["path"], "/wiki/Мозг")


class FilesTests(unittest.TestCase):
    def test_files_from_text_and_attachments(self):
        body = ("Поправил brain/server.py и ~/brain/README.md, приложил [вложения: отчёт.pdf, фото.jpg]. "
                "Библиотека three.js не файл, как и https://site.com/page.html.")
        self.assertEqual(artifacts.extract(body, [], None)["files"],
                         ["отчёт.pdf", "фото.jpg", "brain/server.py", "~/brain/README.md"])


class CommandsTests(unittest.TestCase):
    def test_commands_from_knowledge_code_blocks_and_inline_code(self):
        body = ("Запусти:\n```bash\n# сборка\nnpm run build\n$ bin/brain serve --open\n```\n"
                "Потом `git status` и `не команда`.")
        atoms = [("command", "Проверка: `brain sync` и `brain show 12`"), ("decision", "`git push` не делаем")]
        self.assertEqual(artifacts.extract(body, atoms, None)["commands"],
                         ["brain sync", "brain show 12", "npm run build", "bin/brain serve --open", "git status"])

    def test_command_knowledge_without_backticks_is_taken_whole(self):
        self.assertEqual(artifacts.extract("", [("command", "launchctl kickstart gui/501/x")], None)["commands"],
                         ["launchctl kickstart gui/501/x"])


class LimitsTests(unittest.TestCase):
    def test_lists_are_capped(self):
        body = " ".join(f"https://example.com/{i} file{i}.py `git log -{i}`" for i in range(60))
        found = artifacts.extract(body, [], None)
        self.assertEqual((len(found["links"]), len(found["files"]), len(found["commands"])),
                         (artifacts.MAX_LINKS, artifacts.MAX_FILES, artifacts.MAX_COMMANDS))


if __name__ == "__main__":
    unittest.main()
