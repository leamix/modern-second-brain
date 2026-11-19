import tempfile
import unittest
from pathlib import Path

from brain import config, db, sync
from brain.connectors.obsidian import ObsidianConnector


class ObsidianTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / 'vault'
        self.root.mkdir()
        self.cfg = config.load()
        self.cfg['sources']['obsidian'] = {'enabled': True, 'roots': [str(self.root)], 'idle_minutes': 0}
        self.connector = ObsidianConnector(self.cfg)

    def test_only_visible_markdown_notes_in_vault(self):
        (self.root / 'Folder').mkdir()
        note = self.root / 'Folder' / 'Note.md'
        note.write_text('# Test\ncontent', encoding='utf-8')
        (self.root / '.obsidian').mkdir()
        (self.root / '.obsidian' / 'private.md').write_text('ignore')
        (self.root / '.hidden.md').write_text('ignore')
        (self.root / 'photo.png').write_bytes(b'image')
        (self.root / 'link.md').symlink_to(note)
        self.assertEqual(list(self.connector.files()), [note])
        record = self.connector.parse(note)[0]
        self.assertEqual((record.source, record.title, record.kind), ('obsidian', 'Note', 'document'))
        self.assertEqual(record.body, '# Test\ncontent')

    def test_sync_imports_and_updates_note(self):
        note = self.root / 'note.md'
        note.write_text('first text', encoding='utf-8')
        conn = db.connect(str(Path(self.tmp.name) / 'test.db'))
        first = sync.sync(self.cfg, conn, only='obsidian', log=lambda *_: None)
        self.assertEqual(first['obsidian']['new'], 1)
        note.write_text('changed text is longer', encoding='utf-8')
        second = sync.sync(self.cfg, conn, only='obsidian', log=lambda *_: None)
        self.assertEqual(second['obsidian']['changed'], 1)
        self.assertEqual(conn.execute('select body from records').fetchone()[0], 'changed text is longer')
        conn.close()

    def test_missing_vault_does_not_silently_look_like_success(self):
        self.root.rmdir()
        with self.assertRaises(OSError):
            list(self.connector.files())

    def test_inaccessible_vault_records_error_without_failing_entire_sync(self):
        note = self.root / 'note.md'
        note.write_text('keep me', encoding='utf-8')
        conn = db.connect(str(Path(self.tmp.name) / 'test.db'))
        sync.sync(self.cfg, conn, only='obsidian', log=lambda *_: None)
        self.root.rename(Path(self.tmp.name) / 'offline')
        report = sync.sync(self.cfg, conn, only='obsidian', log=lambda *_: None)
        self.assertEqual(report['obsidian']['errors'], 1)
        self.assertEqual(conn.execute('select count(*) from records').fetchone()[0], 1)
        self.assertIsNotNone(conn.execute("select last_error from sync_state where source = 'obsidian'").fetchone()[0])
        conn.close()

    def test_manual_only_is_skipped_by_scheduled_sync_but_explicit_sync_works(self):
        (self.root / 'note.md').write_text('manual note', encoding='utf-8')
        for source in self.cfg['sources'].values():
            source['enabled'] = False
        self.cfg['sources']['obsidian'].update(enabled=True, manual_only=True)
        conn = db.connect(str(Path(self.tmp.name) / 'test.db'))
        report = sync.sync(self.cfg, conn, log=lambda *_: None)
        self.assertNotIn('obsidian', report)
        self.assertEqual(conn.execute('select count(*) from records').fetchone()[0], 0)
        report = sync.sync(self.cfg, conn, only='obsidian', log=lambda *_: None)
        self.assertEqual(report['obsidian']['new'], 1)
        conn.close()
