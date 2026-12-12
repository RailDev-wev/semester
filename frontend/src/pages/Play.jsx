import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { joinRoom, useGameSocket, won } from "../api.js";
import JobPicker from "../components/JobPicker.jsx";
import Report from "../components/Report.jsx";
import StatBars, { STATS } from "../components/StatBars.jsx";

const storageKey = (code) => `semester:${code.toUpperCase()}`;

function JoinForm({ code, onJoined }) {
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const data = await joinRoom(code, name);
      localStorage.setItem(storageKey(code), JSON.stringify(data));
      onJoined(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <form className="wrap stack" onSubmit={submit} style={{ paddingTop: 60 }}>
      <span className="pill">Room {code.toUpperCase()}</span>
      <h1 style={{ fontSize: 40 }}>Your first semester in Seoul starts now.</h1>
      <p className="muted">Ten weeks. Rent, food, exams, and a job offer that pays in cash. Try to survive.</p>
      <input className="field" placeholder="Your name" value={name} maxLength={20} autoFocus
        onChange={(e) => setName(e.target.value)} aria-label="Your name" />
      {error && <div className="error">{error}</div>}
      <button className="btn green block" disabled={!name.trim() || busy}>Join the game</button>
    </form>
  );
}

function Choosing({ state, send, error }) {
  const [food, setFood] = useState("cook");
  const [job, setJob] = useState({ kind: "none", hours: 0 });
  const [choice, setChoice] = useState(null);
  const ev = state.event;
  const needsChoice = ev?.choices?.length > 0;

  // a new week = a fresh form
  useEffect(() => { setChoice(null); setJob((j) => (j.kind === "apply_permit" ? { kind: "none", hours: 0 } : j)); }, [state.week]);

  if (state.me.ready) {
    return (
      <div className="big-msg">
        <h1>Locked in.</h1>
        <p className="muted">Waiting for the others…</p>
      </div>
    );
  }

  return (
    <div className="stack">
      {ev && (
        <div className="card stack">
          <div className="spread">
            <span className="section-title">This week</span>
            {ev.source === "llm" && <span className="pill llm">AI-written</span>}
          </div>
          <h2 className="event-title">{ev.title}</h2>
          <p style={{ margin: 0 }}>{ev.text}</p>
          {ev.choices.map((c, i) => (
            <button key={i} className={`opt ${choice === i ? "on" : ""}`} onClick={() => setChoice(i)}>{c.label}</button>
          ))}
        </div>
      )}

      <p className="section-title">Food</p>
      <div className="seg">
        {Object.entries(state.rules.food).map(([k, cost]) => (
          <button key={k} className={`opt ${food === k ? "on" : ""}`} onClick={() => setFood(k)}>
            {k === "cook" ? "Cook at home" : "Order delivery"}
            <small>{won(-cost)} / week</small>
          </button>
        ))}
      </div>

      <p className="section-title">Part-time job</p>
      <JobPicker job={job} setJob={setJob} hasPermit={state.has_permit} permitPending={state.permit_pending}
        streak={state.illegal_streak} strikes={state.strikes} rules={state.rules} />

      {error && <div className="error">{error}</div>}
      <button className="btn green block" disabled={needsChoice && choice === null}
        onClick={() => send({ type: "submit", decision: { food, job, choice: choice ?? 0 } })}>
        {needsChoice && choice === null ? "Pick an option above" : "Lock in my week"}
      </button>
    </div>
  );
}

function Results({ last, solo, onNext }) {
  if (!last) return null;
  const bad = (n) => /caught|failed|burnout|debt|didn't pay/i.test(n);
  return (
    <div className="stack">
      <h2>Week {last.week} results</h2>
      {last.notes.map((n) => <div key={n} className={`note ${bad(n) ? "bad" : "good"}`}>{n}</div>)}
      <div className="card stack">
        {last.choice && <div className="spread"><span className="muted">You chose</span><b>{last.choice}</b></div>}
        {last.job.income > 0 && <div className="spread"><span className="muted">Job paid</span><b className="up">+{won(last.job.income)}</b></div>}
        {["money", ...STATS.map((s) => s.key)].map((k) => last.change[k] ? (
          <div className="spread" key={k}>
            <span className="muted" style={{ textTransform: "capitalize" }}>{k}</span>
            <span className={`delta ${(k === "stress" ? -last.change[k] : last.change[k]) > 0 ? "up" : "down"}`}>
              {last.change[k] > 0 ? "+" : ""}{k === "money" ? won(last.change[k]) : last.change[k]}
            </span>
          </div>
        ) : null)}
      </div>
      {solo
        ? <button className="btn green block" onClick={onNext}>Start week {last.week + 1}</button>
        : <p className="muted" style={{ textAlign: "center" }}>Next week starts when the host is ready.</p>}
    </div>
  );
}

export default function Play() {
  const { code } = useParams();
  const [me, setMe] = useState(() => {
    try { return JSON.parse(localStorage.getItem(storageKey(code))); } catch { return null; }
  });
  const { state, error, send } = useGameSocket(me ? `/ws/${code.toUpperCase()}/player/${me.player_id}` : null);

  // the room was deleted or the server restarted: ask for a name again
  useEffect(() => {
    if (error === "Room not found" || error === "Player not found") {
      try { localStorage.removeItem(storageKey(code)); } catch {}
      setMe(null);
    }
  }, [error, code]);

  if (!me) return <JoinForm code={code} onJoined={setMe} />;
  if (!state) return <div className="wrap big-msg"><p className="muted">Connecting…</p></div>;

  const out = state.me.status !== "playing";
  return (
    <div className="wrap stack">
      <div className="spread">
        <b className="display" style={{ fontSize: 20 }}>{state.me.name}</b>
        <span className="pill">{state.week ? `Week ${state.week} / ${state.rules.weeks}` : `Room ${code.toUpperCase()}`}</span>
      </div>
      {state.phase !== "finished" && <StatBars stats={state.me.stats} />}

      {state.phase === "lobby" && (
        <div className="big-msg"><h1>You're in.</h1><p className="muted">Look at the big screen. The semester starts soon.</p></div>
      )}
      {state.world_event && state.phase === "choosing" && !out && (
        <div className="card world">
          <span className="section-title">Everyone this week</span>
          <h3 style={{ margin: "6px 0" }}>{state.world_event.title}</h3>
          <p className="muted" style={{ margin: 0 }}>{state.world_event.text}</p>
        </div>
      )}
      {state.phase === "choosing" && !out && <Choosing state={state} send={send} error={error} />}
      {state.phase === "results" && !out && (
        <Results last={state.last} solo={state.solo} onNext={() => send({ type: "next" })} />
      )}
      {out && state.phase !== "finished" && (
        <div className="big-msg">
          <h1>{state.me.status === "deported" ? "Deported." : "Dropped out."}</h1>
          <p className="muted">{state.me.status === "deported"
            ? "Caught working illegally twice. Your semester ends here."
            : "Your debt got too big to continue. Your semester ends here."}</p>
          <Results last={state.last} />
        </div>
      )}
      {state.phase === "finished" && state.report && <Report report={state.report} rank={state.rank} name={state.me.name} />}
    </div>
  );
}
