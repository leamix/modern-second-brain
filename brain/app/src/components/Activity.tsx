import type { Home } from "../api";
import { topicHref } from "../route";
import { dm, n } from "../format";

export function WeeklyChart({ weekly, id }: { weekly: Home["weekly"]; id?: string }) {
  const max = Math.max(1, ...weekly.map((w) => w.count));
  return (
    <div className="chart" id={id} role="img" aria-label="Записи по неделям">
      {weekly.map((w, i) => (
        <div key={w.week} className={i === weekly.length - 1 ? "now" : ""}>
          <b>{w.count}</b>
          <i style={{ height: `${Math.round((w.count / max) * 100)}%` }} />
          <span>{dm(w.week)}</span>
        </div>
      ))}
    </div>
  );
}

export function Activity({ home }: { home: Home }) {
  const max = Math.max(1, ...home.work.items.map((p) => p.count));
  const total = home.weekly.reduce((sum, w) => sum + w.count, 0);
  return (
    <div className="section rise">
      <div className="sec-head"><h2>Активность</h2></div>
      <div className="grid cols-2">
        <div className="card glass">
          <div className="card-head"><h3>Где шла работа</h3><span className="hint">записей за 7 дней</span></div>
          <div id="proj-list">
            {home.work.items.length === 0 && <p className="empty">За неделю записей по проектам нет.</p>}
            {home.work.items.map((p) => (
              <div className="proj" key={p.key}>
                <div><b>{p.topic ? <a className="plink" href={topicHref(p.topic)}>{p.name}</a> : p.name}</b><span>{p.last_title}</span></div>
                <div className="bar"><i style={{ width: `${Math.round((p.count / max) * 100)}%` }} /></div>
                <span className="num">{p.count}</span>
              </div>
            ))}
          </div>
        </div>
        <div className="card glass">
          <div className="card-head"><h3>Записи по неделям</h3><span className="hint">{n(total)} за 12 недель</span></div>
          <WeeklyChart weekly={home.weekly} id="wk-chart" />
        </div>
      </div>
    </div>
  );
}
