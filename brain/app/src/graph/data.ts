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
