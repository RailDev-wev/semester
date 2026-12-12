import { won } from "../api.js";
import { Bar } from "./StatBars.jsx";

function MoneyChart({ points }) {
  if (!points?.length) return null;
  const W = 320, H = 150, pad = 24;
  const values = points.map((p) => p.money);
  const lo = Math.min(0, ...values), hi = Math.max(...values, 1);
  const x = (i) => pad + (i / Math.max(1, points.length - 1)) * (W - pad * 2);
  const y = (v) => H - pad - ((v - lo) / (hi - lo || 1)) * (H - pad * 2);
  const line = points.map((p, i) => `${i ? "L" : "M"}${x(i)},${y(p.money)}`).join(" ");
  return (
    <div className="chart">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Money by week">
        <line x1={pad} x2={W - pad} y1={y(0)} y2={y(0)} stroke="var(--line)" strokeDasharray="4 4" />
        <path d={line} fill="none" stroke="var(--blue)" strokeWidth="3" strokeLinejoin="round" />
        {points.map((p, i) => (
          <circle key={p.week} cx={x(i)} cy={y(p.money)} r="3.5" fill={p.money < 0 ? "var(--red)" : "var(--blue)"} />
        ))}
        <text x={pad} y={H - 4} fill="var(--soft)" fontSize="11">week 1</text>
        <text x={W - pad} y={H - 4} fill="var(--soft)" fontSize="11" textAnchor="end">week {points.at(-1).week}</text>
      </svg>
    </div>
  );
}

function Breakdown({ title, rows, color }) {
  const max = Math.max(1, ...rows.map((r) => r.amount));
  return (
    <div className="card stack">
      <h3>{title}</h3>
      {rows.slice(0, 6).map((r) => (
        <div className="hbar" key={r.category}>
          <span>{r.category}<br /><span className="muted">{won(r.amount)}</span></span>
          <Bar value={(r.amount / max) * 100} color={color} />
        </div>
      ))}
    </div>
  );
}

export default function Report({ report, rank, name }) {
  const ended = { deported: "Deported", dropped_out: "Dropped out" }[report.status];
  return (
    <div className="stack">
      <div className="big-msg" style={{ paddingBottom: 10 }}>
        <p className="muted" style={{ margin: 0 }}>{name}, your semester is over</p>
        <h1>{ended || `#${rank} · ${report.score} pts`}</h1>
        {ended && <p className="muted">Score {report.score} · rank #{rank}</p>}
      </div>

      <div className="card stack">
        <h3>What this semester taught you</h3>
        {report.insights.map((t) => <div className="note" key={t}>{t}</div>)}
      </div>

      <div className="card stack">
        <h3>Money by week</h3>
        <MoneyChart points={report.money_by_week} />
      </div>

      <Breakdown title="Where the money went" rows={report.spent} color="var(--orange)" />
      <Breakdown title="Where it came from" rows={report.earned} color="var(--green)" />

      {report.illegal.weeks > 0 && (
        <div className="card stack">
          <h3>Cash job</h3>
          <div className="spread"><span className="muted">Weeks · hours</span><b>{report.illegal.weeks} · {report.illegal.hours}h</b></div>
          <div className="spread"><span className="muted">Earned</span><b>{won(report.illegal.earned)}</b></div>
          <div className="spread"><span className="muted">Unpaid weeks</span><b>{report.illegal.unpaid_weeks}</b></div>
          <div className="spread"><span className="muted">Chance of getting caught</span><b style={{ color: "var(--red)" }}>{report.illegal.risk_of_getting_caught}%</b></div>
        </div>
      )}
    </div>
  );
}
