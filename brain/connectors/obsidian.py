"""Локальные Markdown-заметки Obsidian, только чтение."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Iterable, List

from ..timeutil import to_iso
from .base import FileConnector, Record, home_relative


class ObsidianConnector(FileConnector):
    name = "obsidian"
    source = "obsidian"
    title = "Obsidian"
    about = "заметки Markdown из выбранных хранилищ Obsidian"
    empty_hint = "Укажи путь к хранилищу Obsidian в config.json."

    def files(self) -> Iterable[Path]:
        def raise_error(exc):
            raise exc

        for root in self.roots():
            base = Path(root)
            if not base.is_dir():
                raise FileNotFoundError(f"Хранилище Obsidian недоступно: {base}")
            for directory, names, files in os.walk(base, followlinks=False, onerror=raise_error):
                names[:] = sorted(n for n in names if not n.startswith('.') and not (Path(directory) / n).is_symlink())
                for name in sorted(files):
                    path = Path(directory) / name
                    if not name.startswith('.') and path.suffix.lower() == '.md' and not path.is_symlink():
                        yield path

    def parse(self, path: Path) -> List[Record]:
        stat = path.stat()
        return [Record(source=self.source, external_id=str(path), title=path.stem,
                       body=path.read_text(encoding='utf-8'), updated_at=to_iso(stat.st_mtime),
                       location=home_relative(str(path)), kind='document')]
