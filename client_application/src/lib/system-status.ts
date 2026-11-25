import type { HealthCheckOutcome } from "@/services/health";

/** How often /health is checked, and how many checks are kept. */
export const HEALTH_CHECK_INTERVAL_MS = 5_000;
export const HEALTH_CHECK_HISTORY_SIZE = 30;

/** One health check, as seen from the browser. */
export type HealthCheckRecord = {
  id: number;
  checkedAt: number;
  outcome: HealthCheckOutcome;
  /** Browser → API → browser, in milliseconds. */
  roundTripMs: number;
};

export type ConnectionState = "healthy" | "degraded" | "offline" | "pending";

type SystemStatus = {
  overall: ConnectionState;
  label: string;
};

const STATUS_LABELS: Record<ConnectionState, string> = {
  healthy: "All systems connected",
  degraded: "Server application up, database unreachable",
  offline: "Server application unreachable",
  pending: "Checking connection…",
};

/** Turn the latest health check into one state and its label. */
export function toSystemStatus(record: HealthCheckRecord | undefined): SystemStatus {
  const overall: ConnectionState = !record
    ? "pending"
    : !record.outcome.reachable
      ? "offline"
      : record.outcome.health.database.status === "connected"
        ? "healthy"
        : "degraded";
  return { overall, label: STATUS_LABELS[overall] };
}
