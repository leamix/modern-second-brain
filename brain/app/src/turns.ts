// Разговор по репликам — как в прежней панели: чаты — «Пользователь: … / Claude: …»,
// почта — «Имя <адрес>, 2026-11-28 10:00:» перед письмом. Реплика начинается только после пустой строки.
const SPEAKERS = "Пользователь|Claude Code|Claude|Codex|Kimi Code|Kimi|ChatGPT";
const CHAT = new RegExp(`^(${SPEAKERS}): `);
const MAIL = /^(.{1,120}), (\d{4}-\d{2}-\d{2} \d{2}:\d{2}):$/;

export type Turn = { who: string; when?: string; text: string; me: boolean };

export function turns(body: string): Turn[] | null {
  const out: { who: string; when?: string; lines: string[] }[] = [];
  let cur: { who: string; when?: string; lines: string[] } = { who: "", lines: [] };
  let blank = true;
  for (const line of body.split("\n")) {
    const c = blank ? CHAT.exec(line) : null;
    const m = blank && !c ? MAIL.exec(line) : null;
    if (c || m) {
      out.push(cur);
      cur = c ? { who: c[1], lines: [line.slice(c[0].length)] } : { who: m![1].replace(/\s*<[^>]*>/, ""), when: m![2], lines: [] };
    } else cur.lines.push(line);
    blank = !line.trim();
  }
  out.push(cur);
  // Пустые строки подряд и «&#x20;» из редакторов только растягивают реплику.
  const list = out
    .map((t) => ({ who: t.who, when: t.when, me: t.who === "Пользователь" || /^я$/i.test(t.who),
      text: t.lines.join("\n").replace(/&#x20;/g, " ").replace(/\n{3,}/g, "\n\n").trim() }))
    .filter((t) => t.who || t.text);
  return list.some((t) => t.who) ? list : null;
}
