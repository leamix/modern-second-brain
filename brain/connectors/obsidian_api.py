"""Obsidian через уже настроенный локальный REST API; только чтение."""
from __future__ import annotations

import json
from contextlib import closing
from pathlib import Path, PurePosixPath
import shutil
import sqlite3
import subprocess
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from typing import Iterator, Optional

from ..timeutil import to_iso
from .base import ApiConnector, Batch, Record, home_relative


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class ObsidianLocalAPI:
    def __init__(self):
        try:
            executable = shutil.which('codex') or '/opt/homebrew/bin/codex'
            p = subprocess.run([executable, 'mcp', 'get', 'obsidian-mcp', '--json'],
                               capture_output=True, text=True, timeout=15, check=True)
            env = json.loads(p.stdout)['transport']['env']
            self.key = env['OBSIDIAN_API_KEY']
            port = int(env.get('OBSIDIAN_PORT', 27123))
            if env.get('OBSIDIAN_HOST', '127.0.0.1') != '127.0.0.1' or port != 27123 or not self.key:
                raise ValueError('unexpected endpoint')
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
            raise RuntimeError('Obsidian: проверь локальный MCP obsidian-mcp в Codex') from None
        self.base = 'http://127.0.0.1:27123/vault/'
        self.opener = urllib.request.build_opener(NoRedirect)

    def get_json(self, path: str, note: bool = False) -> dict:
        headers = {'Authorization': 'Bearer ' + self.key, 'Accept':
                   'application/vnd.olrapi.note+json' if note else 'application/json'}
        request = urllib.request.Request(self.base + urllib.parse.quote(path, safe='/'), headers=headers)
        try:
            with self.opener.open(request, timeout=10) as response:
                data = response.read(16 * 1024 * 1024 + 1)
            if len(data) > 16 * 1024 * 1024:
                raise RuntimeError('Obsidian: слишком большой ответ')
            result = json.loads(data)
            if not isinstance(result, dict):
                raise ValueError('invalid response')
            return result
        except (OSError, ValueError, urllib.error.URLError):
            raise RuntimeError('Obsidian: локальный API недоступен; открой нужное хранилище в Obsidian') from None

    def list_dir(self, path: str):
        files = self.get_json(path).get('files')
        if not isinstance(files, list) or not all(isinstance(item, str) for item in files):
            raise RuntimeError('Obsidian: некорректный список файлов')
        return files

    def read_note(self, path: str):
        return self.get_json(path, note=True)


class ObsidianApiConnector(ApiConnector):
    name = 'obsidian'
    source = 'obsidian'
    title = 'Obsidian'
    about = 'заметки Markdown из выбранных хранилищ Obsidian'
    default_every_minutes = 15

    def fetch(self, cursor: Optional[str]) -> Iterator[Batch]:
        roots = self.settings.get('roots') or []
        if len(roots) != 1:
            raise RuntimeError('Obsidian: укажи одно хранилище для локального API')
        root = Path(roots[0]).expanduser()
        # Obsidian may return NFC paths while the filesystem returned decomposed
        # names. Reuse the existing identity so switching transports adds no copies.
        db_uri = Path(self.cfg['db_path']).expanduser().resolve().as_uri() + '?mode=ro'
        with closing(sqlite3.connect(db_uri, uri=True)) as conn:
            existing = {}
            for (path,) in conn.execute("SELECT external_id FROM records WHERE source = ? ORDER BY id", (self.source,)):
                existing.setdefault(unicodedata.normalize('NFC', path), path)
        api = ObsidianLocalAPI()
        folders, batch = [''], []
        while folders:
            folder = folders.pop()
            for entry in api.list_dir(folder):
                # A directory listing must contain immediate, visible children.
                name = entry[:-1] if entry.endswith('/') else entry
                if not name or name.startswith('.') or '/' in name or name in ('.', '..'):
                    continue
                relative = folder + entry
                if entry.endswith('/'):
                    folders.append(relative)
                elif entry.lower().endswith('.md'):
                    data = api.read_note(relative)
                    content, stat = data.get('content'), data.get('stat') or {}
                    if not isinstance(content, str) or not isinstance(stat.get('mtime'), (int, float)):
                        raise RuntimeError('Obsidian: некорректные данные заметки')
                    path = root.joinpath(*PurePosixPath(relative).parts)
                    path = Path(existing.get(unicodedata.normalize('NFC', str(path)), str(path)))
                    batch.append(Record(source=self.source, external_id=str(path), title=path.stem,
                                        body=content, updated_at=to_iso(stat['mtime'] / 1000),
                                        location=home_relative(str(path)), kind='document'))
                    if len(batch) >= 20:
                        yield Batch(batch, '')
                        batch = []
        if batch:
            yield Batch(batch, '')
