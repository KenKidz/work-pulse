import type {
  RealtimeActivityEntryAction,
  RealtimeBoardCounts,
  RealtimeBoardSnapshot,
  PresenceRow,
} from "@workpulse/api-client/index.schemas";

export type {
  Employee,
  EmployeeSummary,
  PresenceRow,
  PresenceRowStatus,
  RealtimeActivityEntry,
  RealtimeActivityEntryAction,
  RealtimeBoardCounts,
  RealtimeBoardSnapshot,
} from "@workpulse/api-client/index.schemas";

export type RealtimeSnapshotFrame = RealtimeBoardSnapshot & { type: "snapshot" };

export type RealtimePresenceReason = RealtimeActivityEntryAction | "leave_approved";

export type RealtimePresenceUpsertFrame = {
  type: "presence.upsert";
  date: string;
  counts: RealtimeBoardCounts;
  row: PresenceRow;
  occurred_at: string;
  reason: RealtimePresenceReason;
};

export type RealtimeFrame = RealtimeSnapshotFrame | RealtimePresenceUpsertFrame;
