// Лицензии пакетов графа рядом со сборкой: dist/GraphPage.LICENSE.txt.
// Vite вырезает комментарии с лицензиями из GraphPage.js, а распространять код без них нельзя.
import { readFile, writeFile } from "node:fs/promises";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
// glisse — в app.js (эксперимент с темой Glisse), его MIT-лицензия лежит в том же файле.
const ROOTS = ["3d-force-graph", "three", "three-spritetext", "d3-force-3d", "glisse"];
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
