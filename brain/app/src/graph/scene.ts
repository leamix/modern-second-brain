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
