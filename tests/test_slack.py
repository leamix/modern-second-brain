import json
import unittest
from unittest.mock import patch

from brain import config, db, sync
from brain.connectors.slack import SlackAPI, SlackConnector, candidate


class FakeSlack:
    def __init__(self):
        self.threads = {
            ('C1', '100.000001'): [
                {'ts': '100.000001', 'user': 'UOTHER', 'text': 'Начало'},
                {'ts': '101.000001', 'thread_ts': '100.000001', 'user': 'UME', 'text': 'Ответ'},
            ],
            ('C1', '200.000001'): [{'ts': '200.000001', 'user': 'UOTHER', 'text': 'Чужое'}],
        }
        self.fail = False

    def request(self, method, params=None):
        if method == 'auth.test':
            return {'user_id': 'UME', 'team_id': 'T1', 'url': 'https://team.slack.com/'}
        if method == 'search.messages':
            return {'messages': {'matches': [
                {'user': 'UME', 'ts': '101.000001', 'channel': {'id': 'C1'},
                 'permalink': 'https://team.slack.com/archives/C1/p101000001?thread_ts=100.000001'},
                {'user': 'UME', 'ts': '200.000001', 'channel': {'id': 'C1'}},
                {'user': 'UOTHER', 'ts': '300.000001', 'channel': {'id': 'C1'}},
            ], 'paging': {'pages': 1}}}
        raise AssertionError(method)

    def thread(self, channel, ts):
        if self.fail:
            raise RuntimeError('interrupted')
        return self.threads[(channel, ts)]


class SlackTest(unittest.TestCase):
    def setUp(self):
        self.cfg = config._merge(config.DEFAULTS, {'sources': {'slack': {'enabled': True, 'max_threads_per_run': 1}}})
        self.connector = SlackConnector(self.cfg)
        self.api = FakeSlack()
        self.identity = self.api.request('auth.test')

    def test_own_message_required_and_checkpoint_resumes(self):
        pos = {'identity': ['T1', 'UME']}
        batches = list(self.connector._pass(self.api, pos, self.identity))
        records = [r for b in batches for r in b.records]
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].external_id, 'T1:C1:100.000001')
        self.assertIn('Начало', records[0].body)
        self.assertIn('Ответ', records[0].body)
        saved = json.loads(batches[-1].cursor)
        self.assertEqual(saved['pending'], [['C1', '200.000001']])
        self.assertFalse([r for b in self.connector._pass(self.api, saved, self.identity) for r in b.records])

    def test_failed_thread_remains_queued_at_last_checkpoint(self):
        self.api.fail = True
        batches = self.connector._pass(self.api, {'identity': ['T1', 'UME']}, self.identity)
        saved = json.loads(next(batches).cursor)
        with self.assertRaisesRegex(RuntimeError, 'interrupted'):
            next(batches)
        self.assertEqual(saved['pending'][0], ['C1', '100.000001'])

    def test_thread_fetch_paginates_and_rejects_broken_pagination(self):
        api = SlackAPI('xoxp-test')
        with patch.object(api, 'request', side_effect=[
            {'messages': [{'ts': '1.1'}], 'has_more': True, 'response_metadata': {'next_cursor': 'next'}},
            {'messages': [{'ts': '1.2'}], 'has_more': False},
        ]):
            self.assertEqual(len(api.thread('C1', '1.1')), 2)
        with patch.object(api, 'request', return_value={'messages': [], 'has_more': True}):
            with self.assertRaisesRegex(RuntimeError, 'неполный'):
                api.thread('C1', '1.1')

    def test_sync_indexes_and_updates_existing_thread(self):
        conn = db.connect(':memory:')
        with patch('brain.connectors.slack.keychain.password', return_value='xoxp-test'), \
             patch('brain.connectors.slack.SlackAPI', return_value=self.api):
            result = sync.sync(self.cfg, conn, only='slack', log=lambda _: None)
            self.assertEqual(result['slack']['new'], 1)
            sync.sync(self.cfg, conn, only='slack', log=lambda _: None)
            self.api.threads[('C1', '100.000001')].append(
                {'ts': '102.000001', 'user': 'UOTHER', 'text': 'Новый ответ'})
            result = sync.sync(self.cfg, conn, only='slack', log=lambda _: None)
            self.assertEqual(result['slack']['changed'], 1)
            self.assertEqual(conn.execute("select count(*) from records where source='slack'").fetchone()[0], 1)
        conn.close()

    def test_thread_root_from_permalink(self):
        self.assertEqual(candidate({'channel': {'id': 'C1'}, 'ts': '3.1',
                                    'permalink': 'https://example.slack.com/a?thread_ts=1.1'}), ('C1', '1.1'))


if __name__ == '__main__':
    unittest.main()
