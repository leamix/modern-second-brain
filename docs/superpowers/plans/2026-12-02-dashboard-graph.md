# Раздел «Граф» в панели — план реализации

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** перенести 3D-граф из прежней панели в новое приложение `brain/app` разделом «Граф»: темы фактов — центры, записи без темы — серые центры по источникам, режимы «Карта» и «Все записи», поиск, фильтры, панель узла.

**Architecture:** сервер отдаёт `GET /api/graph` (`brain/graph_views.py`): центры, связи между ними, записи и пары похожих записей компактными массивами; пары берутся из готового кэша `views.Similar`. Клиент строит модель и видимую часть графа (`src/graph/data.ts`, без DOM), рисует её через `3d-force-graph` (`src/graph/scene.ts` — перенос `brain/web/graph-3d.js` на TypeScript) и показывает в странице `GraphPage` с панелью `GraphPanel`. Страница грузится лениво: Three.js попадает в отдельный `dist/GraphPage.js`.

**Tech Stack:** Python 3.9 (только стандартная библиотека), SQLite; React 19, Vite 8, TypeScript 7 (strict, `noUnusedLocals`); `3d-force-graph` 1.80.1, `three` 0.187.0, `three-spritetext` 1.10.0, `d3-force-3d` 3.0.6; Playwright для сквозной проверки.

**Спецификация:** `docs/superpowers/specs/2026-12-02-dashboard-graph-design.md`.

## Global Constraints

- Python — `/usr/bin/python3` (3.9), только стандартная библиотека; тесты: `/usr/bin/python3 -m unittest discover -s tests`.
- Пакеты графа — точные версии: `3d-force-graph` 1.80.1, `three` 0.187.0, `three-spritetext` 1.10.0, `d3-force-3d` 3.0.6, `@types/three` 0.187.0 (dev).
- Без 2D-запасного варианта: без WebGL — сообщение «3D недоступен в этом браузере».
- Стиль — стекло, как остальные разделы; все надписи интерфейса по-русски.
- `brain/app/dist/` в git: после правок интерфейса — `npm run build` и коммит `dist/`. Имена файлов сборки — `[name].js`.
- Сквозная проверка не ходит в сеть (шрифты подменяются), узлы выбираются через поиск, а не кликом по холсту.
- Проверять на настоящих данных только на копии базы (`sqlite3 … ".backup"`), настоящую базу не менять и синхронизацию не запускать.
- Коммиты заканчиваются строкой `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Ветка — `feat/knowledge-core`; в `main` и в удалённый репозиторий не отправлять.

## Карта файлов

| Файл | Что делает |
|---|---|
| `brain/graph_views.py` (новый) | ответ `/api/graph`: центры, связи центров (`hub_links`), записи, пары |
| `brain/server.py` | маршрут `GET /api/graph` |
| `tests/test_graph_views.py` (новый) | центры, записи, связи, кэш |
| `tests/test_server.py` | 401 без куки, 200 и ключи с кукой |
| `brain/app/package.json`, `package-lock.json` | пакеты графа, сборка с лицензиями |
| `brain/app/scripts/licenses.mjs` (новый) | `dist/GraphPage.LICENSE.txt` |
| `brain/app/vite.config.ts` | порог предупреждения о размере чанка |
| `brain/app/src/graph/d3-force-3d.d.ts` (новый) | типы для `forceCollide` |
| `brain/app/src/route.ts` | страница `{ page: "graph", graph: { mode, node, days, off } }` |
| `brain/app/src/api.ts` | типы `GraphHub`, `GraphData`, `api.graph()` |
| `brain/app/src/format.ts`, `src/styles/app.css` (палитра) | 10 цветов источников, `sourceVar` |
| `brain/app/src/graph/data.ts` (новый) | модель, фильтр, видимый граф, поиск — без DOM |
| `brain/app/src/graph/scene.ts` (новый) | 3D-сцена: силы, подписи, камера, тема, потеря контекста |
| `brain/app/src/components/GraphPanel.tsx` (новый) | панель темы, серого центра и записи |
| `brain/app/src/pages/GraphPage.tsx` (новый) | раздел: инструменты, адрес, память, сообщения |
| `brain/app/src/App.tsx`, `src/components/TopBar.tsx` | ленивая страница, вкладка «Граф» вместо ссылки на `/legacy/` |
| `brain/app/src/styles/app.css` (раздел графа) | холст, панель инструментов, панель узла, нижний лист на телефоне |
| `tests/app_fixture.py`, `brain/app/tests/smoke.mjs` | запись без темы и шаги «Графа» |
| `README.md` | описание раздела |

---

### Task 1: Данные графа на сервере

**Files:**
- Create: `brain/graph_views.py`
- Create: `tests/test_graph_views.py`
- Modify: `brain/server.py` (импорт и ветка в `Handler.api`)
- Modify: `tests/test_server.py` (класс `GraphApiTests` перед `StaticTests`)

**Interfaces:**
- Consumes: `views.Similar().refresh(conn, cfg).pairs` — список `(id, id, вес)`; `topic_views._tree(conn) -> (tree, total, children)`, где у узла дерева `id`, `name`, `kind`, а `total[id]` — действующие факты темы вместе с частями; `topic_views.record_topics(conn) -> Dict[int, List[str]]`; `connectors.registry()` — порядок и названия источников.
- Produces: `graph_views.HUB_LINKS = 6`, `graph_views.MIN_SIMILAR = 2`; `graph_views.hub_links(rec_hubs: Dict[int, Sequence[int]], pairs) -> List[List[int]]` — `[[a, b, общие, похожие]]`; `graph_views.graph(conn, cfg, similar) -> dict` с ключами `sources` (`[{source, title}]`), `hubs` (`[{key, label, kind, records, facts, last, by_source}]`, `key` — `t:<тема>` или `s:<источник>`), `hub_links`, `records` (`[[id, название, индекс источника, день, [индексы центров]]]`), `pairs` (`[[id, id, вес]]`). `GET /api/graph` отдаёт этот словарь.

- [ ] **Step 1: Написать тесты данных графа**

Создать `tests/test_graph_views.py`:

````python
"""Тесты раздела «Граф»: /usr/bin/python3 -m unittest tests.test_graph_views (из корня проекта)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_views import card, fresh_db, record, seed  # noqa: E402
from brain import db, facts, graph_views, topics, views  # noqa: E402
from brain.connectors.base import Record  # noqa: E402


class GraphTests(unittest.TestCase):
    """seed: a — «Субтитры для рилса», на неё ссылается факт темы «Клуб»; b — «Шрифты лендинга» без темы.
    Здесь же: a ещё и в теме «Рилсы», c — письмо без темы, d — «Монтаж рилса» без темы, похожая на a и b."""

    def setUp(self):
        self.cfg, self.conn = fresh_db()
        self.ids, self.a, self.b = seed(self.conn)
        db.upsert(self.conn, Record("gmail", "c", "Письмо про аренду", "текст письма", "2026-11-25T10:00:00Z"))
        self.c = self.conn.execute("SELECT id FROM records WHERE external_id = 'c'").fetchone()[0]
        self.d = record(self.conn, "d", "2026-11-24T10:00:00Z", title="Монтаж рилса")
        card(self.conn, self.d, "", "Смонтировали рилс", "рилс, монтаж")
        reels = facts.get_or_create_topic(self.conn, "Рилсы", "area")
        facts.add_fact(self.conn, reels["id"], "decision", "Рилсы по средам", "2026-11-27T10:00:00Z", "model",
                       record_id=self.a)
        self.conn.commit()

    def graph(self):
        return graph_views.graph(self.conn, self.cfg, views.Similar())

    def test_hubs_are_topics_then_sources_without_topic(self):
        g = self.graph()
        self.assertEqual([s["source"] for s in g["sources"]], ["codex", "gmail"])
        self.assertEqual([(h["key"], h["label"], h["kind"], h["records"]) for h in g["hubs"]], [
            ("t:Клуб", "Клуб", "project", 1), ("t:Рилсы", "Рилсы", "area", 1),
            ("s:codex", "Codex без темы", "source", 2), ("s:gmail", "Gmail без темы", "source", 1)])
        club = g["hubs"][0]
        self.assertEqual((club["facts"], club["last"], club["by_source"]), (4, "2026-11-27", [[0, 1]]))
        self.assertEqual(g["hubs"][2]["facts"], 0)

    def test_records_point_to_their_hubs(self):
        g = self.graph()
        rec = {r[0]: r for r in g["records"]}
        self.assertEqual([r[0] for r in g["records"]], [self.a, self.b, self.c, self.d])   # свежие первыми
        self.assertEqual(rec[self.a], [self.a, "Субтитры для рилса", 0, "2026-11-27", [0, 1]])
        self.assertEqual(rec[self.b][4], [2])
        self.assertEqual(rec[self.c][2:], [1, "2026-11-25", [3]])

    def test_folder_linked_to_topic_brings_its_records(self):
        club = facts.get_or_create_topic(self.conn, "Клуб", "project")
        facts.add_alias(self.conn, club["id"], "club-landing")   # папка привязывается к теме по имени
        self.conn.commit()
        g = self.graph()
        self.assertEqual(g["hubs"][0]["records"], 2)
        self.assertEqual({r[0]: r[4] for r in g["records"]}[self.b], [0])

    def test_links_shared_and_similar(self):
        g = self.graph()
        self.assertIn([self.a, self.b, 1.0], g["pairs"])
        self.assertEqual(g["hub_links"], [[0, 1, 1, 0], [0, 2, 0, 2], [1, 2, 0, 2]])

    def test_similar_pairs_come_from_cache(self):
        similar = views.Similar()
        with mock.patch("brain.views.topics.build", wraps=topics.build) as build:
            graph_views.graph(self.conn, self.cfg, similar)
            graph_views.graph(self.conn, self.cfg, similar)
        self.assertEqual(build.call_count, 1)


class HubLinkTests(unittest.TestCase):
    def test_shared_always_similar_needs_two_pairs(self):
        rec_hubs = {1: [0, 1], 2: [2], 3: [3], 4: [3]}
        pairs = [(1, 2, 0.5), (2, 3, 0.5), (2, 4, 0.5)]
        self.assertEqual(graph_views.hub_links(rec_hubs, pairs), [[0, 1, 1, 0], [2, 3, 0, 2]])

    def test_no_self_links(self):
        self.assertEqual(graph_views.hub_links({1: [0], 2: [0]}, [(1, 2, 0.9)]), [])

    def test_weak_similar_link_dropped_when_not_top_at_either_end(self):
        # Центры 0 и 9 похожи на центры 1…7 (по 3 пары) и друг на друга слабее (2 пары):
        # у обоих концов связь 0–9 восьмая по силе — её нет. Связи 0–k и k–9 остаются.
        rec_hubs, pairs, rid = {1: [0], 2: [9]}, [(1, 2, 0.5), (1, 2, 0.5)], 100
        for hub in range(1, 8):
            for _ in range(3):
                rid += 1
                rec_hubs[rid] = [hub]
                pairs += [(1, rid, 0.5), (2, rid, 0.5)]
        kept = {(l[0], l[1]) for l in graph_views.hub_links(rec_hubs, pairs)}
        self.assertNotIn((0, 9), kept)
        self.assertEqual(kept, {(0, k) for k in range(1, 8)} | {(k, 9) for k in range(1, 8)})

if __name__ == "__main__":
    unittest.main()
````

- [ ] **Step 2: Убедиться, что тесты падают**

Run: `/usr/bin/python3 -m unittest tests.test_graph_views -v`
Expected: ошибка импорта `cannot import name 'graph_views' from 'brain'`.

- [ ] **Step 3: Написать `brain/graph_views.py`**

````python
"""Раздел «Граф» панели-приложения: темы фактов и записи вокруг них — структурой для JSON.

Центр графа — верхняя тема, к которой запись относят факты и привязанные папки (как на странице темы).
Записи без темы собраны в серые центры по источнику. Связи записей по ключевым словам — из views.Similar.
Спека: docs/superpowers/specs/2026-12-02-dashboard-graph-design.md.
"""
from __future__ import annotations

import sqlite3
from collections import Counter, defaultdict
from typing import Dict, Iterable, List, Sequence, Tuple

from . import connectors, topic_views
from .views import Similar

HUB_LINKS = 6     # у центра остаются связи «похожие записи» только с самыми сильными соседями
MIN_SIMILAR = 2   # связь только по похожим записям рисуем, если таких пар не меньше


def hub_links(rec_hubs: Dict[int, Sequence[int]], pairs: Iterable[Tuple[int, int, float]]) -> List[List[int]]:
    """[[центр, центр, общие записи, похожие записи]]: общие — запись в обоих центрах, похожие — пары
    записей из разных центров. Общие остаются всегда; связь только по похожим — если она среди HUB_LINKS
    сильнейших у одного из концов и пар не меньше MIN_SIMILAR. Сила — общие × 5 + похожие."""
    shared: Counter = Counter()
    similar: Counter = Counter()
    for hs in rec_hubs.values():
        for i, a in enumerate(hs):
            for b in hs[i + 1:]:
                shared[(min(a, b), max(a, b))] += 1
    for a, b, _w in pairs:
        for ha in rec_hubs.get(a, ()):
            for hb in rec_hubs.get(b, ()):
                if ha != hb:
                    similar[(min(ha, hb), max(ha, hb))] += 1
    strength = {p: shared[p] * 5 + similar[p] for p in set(shared) | set(similar)}
    per: Dict[int, List[Tuple[int, Tuple[int, int]]]] = defaultdict(list)
    for p, s in strength.items():
        per[p[0]].append((-s, p))
        per[p[1]].append((-s, p))
    top = {p for lst in per.values() for _, p in sorted(lst)[:HUB_LINKS]}
    return [[a, b, shared[(a, b)], similar[(a, b)]] for a, b in sorted(strength)
            if shared[(a, b)] or ((a, b) in top and similar[(a, b)] >= MIN_SIMILAR)]


def graph(conn: sqlite3.Connection, cfg: dict, similar: Similar) -> dict:
    """Центры, связи между ними, записи и пары похожих записей. Записи и центры — компактными массивами:
    на базе в 4 тысячи записей ответ около 600 КБ."""
    pairs = similar.refresh(conn, cfg).pairs
    rows = conn.execute("""SELECT id, source, COALESCE(ai_title, title) AS title, substr(updated_at, 1, 10) AS day
                           FROM records ORDER BY updated_at DESC, id DESC""").fetchall()
    tree, total, _children = topic_views._tree(conn)
    kinds = {t["name"]: t["kind"] for t in tree}
    active = {t["name"]: total[t["id"]] for t in tree}
    of = topic_views.record_topics(conn)

    registry = connectors.registry()
    order = [m["source"] for m in registry]
    titles = {m["source"]: m["title"] for m in registry}
    present = {r["source"] for r in rows}
    sources = sorted(present, key=lambda s: (order.index(s) if s in order else len(order), s))
    src = {s: i for i, s in enumerate(sources)}

    keys_of = {r["id"]: ["t:" + name for name in of.get(r["id"], [])] or ["s:" + r["source"]] for r in rows}
    stat: Dict[str, dict] = {}
    for r in rows:
        for key in keys_of[r["id"]]:
            h = stat.setdefault(key, {"records": 0, "by_source": Counter(), "last": ""})
            h["records"] += 1
            h["by_source"][src[r["source"]]] += 1
            h["last"] = max(h["last"], r["day"] or "")
    # Темы — первыми и крупными вперёд, серые центры — за ними.
    keys = sorted(stat, key=lambda k: (k.startswith("s:"), -stat[k]["records"], k))
    index = {k: i for i, k in enumerate(keys)}
    hubs = []
    for key in keys:
        name, topic, h = key[2:], key.startswith("t:"), stat[key]
        hubs.append({"key": key, "label": name if topic else f"{titles.get(name, name)} без темы",
                     "kind": kinds.get(name, "project") if topic else "source",
                     "records": h["records"], "facts": active.get(name, 0) if topic else 0, "last": h["last"],
                     "by_source": [[i, n] for i, n in h["by_source"].most_common()]})
    rec_hubs = {rid: [index[k] for k in ks] for rid, ks in keys_of.items()}
    return {
        "sources": [{"source": s, "title": titles.get(s, s)} for s in sources],
        "hubs": hubs,
        "hub_links": hub_links(rec_hubs, pairs),
        "records": [[r["id"], r["title"] or "Без названия", src[r["source"]], r["day"] or "", rec_hubs[r["id"]]]
                    for r in rows],
        "pairs": [[a, b, round(w, 2)] for a, b, w in pairs if a in rec_hubs and b in rec_hubs],
    }
````

- [ ] **Step 4: Тесты данных проходят**

Run: `/usr/bin/python3 -m unittest tests.test_graph_views -v`
Expected: `Ran 8 tests … OK`.

- [ ] **Step 5: Написать тест адреса**

В `tests/test_server.py` перед `class StaticTests(ServerCase):`:

````diff
diff --git a/tests/test_server.py b/tests/test_server.py
index 747a459..8f1c58d 100644
--- a/tests/test_server.py
+++ b/tests/test_server.py
@@ -229,6 +229,15 @@ class BaseApiTests(ServerCase):
         self.assertEqual(self.call("/api/sync", "POST", {}, headers={"Origin": "http://evil.example"})[0], 403)
 
 
+class GraphApiTests(ServerCase):
+    def test_graph(self):
+        self.assertEqual(self.call("/api/graph", cookie=False)[0], 401)
+        status, body, _ = self.call("/api/graph")
+        self.assertEqual((status, sorted(body)), (200, ["hub_links", "hubs", "pairs", "records", "sources"]))
+        self.assertEqual([h["key"] for h in body["hubs"]], ["t:Клуб", "s:codex"])
+        self.assertEqual(len(body["records"]), 2)
+
+
 class StaticTests(ServerCase):
     def test_static_files_and_app_fallback(self):
         status, body, headers = self.call("/", cookie=False)
````

Run: `/usr/bin/python3 -m unittest tests.test_server.GraphApiTests -v`
Expected: FAIL — с кукой приходит не 200 (адреса ещё нет).

- [ ] **Step 6: Подключить адрес в сервере**

````diff
diff --git a/brain/server.py b/brain/server.py
index bf70a09..2a94851 100644
--- a/brain/server.py
+++ b/brain/server.py
@@ -24,7 +24,7 @@ from pathlib import Path
 from typing import Optional, Tuple
 from urllib.parse import parse_qs, unquote, urlsplit
 
-from . import base_views, dashboard, db, folders, topic_views, views
+from . import base_views, dashboard, db, folders, graph_views, topic_views, views
 
 DIST = Path(__file__).resolve().parent / "app" / "dist"
 DEFAULT_PORT = 8787
@@ -191,6 +191,8 @@ class Handler(BaseHTTPRequestHandler):
             m = re.fullmatch(r"/api/facts/(\d+)/status", path)
             if method == "POST" and m:
                 return {"ok": True, "message": views.set_status(conn, int(m.group(1)), self.read_json().get("status"))}
+            if method == "GET" and path == "/api/graph":
+                return graph_views.graph(conn, self.app.cfg, self.app.similar)
             if path.startswith(("/api/feed", "/api/sources", "/api/sync")):
                 return self.api_base(conn, method, path, query)
             return self.api_topics(conn, method, path)
````

- [ ] **Step 7: Весь набор тестов**

Run: `/usr/bin/python3 -m unittest discover -s tests`
Expected: `OK` (было 339 тестов, стало 348).

- [ ] **Step 8: Commit**

```bash
git add brain/graph_views.py brain/server.py tests/test_graph_views.py tests/test_server.py
git commit -m "feat: адрес /api/graph — центры тем и источников, связи между ними, записи и похожие пары

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 2: Пакеты графа и сборка

