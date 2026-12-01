import { useEffect, useRef, useState } from "react";
import type { Entry, GsEvent, PacketEntry, Status } from "./types";

const MAX_ENTRIES = 3000; // ±50 menit pada 1 Hz, ±1 menit pada mode latihan 20 ms
const FLUSH_MS = 40;      // paket yang datang rapat (20 ms) digambar bersama, ±25 kali per detik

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
      // Pesan dikumpulkan dulu lalu diterapkan bersama. Pada 1 Hz ini hanya menunda ±40 ms;
      // pada 50 paket/detik React tidak perlu menggambar ulang seluruh halaman 50 kali per detik.
      ws.onmessage = (ev) => {
        queue.push(JSON.parse(ev.data));
        if (!timer) timer = window.setTimeout(flush, FLUSH_MS);
      };
    };

    let queue: any[] = []; // eslint-disable-line @typescript-eslint/no-explicit-any
    let timer = 0;
    const flush = () => {
      timer = 0;
      const msgs = queue;
      queue = [];
      setState((s0) => msgs.reduce(apply, s0));
    };
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const apply = (s: GsState, msg: any): GsState => {
          switch (msg.type) {
            case "snapshot":
              return { ...s, status: msg.status, entries: msg.history, events: msg.events };
            case "reset":
              return { ...s, status: msg.status, entries: [] };
            case "packet": {
              const missing: Entry[] = msg.missing.map((c: number) => ({ kind: "missing", count: c, time: msg.packet.time }));
              const entries = s.entries.concat(missing, [msg.packet]);
              if (entries.length > MAX_ENTRIES) entries.splice(0, entries.length - MAX_ENTRIES);
              return { ...s, status: msg.status, entries };
            }
            case "status":
              return { ...s, status: msg.status };
            case "event":
              return { ...s, events: [...s.events, msg.event].slice(-100) };
            default:
              return s;
          }
    };

    connect();
    return () => {
      closed = true;
      window.clearTimeout(timer);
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
