"""Slack Web API: read only threads containing a message from the token owner."""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Iterator, Optional

from .. import secret_store
from ..timeutil import to_iso
from .base import ApiConnector, Batch, Record, first_line


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class SlackAPIError(RuntimeError):
    def __init__(self, code: str):
        self.code = code
        super().__init__(f'Slack: ошибка API {code}; проверь токен и права')


class SlackAPI:
    def __init__(self, token: str):
        self.token = token
        self.opener = urllib.request.build_opener(NoRedirect)

    def request(self, method: str, params: dict = None) -> dict:
        url = 'https://slack.com/api/' + method
        request = urllib.request.Request(url, data=urllib.parse.urlencode(params or {}).encode(),
                                         headers={'Authorization': 'Bearer ' + self.token,
                                                  'User-Agent': 'brain-sync'})
        try:
            with self.opener.open(request, timeout=30) as response:
                raw = response.read(32 * 1024 * 1024 + 1)
            if len(raw) > 32 * 1024 * 1024:
                raise RuntimeError('Slack: слишком большой ответ API')
            data = json.loads(raw)
        except urllib.error.HTTPError as exc:
            code = exc.code
            exc.close()
            raise RuntimeError(f'Slack: ошибка HTTP {code}; повторим при следующем запуске') from None
        except (OSError, ValueError):
            raise RuntimeError('Slack: API недоступен или вернул некорректный ответ') from None
        if not isinstance(data, dict) or data.get('ok') is not True:
            error = data.get('error', 'invalid_response') if isinstance(data, dict) else 'invalid_response'
            if not isinstance(error, str) or not re.fullmatch(r'[a-z_]+', error):
                error = 'invalid_response'
            raise SlackAPIError(error)
        return data

    def thread(self, channel: str, ts: str) -> list:
        messages, cursor, seen = [], '', set()
        while True:
            params = {'channel': channel, 'ts': ts, 'limit': 100}
            if cursor:
                params['cursor'] = cursor
            data = self.request('conversations.replies', params)
            page = data.get('messages')
            if not isinstance(page, list):
                raise RuntimeError('Slack: некорректный список сообщений треда')
            messages.extend(page)
            next_cursor = (data.get('response_metadata') or {}).get('next_cursor') or ''
            if not next_cursor:
                if data.get('has_more'):
                    raise RuntimeError('Slack: неполный тред без курсора')
                return messages
            if next_cursor in seen:
                raise RuntimeError('Slack: пагинация треда не продвинулась')
            seen.add(next_cursor)
            cursor = next_cursor


def timestamp(value) -> str:
    if not isinstance(value, str) or not re.fullmatch(r'\d+\.\d+', value):
        raise RuntimeError('Slack: некорректное время сообщения')
    return value


def candidate(match: dict):
    channel = (match.get('channel') or {}).get('id')
    if not isinstance(channel, str) or not re.fullmatch(r'[A-Z0-9]+', channel):
        raise RuntimeError('Slack: некорректный канал в поиске')
    # Search results may expose the root only in permalink; replies accepts either ts.
    permalink = urllib.parse.urlsplit(match.get('permalink') or '')
    root = urllib.parse.parse_qs(permalink.query).get('thread_ts', [None])[0]
    ts = match.get('thread_ts') or root or match.get('ts')
    return channel, timestamp(ts)


