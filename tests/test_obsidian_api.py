import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from brain import config, connectors, db, sync


class ObsidianApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = str(Path(self.temp.name) / 'vault')
        self.cfg = config.load()
        self.cfg['sources']['obsidian'] = {'enabled': True, 'mode': 'local_api', 'roots': [self.root]}
        self.cfg['db_path'] = str(Path(self.temp.name) / 'brain.db')
        self.conn = db.connect(self.cfg['db_path'])
        self.addCleanup(self.conn.close)

    @patch('brain.connectors.obsidian_api.ObsidianLocalAPI')
    def test_uses_existing_api_for_recursive_read_without_filesystem_access(self, api_cls):
        api = api_cls.return_value
        api.list_dir.side_effect = lambda p: {'': ['Folder/', 'root.md', '.hidden.md', 'file.png'], 'Folder/': ['note.md']}[p]
        api.read_note.side_effect = lambda p: {'content': 'body ' + p, 'stat': {'mtime': 1700000000000}}
        run = sync.sync(self.cfg, self.conn, only='obsidian', log=lambda *_: None)
        self.assertEqual(run['obsidian']['new'], 2)
        rows = self.conn.execute('select external_id, body from records order by external_id').fetchall()
        self.assertEqual([r[0] for r in rows], [self.root + '/Folder/note.md', self.root + '/root.md'])
        self.assertEqual(api.read_note.call_count, 2)
        self.assertIsInstance(connectors.enabled(self.cfg, only='obsidian')[0], connectors.ApiConnector)

    @patch('brain.connectors.obsidian_api.ObsidianLocalAPI')
    def test_when_obsidian_is_closed_error_is_recorded_without_deleting_notes(self, api_cls):
        api_cls.return_value.list_dir.side_effect = RuntimeError('Obsidian unavailable')
        report = sync.sync(self.cfg, self.conn, only='obsidian', log=lambda *_: None)
        self.assertEqual(report['obsidian']['errors'], 1)
        self.assertIn('Obsidian unavailable', self.conn.execute("select last_error from sync_state where source='obsidian'").fetchone()[0])

    @patch('brain.connectors.obsidian_api.ObsidianLocalAPI')
    def test_preserves_identity_when_api_normalizes_unicode_path(self, api_cls):
        from brain.connectors.base import Record
        from brain.timeutil import to_iso
        import unicodedata
        from pathlib import Path

        original_path = self.root + '/' + unicodedata.normalize('NFD', 'é') + '.md'
        db.upsert(self.conn, Record(source='obsidian', external_id=original_path,
            title=Path(original_path).stem, body='same', updated_at=to_iso(1700000000), kind='document'))
        self.conn.commit()
        api_cls.return_value.list_dir.return_value = ['é.md']
        api_cls.return_value.read_note.return_value = {'content': 'same', 'stat': {'mtime': 1700000000000}}
        report = sync.sync(self.cfg, self.conn, only='obsidian', log=lambda *_: None)
        self.assertEqual((report['obsidian']['new'], report['obsidian']['changed']), (0, 0))
        self.assertEqual(self.conn.execute('select count(*) from records').fetchone()[0], 1)
