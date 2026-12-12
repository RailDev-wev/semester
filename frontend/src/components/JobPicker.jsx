// Job choice. All numbers come from the server (state.rules), the server re-checks everything.

function riskOf(hours, streak, r) {
  return Math.min(r.risk_max, r.risk_base + r.risk_per_hour * hours + r.risk_per_streak_week * streak);
}

function riskLabel(risk) {
  if (risk < 0.08) return ["low", "var(--yellow)"];
  if (risk < 0.15) return ["medium", "var(--orange)"];
  return ["high", "var(--red)"];
}

export default function JobPicker({ job, setJob, hasPermit, permitPending, streak, strikes, rules }) {
  const kinds = [
    { kind: "none", title: "No job", sub: "rest & study" },
    hasPermit
      ? { kind: "legal", title: "Legal job", sub: `${rules.min_wage.toLocaleString()} ₩/h · max ${rules.legal_hours_limit}h` }
      : permitPending
        ? { kind: "pending", title: "Permit", sub: "arrives next week", disabled: true }
        : { kind: "apply_permit", title: "Get permit", sub: "takes 1 week" },
    { kind: "illegal", title: "Cash job", sub: `${rules.illegal_wage.toLocaleString()} ₩/h · no contract`, danger: true },
  ];
  const maxFor = (kind) => (kind === "legal" ? rules.legal_hours_limit : rules.illegal_max_hours);
  const working = job.kind === "legal" || job.kind === "illegal";
  const [label, color] = riskLabel(riskOf(job.hours, streak, rules));

  const pick = (kind) => {
    const works = kind === "legal" || kind === "illegal";
    setJob({ kind, hours: works ? Math.min(job.hours || 15, maxFor(kind)) : 0 });
  };

  return (
    <div className="stack">
      <div className="seg" style={{ gridTemplateColumns: "repeat(3, minmax(0,1fr))" }}>
        {kinds.map((k) => (
          <button key={k.kind} disabled={k.disabled} onClick={() => pick(k.kind)}
            className={`opt ${job.kind === k.kind ? "on" : ""} ${k.danger ? "danger" : ""}`}>
            {k.title}
            <small>{k.sub}</small>
          </button>
        ))}
      </div>
      {working && (
        <div className="card flat stack">
          <div className="spread">
            <span>Hours this week</span>
            <b className="display" style={{ fontSize: 24 }}>{job.hours}h</b>
          </div>
          <input type="range" min="1" max={maxFor(job.kind)} value={job.hours} aria-label="Hours"
            onChange={(e) => setJob({ ...job, hours: Number(e.target.value) })} />
          <div className="spread muted" style={{ fontSize: 14 }}>
            <span>≈ {(job.hours * (job.kind === "legal" ? rules.min_wage : rules.illegal_wage)).toLocaleString()} ₩</span>
            {job.kind === "illegal" && (
              <span>Inspection risk: <span className="risk" style={{ color }}>{label}</span></span>
            )}
          </div>
          {job.kind === "illegal" && strikes > 0 && (
            <div className="note bad">You were caught once already. Next time means deportation.</div>
          )}
        </div>
      )}
    </div>
  );
}