class SlackConnector(ApiConnector):
    name = source = 'slack'
    title = 'Slack'
    about = 'треды Slack с участием владельца аккаунта'
    default_every_minutes = 15
    empty_hint = 'Подключи пользовательский токен Slack (README, раздел «Slack»).'

    def fetch(self, cursor: Optional[str]) -> Iterator[Batch]:
        try:
            token = secret_store.get(self.settings.get('keychain_service') or 'brain-slack',
                                      self.settings.get('keychain_account') or 'default')
        except RuntimeError:
            raise RuntimeError('Slack: нет токена в связке ключей (README, раздел «Slack»)') from None
        if not token.startswith('xoxp-'):
            raise RuntimeError('Slack: нужен пользовательский токен xoxp, а не токен бота')
        api = SlackAPI(token)
        identity = api.request('auth.test')
        user, team = identity.get('user_id'), identity.get('team_id')
        if not all(isinstance(x, str) and re.fullmatch(r'[A-Z0-9]+', x) for x in (user, team)) or identity.get('bot_id'):
            raise RuntimeError('Slack: не удалось определить пользователя и workspace')
        try:
            pos = json.loads(cursor) if cursor else {}
        except (ValueError, TypeError):
            pos = {}
        if not isinstance(pos, dict) or pos.get('identity') != [team, user]:
            pos = {'identity': [team, user]}
        yield from self._pass(api, pos, identity)

    def _pass(self, api, pos: dict, identity: dict) -> Iterator[Batch]:
        user, team = identity['user_id'], identity['team_id']
        if 'since' not in pos:
            pos['since'] = (datetime.now(timezone.utc) - timedelta(days=self.backfill_days)).strftime('%Y-%m-%d')
        pos.setdefault('page', 1)
        pos.setdefault('pending', [])
        pos.setdefault('seen', [])
        max_threads = max(1, int(self.settings.get('max_threads_per_run', 5)))
        processed, search_pages = 0, 0
        while processed < max_threads:
            if not pos['pending']:
                if pos['page'] == 0:
                    break
                if search_pages >= 5:
                    break
                query = f'from:<@{user}> after:{pos["since"]}'
                result = api.request('search.messages', {'query': query, 'count': 100,
                                                          'page': pos['page'], 'sort': 'timestamp',
                                                          'sort_dir': 'asc'})
                results = result.get('messages') or {}
                matches, paging = results.get('matches'), results.get('paging') or {}
                if not isinstance(matches, list):
                    raise RuntimeError('Slack: некорректный результат поиска')
                page = int(pos['page'])
                pages = int(paging.get('pages', 1))
                if pages > 100:
                    raise RuntimeError('Slack: поиск превышает предел 100 страниц; уменьши backfill_days')
                seen = set(pos['seen'])
                pending = []
                for match in matches:
                    if not isinstance(match, dict) or match.get('user') != user:
                        continue
                    channel, ts = candidate(match)
                    key = channel + ':' + ts
                    if key not in seen:
                        pending.append([channel, ts])
                        seen.add(key)
                pos['pending'] = pending
                pos['seen'] = sorted(seen)
                pos['page'] = page + 1 if page < pages else 0
                search_pages += 1
                # Save discovery before fetching so an interruption never advances past it.
                yield Batch([], json.dumps(pos, sort_keys=True))
                if not pending and pos['page'] == 0:
                    break
                if not pending:
                    continue
            channel, ts = pos['pending'][0]
            try:
                messages = api.thread(channel, ts)
            except SlackAPIError as exc:
                if exc.code not in ('thread_not_found', 'channel_not_found', 'not_in_channel'):
                    raise
                # Deleted or inaccessible threads must not block the rest of the queue.
                pos['pending'].pop(0)
                processed += 1
                yield Batch([], json.dumps(pos, sort_keys=True))
                continue
            if not isinstance(messages, list) or not all(isinstance(m, dict) for m in messages):
                raise RuntimeError('Slack: некорректный тред')
            records = []
            if any(m.get('user') == user for m in messages):
                records = [self.record(team, channel, messages, identity)]
            pos['pending'].pop(0)
            processed += 1
            yield Batch(records, json.dumps(pos, sort_keys=True))
            if not pos['pending'] and pos['page'] == 0:
                break
        if not pos['pending'] and pos['page'] == 0:
            # Start a new scan next time: existing threads can receive replies from others.
            pos = {'identity': [team, user]}
        yield Batch([], json.dumps(pos, sort_keys=True))

    @staticmethod
    def record(team: str, channel: str, messages: list, identity: dict) -> Record:
        if not messages:
            raise RuntimeError('Slack: пустой тред')
        messages = sorted(messages, key=lambda m: float(timestamp(m.get('ts'))))
        root = timestamp(messages[0].get('thread_ts') or messages[0]['ts'])
        turns = []
        for m in messages:
            text = m.get('text') or ''
            files = ', '.join(f.get('name', '') for f in m.get('files', []) if isinstance(f, dict) and f.get('name'))
            if files:
                text += '\nВложения: ' + files
            if text:
                turns.append(f"{to_iso(float(m['ts']))} {m.get('user') or m.get('username') or 'Slack'}: {text}")
        body = '\n\n'.join(turns)
        title = first_line(messages[0].get('text') or '') or 'Тред Slack'
        base = identity.get('url', '')
        url = urllib.parse.urlsplit(base)
        location = None
        if url.scheme == 'https' and url.hostname and url.hostname.endswith('.slack.com'):
            location = f'https://{url.hostname}/archives/{channel}/p{root.replace(".", "")}'
        return Record('slack', f'{team}:{channel}:{root}', title, body,
                      to_iso(float(messages[-1]['ts'])), started_at=to_iso(float(messages[0]['ts'])),
                      location=location, kind='discussion')
