// Числа, склонения и даты по-русски.
import { ApiError } from "./api";

const nf = new Intl.NumberFormat("ru-RU");
export const n = (x: number) => nf.format(x);

export type Forms = [string, string, string];

export function plural(x: number, [one, few, many]: Forms): string {
  const a = Math.abs(x) % 100;
  const b = a % 10;
  if (a > 10 && a < 20) return many;
  if (b === 1) return one;
  return b >= 2 && b <= 4 ? few : many;
}

export const words = (x: number, forms: Forms) => `${n(x)} ${plural(x, forms)}`;

// «2026-12-02» без времени — полдень, чтобы дата не съехала на день в часовых поясах западнее UTC.
const date = (iso: string) => new Date(/^\d{4}-\d\d-\d\d$/.test(iso) ? `${iso}T12:00:00` : iso);
export const dm = (iso: string) => date(iso).toLocaleDateString("ru-RU", { day: "numeric", month: "short" }).replace(".", "");
export const hm = (iso: string) => date(iso).toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" });

// Цвет источника — по его месту в общем списке (sync.sources): на всех страницах один и тот же.
export const PALETTE = 10;
export function sourceVar(sources: { source: string }[], key: string): string {
  const i = sources.findIndex((s) => s.source === key);
  return `--s${(Math.max(i, 0) % PALETTE) + 1}`;
}
export const sourceColor = (sources: { source: string }[], key: string) => `var(${sourceVar(sources, key)})`;

export const RECORDS: Forms = ["запись", "записи", "записей"];

// Текст ошибки для уведомления: у ответа сервера — его сообщение.
export const message = (e: unknown) => (e instanceof ApiError ? e.message : "Не получилось загрузить данные");

// «ноябрь 2026» — заголовок группы записей по месяцам.
export const monthName = (iso: string) => date(iso).toLocaleDateString("ru-RU", { month: "long", year: "numeric" }).replace(" г.", "");
