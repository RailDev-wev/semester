import { QRCodeSVG } from "qrcode.react";
import { useParams } from "react-router-dom";
import { useGameSocket } from "../api.js";
import { Bar, STATS } from "../components/StatBars.jsx";

function Leaderboard({ players }) {
  return (
    <div className="lb">
      {players.map((p, i) => (
        <div key={p.id} className={`lb-row ${p.status !== "playing" ? "out" : ""}`}>
          <span className="rank">{i + 1}</span>
          <span className="name">
            {p.name}{p.status === "deported" ? " · deported" : p.status === "dropped_out" ? " · dropped out" : ""}
          </span>
          <div className="mini">
            {STATS.map((s) => <Bar key={s.key} value={p.stats[s.key]} color={s.color} />)}
          </div>
          <span className="score">{p.score}</span>
        </div>
      ))}
    </div>
  );
}

function Progress({ week, weeks }) {
  return (
    <div className="progress" aria-label={`Week ${week} of ${weeks}`}>
      {Array.from({ length: weeks }, (_, i) => (
        <i key={i} className={i + 1 < week ? "done" : i + 1 === week ? "now" : ""} />
      ))}
    </div>
  );
}

export default function Host() {
  const { code } = useParams();
  const token = sessionStorage.getItem(`host:${code}`) || "";
  const { state, error, send } = useGameSocket(`/ws/${code}/host?token=${encodeURIComponent(token)}`);
  const joinUrl = `${location.origin}/play/${code}`;

  if (!state) return <div className="wide big-msg"><p className="muted">{error || "Connecting…"}</p></div>;

  const legend = (
    <div className="row muted" style={{ fontSize: 13, flexWrap: "wrap" }}>
      {STATS.map((s) => <span key={s.key} className="row" style={{ gap: 6 }}><i style={{ width: 10, height: 10, borderRadius: 99, background: s.color, display: "inline-block" }} />{s.label}</span>)}
    </div>
  );

  if (state.phase === "lobby") {
    return (
      <div className="wide host-grid">
        <div className="stack" style={{ gap: 24 }}>
          <span className="pill">{state.llm ? "AI events on" : "Event deck mode"}</span>
          <h1 style={{ fontSize: 64 }}>Semester Survival</h1>
          <p className="muted" style={{ fontSize: 20, maxWidth: 640 }}>
            Scan the code, pick a name, and survive ten weeks as a first-year student in Seoul.
          </p>
          <div className="players">
            {state.players.map((p) => <span className="chip" key={p.id}>{p.name}</span>)}
            {!state.players.length && <span className="muted">Waiting for players…</span>}
          </div>
          <div className="row">
            <button className="btn green" disabled={!state.players.length} onClick={() => send({ type: "start" })}>
              Start the semester ({state.players.length})
            </button>
          </div>
          {error && <div className="error">{error}</div>}
        </div>
        <div className="stack" style={{ justifyItems: "center", textAlign: "center" }}>
          <div className="qr"><QRCodeSVG value={joinUrl} size={300} /></div>
          <div className="code">{code}</div>
          <span className="muted">{joinUrl.replace(/^https?:\/\//, "")}</span>
        </div>
      </div>
    );
  }

  if (state.phase === "finished") {
    const [first, second, third] = state.players;
    const step = (p, h, place) => p && (
      <div className="step" style={{ height: h }}>
        <div className="display" style={{ fontSize: 40, fontWeight: 800 }}>{place}</div>
        <div style={{ fontSize: 22, fontWeight: 600 }}>{p.name}</div>
        <div className="muted">{p.score} pts</div>
      </div>
    );
    return (
      <div className="wide stack" style={{ gap: 28 }}>
        <h1 style={{ fontSize: 56 }}>The semester is over.</h1>
        <div className="podium">{step(second, 200, 2)}{step(first, 260, 1)}{step(third, 160, 3)}</div>
        <p className="muted" style={{ fontSize: 18 }}>Check your phone for your personal semester report.</p>
        <Leaderboard players={state.players} />
      </div>
    );
  }

  const ev = state.world_event;
  return (
    <div className="wide stack" style={{ gap: 24 }}>
      <div className="spread">
        <h2 style={{ fontSize: 32 }}>Week {state.week} <span className="muted">/ {state.weeks}</span></h2>
        <span className="pill">Room {code}</span>
      </div>
      <Progress week={state.week} weeks={state.weeks} />
      <div className="host-grid">
        <div className="stack" style={{ gap: 20 }}>
          {state.phase === "choosing" && ev && (
            <div className="card world stack" style={{ padding: 28 }}>
              <span className="section-title">This week, for everyone{ev.source === "llm" ? " · AI-written" : ""}</span>
              <h1 className="world-big">{ev.title}</h1>
              <p style={{ fontSize: 22, margin: 0 }} className="muted">{ev.text}</p>
            </div>
          )}
          {state.phase === "results" && (
            <div className="card stack" style={{ padding: 28 }}>
              <span className="section-title">What happened in week {state.week}</span>
              {state.headlines.length === 0 && <p className="muted" style={{ fontSize: 20 }}>A quiet week. Nobody got caught. Yet.</p>}
              {state.headlines.map((h, i) => (
                <div key={i} className={`note ${/caught|failed|burnout|debt|didn't pay/i.test(h.note) ? "bad" : "good"}`} style={{ fontSize: 18 }}>
                  <b>{h.name}</b>: {h.note}
                </div>
              ))}
            </div>
          )}
          {legend}
          <Leaderboard players={state.players} />
        </div>
        <div className="card stack" style={{ position: "sticky", top: 20, padding: 24 }}>
          {state.phase === "choosing" ? (
            <>
              <span className="section-title">Decisions locked in</span>
              <div className="display" style={{ fontSize: 72, fontWeight: 800 }}>{state.ready}<span className="muted" style={{ fontSize: 36 }}> / {state.active}</span></div>
              <Bar value={(state.ready / Math.max(1, state.active)) * 100} color="var(--green)" />
              <button className="btn ghost" onClick={() => send({ type: "resolve" })}>End the week now</button>
              <p className="muted" style={{ fontSize: 14, margin: 0 }}>Players who haven't chosen will cook at home and skip work.</p>
            </>
          ) : (
            <>
              <span className="section-title">Ready?</span>
              <button className="btn green" onClick={() => send({ type: "next" })}>Start week {state.week + 1}</button>
            </>
          )}
          {error && <div className="error">{error}</div>}
        </div>
      </div>
    </div>
  );
}
