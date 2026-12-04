// Подписи видов тем и типов фактов, общие для списка и страницы темы.
import type { Forms } from "./format";

export const KIND: Record<string, [string, string]> = {
  project: ["Проект", "Проекты"], person: ["Человек", "Люди"], area: ["Область", "Области"], self: ["О тебе", "О тебе"],
};
// Порядок как у facts.TYPES; цвет — та же палитра, что у полосы «Факты по типам» на главном экране.
export const FACT_TYPES: { type: string; title: string; color: string }[] = [
  { type: "state", title: "Состояние", color: "--s1" }, { type: "decision", title: "Решения", color: "--s2" },
  { type: "task", title: "Задачи", color: "--s3" }, { type: "agreement", title: "Договорённости", color: "--s4" },
  { type: "priority", title: "Приоритеты", color: "--s6" }, { type: "idea", title: "Идеи", color: "--s5" },
];
export const STATUS_WORD: Record<string, string> = {
  done: "выполнено", cancelled: "отменено", replaced: "заменён", wrong: "ошибка",
};
export const FACTS: Forms = ["факт", "факта", "фактов"];
export const PARTS: Forms = ["часть", "части", "частей"];
