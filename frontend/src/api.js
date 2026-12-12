import { useCallback, useEffect, useRef, useState } from "react";

export async function createRoom() {
  const res = await fetch("/api/rooms", { method: "POST" });
  if (!res.ok) throw new Error("Could not create a room");
  return res.json();
}

export async function playSolo(name) {
  const res = await fetch("/api/solo", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name }),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Could not start a solo game");
  return data;
}

export async function joinRoom(code, name) {
  const res = await fetch(`/api/rooms/${code}/join`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name }),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Could not join");
  return data;
}

/**
 * Keeps a WebSocket open to the server and returns the latest game state.
 * Reconnects automatically (phones lock their screens, Wi-Fi drops).
 */
export function useGameSocket(path) {
  const [state, setState] = useState(null);
  const [error, setError] = useState("");
  const [connected, setConnected] = useState(false);
  const wsRef = useRef(null);

  useEffect(() => {
    if (!path) return;
    let closedByUs = false;
    let retry;

    const connect = () => {
      const proto = location.protocol === "https:" ? "wss" : "ws";
      const ws = new WebSocket(`${proto}://${location.host}${path}`);
      wsRef.current = ws;
      ws.onopen = () => setConnected(true);
      ws.onmessage = (e) => {
        const msg = JSON.parse(e.data);
        if (msg.type === "state") {
          setState(msg.state);
          setError("");
        } else if (msg.type === "error") {
          setError(msg.message);
        }
      };
      ws.onclose = () => {
        setConnected(false);
        if (!closedByUs) retry = setTimeout(connect, 1500);
      };
    };
    connect();
    return () => {
      closedByUs = true;
      clearTimeout(retry);
      wsRef.current?.close();
    };
  }, [path]);

  const send = useCallback((message) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) wsRef.current.send(JSON.stringify(message));
    else setError("Reconnecting… try again in a second");
  }, []);

  return { state, error, connected, send, clearError: () => setError("") };
}

export const won = (n) => `${Math.round(n).toLocaleString("en-US")} ₩`;
