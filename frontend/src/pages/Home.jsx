import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { createRoom, playSolo } from "../api.js";

export default function Home() {
  const navigate = useNavigate();
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [soloName, setSoloName] = useState("");

  const solo = async (e) => {
    e.preventDefault();
    try {
      const data = await playSolo(soloName);
      localStorage.setItem(`semester:${data.code}`, JSON.stringify(data));
      navigate(`/play/${data.code}`);
    } catch (err) {
      setError(err.message);
    }
  };

  const host = async () => {
    try {
      const room = await createRoom();
      sessionStorage.setItem(`host:${room.code}`, room.host_token);
      navigate(`/host/${room.code}`);
    } catch (e) {
      setError(e.message);
    }
  };

  return (
    <div className="wrap stack" style={{ paddingTop: 70 }}>
      <span className="pill">A multiplayer life simulator</span>
      <h1 style={{ fontSize: 52 }}>Semester<br />Survival</h1>
      <p className="muted" style={{ fontSize: 18 }}>
        Ten weeks as a first-year student in Seoul. Pay the rent, pass the exams, keep your sanity.
        The cash job pays better. Until it doesn't.
      </p>
      <form className="stack" onSubmit={(e) => { e.preventDefault(); if (code.trim()) navigate(`/play/${code.trim().toUpperCase()}`); }}>
        <input className="field" placeholder="Room code" value={code} maxLength={4}
          onChange={(e) => setCode(e.target.value.toUpperCase())} aria-label="Room code"
          style={{ textTransform: "uppercase", letterSpacing: ".15em", fontWeight: 700 }} />
        <button className="btn green block" disabled={code.trim().length !== 4}>Join a game</button>
      </form>
      <button className="btn ghost block" onClick={host}>Host a game on this screen</button>

      <div className="card stack" style={{ marginTop: 12 }}>
        <h3>Play solo</h3>
        <p className="muted" style={{ margin: 0 }}>No host, no friends needed. You move to the next week yourself.</p>
        <form className="stack" onSubmit={solo}>
          <input className="field" placeholder="Your name" value={soloName} maxLength={20}
            onChange={(e) => setSoloName(e.target.value)} aria-label="Your name for solo game" />
          <button className="btn block" disabled={!soloName.trim()}>Start a solo semester</button>
        </form>
      </div>
      {error && <div className="error">{error}</div>}
    </div>
  );
}
