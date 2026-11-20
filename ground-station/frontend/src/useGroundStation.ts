import { useEffect, useRef, useState } from "react";
import type { Entry, GsEvent, PacketEntry, Status } from "./types";

const MAX_ENTRIES = 900; // ±15 menit pada 1 Hz

export type GsState = {
  online: boolean; // WebSocket ke backend tersambung
  status: Status | null;
  entries: Entry[];
  events: GsEvent[];
};

/** Satu koneksi WebSocket ke backend; tersambung ulang otomatis kalau putus. */
export function useGroundStation(): GsState {
  const [state, setState] = useState<GsState>({ online: false, status: null, entries: [], events: [] });
  const retry = useRef<number>();

  useEffect(() => {
    let ws: WebSocket | null = null;
    let closed = false;

    const connect = () => {
      const proto = location.protocol === "https:" ? "wss" : "ws";
      ws = new WebSocket(`${proto}://${location.host}/ws`);
      ws.onopen = () => setState((s) => ({ ...s, online: true }));
      ws.onclose = () => {
        setState((s) => ({ ...s, online: false }));
        if (!closed) retry.current = window.setTimeout(connect, 1500);
      };
      ws.onmessage = (ev) => {
        const msg = JSON.parse(ev.data);
        setState((s) => {
          switch (msg.type) {
            case "snapshot":
              return { ...s, status: msg.status, entries: msg.history, events: msg.events };
            case "reset":
              return { ...s, status: msg.status, entries: [] };
            case "packet": {
              const missing: Entry[] = msg.missing.map((c: number) => ({ kind: "missing", count: c, time: msg.packet.time }));
              const entries = [...s.entries, ...missing, msg.packet].slice(-MAX_ENTRIES);
              return { ...s, status: msg.status, entries };
            }
            case "status":
              return { ...s, status: msg.status };
            case "event":
              return { ...s, events: [...s.events, msg.event].slice(-100) };
            default:
              return s;
          }
        });
      };
    };

    connect();
    return () => {
      closed = true;
      window.clearTimeout(retry.current);
      ws?.close();
    };
  }, []);

  return state;
}

export const packetsOnly = (entries: Entry[]) => entries.filter((e): e is PacketEntry => e.kind === "packet");

/** Detik berjalan, supaya label "x s lalu" ikut bergerak walau tidak ada paket. */
export function useNow(intervalMs = 500): number {
  const [now, setNow] = useState(Date.now() / 1000);
  useEffect(() => {
    const id = window.setInterval(() => setNow(Date.now() / 1000), intervalMs);
    return () => window.clearInterval(id);
  }, [intervalMs]);
  return now;
}

export async function api<T = unknown>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.detail ?? `HTTP ${res.status}`);
  return body as T;
}

export const fmt = (v: number | null | undefined, digits = 1) => {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  const s = v.toFixed(digits);
  return /^-0(\.0+)?$/.test(s) ? s.slice(1) : s; // hindari tampilan "-0.0"
};
