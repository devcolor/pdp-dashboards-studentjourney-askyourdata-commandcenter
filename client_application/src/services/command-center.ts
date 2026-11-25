/** Command Center's requests. */

import { apiRequest } from "@/lib/api-client";

export const commandCenterAccessPath = "/command-center/access";
export const commandCenterPeoplePath = "/command-center/people";
export const commandCenterPersonPath = `${commandCenterPeoplePath}/{person_id}`;
export const commandCenterDeactivatePath = `${commandCenterPersonPath}/deactivate`;
export const commandCenterReactivatePath = `${commandCenterPersonPath}/reactivate`;
export const commandCenterInvitePath = `${commandCenterPersonPath}/invite`;
export const commandCenterResetPath = `${commandCenterPersonPath}/reset`;
export const commandCenterAiFeaturePath = `${commandCenterPersonPath}/ai-features/{feature}`;
export const commandCenterAiSettingsPath = "/command-center/ai-settings";
export const commandCenterLinksPath = "/command-center/links";
export const commandCenterCancelLinkPath = `${commandCenterLinksPath}/{link_id}/cancel`;
export const commandCenterActivityPath = "/command-center/activity";
export const commandCenterSharedPagesPath = "/command-center/shared-pages";
export const commandCenterQuestionsPath = "/command-center/questions";
export const accessLinkPath = "/access-links/{token}";

/** Mirrors Role in server_application/app/core/access.py, in its order. */
export const roles = ["StudentSupport", "Leadership", "Analyst", "SuperAdmin"] as const;
export type Role = (typeof roles)[number];

/** How each role reads on screen. The stored name stays as the server spells it (StudentSupport). */
export const roleLabels: Record<Role, string> = {
  StudentSupport: "Student Support",
  Leadership: "Leadership",
  Analyst: "Analyst",
  SuperAdmin: "SuperAdmin",
};

/**
 * Whether a role can use an area: yes, no, part of it (`detail` says which), not decided yet, or given per person
 * (`detail` says whether the role has it by default).
 */
export type AreaAccess = { level: "yes" | "no" | "part" | "to-decide" | "per-person"; detail: string | null };

/** One row of Roles & Access; `group` is the sidebar group it sits under, when that group has more than one row. */
export type AccessArea = { area: string; access: Record<Role, AreaAccess>; group: string | null };

/**
 * Mirrors AiFeature in server_application/app/core/access.py: the one AI switch, given per person. Askme with AI opens
 * every AI feature: Analyst and What-If.
 */
export const aiFeatures = ["askme_with_ai"] as const;
export type AiFeature = (typeof aiFeatures)[number];

export const aiFeatureLabels: Record<AiFeature, string> = { askme_with_ai: "Askme with AI" };

/** Mirrors ai_features_by_role: whether these roles come with Askme with AI. Analysts and SuperAdmins have it. */
export function aiFeaturesByRole(personRoles: readonly Role[]): boolean {
  return personRoles.includes("Analyst") || personRoles.includes("SuperAdmin");
}

/** Mirrors AccessRead in server_application/app/schemas/command_center.py. */
export type Access = {
  roles: { name: Role; description: string }[];
  areas: AccessArea[];
};

export function fetchAccess(): Promise<Access> {
  return apiRequest<Access>(commandCenterAccessPath, { cache: "no-store" });
}

/** Mirrors UserStatus in server_application/app/models/user.py. */
export type PersonStatus = "pending" | "active" | "deactivated";

/** Mirrors PersonRead in server_application/app/schemas/people.py. Times are UTC. */
export type Person = {
  id: string;
  name: string;
  email: string;
  roles: Role[];
  status: PersonStatus;
  /** Given Askme with AI. */
  askme_with_ai: boolean;
  created_at: string;
  updated_at: string;
  password_set_at: string | null;
  last_signed_in_at: string | null;
  deactivated_at: string | null;
  deactivation: { deactivated_by_id: string | null; deactivated_by_label: string; reason: string } | null;
  /** The later of their last sign-in and the last thing the activity log records them doing. */
  last_active_at: string | null;
};

/** Mirrors PeoplePage in server_application/app/schemas/people.py. */
export type PeoplePage = {
  people: Person[];
  total: number;
  page: number;
  page_size: number;
  active_super_admins: number;
  min_super_admins: number;
};

type PeopleQuery = { search: string; status: PersonStatus | null; page: number; pageSize: number };

