"use client";

import { useQueryClient, type QueryClient } from "@tanstack/react-query";
import { apiBaseUrl } from "@workpulse/api-client/mutator/custom-fetch";
import { useEffect, useRef, useState } from "react";

import { invalidateRealtimeBoard, realtimeBoardQueryKey } from "../api";
import type {
  PresenceRow,
  RealtimeBoardSnapshot,
  RealtimeFrame,
  RealtimePresenceUpsertFrame,
  RealtimeSnapshotFrame,
} from "../types";

export type PresenceSocketStatus = "connecting" | "live" | "unavailable";

export type SocketFactory = (url: string) => WebSocket;

const RETRY_BASE_MS = 1_000;
const RETRY_MAX_MS = 15_000;
const ACTIVITY_CAP = 20;
const VALID_STATUSES = new Set(["present", "remote", "checked_out", "absent", "on_leave"]);

export function realtimeBoardSocketUrl(): string {
  const url = new URL("/api/v1/realtime/board", apiBaseUrl());
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  return url.toString();
}

type BoardResponse = { data: RealtimeBoardSnapshot; status: 200; headers: Headers };

export function usePresenceSocket({
  enabled,
  socketFactory,
}: {
  enabled: boolean;
  socketFactory?: SocketFactory;
}) {
  const queryClient = useQueryClient();
  const [status, setStatus] = useState<PresenceSocketStatus>("connecting");
  const factoryRef = useRef<SocketFactory | undefined>(socketFactory);
  useEffect(() => {
    factoryRef.current = socketFactory;
  }, [socketFactory]);

  useEffect(() => {
    if (!enabled) return;
    let disposed = false;
    let socket: WebSocket | null = null;
    let retryTimer: ReturnType<typeof setTimeout> | null = null;
    let attempt = 0;

    function scheduleRetry() {
      if (disposed) return;
      attempt += 1;
      const delay = Math.min(RETRY_BASE_MS * 2 ** (attempt - 1), RETRY_MAX_MS);
      retryTimer = setTimeout(connect, delay);
    }

    function connect() {
      if (disposed) return;
      let next: WebSocket;
      try {
        const url = realtimeBoardSocketUrl();
        next = factoryRef.current ? factoryRef.current(url) : new WebSocket(url);
      } catch {
        setStatus("unavailable");
        scheduleRetry();
        return;
      }
      socket = next;
      next.onopen = () => {
        attempt = 0;
        setStatus("live");
      };
      next.onmessage = (event: MessageEvent) => {
        if (typeof event.data !== "string") return;
        const frame = parseFrame(event.data);
        if (frame !== null) applyFrame(queryClient, frame);
      };
      next.onerror = () => {
        setStatus("unavailable");
      };
      next.onclose = () => {
        if (disposed) return;
        setStatus("unavailable");
        scheduleRetry();
      };
    }

    connect();

    return () => {
      disposed = true;
      if (retryTimer !== null) clearTimeout(retryTimer);
      if (socket !== null) {
        socket.onopen = null;
        socket.onmessage = null;
        socket.onerror = null;
        socket.onclose = null;
        try {
          socket.close();
        } catch {}
      }
    };
  }, [enabled, queryClient]);

  return { status };
}

function parseFrame(raw: string): RealtimeFrame | null {
  let value: unknown;
  try {
    value = JSON.parse(raw);
  } catch {
    console.warn("Ignoring unparseable realtime frame");
    return null;
  }
  if (!isRecord(value)) {
    console.warn("Ignoring non-object realtime frame");
    return null;
  }

  if (value.type === "snapshot") {
    if (
      typeof value.date === "string" &&
      isRecord(value.counts) &&
      Array.isArray(value.presence) &&
      Array.isArray(value.activity)
    ) {
      return value as unknown as RealtimeSnapshotFrame;
    }
    console.warn("Ignoring malformed snapshot frame");
    return null;
  }

  if (value.type === "presence.upsert") {
    if (
      typeof value.date === "string" &&
      isRecord(value.counts) &&
      isRecord(value.row) &&
      typeof value.row.employee_id === "string" &&
      typeof value.row.status === "string" &&
      VALID_STATUSES.has(value.row.status) &&
      typeof value.occurred_at === "string" &&
      (value.reason === "checked_in" ||
        value.reason === "checked_out" ||
        value.reason === "leave_approved")
    ) {
      return value as unknown as RealtimePresenceUpsertFrame;
    }
    console.warn("Ignoring malformed presence.upsert frame");
    return null;
  }

  console.warn("Ignoring unknown realtime frame type");
  return null;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function applyFrame(queryClient: QueryClient, frame: RealtimeFrame): void {
  if (frame.type === "snapshot") {
    queryClient.setQueryData(realtimeBoardQueryKey, {
      data: snapshotBody(frame),
      status: 200,
      headers: new Headers(),
    } satisfies BoardResponse);
    return;
  }

  const current = queryClient.getQueryData<BoardResponse>(realtimeBoardQueryKey);
  if (current === undefined || current.data.date !== frame.date) {
    void invalidateRealtimeBoard(queryClient);
    return;
  }

  if (frame.reason === "leave_approved") {
    queryClient.setQueryData(realtimeBoardQueryKey, {
      ...current,
      data: {
        ...current.data,
        counts: frame.counts,
        presence: upsertRow(current.data.presence, frame.row),
      },
    } satisfies BoardResponse);
    return;
  }

  const entry = {
    occurred_at: frame.occurred_at,
    employee_id: frame.row.employee_id,
    action: frame.reason,
  };
  const activity = [
    entry,
    ...current.data.activity.filter(
      (item) =>
        !(
          item.employee_id === entry.employee_id &&
          item.action === entry.action &&
          item.occurred_at === entry.occurred_at
        ),
    ),
  ].slice(0, ACTIVITY_CAP);

  queryClient.setQueryData(realtimeBoardQueryKey, {
    ...current,
    data: {
      ...current.data,
      counts: frame.counts,
      presence: upsertRow(current.data.presence, frame.row),
      activity,
    },
  } satisfies BoardResponse);
}

function upsertRow(rows: PresenceRow[], row: PresenceRow): PresenceRow[] {
  const index = rows.findIndex((candidate) => candidate.employee_id === row.employee_id);
  if (index === -1) return [...rows, row];
  const next = [...rows];
  next[index] = row;
  return next;
}

function snapshotBody(frame: RealtimeSnapshotFrame): RealtimeBoardSnapshot {
  return {
    date: frame.date,
    counts: frame.counts,
    presence: frame.presence,
    activity: frame.activity,
  };
}