**Files:**
- Modify: `brain/app/package.json`, `brain/app/package-lock.json`
- Create: `brain/app/scripts/licenses.mjs`
- Modify: `brain/app/vite.config.ts`
- Create: `brain/app/src/graph/d3-force-3d.d.ts`

**Interfaces:**
- Produces: модули `3d-force-graph`, `three`, `three-spritetext`, `d3-force-3d` (с `forceCollide<N>(radius)`, у результата `.iterations(n)`); `npm run build` пишет `dist/GraphPage.LICENSE.txt`.

- [ ] **Step 1: Поставить пакеты точными версиями**

```bash
cd brain/app
npm install --save-exact 3d-force-graph@1.80.1 three@0.187.0 three-spritetext@1.10.0 d3-force-3d@3.0.6
npm install --save-exact -D @types/three@0.187.0
npm ls three
```

Expected: `npm ls three` показывает одну версию `three@0.187.0` (у всех пакетов `deduped`).

- [ ] **Step 2: Скрипт лицензий**

Создать `brain/app/scripts/licenses.mjs`:

````js
// Лицензии пакетов графа рядом со сборкой: dist/GraphPage.LICENSE.txt.
// Vite вырезает комментарии с лицензиями из GraphPage.js, а распространять код без них нельзя.
import { readFile, writeFile } from "node:fs/promises";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const ROOTS = ["3d-force-graph", "three", "three-spritetext", "d3-force-3d"];
const FILES = ["LICENSE", "LICENSE.txt", "LICENSE.md", "license", "license.txt", "license.md", "LICENCE"];

const seen = new Map();
async function walk(name) {
  if (seen.has(name)) return;
  const dir = resolve(root, "node_modules", name);
  const pkg = JSON.parse(await readFile(resolve(dir, "package.json"), "utf8"));
  seen.set(name, { dir, pkg });
  for (const dep of Object.keys(pkg.dependencies ?? {})) await walk(dep);
}
for (const name of ROOTS) await walk(name);

const notices = [];
for (const name of [...seen.keys()].sort()) {
  const { dir, pkg } = seen.get(name);
  let text;
  for (const file of FILES) {
    try { text = await readFile(resolve(dir, file), "utf8"); break; } catch (error) {
      if (error.code !== "ENOENT") throw error;
    }
  }
  if (!text) throw new Error(`Нет файла лицензии: ${name}`);
  notices.push(`${name}@${pkg.version}\n${"=".repeat(72)}\n${text.trim()}\n`);
}
await writeFile(resolve(root, "dist/GraphPage.LICENSE.txt"), notices.join("\n"));
console.log(`Лицензии: ${notices.length} пакетов → dist/GraphPage.LICENSE.txt`);
````

В `brain/app/package.json` заменить скрипт сборки:

```json
"build": "tsc --noEmit && vite build && node scripts/licenses.mjs",
```

- [ ] **Step 3: Порог размера чанка**

````diff
diff --git a/brain/app/vite.config.ts b/brain/app/vite.config.ts
index 661323b..82754c4 100644
--- a/brain/app/vite.config.ts
+++ b/brain/app/vite.config.ts
@@ -8,6 +8,8 @@ export default defineConfig({
     outDir: "dist",
     emptyOutDir: true,
     rollupOptions: { output: { entryFileNames: "app.js", chunkFileNames: "[name].js", assetFileNames: "[name][extname]" } },
+    // GraphPage.js с Three.js весит около 1,6 МБ: грузится только в разделе «Граф», с локального сервера.
+    chunkSizeWarningLimit: 1700,
   },
   // npm run dev вместе с `brain serve --dev`: запросы к API уходят на сервер панели.
   server: { port: 5173, proxy: { "/api": "http://127.0.0.1:8787", "/legacy": "http://127.0.0.1:8787" } },
````

- [ ] **Step 4: Типы `d3-force-3d`**

Создать `brain/app/src/graph/d3-force-3d.d.ts`:

````ts
// У d3-force-3d нет своих типов; графу нужна только сила столкновений.
declare module "d3-force-3d" {
  type Collide = ((alpha: number) => void) & { iterations: (n: number) => Collide };
  export function forceCollide<N>(radius: (node: N) => number): Collide;
}
````

- [ ] **Step 5: Сборка**

Run: `cd brain/app && npm run build`
Expected: без ошибок, последняя строка `Лицензии: 37 пакетов → dist/GraphPage.LICENSE.txt`. Файл лицензий появится в коммите вместе с разделом (Task 6), сейчас его не добавлять.

- [ ] **Step 6: Commit**

```bash
git add brain/app/package.json brain/app/package-lock.json brain/app/scripts/licenses.mjs brain/app/vite.config.ts brain/app/src/graph/d3-force-3d.d.ts
git commit -m "build: пакеты 3D-графа точными версиями и сборка лицензий

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 3: Адрес раздела, тип ответа и палитра из 10 цветов

**Files:**
- Modify: `brain/app/src/route.ts`
- Modify: `brain/app/src/api.ts`
- Modify: `brain/app/src/format.ts`
- Modify: `brain/app/src/styles/app.css` (три строки с `--s1…`)

**Interfaces:**
- Produces: `GraphState = { mode: "map" | "all"; node: string; days: number; off: string[] }`, `GRAPH_DAYS = [365, 91, 31]`, страница `{ page: "graph"; graph: GraphState }` в `Page`; `parseHash("#graph?mode=all&node=t:Клуб&days=31&off=gmail,notion")` → `graph: { mode: "all", node: "t:Клуб", days: 31, off: ["gmail", "notion"] }`; `toHash` пишет параметры только не по умолчанию. `GraphHub`, `GraphData`, `api.graph(): Promise<GraphData>`. `PALETTE = 10`, `sourceVar(sources, key) -> "--sN"`, `sourceColor(sources, key) -> "var(--sN)"`.

- [ ] **Step 1: Адрес**

````diff
diff --git a/brain/app/src/route.ts b/brain/app/src/route.ts
index daf870b..59ad3a9 100644
--- a/brain/app/src/route.ts
+++ b/brain/app/src/route.ts
@@ -1,10 +1,14 @@
 // Адрес страницы — в хеше: пусто или #?q=… — «Сегодня», #projects — список тем, #topic/<имя> — тема,
-// #base?type=…&topic=… — «База» с фильтрами ленты. ?record=<id> открывает карточку записи поверх любой страницы.
+// #base?type=…&topic=… — «База» с фильтрами ленты, #graph?mode=all&node=t:<тема>&days=31&off=notion — «Граф».
+// ?record=<id> открывает карточку записи поверх любой страницы.
 export type BaseFilters = { q: string; topic: string; days: number; type: string; source: string; status: string };
 export const NO_FILTERS: BaseFilters = { q: "", topic: "", days: 0, type: "", source: "", status: "" };
+// Граф: режим, выбранный узел (t:<тема>, s:<источник>, r:<id>), период в днях и скрытые источники.
+export type GraphState = { mode: "map" | "all"; node: string; days: number; off: string[] };
+export const GRAPH_DAYS = [365, 91, 31];
 export type Page =
   | { page: "home"; q: string } | { page: "projects" } | { page: "topic"; name: string }
-  | { page: "base"; filters: BaseFilters };
+  | { page: "base"; filters: BaseFilters } | { page: "graph"; graph: GraphState };
 export type Route = Page & { record: number | null };
 
 export function parseHash(hash: string): Route {
@@ -24,6 +28,13 @@ export function parseHash(hash: string): Route {
       type: get("type"), source: get("source"), status: get("status"),
     } };
   }
+  if (path === "graph") {
+    const days = Number(params.get("days"));
+    return { page: "graph", record, graph: {
+      mode: params.get("mode") === "all" ? "all" : "map", node: params.get("node") ?? "",
+      days: GRAPH_DAYS.includes(days) ? days : 0, off: (params.get("off") ?? "").split(",").filter(Boolean),
+    } };
+  }
   const topic = /^topic\/(.+)$/.exec(path);
   if (topic) return { page: "topic", name: decodeURIComponent(topic[1]), record };
   return { page: "home", q: params.get("q") ?? "", record };
@@ -35,9 +46,16 @@ export function toHash(page: Page, record: number | null = null): string {
   if (page.page === "base") {
     for (const [k, v] of Object.entries(page.filters)) if (v) params.set(k, String(v));
   }
+  if (page.page === "graph") {
+    const g = page.graph;
+    if (g.mode === "all") params.set("mode", "all");
+    if (g.node) params.set("node", g.node);
+    if (g.days) params.set("days", String(g.days));
+    if (g.off.length) params.set("off", g.off.join(","));
+  }
   if (record !== null) params.set("record", String(record));
   const path = page.page === "projects" ? "projects" : page.page === "topic" ? `topic/${encodeURIComponent(page.name)}`
-    : page.page === "base" ? "base" : "";
+    : page.page === "base" ? "base" : page.page === "graph" ? "graph" : "";
   const query = params.toString();
   return `#${path}${query ? `?${query}` : ""}`;
 }