type PersonChanges = Partial<Pick<Person, "name" | "email" | "roles">>;

function personPath(template: string, id: string): string {
  return template.replace("{person_id}", encodeURIComponent(id));
}

export function fetchPeople({ search, status, page, pageSize }: PeopleQuery): Promise<PeoplePage> {
  const query = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
  if (search.trim()) query.set("q", search.trim());
  if (status) query.set("status", status);
  return apiRequest<PeoplePage>(`${commandCenterPeoplePath}?${query}`, { cache: "no-store" });
}

export function updatePerson(id: string, changes: PersonChanges): Promise<Person> {
  return apiRequest<Person>(personPath(commandCenterPersonPath, id), { method: "PATCH", json: changes });
}

/** Deactivate or reactivate someone. Both need a reason. */
export function changePersonAccess(id: string, change: "deactivate" | "reactivate", reason: string): Promise<Person> {
  const template = change === "deactivate" ? commandCenterDeactivatePath : commandCenterReactivatePath;
  return apiRequest<Person>(personPath(template, id), { method: "POST", json: { reason } });
}

/**
 * Give someone an AI feature, or take it from them. The server refuses taking one from a SuperAdmin, and giving Askme
 * Analyst AI to roles that don't write insights.
 */
export function setAiFeature(id: string, feature: AiFeature, on: boolean): Promise<Person> {
  const path = personPath(commandCenterAiFeaturePath, id).replace("{feature}", feature);
  return apiRequest<Person>(path, { method: "POST", json: { on } });
}

/** Mirrors AiModelRead in server_application/app/schemas/ai_settings.py. */
/** `used_by`: what uses it, from the server's settings; "(backup)" when another model is tried first. */
export type AiModel = { id: string; label: string; note: string; used_by: string[] };

/** Mirrors AiUseModels: one AI use a switch opens, and the models it tries in order (the first one allowed answers). */
export type AiUseModels = { label: string; models: string[] };

/** Mirrors AiFeatureSummary: how many people (not deactivated) have an AI switch, overall and in each role, and its uses. */
export type AiFeatureSummary = {
  feature: AiFeature;
  uses: AiUseModels[];
  given: number;
  total: number;
  by_role: { role: Role; given: number; total: number }[];
};

/** Mirrors AiSettingsRead. `ai_enabled` is the college's switch; AI runs only while `server_ai_enabled` is on too. */
export type AiSettings = {
  ai_enabled: boolean;
  server_ai_enabled: boolean;
  allowed_models: string[];
  models: AiModel[];
  ai_features: AiFeatureSummary[];
  updated_at: string | null;
  updated_by_label: string | null;
};

export type AiSettingsChanges = Partial<Pick<AiSettings, "ai_enabled" | "allowed_models">>;

export function fetchAiSettings(): Promise<AiSettings> {
  return apiRequest<AiSettings>(commandCenterAiSettingsPath, { cache: "no-store" });
}

export function updateAiSettings(changes: AiSettingsChanges): Promise<AiSettings> {
  return apiRequest<AiSettings>(commandCenterAiSettingsPath, { method: "PATCH", json: changes });
}

/** Mirrors AccessLinkKind in server_application/app/models/access_link.py. */
export type AccessLinkKind = "invite" | "reset";

/** Mirrors AccessLinkRead in server_application/app/schemas/access_link.py. Never its token. */
export type AccessLink = {
  id: string;
  kind: AccessLinkKind;
  person_id: string;
  person_name: string;
  person_email: string;
  created_at: string;
  expires_at: string;
  created_by_label: string;
};

/** A new link with its token: shown this once, then only its hash is kept. */
export type AccessLinkCreated = { link: AccessLink; token: string };

/** Mirrors PersonInvite. Leave an AI feature out for the roles' default. */
export type PersonInvite = { name: string; email: string; roles: Role[] } & Partial<Record<AiFeature, boolean>>;

/** Mirrors AccessLinkPreview: who the link is for. */
export type AccessLinkPreview = {
  kind: AccessLinkKind;
  name: string;
  email: string;
  roles: Role[];
  expires_at: string;
};

/** Mirrors the rules in server_application/app/services/passwords.py, which has the final say. */
const PASSWORD_MIN_LENGTH = 12;
export const passwordRules: { label: string; passes: (password: string) => boolean }[] = [
  { label: `At least ${PASSWORD_MIN_LENGTH} characters`, passes: (password) => password.length >= PASSWORD_MIN_LENGTH },
  { label: "At least one letter", passes: (password) => /\p{L}/u.test(password) },
  { label: "At least one number", passes: (password) => /\d/.test(password) },
];

