import { won } from "../api.js";

export const STATS = [
  { key: "energy", label: "Energy", color: "var(--green)" },
  { key: "study", label: "Study", color: "var(--blue)" },
  { key: "social", label: "Social", color: "var(--purple)" },
  { key: "stress", label: "Stress", color: "var(--red)" },
];

export function Bar({ value, color }) {
  return (
    <div className="bar">
      <i style={{ width: `${Math.max(0, Math.min(100, value))}%`, background: color }} />
    </div>
  );
}

export default function StatBars({ stats }) {
  return (
    <div className="card stack">
      <div className="spread">
        <span className="muted">Money</span>
        <span className={`money ${stats.money < 0 ? "neg" : ""}`}>{won(stats.money)}</span>
      </div>
      <div className="stats">
        {STATS.map((s) => (
          <div className="stat" key={s.key}>
            <span className="muted">{s.label}</span>
            <Bar value={stats[s.key]} color={s.color} />
            <b style={{ textAlign: "right" }}>{stats[s.key]}</b>
          </div>
        ))}
      </div>
    </div>
  );
}