@@ -47,6 +65,7 @@ export function pageOf(route: Route): Page {
   if (route.page === "home") return { page: "home", q: route.q };
   if (route.page === "topic") return { page: "topic", name: route.name };
   if (route.page === "base") return { page: "base", filters: route.filters };
+  if (route.page === "graph") return { page: "graph", graph: route.graph };
   return { page: "projects" };
 }
 
````

- [ ] **Step 2: Тип ответа и запрос**

````diff
diff --git a/brain/app/src/api.ts b/brain/app/src/api.ts
index 6173f7d..dc0d545 100644
--- a/brain/app/src/api.ts
+++ b/brain/app/src/api.ts
@@ -88,6 +88,18 @@ export type SourceRow = {
 };
 export type Sources = { items: SourceRow[]; pending: number; batch_limit: number };
 
+// Раздел «Граф» (brain/graph_views.py): записи и центры компактными массивами.
+export type GraphHub = {
+  key: string; label: string; kind: string; records: number; facts: number; last: string; by_source: [number, number][];
+};
+export type GraphData = {
+  sources: { source: string; title: string }[];
+  hubs: GraphHub[];
+  hub_links: [number, number, number, number][];          // центр, центр, общие записи, похожие записи
+  records: [number, string, number, string, number[]][];  // id, название, источник, дата, центры
+  pairs: [number, number, number][];                       // id, id, сходство
+};
+
 export class ApiError extends Error {
   status: number;
   constructor(status: number, message: string) {
@@ -143,6 +155,7 @@ export const api = {
   feedMarkdown: (f: BaseFilters) => request<{ markdown: string; total: number; truncated: boolean }>(`/api/feed/markdown?${feedQuery(f)}`),
   sources: () => request<Sources>("/api/sources"),
   startSync: () => post<{ ok: boolean; message: string }>("/api/sync", {}),
+  graph: () => request<GraphData>("/api/graph"),
 };
 
 function feedQuery(f: BaseFilters, extra: Record<string, number> = {}): string {
````

- [ ] **Step 3: Палитра**

````diff
diff --git a/brain/app/src/format.ts b/brain/app/src/format.ts
index b34fa6b..662cc51 100644
--- a/brain/app/src/format.ts
+++ b/brain/app/src/format.ts
@@ -21,11 +21,13 @@ const date = (iso: string) => new Date(/^\d{4}-\d\d-\d\d$/.test(iso) ? `${iso}T1
 export const dm = (iso: string) => date(iso).toLocaleDateString("ru-RU", { day: "numeric", month: "short" }).replace(".", "");
 export const hm = (iso: string) => date(iso).toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" });
 
-// Цвет источника — по его месту в списке источников главного экрана.
-export function sourceColor(sources: { source: string }[], key: string): string {
+// Цвет источника — по его месту в общем списке (sync.sources): на всех страницах один и тот же.
+export const PALETTE = 10;
+export function sourceVar(sources: { source: string }[], key: string): string {
   const i = sources.findIndex((s) => s.source === key);
-  return `var(--s${(Math.max(i, 0) % 7) + 1})`;
+  return `--s${(Math.max(i, 0) % PALETTE) + 1}`;
 }
+export const sourceColor = (sources: { source: string }[], key: string) => `var(${sourceVar(sources, key)})`;
 
 export const RECORDS: Forms = ["запись", "записи", "записей"];
 
````

В `brain/app/src/styles/app.css` дописать три цвета в каждую из трёх строк с `--s1…--s7`:

```css
  --s1: #7C3AED; --s2: #16a070; --s3: #eb6834; --s4: #2a78d6; --s5: #e87ba4; --s6: #eda100; --s7: #008b9a; --s8: #5f9e1a; --s9: #a86b32; --s10: #b5179e;
```

```css
  :root:not([data-theme="light"]) { --s1: #8e72f2; --s2: #199e70; --s3: #d95926; --s4: #3987e5; --s5: #d55181; --s6: #c98500; --s7: #36b7c5; --s8: #7cbd34; --s9: #c48a55; --s10: #d64fc0; }
```

```css
:root[data-theme="dark"] { --s1: #8e72f2; --s2: #199e70; --s3: #d95926; --s4: #3987e5; --s5: #d55181; --s6: #c98500; --s7: #36b7c5; --s8: #7cbd34; --s9: #c48a55; --s10: #d64fc0; }
```

- [ ] **Step 4: Проверка типов**

Run: `cd brain/app && npx tsc --noEmit`
Expected: без вывода, код 0.

- [ ] **Step 5: Commit**

```bash
git add brain/app/src/route.ts brain/app/src/api.ts brain/app/src/format.ts brain/app/src/styles/app.css
git commit -m "feat: адрес #graph, тип ответа графа и палитра из 10 цветов источников

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 4: Модель графа

**Files:**
- Create: `brain/app/src/graph/data.ts`

**Interfaces:**
- Consumes: `GraphData` из `../api` (Task 3).
- Produces: типы `Hub`, `Rec`, `GNode`, `LinkKind`, `GLink`, `Mode = "map" | "all"`, `Model`, `View = { nodes, links, adj }`; функции `recId(rid) -> "r:<rid>"`, `hubRadius(count)`, `isHub(x)`, `model(d: GraphData): Model`, `passer(days, off: Set<number>, now?) -> (r: Rec) => boolean`, `visible(m, mode, expanded: Set<string>, pass): View` (заодно пересчитывает `count` и `r` центров под фильтр), `neighbors(v, id)`, `unplace(m)`, `find(m, query, pass): GNode[]` (от 2 символов, «ё» = «е», сначала центры).

- [ ] **Step 1: Написать `data.ts`**

````ts
// Модель графа из ответа /api/graph и видимая часть под режим, фильтры и раскрытые центры. Без DOM.
import type { GraphData } from "../api";

// Координаты и скорости дописывает раскладка (d3-force-3d) прямо в узлы.
type Placed = { x?: number; y?: number; z?: number; vx?: number; vy?: number; vz?: number; fx?: number; fy?: number; fz?: number };
export type Hub = Placed & {
  id: string; kind: "topic" | "source"; tkind: string; label: string;
  total: number; facts: number; last: string; bySource: [number, number][];
  kids: Rec[]; count: number; r: number;
};
export type Rec = Placed & { id: string; rid: number; kind: "record"; label: string; src: number; date: string; hubs: string[]; r: number };
export type GNode = Hub | Rec;
export type LinkKind = "shared" | "similar" | "member" | "kw";
export type GLink = {
  s: string; t: string; source: string | GNode; target: string | GNode; kind: LinkKind;
  n: number; w: number; cross: boolean; shared: number; similar: number;
};
export type Mode = "map" | "all";
export type Model = {
  sources: { source: string; title: string }[];
  hubs: Hub[]; recs: Rec[]; byId: Map<string, GNode>;
  near: Map<string, [string, number][]>;
  pairs: { a: string; b: string; w: number }[];
  hubLinks: { a: string; b: string; shared: number; similar: number }[];
};
export type View = { nodes: GNode[]; links: GLink[]; adj: Map<string, GLink[]> };

export const recId = (rid: number) => `r:${rid}`;
export const hubRadius = (count: number) => 2.5 + 2.2 * Math.pow(count, 0.4);
export const isHub = (x: GNode): x is Hub => x.kind !== "record";

export function model(d: GraphData): Model {
  const hubs: Hub[] = d.hubs.map((h) => ({
    id: h.key, kind: h.kind === "source" ? "source" : "topic", tkind: h.kind, label: h.label,
    total: h.records, facts: h.facts, last: h.last, bySource: h.by_source, kids: [], count: h.records, r: hubRadius(h.records),
  }));
  const recs: Rec[] = d.records.map(([rid, title, src, date, hs]) => ({
    id: recId(rid), rid, kind: "record", label: title, src, date, hubs: hs.map((i) => hubs[i].id), r: 1.7,
  }));
  const byId = new Map<string, GNode>([...hubs, ...recs].map((x) => [x.id, x]));
  for (const r of recs) for (const h of r.hubs) (byId.get(h) as Hub).kids.push(r);
  const near = new Map<string, [string, number][]>();
  const add = (a: string, b: string, w: number) => { const l = near.get(a); if (l) l.push([b, w]); else near.set(a, [[b, w]]); };
  const pairs = d.pairs.map(([a, b, w]) => {
    const p = { a: recId(a), b: recId(b), w };
    add(p.a, p.b, w); add(p.b, p.a, w);
    return p;
  });
  const hubLinks = d.hub_links.map(([a, b, shared, similar]) => ({ a: hubs[a].id, b: hubs[b].id, shared, similar }));
  return { sources: d.sources, hubs, recs, byId, near, pairs, hubLinks };
}

// Фильтр записей: период — по дате последней активности, источники — скрытые индексы.
export function passer(days: number, off: Set<number>, now = new Date()): (r: Rec) => boolean {
  const cut = days ? new Date(now.getTime() - days * 864e5).toISOString().slice(0, 10) : "";
  return (r) => !off.has(r.src) && r.date >= cut;
}

// Карта: все центры с записями под фильтром и записи раскрытых центров. Все записи: каждая запись и её центры.
export function visible(m: Model, mode: Mode, expanded: Set<string>, pass: (r: Rec) => boolean): View {
  const nodes: GNode[] = [], links: GLink[] = [];
  for (const h of m.hubs) {
    h.count = h.kids.filter(pass).length;
    h.r = hubRadius(h.count);
    if (h.count) nodes.push(h);
  }
  const vh = new Set(nodes.map((h) => h.id));
  const vr = m.recs.filter((r) => pass(r) && (mode === "all" || r.hubs.some((h) => expanded.has(h))));
  const rs = new Set(vr.map((r) => r.id));
  nodes.push(...vr);
  const link = (s: string, t: string, kind: LinkKind, extra: Partial<GLink> = {}): GLink =>
    ({ s, t, source: s, target: t, kind, n: 0, w: 0, cross: false, shared: 0, similar: 0, ...extra });
  if (mode === "map") {
    for (const l of m.hubLinks) if (vh.has(l.a) && vh.has(l.b)) {
      links.push(link(l.a, l.b, l.shared ? "shared" : "similar", { n: l.shared || l.similar, shared: l.shared, similar: l.similar }));
    }
  }
  for (const r of vr) for (const h of r.hubs) if (vh.has(h)) links.push(link(r.id, h, "member"));
  for (const p of m.pairs) if (rs.has(p.a) && rs.has(p.b)) {
    const a = m.byId.get(p.a) as Rec, b = m.byId.get(p.b) as Rec;
    links.push(link(p.a, p.b, "kw", { w: p.w, cross: !a.hubs.some((h) => b.hubs.includes(h)) }));
  }
  const adj = new Map<string, GLink[]>(nodes.map((x) => [x.id, []]));
  for (const l of links) { adj.get(l.s)!.push(l); adj.get(l.t)!.push(l); }
  return { nodes, links, adj };
}

// Соседи узла в видимом графе: для подсветки и панели.
export const neighbors = (v: View, id: string) => (v.adj.get(id) ?? []).map((l) => (l.s === id ? l.t : l.s));

// Новая раскладка: координаты забываем, узлы встанут заново.
export function unplace(m: Model): void {
  for (const x of [...m.hubs, ...m.recs]) {
    delete x.x; delete x.y; delete x.z; delete x.vx; delete x.vy; delete x.vz; delete x.fx; delete x.fy; delete x.fz;
  }
}

const norm = (s: string) => s.toLowerCase().replace(/ё/g, "е");

// Поиск по названиям: сначала центры, потом записи; только то, что проходит фильтры.
export function find(m: Model, query: string, pass: (r: Rec) => boolean): GNode[] {
  const q = norm(query.trim());
  if (q.length < 2) return [];
  return [...m.hubs.filter((h) => h.count && norm(h.label).includes(q)), ...m.recs.filter((r) => pass(r) && norm(r.label).includes(q))];
}
````

- [ ] **Step 2: Проверка типов**

Run: `cd brain/app && npx tsc --noEmit`
Expected: без вывода. Поведение модели проверяет сквозной сценарий в Task 6 (счётчики «1 тема», «1 группа без темы», «раскрыто 2 записи», «3 записи» → «2 записи» после фильтра).

- [ ] **Step 3: Commit**

```bash
git add brain/app/src/graph/data.ts
git commit -m "feat: модель графа — центры, записи, видимая часть под режим и фильтры, поиск

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 5: 3D-сцена

**Files:**
- Create: `brain/app/src/graph/scene.ts`

**Interfaces:**
- Consumes: `GNode`, `GLink`, `Mode`, `View`, `isHub` из `./data` (Task 4); `forceCollide` из `d3-force-3d` (Task 2).
- Produces: `webglOk(): boolean`; `type Labels = "big" | "all"`; `type Inset = { right: number; bottom: number }`; `type SceneHandlers = { onClick(x), onBackground(), onHover(x | null), onStop(), onLost(), colorVar(x) -> имя CSS-переменной, inset() -> Inset }`; `createScene(host: HTMLElement, h: SceneHandlers)` возвращает `{ setData(view, { mode, saved, fit }), focus({ sel, marked, fly }), setLabels(labels), fit(), resize(), positions(): Record<string, number[]>, dispose() }`; `type Scene = ReturnType<typeof createScene>`.

Что перенесено из `brain/web/graph-3d.js`: широкая зона попадания луча, минимальный размер узла в пикселях, подписи `SpriteText` без наложений (не больше 60; в режиме «крупные» центры меньше 12 записей без подписи; записи подписываются только в фокусе), силы (отталкивание записей −30, центров −420 на карте и −240 во «Всех записях»; длины и жёсткость связей по виду; столкновения; удержание в границах), вписывание с учётом панели справа и нижнего листа, перелёт камеры к узлу, перекраска при смене темы, пауза в скрытой вкладке, потеря WebGL-контекста. Серые центры полупрозрачные (0,4).

- [ ] **Step 1: Написать `scene.ts`**

````ts
// 3D-сцена графа: перенос brain/web/graph-3d.js. Рисует видимый граф (data.ts), подсвечивает фокус,
// подписывает узлы без наложения и водит камеру. Состояние страницы (выбор, фильтры) живёт в GraphPage.
import ForceGraph3D, { type ForceGraph3DInstance } from "3d-force-graph";
import { forceCollide } from "d3-force-3d";
import { Group, Mesh, MeshBasicMaterial, MeshLambertMaterial, SphereGeometry, Vector3, type Raycaster, type Intersection, type PerspectiveCamera } from "three";
import type { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import SpriteText from "three-spritetext";
import { isHub, type GLink, type GNode, type Mode, type View } from "./data";

export type Labels = "big" | "all";
export type Inset = { right: number; bottom: number };
export type SceneHandlers = {
  onClick: (x: GNode) => void;
  onBackground: () => void;
  onHover: (x: GNode | null) => void;
  onStop: () => void;          // раскладка успокоилась: пора сохранить координаты
  onLost: () => void;          // WebGL-контекст потерян
  colorVar: (x: GNode) => string;  // имя CSS-переменной цвета узла
  inset: () => Inset;          // часть холста под панелью узла
};
export type Scene = ReturnType<typeof createScene>;

type FG = ForceGraph3DInstance<GNode, GLink>;
type Obj = { group: Group; ball: Mesh<SphereGeometry, MeshLambertMaterial>; ring: Mesh<SphereGeometry, MeshBasicMaterial> | null; label: SpriteText | null };
type Force = { strength: (f: unknown) => Force; distance: (f: unknown) => Force; distanceMax: (d: number) => Force };

const LABEL_LIMIT = 60, BIG_HUB = 12;

// Есть ли WebGL2 и не выключен ли он.
export function webglOk(): boolean {
  try {
    const gl = document.createElement("canvas").getContext("webgl2");
    gl?.getExtension("WEBGL_lose_context")?.loseContext();
    return !!gl;
  } catch {
    return false;
  }
}

const probe = document.createElement("canvas").getContext("2d")!;
// Любой CSS-цвет → rgba с прозрачностью: 3d-force-graph берёт прозрачность ребра из его цвета.
function rgba(color: string, alpha: number): string {
  probe.fillStyle = "#000";
  probe.fillStyle = color;
  const v = String(probe.fillStyle);
  if (v.startsWith("#")) {
    const x = parseInt(v.slice(1), 16);
    return `rgba(${x >> 16},${(x >> 8) & 255},${x & 255},${alpha})`;
  }
  return v.replace(/rgba?\(([^)]+)\)/, (_m, p: string) => `rgba(${p.split(",").slice(0, 3).join(",")},${alpha})`);
}

export function createScene(host: HTMLElement, h: SceneHandlers) {
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  const ms = (t: number) => (motion.matches ? 0 : t);
  const sphere = new SphereGeometry(1, 14, 10);
  const objects = new Map<string, Obj>();
  let view: View = { nodes: [], links: [], adj: new Map() };
  let mode: Mode = "map", labels: Labels = "big";
  let sel: string | null = null, hover: string | null = null, marked: Set<string> | null = null, focus: Set<string> | null = null;
  let width = 0, height = 0, tick = 0, autoFit = true, follow = false, labelTimer = 0;
  let theme = { ink: "", muted: "", subtle: "", accent: "", surface: "" };
  const colors = new Map<string, string>();

  function readTheme() {
    const css = getComputedStyle(document.documentElement), v = (k: string) => css.getPropertyValue(k).trim();
    theme = { ink: v("--color-ink"), muted: v("--color-ink-muted"), subtle: v("--color-ink-subtle"), accent: v("--color-accent"), surface: v("--color-surface") };
    colors.clear();
  }
  const color = (x: GNode) => {
    const name = h.colorVar(x);
    if (!colors.has(name)) colors.set(name, getComputedStyle(document.documentElement).getPropertyValue(name).trim() || theme.muted);
    return colors.get(name)!;
  };
  const opacity = (x: GNode) => (x.kind === "source" ? 0.4 : 0.95);   // серые центры не перетягивают взгляд у тем
  readTheme();

  function makeNode(x: GNode): Group {
    const had = objects.get(x.id);
    if (had) return had.group;
    const group = new Group();
    const ball = new Mesh(sphere, new MeshLambertMaterial({ color: color(x), transparent: true, opacity: opacity(x), emissive: "#000000", emissiveIntensity: 0.35 }));
    ball.scale.setScalar(x.r);
    // Зона попадания шире самой сферы: мелкий узел в 2–4 px иначе не поймать курсором.
    ball.raycast = (raycaster: Raycaster, hits: Intersection[]) => {
      const center = new Vector3(x.x, x.y, x.z), ray = raycaster.ray;
      const distance = center.clone().sub(ray.origin).dot(ray.direction);
      if (distance <= 0) return;
      const pixel = 2 * distance * Math.tan(camera.fov * Math.PI / 360) / Math.max(1, height);
      const reach = Math.max(ball.scale.x * 1.2, pixel * (isHub(x) ? 12 : 7));
      const miss = Math.sqrt(ray.distanceSqToPoint(center));
      if (miss > reach) return;
      // Точное попадание важнее запаса: соседний узел не перехватит клик, даже если он ближе к камере.
      hits.push({ distance: miss <= ball.scale.x ? distance : 1e6 + miss / pixel, point: center, object: ball });
    };
    group.add(ball);
    let ring: Obj["ring"] = null;
    if (isHub(x)) {
      ring = new Mesh(sphere, new MeshBasicMaterial({ color: color(x), wireframe: true, transparent: true, opacity: 0.28 }));
      ring.scale.setScalar(x.r * 1.4);
      ring.raycast = () => {};
      group.add(ring);
    }
    objects.set(x.id, { group, ball, ring, label: null });
    return group;
  }

  function linkColor(l: GLink): string {
    if (focus?.has(l.s) && focus.has(l.t)) return rgba(theme.accent, 0.95);
    const dim = focus ? 0.12 : 1;
    if (l.kind === "shared") return rgba(theme.accent, (0.35 + 0.5 * Math.min(1, l.n / 25)) * dim);
    if (l.kind === "similar") return rgba(theme.muted, (0.18 + 0.25 * Math.min(1, l.n / 40)) * dim);
    if (l.kind === "member") return rgba(theme.subtle, 0.28 * dim);
    // Связей по ключевым словам тысячи: между разными центрами — почти прозрачные.
    return rgba(theme.accent, (l.cross ? 0.05 + 0.1 * Math.min(1, l.w) : 0.14 + 0.3 * Math.min(1, l.w)) * dim);
  }

  const fg = new ForceGraph3D(host, { controlType: "orbit", rendererConfig: { antialias: true, alpha: true } }) as unknown as FG;
  fg.backgroundColor("rgba(0,0,0,0)").showNavInfo(false).enableNodeDrag(false)
    .nodeThreeObject(makeNode).nodeLabel("").linkLabel("").linkWidth(0).linkOpacity(1).linkColor(linkColor)
    .d3AlphaDecay(0.03).d3VelocityDecay(0.35).cooldownTicks(motion.matches ? 0 : 180).cooldownTime(6000)
    .onNodeClick((x) => h.onClick(x))
    .onBackgroundClick(() => h.onBackground())
    .onNodeHover((x) => {
      hover = x?.id ?? null;
      host.style.cursor = x ? "pointer" : "";
      h.onHover(x);
      refocus();
    })
    .onEngineTick(() => {
      if (++tick % 24 === 0) {
        if (autoFit) fitNow(0);
        else if (follow && sel) flyTo(sel, 250);   // пока раскладка успокаивается, камера идёт за выбранным
      }
      if (tick % 10 === 0) scheduleLabels();
    })
    .onEngineStop(() => {
      if (autoFit) fitNow(); else if (follow && sel) flyTo(sel);
      follow = false;
      updateLabels();
      h.onStop();
    });
  const controls = fg.controls() as OrbitControls;
  controls.enableDamping = !motion.matches;
  controls.dampingFactor = 0.12;
  controls.minDistance = 20;
  controls.maxDistance = 16000;
  const renderer = fg.renderer();
  renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 2));
  const camera = fg.camera() as PerspectiveCamera;
  camera.far = 50000;
  camera.updateProjectionMatrix();

  const force = (name: string) => fg.d3Force(name) as unknown as Force;
  force("charge").strength((x: GNode) => (x.kind === "record" ? -30 : mode === "map" ? -420 : -240)).distanceMax(700);
  force("link")
    .distance((l: { kind: string; source: GNode; target: GNode; cross: boolean }) => l.kind === "member" ? 14 + l.target.r * 1.3
      : l.kind === "shared" ? 70 + l.source.r + l.target.r : l.kind === "similar" ? 150 + l.source.r + l.target.r : l.cross ? 160 : 45)
    .strength((l: GLink & { source: GNode }) => l.kind === "member" ? ((l.source as { hubs?: string[] }).hubs!.length > 1 ? 0.25 : 0.6)
      : l.kind === "shared" ? 0.08 + 0.3 * Math.min(1, l.n / 20) : l.kind === "similar" ? 0.02 + 0.05 * Math.min(1, l.n / 40)
        : l.cross ? 0.01 + l.w * 0.03 : 0.04 + l.w * 0.08);
  fg.d3Force("collide", forceCollide((x: GNode) => x.r * (x.kind === "record" ? 1.6 : 1.5) + 2).iterations(1));
  // Слабое притяжение к центру: на карте держит одиночные темы рядом с облаком.
  fg.d3Force("bounds", ((alpha: number) => {
    for (const x of view.nodes) {
      const k = (mode === "map" && isHub(x) ? 0.012 : 0.002) * alpha;
      x.vx = (x.vx ?? 0) - (x.x ?? 0) * k; x.vy = (x.vy ?? 0) - (x.y ?? 0) * k; x.vz = (x.vz ?? 0) - (x.z ?? 0) * k;
    }
  }) as never);

  // Узел без координат встаёт рядом со своим центром, центр — на сфере вокруг начала.
  function place(x: GNode, saved: Record<string, number[]>) {
    if (x.x !== undefined) return;
    const p = saved[x.id];
    if (p?.length === 3 && p.every(Number.isFinite)) { [x.x, x.y, x.z] = p; return; }
    const anchor = x.kind === "record" ? x.hubs.map((id) => view.nodes.find((n) => n.id === id)).find((n) => n?.x !== undefined) : undefined;
    const a = Math.random() * Math.PI * 2, y = Math.random() * 2 - 1, k = Math.sqrt(1 - y * y);
    const d = anchor ? anchor.r + 8 + 26 * Math.random() : 120 + 160 * Math.random();
    x.x = (anchor?.x ?? 0) + Math.cos(a) * k * d; x.y = (anchor?.y ?? 0) + y * d; x.z = (anchor?.z ?? 0) + Math.sin(a) * k * d;
    x.vx = x.vy = x.vz = 0;
  }

  function refocus() {
    const id = sel ?? hover;
    focus = null;
    if (id && view.adj.has(id)) {
      focus = new Set([id]);
      for (const l of view.adj.get(id)!) focus.add(l.s === id ? l.t : l.s);
    }
    for (const x of view.nodes) {
      const o = objects.get(x.id);
      if (!o) continue;
      const dim = (focus && !focus.has(x.id)) || (marked && !marked.has(x.id) && x.id !== sel);
      o.ball.material.opacity = dim ? (x.kind === "record" ? 0.1 : 0.14) : opacity(x);
      o.ball.material.emissive.set(x.id === sel || marked?.has(x.id) ? color(x) : "#000000");
      if (o.ring) o.ring.material.opacity = dim ? 0.05 : x.id === sel ? 0.6 : 0.28;
    }
    fg.linkColor(linkColor);
    updateLabels();
  }

  function scheduleLabels() { if (!labelTimer) labelTimer = window.setTimeout(updateLabels, 90); }
  // Подписи: выбранный, под курсором, найденные, соседи выбранного, затем крупные центры. Записи — только в фокусе.
  function updateLabels() {
    clearTimeout(labelTimer);
    labelTimer = 0;
    if (!width) return;
    const tanY = Math.tan(camera.fov * Math.PI / 360);
    const prio = (x: GNode) => (x.id === sel ? 0 : x.id === hover ? 1 : marked?.has(x.id) ? 2 : focus?.has(x.id) ? 3 : isHub(x) ? 4 : 5);
    const cand: { x: GNode; pr: number; sx: number; sy: number }[] = [];
    for (const x of view.nodes) {
      const pr = prio(x);
      if (pr === 5) continue;
      if (pr === 4 && (focus || (labels === "big" && isHub(x) && x.count < BIG_HUB))) continue;
      const p = new Vector3(x.x, x.y, x.z).project(camera);
      if (Math.abs(p.x) > 0.95 || Math.abs(p.y) > 0.92 || p.z < -1 || p.z > 1) continue;
      const px = 2 * camera.position.distanceTo(new Vector3(x.x, x.y, x.z)) * tanY / Math.max(1, height);
      const lift = Math.max(x.r, px * (isHub(x) ? 4 : 1.8)) * (isHub(x) ? 1.4 : 1) / px + 9;
      cand.push({ x, pr, sx: (p.x + 1) * width / 2, sy: (1 - p.y) * height / 2 - lift });
    }
    cand.sort((a, b) => a.pr - b.pr || (isHub(b.x) ? b.x.count : 0) - (isHub(a.x) ? a.x.count : 0));
    const chosen = new Set<string>(), rects: { x: number; y: number; w: number }[] = [];
    for (const c of cand) {
      if (chosen.size >= LABEL_LIMIT) break;
      const w = Math.min(c.x.label.length, 36) * 3.7 + 6;
      if (c.pr > 1 && rects.some((r) => Math.abs(r.x - c.sx) < r.w + w && Math.abs(r.y - c.sy) < 22)) continue;
      chosen.add(c.x.id);
      rects.push({ x: c.sx, y: c.sy, w });
    }
    for (const x of view.nodes) {
      const o = objects.get(x.id);
      if (!o) continue;
      const on = chosen.has(x.id);
      if (on && !o.label) {
        const s = new SpriteText(x.label.length > 36 ? x.label.slice(0, 35) + "…" : x.label, 8, theme.ink);
        s.fontFace = "Golos Text, system-ui, sans-serif";
        s.fontSize = 44;
        s.fontWeight = isHub(x) ? "600" : "400";
        s.backgroundColor = rgba(theme.surface, 0.82);
        s.padding = [3, 1.5];
        s.borderRadius = 3;
        s.material.depthWrite = false;
        s.material.depthTest = false;
        s.renderOrder = 10;
        s.raycast = () => {};
        o.label = s;
        o.group.add(s);
      }
      // Мелкие узлы различимы и в обзоре большой базы: не меньше пары пикселей.
      const px = 2 * camera.position.distanceTo(new Vector3(x.x, x.y, x.z)) * tanY / Math.max(1, height);
      const rad = Math.max(x.r, px * (isHub(x) ? 4 : 1.8));
      o.ball.scale.setScalar(rad);
      o.ring?.scale.setScalar(rad * 1.4);
      if (o.label) {
        o.label.visible = on;
        if (on) {
          o.label.textHeight = Math.max(3, (isHub(x) ? 13.5 : 12) * px);
          o.label.position.set(0, rad * (o.ring ? 1.4 : 1) + o.label.textHeight * 0.9, 0);
        }
      }
    }
  }

  // Центр проекции сдвигается в свободную часть холста — рядом с панелью узла.
  function resize() {
    width = host.clientWidth;
    height = host.clientHeight;
    if (!width || !height) return;
    fg.width(width).height(height);
    const { right, bottom } = h.inset();
    camera.setViewOffset(width, height, right / 2, bottom / 2 - 30, width, height);
    camera.updateProjectionMatrix();
    scheduleLabels();
  }
  function fitNow(t = ms(500)) {
    const list = view.nodes;
    if (!list.length || !width) return;
    const min = new Vector3(Infinity, Infinity, Infinity), max = new Vector3(-Infinity, -Infinity, -Infinity);
    for (const x of list) {
      min.min(new Vector3(x.x! - x.r, x.y! - x.r, x.z! - x.r));
      max.max(new Vector3(x.x! + x.r, x.y! + x.r, x.z! + x.r));
    }
    const c = min.clone().add(max).multiplyScalar(0.5);
    const { right, bottom } = h.inset();
    const tanY = Math.tan(camera.fov * Math.PI / 360), tanX = tanY * width / height;
    const freeX = Math.max(0.2, (width - right - 60) / width), freeY = Math.max(0.2, (height - bottom - 150) / height);
    const inv = camera.quaternion.clone().invert();
    let d = 80;
    for (const x of list) {
      const p = new Vector3(x.x, x.y, x.z).sub(c).applyQuaternion(inv);
      d = Math.max(d, p.z + Math.max((Math.abs(p.x) + x.r) / (tanX * freeX), (Math.abs(p.y) + x.r) / (tanY * freeY)));
    }
    const dir = camera.position.clone().sub(controls.target).normalize();
    if (!dir.lengthSq()) dir.set(0, 0, 1);
    fg.cameraPosition(c.clone().addScaledVector(dir, Math.min(15000, d)), c, t);
    scheduleLabels();
  }
  // К записи — вплотную, к центру — так, чтобы были видны его раскрытые записи.
  function flyTo(id: string, t = ms(600)) {
    const x = view.nodes.find((n) => n.id === id);
    if (!x || x.x === undefined) return;
    autoFit = false;
    let d = 220;
    if (isHub(x)) {
      let rad = x.r * 6;
      for (const l of view.adj.get(x.id) ?? []) if (l.kind === "member") {
        const r = l.source as GNode;
        if (r.x !== undefined) rad = Math.max(rad, Math.hypot(r.x - x.x!, r.y! - x.y!, r.z! - x.z!));
      }
      d = Math.max(300, rad * 3.4);
    }
    const p = new Vector3(x.x, x.y, x.z), dir = camera.position.clone().sub(controls.target).normalize();
    fg.cameraPosition(p.clone().addScaledVector(dir, d), p, t);
  }

  controls.addEventListener("start", () => { autoFit = false; follow = false; });
  controls.addEventListener("change", scheduleLabels);
  const onResize = () => resize();
  addEventListener("resize", onResize);
  // Тема оформления меняется атрибутом data-theme (кнопка в шапке) или системной настройкой.
  const recolor = () => {
    readTheme();
    for (const x of view.nodes) {
      const o = objects.get(x.id);
      if (!o) continue;
      o.ball.material.color.set(color(x));
      o.ring?.material.color.set(color(x));
      if (o.label) { o.label.color = theme.ink; o.label.backgroundColor = rgba(theme.surface, 0.82); }
    }
    refocus();
  };
  const scheme = matchMedia("(prefers-color-scheme: dark)");
  scheme.addEventListener("change", recolor);
  const themeWatch = new MutationObserver(recolor);
  themeWatch.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  const onVisible = () => { if (document.hidden) fg.pauseAnimation(); else fg.resumeAnimation(); };
  document.addEventListener("visibilitychange", onVisible);
  const onLost = (e: Event) => { e.preventDefault(); h.onLost(); };
  renderer.domElement.addEventListener("webglcontextlost", onLost);

  return {
    // Новый видимый граф. saved — сохранённые координаты режима; fit — вписать заново после раскладки.
    setData(next: View, opts: { mode: Mode; saved: Record<string, number[]>; fit: boolean }) {
      mode = opts.mode;
      view = next;
      for (const x of next.nodes) if (isHub(x)) place(x, opts.saved);
      for (const x of next.nodes) if (!isHub(x)) place(x, opts.saved);
      for (const x of next.nodes) {
        const o = objects.get(x.id);
        if (o) { o.ball.scale.setScalar(x.r); o.ring?.scale.setScalar(x.r * 1.4); }
      }
      const known = next.nodes.filter((x) => opts.saved[x.id]).length / Math.max(1, next.nodes.length);
      fg.warmupTicks(motion.matches ? 160 : known > 0.8 ? 0 : 40);
      if (opts.fit) autoFit = true;
      fg.graphData({ nodes: next.nodes, links: next.links });
      if (sel && !next.adj.has(sel)) sel = null;
      refocus();
    },
    focus(next: { sel: string | null; marked: Set<string> | null; fly: boolean }) {
      sel = next.sel;
      marked = next.marked?.size ? next.marked : null;
      resize();
      refocus();
      follow = !!sel && next.fly;
      if (follow && sel) flyTo(sel);
    },
    setLabels(next: Labels) { labels = next; updateLabels(); },
    fit() { autoFit = true; resize(); fitNow(); },
    resize,
    positions(): Record<string, number[]> {
      return Object.fromEntries(view.nodes.filter((x) => x.x !== undefined).map((x) => [x.id, [x.x!, x.y!, x.z!].map((v) => Math.round(v * 10) / 10)]));
    },
    dispose() {
      clearTimeout(labelTimer);
      removeEventListener("resize", onResize);
      scheme.removeEventListener("change", recolor);
      themeWatch.disconnect();
      document.removeEventListener("visibilitychange", onVisible);
      renderer.domElement.removeEventListener("webglcontextlost", onLost);
      fg._destructor();
      host.replaceChildren();
    },
  };
}
````

- [ ] **Step 2: Проверка типов**

Run: `cd brain/app && npx tsc --noEmit`
Expected: без вывода.

- [ ] **Step 3: Commit**

```bash
git add brain/app/src/graph/scene.ts
git commit -m "feat: 3D-сцена графа на TypeScript — перенос graph-3d.js

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 6: Раздел «Граф»

**Files:**
- Modify: `tests/app_fixture.py` (запись Gmail без темы)
- Modify: `brain/app/tests/smoke.mjs` (шаги «Графа» перед проверкой телефона)
- Create: `brain/app/src/components/GraphPanel.tsx`
- Create: `brain/app/src/pages/GraphPage.tsx`
- Modify: `brain/app/src/App.tsx`
- Modify: `brain/app/src/components/TopBar.tsx`
- Modify: `brain/app/src/styles/app.css` (убрать `a.tablink`, дописать раздел графа)
- Modify: `brain/app/dist/` (сборка)

**Interfaces:**
- Consumes: всё из Tasks 3–5; `api.record(id)` (пересказ записи), `topicHref(name)`, `NO_FILTERS`, `toHash`, `go` из `route.ts`; `ToastState` из `components/Toast`; `Icon`; форматирование `dm`, `n`, `plural`, `words`, `RECORDS`, `sourceVar`.
- Produces: `export default function GraphPage({ graph, sources, notify, openRecord })` (`graph: GraphState`, `sources: string[]` — ключи источников из `sync.sources`); `GraphPanel` (forwardRef на `<aside class="gpanel">`). В разметке, на которую опирается сквозной сценарий: поиск `#gq`, результаты `#gres`, кнопка фильтров `#gfbtn`, строка счётчиков `#gstat`, холст `.gcanvas canvas`, панель `.gpanel`.

- [ ] **Step 1: Тестовая база — запись без темы**

````diff
diff --git a/tests/app_fixture.py b/tests/app_fixture.py
index 277cb06..c13fb97 100644
--- a/tests/app_fixture.py
+++ b/tests/app_fixture.py
@@ -10,6 +10,7 @@ from pathlib import Path
 sys.path.insert(0, str(Path(__file__).resolve().parent))
 from test_views import card, make_cfg, record
 from brain import db, facts, projects, server
+from brain.connectors.base import Record
 
 out = Path(sys.argv[1])
 out.mkdir(parents=True, exist_ok=True)
@@ -28,6 +29,7 @@ card(conn, a, "[decision] Субтитры вшиваем через ffmpeg\n[to
      "Собрали рилс с субтитрами", "рилс, субтитры")
 b = record(conn, "b", iso(2), title="Шрифты лендинга", project="~/dev/club-landing")
 card(conn, b, "[fact] Шрифт Golos", "Выбрали шрифт", "шрифт, рилс")
+db.upsert(conn, Record("gmail", "c", "Письмо про аренду", "текст письма", iso(3)))   # запись без темы — серый центр графа
 club = facts.get_or_create_topic(conn, "Клуб", "project")
 facts.add_alias(conn, club["id"], "club-landing")  # папка привязывается к теме по имени
 facts.add_fact(conn, club["id"], "task", "Выложить пост", iso(8), "model",
````

- [ ] **Step 2: Шаги «Графа» в сквозном сценарии**

````diff
diff --git a/brain/app/tests/smoke.mjs b/brain/app/tests/smoke.mjs
index b132978..a6b6669 100644
--- a/brain/app/tests/smoke.mjs
+++ b/brain/app/tests/smoke.mjs
@@ -1,4 +1,5 @@
-// Сквозная проверка панели на тестовой базе: вход, показатели, поиск с фильтром, карточка записи, «Готово» и «Вернуть».
+// Сквозная проверка панели на тестовой базе: вход, показатели, поиск с фильтром, карточка записи, «Готово» и «Вернуть»,
+// «Проекты», «База» и «Граф».
 import assert from "node:assert/strict";
 import { spawn } from "node:child_process";
 import { mkdtemp, rm } from "node:fs/promises";
@@ -113,9 +114,54 @@ try {
   await page.locator(".toast", { hasText: "не установлена" }).waitFor();
   assert.equal(await page.locator("#syncbtn").isEnabled(), true);
 
-  // Телефон: без горизонтальной прокрутки.
+  // «Граф»: карта, тема из поиска раскрывает записи, запись и «Назад», карточка, «Все записи», фильтр источника.
+  // Узлы выбираются поиском: клик по точке холста в браузере без экрана ненадёжен.
+  await page.locator(".tabs button", { hasText: "Граф" }).click();
+  await page.locator(".gcanvas canvas").waitFor();
+  await page.locator("#gstat", { hasText: "1 тема" }).waitFor();
+  assert.match(await page.locator("#gstat").innerText(), /1 группа без темы/);
+  await page.locator("#gq").fill("клуб");
+  await page.locator("#gq").press("Enter");
+  await page.locator(".gpanel h2", { hasText: /^Клуб$/ }).waitFor();
+  assert.match(decodeURIComponent(page.url()), /#graph\?node=t:Клуб$/);
+  await page.locator("#gstat", { hasText: "раскрыто 2 записи" }).waitFor();
+  await page.locator(".gpanel .glist button", { hasText: "Субтитры для рилса" }).click();
+  await page.locator(".gpanel h2", { hasText: "Субтитры для рилса" }).waitFor();
+  await page.locator(".gpanel .gsum", { hasText: "Собрали рилс" }).waitFor();
+  await page.goBack();
+  await page.locator(".gpanel h2", { hasText: /^Клуб$/ }).waitFor();
+  await page.goForward();
+  await page.locator(".gpanel button", { hasText: "Открыть карточку" }).click();
+  await page.locator(".rp h2", { hasText: "Субтитры для рилса" }).waitFor();
+  await page.keyboard.press("Escape");
+  await page.locator(".rp").waitFor({ state: "detached" });
+  await page.locator(".gpanel h2", { hasText: "Субтитры для рилса" }).waitFor();
+  await page.locator(".gbar .seg button", { hasText: "Все записи" }).click();
+  await page.locator("#gstat", { hasText: "3 записи" }).waitFor();
+  await page.locator("#gfbtn").click();
+  await page.locator(".gpop label", { hasText: "Gmail" }).click();
+  await page.locator("#gstat", { hasText: "2 записи" }).waitFor();
+  assert.match(page.url(), /mode=all/);
+  assert.match(page.url(), /off=gmail/);
+
+  // Без WebGL граф не рисуется: вместо него — объяснение.
+  const nogl = await ctx.newPage();
+  await nogl.addInitScript(() => {
+    const original = HTMLCanvasElement.prototype.getContext;
+    HTMLCanvasElement.prototype.getContext = function (kind, ...args) {
+      return String(kind).startsWith("webgl") ? null : original.call(this, kind, ...args);
+    };
+  });
+  await nogl.goto(new URL(url).origin + "/#graph");
+  await nogl.locator(".gmsg h2", { hasText: "3D недоступен в этом браузере" }).waitFor();
+  await nogl.close();
+
+  // Телефон: без горизонтальной прокрутки — на «Графе» и в «Базе».
   await page.setViewportSize({ width: 375, height: 812 });
   assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 375);
+  await page.locator(".tabs button", { hasText: "База" }).click();
+  await page.locator("#feed .rcard").first().waitFor();
+  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 375);
 
   assert.deepEqual(failures, []);
   console.log("ok");
````

- [ ] **Step 3: Убедиться, что сценарий падает**

Run: `cd brain/app && npm run test:smoke`
Expected: FAIL — истекает ожидание кнопки «Граф» в `.tabs` (сейчас там ссылка на прежнюю панель).

- [ ] **Step 4: Панель узла**

Создать `brain/app/src/components/GraphPanel.tsx`:

````tsx
import { forwardRef, useEffect, useState } from "react";
import { api } from "../api";
import { dm, n, plural, RECORDS, words } from "../format";
import { isHub, type GNode, type Hub, type Model, type Mode, type Rec, type View } from "../graph/data";
import { NO_FILTERS, toHash, topicHref } from "../route";
import { Icon } from "./Icon";

const KIND: Record<string, string> = {
  project: "Тема · проект", person: "Тема · человек", area: "Тема · область", self: "Тема · о тебе", source: "Записи без темы",
};
const FACTS: [string, string, string] = ["факт", "факта", "фактов"];
const SHOWN = 8, SIMILAR = 6, RELATED = 8;

type Props = {
  node: GNode; data: Model; view: View; mode: Mode; expanded: Set<string>;
  pass: (r: Rec) => boolean; srcColor: (src: number) => string;
  onPick: (id: string) => void; onToggle: (id: string) => void; onCard: (rid: number) => void; onClose: () => void;
};

function RecList({ items, srcColor, onPick }: { items: Rec[]; srcColor: Props["srcColor"]; onPick: Props["onPick"] }) {
  return (
    <ul className="glist">
      {items.map((r) => (
        <li key={r.id}>
          <button type="button" onClick={() => onPick(r.id)}>
            <span className="dot" style={{ background: srcColor(r.src) }} /><span className="t">{r.label}</span><small>{dm(r.date)}</small>
          </button>
        </li>
      ))}
    </ul>
  );
}

// Панель выбранного узла: тема или серый центр — сводка и последние записи, запись — пересказ и похожие.
export const GraphPanel = forwardRef<HTMLElement, Props>(function GraphPanel(props, ref) {
  const { node, onClose } = props;
  return (
    <aside className="gpanel glass" ref={ref} aria-label="Выбранный узел">
      <div className="gp-head">
        <div>
          <div className="kind">{isHub(node) ? KIND[node.tkind] ?? "Тема" : "Запись"}</div>
          <h2>{node.label}</h2>
        </div>
        <button className="check" type="button" aria-label="Снять выбор" title="Снять выбор (Esc)" onClick={onClose}><Icon name="x" /></button>
      </div>
      <div className="gp-body">{isHub(node) ? <HubBody {...props} node={node} /> : <RecBody {...props} node={node} />}</div>
    </aside>
  );
});

function HubBody({ node, data, view, mode, expanded, pass, srcColor, onPick, onToggle }: Props & { node: Hub }) {
  const kids = node.kids.filter(pass).sort((a, b) => b.date.localeCompare(a.date));
  const related = (view.adj.get(node.id) ?? []).filter((l) => l.kind === "shared" || l.kind === "similar")
    .map((l) => ({ hub: data.byId.get(l.s === node.id ? l.t : l.s) as Hub, l }))
    .sort((a, b) => b.l.shared - a.l.shared || b.l.similar - a.l.similar).slice(0, RELATED);
  const split = node.bySource.map(([s]) => [s, kids.filter((r) => r.src === s).length] as const).filter(([, c]) => c > 0);
  const open = expanded.has(node.id);
  const topic = node.kind === "topic";
  return (
    <>
      <p className="nums">
        <span><b>{n(node.count)}</b> {plural(node.count, RECORDS)}{node.count !== node.total && ` из ${n(node.total)}`}</span>
        {topic && <span><b>{n(node.facts)}</b> {plural(node.facts, FACTS)}</span>}
        {node.last && <span>последняя {dm(node.last)}</span>}
      </p>
      <div className="gsplit">{split.map(([s, c]) => <i key={s} style={{ flex: c, background: srcColor(s) }} title={`${data.sources[s].title}: ${n(c)}`} />)}</div>
      <p className="gslegend">{split.slice(0, 5).map(([s, c]) => <span key={s}><i style={{ background: srcColor(s) }} />{data.sources[s].title} {n(c)}</span>)}</p>
      {!topic && (
        <p className="hint">Эти записи пока не отнесены ни к одной теме: из них не извлекли фактов, и их папка не привязана к теме. Привязать папку можно на странице темы в «Проектах».</p>
      )}
      <div className="gp-acts">
        {topic
          ? <a className="btn primary sm" href={topicHref(node.label)}>Открыть тему</a>
          : <a className="btn primary sm" href={toHash({ page: "base", filters: { ...NO_FILTERS, source: node.id.slice(2) } })}>Открыть в «Базе»</a>}
        {mode === "map" && <button className="btn sm" type="button" onClick={() => onToggle(node.id)}>{open ? "Свернуть записи" : "Показать записи"}</button>}
      </div>
      {related.length > 0 && (
        <>
          <h3>Связана с</h3>
          <ul className="glist">
            {related.map(({ hub, l }) => (
              <li key={hub.id}>
                <button type="button" onClick={() => onPick(hub.id)}>
                  <span className={`dot ${hub.kind}`} /><span className="t">{hub.label}</span>
                  <small>{l.shared ? `${n(l.shared)} общ.` : `${n(l.similar)} похож.`}</small>
                </button>
              </li>
            ))}
          </ul>
        </>
      )}
      <h3>Последние записи</h3>
      <RecList items={kids.slice(0, SHOWN)} srcColor={srcColor} onPick={onPick} />
      {kids.length > SHOWN && <p className="hint">и ещё {words(kids.length - SHOWN, RECORDS)}</p>}
    </>
  );
}

function RecBody({ node, data, pass, srcColor, onPick, onCard }: Props & { node: Rec }) {
  const [summary, setSummary] = useState<string | null | undefined>(undefined);
  useEffect(() => {
    let alive = true;
    setSummary(undefined);
    api.record(node.rid).then((r) => { if (alive) setSummary(r.summary); }, () => { if (alive) setSummary(null); });
    return () => { alive = false; };
  }, [node.rid]);
  const similar = (data.near.get(node.id) ?? []).filter(([id]) => pass(data.byId.get(id) as Rec))
    .sort((a, b) => b[1] - a[1]).slice(0, SIMILAR).map(([id]) => data.byId.get(id) as Rec);
  return (
    <>
      <p className="nums"><span><span className="dot" style={{ background: srcColor(node.src) }} />{data.sources[node.src].title}</span><span>{dm(node.date)}</span></p>
      <div className="gchips">
        {node.hubs.map((id) => {
          const hub = data.byId.get(id) as Hub;
          return <button key={id} type="button" className={hub.kind} onClick={() => onPick(id)}>{hub.kind === "source" ? "Без темы" : hub.label}</button>;
        })}
      </div>
      <h3>Кратко</h3>
      <p className="gsum">{summary === undefined ? "Загружаю…" : summary || "Пересказа пока нет."}</p>
      <div className="gp-acts"><button className="btn primary sm" type="button" onClick={() => onCard(node.rid)}>Открыть карточку</button></div>
      {similar.length > 0 && (
        <>
          <h3>Похожие записи · {similar.length}</h3>
          <RecList items={similar} srcColor={srcColor} onPick={onPick} />
        </>
      )}
    </>
  );
}
````

- [ ] **Step 5: Страница раздела**

Создать `brain/app/src/pages/GraphPage.tsx`:

````tsx
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api";
import { GraphPanel } from "../components/GraphPanel";
import { Icon } from "../components/Icon";
import type { ToastState } from "../components/Toast";
import { dm, message, n, RECORDS, sourceVar, words } from "../format";
import { find, isHub, model, passer, unplace, visible, type GNode, type Mode, type Model, type View } from "../graph/data";
import { createScene, webglOk, type Labels, type Scene } from "../graph/scene";
import { toHash, type GraphState } from "../route";

const STORE = "brain.graph.v2";
const PERIODS: [number, string][] = [[0, "Всё время"], [365, "Год"], [91, "3 месяца"], [31, "Месяц"]];
const TOPICS: [string, string, string] = ["тема", "темы", "тем"];
const GROUPS: [string, string, string] = ["группа", "группы", "групп"];
const LINKS: [string, string, string] = ["связь", "связи", "связей"];
const RESULTS = 9;

type Handlers = {
  click: (x: GNode) => void; select: (id: string | null) => void; hover: (x: GNode | null) => void; save: () => void;
  colorVar: (x: GNode) => string; inset: () => { right: number; bottom: number };
};
type Saved = { expanded: string[]; labels: Labels; pos: Partial<Record<Mode, Record<string, number[]>>> };
function load(): Saved {
  try {
    const s = JSON.parse(localStorage.getItem(STORE) ?? "null");
    if (s && typeof s === "object") return { expanded: Array.isArray(s.expanded) ? s.expanded : [], labels: s.labels === "all" ? "all" : "big", pos: s.pos ?? {} };
  } catch { /* повреждённое сохранение — начинаем заново */ }
  return { expanded: [], labels: "big", pos: {} };
}

// «Граф»: темы фактов и записи вокруг них в 3D. Режим, выбор и фильтры — в адресе; раскрытые темы и раскладка — в браузере.
export default function GraphPage({ graph, sources, notify, openRecord }: {
  graph: GraphState; sources: string[]; notify: (t: ToastState) => void; openRecord: (id: number) => void;
}) {
  const gl = useMemo(webglOk, []);
  const [data, setData] = useState<Model | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [lost, setLost] = useState(false);
  const [ready, setReady] = useState(0);
  const [view, setView] = useState<View | null>(null);
  const saved = useRef<Saved>(load());
  const [expanded, setExpanded] = useState(() => new Set(saved.current.expanded));
  const [labels, setLabels] = useState<Labels>(saved.current.labels);
  const [q, setQ] = useState("");
  const [cur, setCur] = useState(0);
  const [qOpen, setQOpen] = useState(false);
  const [fOpen, setFOpen] = useState(false);
  const stage = useRef<HTMLElement>(null);
  const host = useRef<HTMLDivElement>(null);
  const tip = useRef<HTMLDivElement>(null);
  const panel = useRef<HTMLElement>(null);
  const scene = useRef<Scene | null>(null);
  const shown = useRef<{ mode: Mode | null; filter: string; fly: string }>({ mode: null, filter: "", fly: "" });

  useEffect(() => {
    let alive = true;
    setError(null);
    api.graph().then((d) => { if (alive) setData(model(d)); }, (e) => { if (alive) setError(message(e)); });
    return () => { alive = false; };
  }, [attempt]);
  useEffect(() => {
    document.body.classList.add("graph-on");
    return () => document.body.classList.remove("graph-on");
  }, []);

  // Адрес разбирается заново при каждом переходе: сравниваем фильтр строкой, иначе граф пересобирался бы на каждый выбор.
  const offKey = graph.off.join(",");
  const off = useMemo(() => new Set(offKey.split(",").map((k) => data?.sources.findIndex((s) => s.source === k) ?? -1).filter((i) => i >= 0)), [data, offKey]);
  const pass = useMemo(() => passer(graph.days, off), [graph.days, off]);
  const nav = useCallback((next: Partial<GraphState>, replace = false) => {
    const hash = toHash({ page: "graph", graph: { ...graph, ...next } });
    if (replace) location.replace(hash); else location.hash = hash;
  }, [graph]);
  const srcColor = useCallback((src: number) => `var(${sourceVar(sources.map((source) => ({ source })), data?.sources[src]?.source ?? "")})`, [sources, data]);

  // Обработчики сцены читают свежее состояние страницы через ссылку: сцена создаётся один раз.
  const handlers = useRef<Handlers>({
    click: () => {}, select: () => {}, hover: () => {}, save: () => {}, colorVar: () => "--color-ink-subtle", inset: () => ({ right: 0, bottom: 0 }),
  });
  handlers.current = {
    click: (x) => {
      if (isHub(x) && graph.mode === "map" && !expanded.has(x.id)) setExpanded((e) => new Set(e).add(x.id));
      if (x.id !== graph.node) nav({ node: x.id });
    },
    select: (id) => { if ((id ?? "") !== graph.node) nav({ node: id ?? "" }, id === null); },
    hover: (x) => {
      const t = tip.current;
      if (!t) return;
      t.hidden = !x;
      if (!x) return;
      const more = isHub(x) && graph.mode === "map" && !expanded.has(x.id) ? " · нажми, чтобы раскрыть" : "";
      t.replaceChildren(x.label, Object.assign(document.createElement("small"), {
        textContent: isHub(x) ? `${words(x.count, RECORDS)}${more}` : `${data?.sources[x.src].title ?? ""} · ${dm(x.date)}`,
      }));
    },
    save: () => {
      if (!scene.current || !shown.current.mode) return;
      const mode = shown.current.mode;
      saved.current.pos[mode] = { ...saved.current.pos[mode], ...scene.current.positions() };
      saved.current.expanded = [...expanded];
      saved.current.labels = labels;
      try { localStorage.setItem(STORE, JSON.stringify(saved.current)); } catch { /* квота или приватный режим */ }
    },
    colorVar: (x) => (isHub(x) ? (x.kind === "topic" ? "--color-accent" : "--color-ink-subtle")
      : sourceVar(sources.map((source) => ({ source })), data?.sources[x.src]?.source ?? "")),
    inset: () => {
      const p = panel.current;
      if (!p) return { right: 0, bottom: 0 };
      return innerWidth > 760 ? { right: p.offsetWidth + 14, bottom: 0 } : { right: 0, bottom: p.offsetHeight + 8 };
    },
  };

  // Сцена: одна на страницу, заново — после потери WebGL-контекста.
  useEffect(() => {
    if (!data || !gl || lost || !host.current) return;
    const s = createScene(host.current, {
      onClick: (x) => handlers.current.click(x),
      onBackground: () => handlers.current.select(null),
      onHover: (x) => handlers.current.hover(x),
      onStop: () => handlers.current.save(),
      onLost: () => setLost(true),
      colorVar: (x) => handlers.current.colorVar(x),
      inset: () => handlers.current.inset(),
    });
    scene.current = s;
    shown.current = { mode: null, filter: "", fly: "" };
    setReady((r) => r + 1);
    const onHide = () => handlers.current.save();
    addEventListener("pagehide", onHide);
    return () => {
      handlers.current.save();
      removeEventListener("pagehide", onHide);
      s.dispose();
      scene.current = null;
    };
  }, [data, gl, lost]);

  // Видимый граф: режим, фильтры, раскрытые темы. Новый режим — новая раскладка, новый фильтр — вписать заново.
  useEffect(() => {
    const s = scene.current;
    if (!data || !s) return;
    const filter = `${graph.days}|${offKey}`;
    const was = shown.current;
    if (was.mode && was.mode !== graph.mode) { handlers.current.save(); unplace(data); }
    const v = visible(data, graph.mode, expanded, pass);
    s.setData(v, { mode: graph.mode, saved: saved.current.pos[graph.mode] ?? {}, fit: was.mode !== graph.mode || was.filter !== filter });
    shown.current = { ...was, mode: graph.mode, filter };
    setView(v);
  }, [data, ready, graph.mode, graph.days, offKey, expanded, pass]);

  useEffect(() => { scene.current?.setLabels(labels); handlers.current.save(); }, [labels, ready]);
  useEffect(() => { handlers.current.save(); }, [expanded]);

  const found = useMemo(() => (data && view ? find(data, q, pass) : []), [data, view, q, pass]);
  const marked = useMemo(() => (found.length ? new Set(found.map((x) => x.id).filter((id) => view?.adj.has(id))) : null), [found, view]);

  // Выбор из адреса: скрытую на карте запись раскрываем, пропавший или отфильтрованный узел снимаем.
  useEffect(() => {
    if (!data || !view || !scene.current) return;
    const id = graph.node;
    if (id && !view.adj.has(id)) {
      const x = data.byId.get(id);
      if (x && !isHub(x) && graph.mode === "map" && pass(x)) {
        setExpanded((e) => new Set(e).add(x.hubs[0]));
        return;
      }
      if (!x) notify({ text: `Узла «${id.slice(2)}» на графе нет` });
      nav({ node: "" }, true);
      return;
    }
    scene.current.focus({ sel: id || null, marked, fly: !!id && shown.current.fly !== id });
    shown.current.fly = id;
  }, [data, view, graph.node, graph.mode, marked, pass, nav, notify]);

  useEffect(() => {
    const key = (e: KeyboardEvent) => { if (e.key === "Escape" && graph.node && !document.querySelector(".rp")) nav({ node: "" }, true); };
    document.addEventListener("keydown", key);
    return () => document.removeEventListener("keydown", key);
  }, [graph.node, nav]);
  useEffect(() => {
    const onFull = () => setTimeout(() => scene.current?.fit(), 50);
    document.addEventListener("fullscreenchange", onFull);
    return () => document.removeEventListener("fullscreenchange", onFull);
  }, []);
  useEffect(() => {
    const close = (e: MouseEvent) => {
      const t = e.target as Element;
      if (t.isConnected && !t.closest(".gfilters")) setFOpen(false);
      if (!t.closest(".gsearch")) setQOpen(false);
    };
    document.addEventListener("click", close);
    return () => document.removeEventListener("click", close);
  }, []);

  const pick = (x: GNode | undefined) => {
    if (!x) return;
    setQOpen(false);
    handlers.current.click(x);
  };
  const toggleSource = (key: string) => nav({ off: graph.off.includes(key) ? graph.off.filter((k) => k !== key) : [...graph.off, key] });
  const relayout = () => {
    if (!data || !scene.current) return;
    delete saved.current.pos[graph.mode];
    unplace(data);
    scene.current.setData(visible(data, graph.mode, expanded, pass), { mode: graph.mode, saved: {}, fit: true });
  };

  if (!gl || lost) {
    return (
      <section className="gstage">
        <div className="gmsg">
          <h2>3D недоступен в этом браузере</h2>
          <p>Граф рисуется через WebGL: включи аппаратное ускорение или открой панель в Chrome или Safari.</p>
          {lost && <button className="btn" type="button" onClick={() => setLost(false)}>Перезагрузить граф</button>}
        </div>
      </section>
    );
  }

  const node = graph.node && view?.adj.has(graph.node) ? data!.byId.get(graph.node)! : null;
  const hubsShown = view?.nodes.filter(isHub) ?? [];
  const topicsShown = hubsShown.filter((h) => h.kind === "topic").length;
  const recsShown = (view?.nodes.length ?? 0) - hubsShown.length;
  const usedSources = [...new Set(view?.nodes.filter((x) => !isHub(x)).map((x) => (x as { src: number }).src))];
  const perSource = data ? data.sources.map((_, i) => data.recs.filter((r) => r.src === i).length) : [];
  const filters = (graph.days ? 1 : 0) + (graph.off.length ? 1 : 0);

  return (
    <section className="gstage" ref={stage}>
      <div className="gcanvas" ref={host} role="img" aria-label="Граф тем и записей"
        onPointerMove={(e) => { const t = tip.current; if (t && !t.hidden) { t.style.left = `${Math.min(innerWidth - t.offsetWidth - 8, e.clientX + 14)}px`; t.style.top = `${e.clientY + 16}px`; } }}
        onPointerLeave={() => { if (tip.current) tip.current.hidden = true; }} />
      <div className="gbar">
        <div className="gsearch">
          <Icon name="search" />
          <input id="gq" type="search" placeholder="Найти тему или запись" autoComplete="off" aria-label="Поиск по графу" value={q}
            onChange={(e) => { setQ(e.target.value); setCur(0); setQOpen(true); }} onFocus={() => setQOpen(true)}
            onKeyDown={(e) => {
              if (e.key === "Enter") pick(found[cur]);
              if (e.key === "ArrowDown" || e.key === "ArrowUp") {
                e.preventDefault();
                setCur((c) => Math.max(0, Math.min(Math.min(found.length, RESULTS) - 1, c + (e.key === "ArrowDown" ? 1 : -1))));
              }
              if (e.key === "Escape") { e.stopPropagation(); setQ(""); e.currentTarget.blur(); }
            }} />
          {qOpen && q.trim().length >= 2 && (
            <ul className="gres glass" id="gres">
              {found.slice(0, RESULTS).map((x, i) => (
                <li key={x.id}>
                  <button type="button" className={i === cur ? "on" : ""} onClick={() => pick(x)}>
                    <span className={`dot ${x.kind}`} style={isHub(x) ? undefined : { background: srcColor(x.src) }} />
                    <span className="t">{x.label}</span><small>{isHub(x) ? words(x.count, RECORDS) : dm(x.date)}</small>
                  </button>
                </li>
              ))}
              {found.length > RESULTS && <li className="hint">Всего совпадений: {n(found.length)} — подсвечены на графе</li>}
              {!found.length && <li className="hint">Ничего не нашлось{filters ? " — попробуй снять фильтры" : ""}</li>}
            </ul>
          )}
        </div>
        <div className="seg glass" role="group" aria-label="Что показать">
          <button type="button" aria-pressed={graph.mode === "map"} onClick={() => nav({ mode: "map" })} title="Темы и записи без темы, сгруппированные по источнику">Карта</button>
          <button type="button" aria-pressed={graph.mode === "all"} onClick={() => nav({ mode: "all" })} title="Каждая запись отдельной точкой">Все записи</button>
        </div>
        <div className="gfilters">
          <button className="gbtn glass" type="button" id="gfbtn" aria-expanded={fOpen} onClick={() => setFOpen(!fOpen)}>
            Фильтры{filters > 0 && <span className="num">{filters}</span>}
          </button>
          {fOpen && data && (
            <div className="gpop glass">
              <h4>Период</h4>
              <div className="gperiods">
                {PERIODS.map(([d, t]) => <button key={d} type="button" aria-pressed={graph.days === d} onClick={() => nav({ days: d })}>{t}</button>)}
              </div>
              <h4>Источники</h4>
              {data.sources.map((s, i) => (
                <label key={s.source}>
                  <input type="checkbox" checked={!graph.off.includes(s.source)} onChange={() => toggleSource(s.source)} />
                  <i style={{ background: srcColor(i) }} />{s.title}<small>{n(perSource[i])}</small>
                </label>
              ))}
              <button className="link" type="button" onClick={() => nav({ days: 0, off: [] })}>Сбросить фильтры</button>
            </div>
          )}
        </div>
        <span className="sp" />
        <button className="gbtn glass" type="button" onClick={() => setLabels(labels === "big" ? "all" : "big")} title="Подписи у всех тем или только у крупных">
          Подписи: {labels === "big" ? "крупные" : "все темы"}
        </button>
        <button className="gbtn glass" type="button" onClick={() => scene.current?.fit()} title="Показать весь граф">Вписать</button>
        <button className="gbtn glass" type="button" aria-label="Во весь экран" title="Во весь экран"
          onClick={() => (document.fullscreenElement ? document.exitFullscreen() : stage.current?.requestFullscreen?.())}>
          <svg className="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 4H4v5M15 4h5v5M20 15v5h-5M4 15v5h5" /></svg>
        </button>
      </div>

      {node && data && view && (
        <GraphPanel ref={panel} node={node} data={data} view={view} mode={graph.mode} expanded={expanded} pass={pass} srcColor={srcColor}
          onPick={(id) => pick(data.byId.get(id))}
          onToggle={(id) => setExpanded((e) => { const next = new Set(e); if (!next.delete(id)) next.add(id); return next; })}
          onCard={openRecord} onClose={() => nav({ node: "" }, true)} />
      )}

      <div className="gfoot">
        {view && (
          <p className="glegend glass">
            <span><i className="topic" />тема</span><span><i className="source" />записи без темы</span>
            {graph.mode === "map" && <><span><i className="line shared" />общие записи</span><span><i className="line similar" />похожие записи</span></>}
            {usedSources.map((s) => <span key={s}><i style={{ background: srcColor(s) }} />{data!.sources[s].title}</span>)}
          </p>
        )}
        {data && !data.hubs.some((h) => h.kind === "topic") && <p className="glegend glass">Тем пока нет: они появятся, когда из записей извлекутся факты.</p>}
        {view && (
          <p className="gstat glass" id="gstat">
            {graph.mode === "map"
              ? <><b>{words(topicsShown, TOPICS)}</b> и {words(hubsShown.length - topicsShown, GROUPS)} без темы{recsShown > 0 && ` · раскрыто ${words(recsShown, RECORDS)}`}</>
              : <><b>{words(recsShown, RECORDS)}</b> · {words(view.links.filter((l) => l.kind === "kw").length, LINKS)} по ключевым словам</>}
            <button className="link" type="button" onClick={relayout}>Разложить заново</button>
          </p>
        )}
      </div>

      {error && (
        <div className="gmsg"><p className="banner">{error}</p><button className="btn" type="button" onClick={() => setAttempt((a) => a + 1)}>Повторить</button></div>
      )}
      {!data && !error && <p className="gmsg hint">Загружаю граф…</p>}
      {view && view.nodes.length === 0 && (
        <div className="gmsg"><p>Ничего не нашлось. Сбрось фильтры</p><button className="btn" type="button" onClick={() => nav({ days: 0, off: [] })}>Сбросить фильтры</button></div>
      )}
      <div className="gtip glass" ref={tip} hidden />
    </section>
  );
}
````

- [ ] **Step 6: Ленивое подключение и вкладка**

````diff
diff --git a/brain/app/src/App.tsx b/brain/app/src/App.tsx
index 43567ee..3ac30d5 100644
--- a/brain/app/src/App.tsx
+++ b/brain/app/src/App.tsx
@@ -1,4 +1,4 @@
-import { useCallback, useEffect, useState } from "react";
+import { lazy, Suspense, useCallback, useEffect, useState } from "react";
 import { api, type Sync } from "./api";
 import type { HowState } from "./components/HowItWorks";
 import { RecordPanel } from "./components/RecordPanel";
@@ -10,6 +10,9 @@ import { TopicPage } from "./pages/TopicPage";
 import { BasePage } from "./pages/BasePage";
 import { go, pageOf, parseHash, toHash, type Route } from "./route";
 
+// Граф с Three.js — отдельный файл сборки: грузится при первом открытии раздела.
+const GraphPage = lazy(() => import("./pages/GraphPage"));
+
 export type AttTab = "overdue" | "open" | "stale" | "priorities";
 export type Step = "sources" | "records" | "facts" | "topics";
 
@@ -50,12 +53,17 @@ export function App() {
   return (
     <>
       <TopBar sync={sync} page={route.page} onSync={toSources} />
-      <main className="wrap">
+      <main className={route.page === "graph" ? "gmain" : "wrap"}>
         {route.page === "home" && (
           <HomePage sync={sync} query={route.q} how={how} onHow={setHow} notify={setToast} openRecord={openRecord} />
         )}
         {route.page === "projects" && <ProjectsPage />}
         {route.page === "base" && <BasePage filters={route.filters} notify={setToast} openRecord={openRecord} />}
+        {route.page === "graph" && (
+          <Suspense fallback={<p className="gmsg hint">Загружаю граф…</p>}>
+            <GraphPage graph={route.graph} sources={sync?.sources ?? []} notify={setToast} openRecord={openRecord} />
+          </Suspense>
+        )}
         {route.page === "topic" && (
           <TopicPage key={route.name} name={route.name} sources={sync?.sources ?? []} notify={setToast} openRecord={openRecord} />
         )}
````

````diff
diff --git a/brain/app/src/components/TopBar.tsx b/brain/app/src/components/TopBar.tsx
index 32734eb..612bcde 100644
--- a/brain/app/src/components/TopBar.tsx
+++ b/brain/app/src/components/TopBar.tsx
@@ -2,10 +2,7 @@ import { useEffect, useState } from "react";
 import type { Sync } from "../api";
 import { dm, hm, plural } from "../format";
 import { go, type Route } from "../route";
-import { Icon } from "./Icon";
 
-// «Граф» пока открывает прежнюю панель в новой вкладке.
-const LEGACY: [string, string][] = [["Граф", "/legacy/#graph"]];
 const THEME_KEY = "brain.theme";
 
 function syncLabel(sync: Sync): string {
@@ -36,11 +33,7 @@ export function TopBar({ sync, page, onSync }: { sync: Sync | null; page: Route[
         <nav className="tabs" aria-label="Разделы">
           <button type="button" aria-current={page === "home" ? "page" : undefined} onClick={() => go("#")}>Сегодня</button>
           <button type="button" aria-current={page === "projects" || page === "topic" ? "page" : undefined} onClick={() => go("#projects")}>Проекты</button>
-          {LEGACY.map(([name, href]) => (
-            <a key={href} className="tablink" href={href} target="_blank" rel="noopener" title="Откроется прежняя панель">
-              {name}<Icon name="out" />
-            </a>
-          ))}
+          <button type="button" aria-current={page === "graph" ? "page" : undefined} onClick={() => go("#graph")}>Граф</button>
           <button type="button" aria-current={page === "base" ? "page" : undefined} onClick={() => go("#base")}>База</button>
         </nav>
         <span className="sp" />
````

- [ ] **Step 7: Стили**

В `brain/app/src/styles/app.css` удалить правила ссылки на старую панель вместе с комментарием:

```css
/* Ссылки на старую панель в шапке */
a.tablink { display: inline-flex; align-items: center; gap: 4px; height: 32px; padding: 0 12px; border-radius: var(--r-s); font-weight: 500; font-size: 14px; color: var(--ink-muted); text-decoration: none; }
a.tablink:hover { background: var(--glass); color: var(--ink); }
a.tablink .icon { width: 12px; height: 12px; }
```

и дописать в конец файла:

````css
/* ---- «Граф»: холст на всю ширину под шапкой, инструменты и панель узла поверх */
body.graph-on { overflow: hidden; }
.gmain { position: relative; }
.gstage { position: relative; height: calc(100dvh - 57px); overflow: hidden; }
.gstage:fullscreen { height: 100vh; background: var(--wallpaper), var(--bg); }
.gcanvas { position: absolute; inset: 0; cursor: grab; }
.gcanvas:active { cursor: grabbing; }
.gbar { position: absolute; top: 14px; left: 14px; right: 14px; z-index: 5; display: flex; flex-wrap: wrap; gap: 8px; align-items: center; pointer-events: none; }
.gbar > * { pointer-events: auto; }
.gbar .sp { flex: 1; pointer-events: none; }
.gbar .seg { height: 36px; padding: 3px; border-radius: var(--r-m); }
.gbar .seg button { height: 28px; padding: 0 12px; font-size: 13.5px; }
.gbtn { display: inline-flex; align-items: center; gap: 6px; height: 36px; padding: 0 12px; border-radius: var(--r-m); font: 500 13.5px var(--font-body); color: var(--ink); }
.gbtn:hover { border-color: var(--line-strong); }
.gbtn .num { padding: 1px 6px; border-radius: 9px; background: var(--accent); color: var(--color-on-accent); font: 500 11px var(--font-mono); }
.gsearch { position: relative; }
.gsearch > .icon { position: absolute; z-index: 1; left: 11px; top: 10px; color: var(--ink-subtle); }
.gsearch input { width: 280px; height: 36px; padding: 0 12px 0 34px; border: 1px solid var(--glass-edge); border-radius: var(--r-m); background: var(--glass-strong); -webkit-backdrop-filter: var(--frost); backdrop-filter: var(--frost); font: 400 14px var(--font-body); color: var(--ink); }
.gsearch input:focus { outline: none; border-color: var(--accent); box-shadow: 0 0 0 3px var(--accent-soft); }
.gres { position: absolute; top: calc(100% + 6px); left: 0; width: 360px; max-height: 360px; overflow-y: auto; padding: 4px; border-radius: var(--r-m); box-shadow: var(--shadow-pop); }
.gres button, .glist button { display: flex; align-items: center; gap: 8px; width: 100%; padding: 7px 9px; border: 0; border-radius: var(--r-s); background: none; text-align: left; font: 400 14px/1.35 var(--font-body); color: var(--ink); }
.gres button:hover, .gres button.on { background: var(--accent-soft); }
.gres .hint { padding: 8px 9px; }
.gres .t, .glist .t { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.gres small, .glist small { flex: none; font: 400 11.5px var(--font-mono); color: var(--ink-subtle); }
.gstage .dot { flex: none; display: inline-block; width: 8px; height: 8px; border-radius: 50%; }
.gstage .dot.topic { background: var(--accent); }
.gstage .dot.source { background: var(--ink-subtle); }
.gfilters { position: relative; }
.gpop { position: absolute; top: calc(100% + 6px); left: 0; z-index: 6; width: 290px; padding: 14px; border-radius: var(--r-m); box-shadow: var(--shadow-pop); }
.gpop h4 { margin: 0 0 8px; font: 500 11px var(--font-mono); letter-spacing: .07em; text-transform: uppercase; color: var(--ink-subtle); }
.gperiods { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 14px; }
.gperiods button { height: 28px; padding: 0 10px; border: 1px solid var(--hair); border-radius: 14px; background: var(--glass); font-size: 13px; color: var(--ink-muted); }
.gperiods button[aria-pressed="true"] { border-color: var(--accent); background: var(--accent-soft); color: var(--accent-text); }
.gpop label { display: flex; align-items: center; gap: 8px; padding: 4px 0; font-size: 14px; cursor: pointer; }
.gpop label i { width: 9px; height: 9px; border-radius: 50%; }
.gpop label small { margin-left: auto; font: 400 12px var(--font-mono); color: var(--ink-subtle); }
.gpop .link { margin-top: 8px; }
.gpanel { position: absolute; top: 64px; right: 14px; bottom: 14px; z-index: 5; width: 372px; display: flex; flex-direction: column; overflow: hidden; border-radius: var(--r-l); box-shadow: var(--shadow-pop); }
.gp-head { display: flex; justify-content: space-between; gap: 10px; padding: 16px 16px 10px; }
.gp-head .kind { font: 500 11px var(--font-mono); letter-spacing: .07em; text-transform: uppercase; color: var(--ink-subtle); }
.gp-head h2 { margin-top: 4px; font: 400 23px/1.2 var(--font-display); letter-spacing: -.005em; overflow-wrap: anywhere; }
.gp-body { flex: 1; overflow-y: auto; padding: 0 16px 16px; }
.gp-body h3 { margin: 18px 0 6px; font: 500 11px var(--font-mono); letter-spacing: .07em; text-transform: uppercase; color: var(--ink-subtle); }
.gp-body .nums { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 14px; font-size: 13.5px; color: var(--ink-muted); }
.gp-body .nums b { font-weight: 500; color: var(--ink); }
.gp-body .nums .dot { margin-right: 6px; }
.gp-body .hint { margin-top: 10px; }
.gp-acts { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 14px; }
.gsplit { display: flex; gap: 2px; height: 7px; margin-top: 12px; }
.gsplit i { border-radius: 2px; min-width: 3px; }
.gslegend { display: flex; flex-wrap: wrap; gap: 2px 12px; margin-top: 8px; font-size: 12.5px; color: var(--ink-muted); }
.gslegend i { display: inline-block; width: 8px; height: 8px; margin-right: 5px; border-radius: 50%; }
.glist li + li button { border-top: 1px solid var(--hair); border-radius: 0; }
.glist button { padding: 6px 4px; }
.glist button:hover { color: var(--accent-text); }
.gchips { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
.gchips button { height: 26px; padding: 0 10px; border: 1px solid var(--hair); border-radius: 13px; background: var(--glass); font-size: 13px; color: var(--ink-muted); }
.gchips button:hover { border-color: var(--accent); color: var(--accent-text); }
.gchips button.source { border-style: dashed; }
.gsum { font-size: 14.5px; line-height: 1.5; }
.gfoot { position: absolute; left: 14px; bottom: 14px; z-index: 4; display: flex; flex-direction: column; gap: 8px; max-width: min(560px, calc(100% - 28px)); }
.glegend { display: flex; flex-wrap: wrap; gap: 4px 14px; padding: 8px 12px; border-radius: var(--r-m); font-size: 12.5px; color: var(--ink-muted); }
.glegend span { display: inline-flex; align-items: center; gap: 6px; }
.glegend i { width: 10px; height: 10px; border-radius: 50%; }
.glegend i.topic { background: var(--accent); box-shadow: 0 0 0 2px var(--accent-soft); }
.glegend i.source { background: var(--ink-subtle); box-shadow: 0 0 0 2px var(--hair); }
.glegend i.line { width: 16px; height: 2px; border-radius: 1px; }
.glegend i.shared { background: var(--accent); }
.glegend i.similar { background: var(--ink-subtle); }
.gstat { padding: 6px 12px; border-radius: var(--r-m); font-size: 12.5px; color: var(--ink-muted); }
.gstat b { font-weight: 500; color: var(--ink); }
.gstat .link { margin-left: 10px; font-size: 12.5px; }
.gtip { position: fixed; z-index: 30; max-width: 320px; padding: 7px 10px; border-radius: var(--r-m); pointer-events: none; font-size: 13px; line-height: 1.35; }
.gtip small { display: block; margin-top: 2px; font-size: 12px; color: var(--ink-subtle); }
.gmsg { position: absolute; left: 50%; top: 50%; z-index: 3; translate: -50% -50%; display: grid; justify-items: center; gap: 12px; max-width: 460px; padding: 0 24px; text-align: center; color: var(--ink-muted); }
.gmsg h2 { font: 400 26px var(--font-display); color: var(--ink); }
@media (max-width: 760px) {
  .gsearch { flex: 1 1 100%; }
  .gsearch input, .gres { width: 100%; }
  .gbar .sp { display: none; }
  .gpanel { top: auto; left: 8px; right: 8px; bottom: 8px; width: auto; max-height: 56%; }
  .gfoot .glegend { display: none; }
  .gpop { left: auto; right: 0; }
}
````

- [ ] **Step 8: Сборка и сквозной сценарий**

```bash
cd brain/app
npm run build
npm run test:smoke
```

Expected: сборка показывает `dist/app.js` около 295 kB, `dist/GraphPage.js` около 1 561 kB и `Лицензии: 37 пакетов → dist/GraphPage.LICENSE.txt`, без предупреждения о размере чанка; сценарий печатает `ok`.

- [ ] **Step 9: Python-тесты (тестовая база изменилась)**

Run: `/usr/bin/python3 -m unittest discover -s tests`
Expected: `OK`.

- [ ] **Step 10: Commit**

```bash
git add tests/app_fixture.py brain/app/tests/smoke.mjs brain/app/src brain/app/dist
git commit -m "feat: раздел «Граф» — карта тем, все записи, поиск, фильтры, панель узла

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 7: README и проверка на копии базы

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Описать раздел**

````diff
diff --git a/README.md b/README.md
index 4f4f336..c375e4b 100644
--- a/README.md
+++ b/README.md
@@ -74,6 +74,7 @@ brain/context.py    готовый текст «что нового» и кар
 brain/mcp_server.py инструменты для Claude/Codex: архив и слой «Сейчас»
 brain/health.py     не молчит ли источник дольше, чем для него обычно
 brain/topics.py     темы записей и похожие записи для графа панели
+brain/graph_views.py данные раздела «Граф»: центры тем и источников, связи между ними, записи
 brain/web/          исходники панели базы (brain dashboard)
 data/brain.db       сама база (в git не попадает)
 ```
@@ -475,15 +476,23 @@ menubar/build.sh --build-only                               # только сб
   Сверху — состояние источников (таблица по ссылке «Подробно») и «Синхронизировать сейчас»: кнопка
   запускает ту же задачу расписания, что значок (`launchctl kickstart`), и показывает прогресс пересказа.
   Метка синхронизации в шапке ведёт сюда.
-- «Граф» пока открывает прежнюю панель (`/legacy/`), описанную ниже.
-- Код: `brain/server.py` (сервер), `brain/views.py`, `brain/topic_views.py` и `brain/base_views.py` (данные для JSON — те же выборки, что у страниц для ИИ),
+- **Граф** (`#graph`, в адресе режим, выбранный узел, период и скрытые источники:
+  `#graph?mode=all&node=t:<тема>&days=31&off=notion`) — 3D-граф тем и записей. «Карта»: центры — темы из
+  «Проектов», записи без темы собраны в серые центры «<Источник> без темы»; связи — общие записи и похожие
+  записи (до 6 сильнейших у центра). Клик по центру раскрывает его записи. «Все записи» — каждая запись
+  и её центры. Поиск по названиям, фильтры периода и источников, «Вписать», полный экран; панель узла:
+  у темы — сводка, «Связана с» и ссылка на тему, у записи — пересказ, похожие записи и «Открыть карточку».
+  Раскрытые темы, подписи и раскладка хранятся в браузере (`brain.graph.v2`). Без WebGL граф не строится,
+  показывается «3D недоступен в этом браузере». Данные: `GET /api/graph` (`brain/graph_views.py`); Three.js
+  и `3d-force-graph` лежат в отдельном `dist/GraphPage.js`, лицензии — в `dist/GraphPage.LICENSE.txt`.
+- Код: `brain/server.py` (сервер), `brain/views.py`, `brain/topic_views.py`, `brain/base_views.py` и `brain/graph_views.py` (данные для JSON — те же выборки, что у страниц для ИИ),
   `brain/app/` (интерфейс на React и Vite). Собранный интерфейс лежит в `brain/app/dist/`: для запуска
   Node.js не нужен.
 - Разработка интерфейса: в одном терминале `bin/brain serve --dev`, в другом `cd brain/app && npm ci && npm run dev`,
   открыть `http://localhost:5173`. Флаг `--dev` пускает Vite без токена — только на время разработки.
   После правок: `npm run build` и коммит `brain/app/dist/`.
 - Спеки: `docs/superpowers/specs/2026-12-01-dashboard-app-design.md`, `docs/superpowers/specs/2026-12-02-dashboard-projects-design.md`,
-  `docs/superpowers/specs/2026-12-02-dashboard-base-design.md`.
+  `docs/superpowers/specs/2026-12-02-dashboard-base-design.md`, `docs/superpowers/specs/2026-12-02-dashboard-graph-design.md`.
 
 ### Прежняя панель (снимок)
 
````

- [ ] **Step 2: Копия базы и сервер на ней**

```bash
CHECK=$(mktemp -d)
sqlite3 data/brain.db ".backup $CHECK/copy.db"
BRAIN_DB=$CHECK/copy.db bin/brain serve --port 8790 --open
```

Expected: в браузере открывается панель на копии базы (`server.json` пишется рядом с копией). Настоящую базу не трогать, синхронизацию не запускать.

- [ ] **Step 3: Пройти раздел руками**

Проверить на копии:
- «Граф» открывается без перехода на `/legacy/`; на карте темы и серые центры «<Источник> без темы», внизу счётчики тем, групп и связей;
- поиск «клуб» → Enter: панель темы с числом записей и фактов, полосой источников, «Связана с», «Последние записи»; записи темы раскрываются вокруг центра;
- клик по записи в панели: пересказ, темы-чипы, похожие записи; «Открыть карточку» открывает ту же карточку, что в «Базе»; Esc закрывает карточку, панель остаётся; «Назад» в браузере возвращает тему;
- «Все записи», фильтр периода «Месяц», скрытие одного источника — в адресе `mode=all`, `days=31`, `off=…`; «Сбросить» возвращает всё;
- «Подписи: все темы», «Вписать», полный экран (и выход из него Esc);
- светлая и тёмная тема, ширина 375 px (панель — нижний лист, без горизонтальной прокрутки);
- после перезагрузки страницы раскрытые темы и раскладка сохраняются.

Остановить сервер (Ctrl+C) и удалить папку копии: `rm -r "$CHECK"`.

- [ ] **Step 4: Commit**

```bash
git add README.md
git commit -m "docs: раздел «Граф» в README

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```
