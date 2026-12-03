/**
 * Command Center › Usage & Activity: each logged action in plain words, from its row's details. The server writes the
 * actions (`record_activity` in server_application/app/services/); one it adds later shows as its code until it's
 * described here.
 */

import { type AiFeature, aiFeatureLabels } from "@/services/command-center";

type Details = Record<string, unknown>;

function text(details: Details, key: string): string {
  const value = details[key];
  return typeof value === "string" ? value : "";
}

const quoted = (words: string) => (words ? `“${words}”` : "");

/** What changed in a `{field: {from, to}}` details object: "name and roles". */
function changedFields(changes: unknown): string {
  const fields = changes && typeof changes === "object" ? Object.keys(changes) : [];
  const words = fields.map((field) => field.replaceAll("_", " "));
  return words.length > 1 ? `${words.slice(0, -1).join(", ")} and ${words.at(-1)}` : (words[0] ?? "details");
}

function linkKind(details: Details): string {
  return text(details, "kind") === "reset" ? "reset" : "invite";
}

/** "an invite link" or "a reset link". */
function aLink(details: Details): string {
  return linkKind(details) === "reset" ? "a reset link" : "an invite link";
}

const CANCELLED_BECAUSE: Record<string, string> = {
  replaced: " (a new one replaced it)",
  deactivated: " (they were deactivated)",
};

function aiSettingsChange(details: Details): string {
  const enabled = details.ai_enabled as { to?: boolean } | undefined;
  const parts = [
    ...(enabled ? [enabled.to ? "Turned AI on for the college" : "Turned AI off for the college"] : []),
    ...("allowed_models" in details ? ["Changed the allowed models"] : []),
  ];
  return parts.join("; ") || "Changed AI Settings";
}

const describers: Record<string, (details: Details) => string> = {
  "person.added": (d) => `Added ${text(d, "name")}`,
  "person.invited": (d) => `Invited ${text(d, "name")}`,
  "person.updated": (d) => `Changed ${text(d, "name")}’s ${changedFields(d.changes)}`,
  "person.ai_feature_changed": (d) => {
    const feature = aiFeatureLabels[d.feature as AiFeature] ?? text(d, "feature");
    return d.on ? `Gave ${text(d, "name")} ${feature}` : `Took ${feature} from ${text(d, "name")}`;
  },
  // Before each AI feature was given on its own (2026-11-13), only Askme Predictive AI was.
  "person.ask_me_with_ai_changed": (d) =>
    d.ask_me_with_ai
      ? `Gave ${text(d, "name")} Askme Predictive AI`
      : `Took Askme Predictive AI from ${text(d, "name")}`,
  "person.deactivated": (d) => `Deactivated ${text(d, "name")}: ${quoted(text(d, "reason"))}`,
  "person.reactivated": (d) => `Reactivated ${text(d, "name")}: ${quoted(text(d, "reason"))}`,
  "access_link.created": (d) => `Made ${text(d, "name")} ${aLink(d)}`,
  "access_link.cancelled": (d) =>
    `Cancelled ${text(d, "name")}’s ${linkKind(d)} link${CANCELLED_BECAUSE[text(d, "why")] ?? ""}`,
  "access_link.used": (d) => `Set a password with ${aLink(d)}`,
  "auth.signed_in": () => "Signed in",
  "auth.signed_out": () => "Signed out",
  // A failure is logged by a hash of the email, with the name only when someone has that email.
  "auth.sign_in_failed": (d) =>
    text(d, "name") ? `A sign-in as ${text(d, "name")} failed` : "A sign-in with an email nobody has failed",
  "ai_settings.updated": aiSettingsChange,
  "insight.created": (d) => `Drafted the insight ${quoted(text(d, "question"))}`,
  "insight.changed": (d) => `Changed the insight ${quoted(text(d, "question"))}`,
  "insight.published": (d) => `Published the insight ${quoted(text(d, "question"))}`,
  "insight.retired": (d) => `Retired the insight ${quoted(text(d, "question"))}`,
  "insight.moved_to_draft": (d) => `Moved the insight ${quoted(text(d, "question"))} back to draft`,
  "insight_category.created": (d) => `Added the category ${quoted(text(d, "name"))}`,
  "insight_category.changed": (d) => `Changed the category ${quoted(text(d, "name"))}`,
  "insight_category.deleted": (d) => `Deleted the category ${quoted(text(d, "name"))}`,
  "shared_page.created": (d) => `Shared the ${text(d, "page")} page by link`,
  "shared_page.opened": (d) => `Opened a shared ${text(d, "page")} page`,
  "shared_page.revoked": (d) => `Revoked a share link to the ${text(d, "page")} page`,
  "upload.loaded": (d) => `Loaded ${text(d, "file_name")} (${Number(d.rows ?? 0).toLocaleString()} rows)`,
  "upload.rejected": (d) => `Tried to load ${text(d, "file_name")}; it was rejected`,
  "ask_ai.asked": (d) => `Asked AI ${quoted(text(d, "question"))}`,
  "ask.unanswered": (d) => `Asked ${quoted(text(d, "question"))} while AI was off`,
  "askme_analyst.asked": (d) => `Asked Askme Analyst ${quoted(text(d, "question"))}${askedAnyway(d)}`,
  "askme_analyst.ai_failed": (d) =>
    `Askme Analyst couldn't answer ${quoted(text(d, "question"))}: ${text(d, "model_label")} failed (${text(d, "error").replaceAll("_", " ")})`,
  "what_if.measured": (d) =>
    `Measured a what-if: ${text(d, "outcome_label")} by ${text(d, "lever_label").toLowerCase()}, ${String(d.cohort_year ?? "")} cohort`,
  "what_if.asked": (d) =>
    d.model_label
      ? `Asked Askme What-If ${quoted(text(d, "question"))}, read by ${text(d, "model_label")}${d.answered ? "" : " (no fit)"}`
      : `Asked Askme What-If ${quoted(text(d, "question"))} while AI couldn't be used`,
  "what_if.ai_failed": (d) =>
    `Askme What-If couldn't read ${quoted(text(d, "question"))}: ${text(d, "model_label")} failed (${text(d, "error").replaceAll("_", " ")})`,
};

/** ", anyway: it sounded like “…”" when Askme Analyst pointed to a Student Insight first. */
function askedAnyway(details: Details): string {
  const similar = details.similar_to;
  const question = similar && typeof similar === "object" ? text(similar as Details, "question") : "";
  return question ? ` anyway: it sounded like ${quoted(question)}` : "";
}

/** "Deactivated Ada Lovelace: “Left the college”", or the action's code when it isn't described here yet. */
export function describeActivity(action: string, details: Details): string {
  return describers[action]?.(details) ?? action;
}

/** The time filter: how far back the log goes. `null` is all of it. */
export const activityPeriods = [
  { id: "all", label: "Any time", hours: null },
  { id: "day", label: "Last 24 hours", hours: 24 },
  { id: "week", label: "Last 7 days", hours: 24 * 7 },
  { id: "month", label: "Last 30 days", hours: 24 * 30 },
] as const;

export type ActivityPeriod = (typeof activityPeriods)[number]["id"];

const REFERENCE = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/i;

/** The Reference in what was pasted, so the whole error message works too; null when there isn't one. */
export function findReference(pasted: string): string | null {
  return pasted.match(REFERENCE)?.[0].toLowerCase() ?? null;
}
