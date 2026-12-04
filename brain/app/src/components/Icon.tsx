// Линейные значки 1,5px со скруглёнными концами (правило дизайн-системы до появления своего набора).
const PATHS = {
  search: <><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></>,
  check: <path d="m5 12.5 4.5 4.5L19 7.5" />,
  chev: <path d="m9 6 6 6-6 6" />,
  out: <><path d="M7 17 17 7" /><path d="M9 7h8v8" /></>,
  x: <path d="M6 6l12 12M18 6 6 18" />,
};

export function Icon({ name, className = "" }: { name: keyof typeof PATHS; className?: string }) {
  return <svg className={`icon ${className}`.trim()} viewBox="0 0 24 24" aria-hidden="true">{PATHS[name]}</svg>;
}