export function invitePerson(invite: PersonInvite): Promise<AccessLinkCreated> {
  return apiRequest<AccessLinkCreated>(commandCenterPeoplePath, { method: "POST", json: invite });
}

/** A new invite link (pending people) or reset link (active people), replacing their open one. */
export function sendAccessLink(id: string, kind: AccessLinkKind): Promise<AccessLinkCreated> {
  const template = kind === "invite" ? commandCenterInvitePath : commandCenterResetPath;
  return apiRequest<AccessLinkCreated>(personPath(template, id), { method: "POST" });
}

export function fetchOpenLinks(): Promise<AccessLink[]> {
  return apiRequest<AccessLink[]>(commandCenterLinksPath, { cache: "no-store" });
}

export function cancelAccessLink(id: string): Promise<void> {
  return apiRequest<void>(commandCenterCancelLinkPath.replace("{link_id}", encodeURIComponent(id)), {
    method: "POST",
  });
}

function tokenPath(token: string): string {
  return accessLinkPath.replace("{token}", encodeURIComponent(token));
}

export function fetchAccessLink(token: string): Promise<AccessLinkPreview> {
  return apiRequest<AccessLinkPreview>(tokenPath(token), { cache: "no-store" });
}

export function setPasswordWithLink(token: string, password: string): Promise<void> {
  return apiRequest<void>(tokenPath(token), { method: "POST", json: { password } });
}

/** Where a link opens, as the person it's for will paste it. */
export function setPasswordUrl(token: string): string {
  return `${window.location.origin}/welcome/${token}`;
}

/** Mirrors ActivityGroup in server_application/app/schemas/usage.py. */
export type ActivityGroup =
  "people" | "links" | "sign_in" | "ai_settings" | "insights" | "share_links" | "uploads" | "questions";

/** Mirrors ActivityEntry: one thing someone did. `details` holds a few words more, never student rows. */
export type ActivityEntry = {
  id: string;
  occurred_at: string;
  actor_label: string;
  /** "<subject>.<verb>", e.g. "person.deactivated". */
  action: string;
  group: ActivityGroup | null;
  subject_type: string;
  subject_id: string;
  organization: string | null;
  details: Record<string, unknown>;
};

/** Mirrors ActivityPage: newest first, with the groups to filter by, in order. */
type ActivityPage = {
  entries: ActivityEntry[];
  total: number;
  page: number;
  page_size: number;
  groups: { key: ActivityGroup; label: string }[];
};

type ActivityQuery = {
  group?: ActivityGroup | null;
  since?: Date | null;
  /** The Reference an error message gave: only the rows about it. */
  reference?: string | null;
  page: number;
  pageSize: number;
};

export function fetchActivity({ group, since, reference, page, pageSize }: ActivityQuery): Promise<ActivityPage> {
  const query = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
  if (group) query.set("group", group);
  if (since) query.set("since", since.toISOString());
  if (reference) query.set("reference", reference);
  return apiRequest<ActivityPage>(`${commandCenterActivityPath}?${query}`, { cache: "no-store" });
}

/** Mirrors ActiveSharedPage: a share link that still opens. Never its token. */
export type ActiveSharedPage = {
  id: string;
  page: string;
  college: string | null;
  created_at: string;
  created_by: string | null;
  expires_at: string;
  opens: number;
  last_opened_at: string | null;
};

/** Mirrors ActiveSharedPages. */
type ActiveSharedPages = { links: ActiveSharedPage[] };

export function fetchActiveSharedPages(): Promise<ActiveSharedPages> {
  return apiRequest<ActiveSharedPages>(commandCenterSharedPagesPath, { cache: "no-store" });
}

/** Mirrors AskedQuestion: a question no Student Insight answered, however it was capitalized. */
type AskedQuestion = { question: string; times: number; ai_off_times: number; last_asked_at: string };

/** Mirrors QuestionsPage: most asked first. */
type QuestionsPage = { questions: AskedQuestion[]; total: number; page: number; page_size: number };

export function fetchQuestions({ page, pageSize }: { page: number; pageSize: number }): Promise<QuestionsPage> {
  const query = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
  return apiRequest<QuestionsPage>(`${commandCenterQuestionsPath}?${query}`, { cache: "no-store" });
}
