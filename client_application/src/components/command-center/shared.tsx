"use client";

import { Check, Circle } from "lucide-react";
import { type FormEvent, type ReactNode, useId, useState } from "react";

import { CopyButton } from "@/components/copy-button";
import { Pager } from "@/components/pager";
import { SearchInput } from "@/components/search-input";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { SheetFooter } from "@/components/ui/sheet";
import { describeError } from "@/lib/errors";
import { cn } from "@/lib/utils";
import {
  type AccessLinkCreated,
  type AiFeature,
  aiFeatureLabels,
  aiFeatures,
  aiFeaturesByRole,
  type PeoplePage,
  type Person,
  type Role,
  roleLabels,
  roles,
  setPasswordUrl,
} from "@/services/command-center";

export function RoleList({ roles }: { roles: Role[] }) {
  return (
    <span className="flex flex-wrap gap-1.5">
      {roles.map((role) => (
        <Badge key={role} variant="secondary">
          {roleLabels[role]}
        </Badge>
      ))}
    </span>
  );
}

/** "1–25 of 112 people", or of whatever `noun` names: ["entry", "entries"]. */
export function PageRange({
  page,
  noun = ["person", "people"],
}: {
  page: Pick<PeoplePage, "total" | "page" | "page_size">;
  noun?: readonly [singular: string, plural: string];
}) {
  const first = page.total === 0 ? 0 : (page.page - 1) * page.page_size + 1;
  const last = Math.min(page.page * page.page_size, page.total);
  return (
    <p className="shrink-0 text-sm text-muted-foreground">
      {first.toLocaleString()}–{last.toLocaleString()} of {page.total.toLocaleString()}{" "}
      {page.total === 1 ? noun[0] : noun[1]}
    </p>
  );
}

/** Previous and next for a paged answer, or nothing when it fits on one page. */
export function PagedAnswerPager({
  page,
  onPageChange,
  className,
}: {
  page: Pick<PeoplePage, "total" | "page" | "page_size">;
  onPageChange: (page: number) => void;
  className?: string;
}) {
  const pageCount = Math.ceil(page.total / page.page_size);
  if (pageCount <= 1) return null;
  return <Pager page={page.page} pageCount={pageCount} onPageChange={onPageChange} className={className} />;
}

/** "Nov 8, 2026, 9:14 PM", in the viewer's time zone; the server keeps UTC. */
export function formatMoment(at: string): string {
  return new Date(at).toLocaleString("en-US", { dateStyle: "medium", timeStyle: "short" });
}

/** Sends a change, keeping the form open with the server's message if it's refused. */
export function useSubmit<T>(send: () => Promise<T>, onDone: (result: T) => void) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      onDone(await send());
    } catch (caught) {
      setError(describeError(caught, "The change couldn't be saved."));
    } finally {
      setBusy(false);
    }
  }
  return { busy, error, submit };
}

export function Field({
  id,
  label,
  note,
  children,
}: {
  id: string;
  label: string;
  note?: string;
  children: ReactNode;
}) {
  return (
    <div className="flex flex-col gap-2">
      <label htmlFor={id} className="text-sm font-medium">
        {label}
      </label>
      {children}
      {note && <p className="text-xs text-muted-foreground">{note}</p>}
    </div>
  );
}

/** A card to tick, for each role. Kept in the roles' own order by whoever saves them. */
function RolePicker({
  roles,
  picked,
  onChange,
}: {
  roles: readonly Role[];
  picked: Role[];
  onChange: (picked: Role[]) => void;
}) {
  return (
    <fieldset className="flex flex-col gap-2">
      <legend className="mb-1 text-sm font-medium">Roles</legend>
      <p className="text-xs text-muted-foreground">They can use whatever any of their roles allows.</p>
      {roles.map((role) => (
        <CheckCard
          key={role}
          checked={picked.includes(role)}
          onChange={() => onChange(picked.includes(role) ? picked.filter((each) => each !== role) : [...picked, role])}
        >
          {roleLabels[role]}
        </CheckCard>
      ))}
    </fieldset>
  );
}

function CheckCard({
  checked,
  disabled,
  onChange,
  children,
}: {
  checked: boolean;
  disabled?: boolean;
  onChange: () => void;
  children: ReactNode;
}) {
  return (
    <label
      className={cn(
        "flex items-center gap-3 rounded-xl border px-4 py-3 text-sm transition-colors",
        disabled ? "cursor-not-allowed opacity-60" : "cursor-pointer",
        checked ? "border-foreground ring-1 ring-foreground" : !disabled && "hover:border-foreground/40",
      )}
    >
      <input
        type="checkbox"
        checked={checked}
        disabled={disabled}
        onChange={onChange}
        className="size-4 accent-foreground"
      />
      <span className="flex flex-col gap-0.5">{children}</span>
    </label>
  );
}

export function FormFooter({
  error,
  onCancel,
  children,
}: {
  error: string | null;
  onCancel: () => void;
  children: ReactNode;
}) {
  return (
    <SheetFooter>
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
      <div className="flex justify-end gap-2">
        <Button type="button" variant="outline" onClick={onCancel}>
          Cancel
        </Button>
        {children}
      </div>
    </SheetFooter>
  );
}

/** A new link, with its token: the only time it can be copied. */
export function LinkReady({ created }: { created: AccessLinkCreated }) {
  const url = setPasswordUrl(created.token);
  const isInvite = created.link.kind === "invite";
  return (
    <div className="flex flex-col gap-2 rounded-xl border bg-muted/40 p-4">
      <p className="text-sm font-medium">
        {isInvite ? "Invite" : "Reset"} link for {created.link.person_name} is ready
      </p>
      <p className="truncate rounded-lg border bg-background px-3 py-2 font-mono text-xs">{url}</p>
      <div>
        <CopyButton text={url} label="Copy link" />
      </div>
      <p className="text-xs text-muted-foreground">
        Send it to {created.link.person_email} yourself. It&rsquo;s shown only this once, works once, and stops working{" "}
        {formatMoment(created.link.expires_at)}.
        {!isInvite && " Their current password keeps working until they set the new one."}
      </p>
    </div>
  );
}

/** One password rule, ticked once it's met. */
export function PasswordRule({ label, passes }: { label: string; passes: boolean }) {
  const Icon = passes ? Check : Circle;
  return (
    <li className={cn("flex list-none items-center gap-1.5", passes ? "text-foreground" : "text-muted-foreground")}>
      <Icon className="size-3.5" aria-hidden />
      {label}
      <span className="sr-only">{passes ? "(done)" : "(not yet)"}</span>
    </li>
  );
}

/** An on/off switch: the college's AI, and each person's AI features. */
export function Switch({
  checked,
  onChange,
  label,
  labelledBy,
  disabled = false,
  size = "md",
  title,
}: {
  checked: boolean;
  onChange: () => void;
  label?: string;
  labelledBy?: string;
  disabled?: boolean;
  size?: "sm" | "md";
  title?: string;
}) {
  const small = size === "sm";
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      aria-labelledby={labelledBy}
      disabled={disabled}
      title={title}
      onClick={onChange}
      className={cn(
        "relative inline-flex shrink-0 items-center rounded-full border transition-colors focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none disabled:cursor-not-allowed disabled:opacity-60",
        small ? "h-5 w-9" : "h-7 w-12",
        checked ? "border-foreground bg-foreground" : "bg-muted",
      )}
    >
      <span
        aria-hidden
        className={cn(
          "rounded-full bg-background shadow-sm transition-transform",
          small ? "size-3.5" : "size-5",
          checked ? (small ? "translate-x-4.5" : "translate-x-6") : "translate-x-0.5",
        )}
      />
    </button>
  );
}

/** A SuperAdmin's choice for each AI feature, where it differs from the roles' default; null leaves it to the roles. */
export type AiFeatureChoices = Record<AiFeature, boolean | null>;

const noAiFeatureChoices: AiFeatureChoices = { askme_with_ai: null };

/**
 * Whether someone with these roles ends up with an AI feature: always as a SuperAdmin, otherwise the SuperAdmin's
 * `choice`, or their roles' default when there's none.
 */
export function aiFeatureFor(picked: readonly Role[], choice: boolean | null): boolean {
  return picked.includes("SuperAdmin") || (choice ?? aiFeaturesByRole(picked));
}

/** The choices where they differ from the roles' default, so the default shows again after the roles change. */
export function aiFeatureChoicesOf(person: Pick<Person, "roles" | AiFeature>): AiFeatureChoices {
  const choices = { ...noAiFeatureChoices };
  for (const feature of aiFeatures)
    if (person[feature] !== aiFeaturesByRole(person.roles)) choices[feature] = person[feature];
  return choices;
}

/**
 * Askme with AI in the invite and edit forms: what the picked roles give, and the SuperAdmin's choice. Clear the
 * choices when the roles change, so the default shows again.
 */
function AiFeatureChoice({
  picked,
  choices,
  onChoice,
}: {
  picked: Role[];
  choices: AiFeatureChoices;
  onChoice: (feature: AiFeature, choice: boolean) => void;
}) {
  const isSuperAdmin = picked.includes("SuperAdmin");
  const byRole = aiFeaturesByRole(picked);
  return (
    <fieldset className="flex flex-col gap-2">
      <legend className="mb-1 text-sm font-medium">AI</legend>
      <p className="text-xs text-muted-foreground">{aiFeaturesNote(picked, isSuperAdmin, byRole)}</p>
      {aiFeatures.map((feature) => {
        const hasIt = aiFeatureFor(picked, choices[feature]);
        return (
          <CheckCard
            key={feature}
            checked={hasIt}
            disabled={isSuperAdmin || picked.length === 0}
            onChange={() => onChoice(feature, !hasIt)}
          >
            <span>{aiFeatureLabels[feature]}</span>
            {!isSuperAdmin && hasIt !== byRole && (
              <span className="text-xs text-muted-foreground">{aiFeatureSource(byRole, hasIt)}</span>
            )}
          </CheckCard>
        );
      })}
    </fieldset>
  );
}

/** What their roles give, and what the SuperAdmin can change. */
function aiFeaturesNote(picked: Role[], isSuperAdmin: boolean, byRole: boolean): string {
  if (picked.length === 0) return "Pick their roles first: Analysts and SuperAdmins have it by default.";
  if (isSuperAdmin) return "SuperAdmins always have it.";
  if (byRole) return "Their Analyst role comes with it. You can take it from them.";
  return "Their roles don't come with it. You can give it to them.";
}

/** Where someone's AI feature comes from: their roles, or a SuperAdmin's choice. */
export function aiFeatureSource(byRole: boolean, hasIt: boolean): string {
  if (hasIt === byRole) return hasIt ? "Comes with their roles" : "Not with their roles";
  return hasIt ? "Given to them, beyond their roles" : "Taken from them, though their roles have it";
}

/** Search people by name or email, beside which of them this page shows. */
export function PeopleSearch({
  search,
  onSearch,
  page,
}: {
  search: string;
  onSearch: (search: string) => void;
  page: PeoplePage | null;
}) {
  return (
    <div className="flex flex-col gap-3 @xl:flex-row @xl:items-center @xl:justify-between">
      <SearchInput
        value={search}
        onChange={onSearch}
        placeholder="Search by name or email"
        label="Search people"
        className="w-full @xl:max-w-md"
      />
      {page && <PageRange page={page} />}
    </div>
  );
}

/** What the invite and edit forms ask for. */
export type PersonDraft = { name: string; email: string; picked: Role[]; aiChoices: AiFeatureChoices };

export const emptyPersonDraft: PersonDraft = { name: "", email: "", picked: [], aiChoices: noAiFeatureChoices };

/** A name, an email and at least one role: enough to invite or save. */
export function isPersonDraftComplete({ name, email, picked }: PersonDraft): boolean {
  return name.trim() !== "" && email.trim() !== "" && picked.length > 0;
}

/** The picked roles, in the roles' own order. */
export function orderedRoles(picked: Role[]): Role[] {
  return roles.filter((role) => picked.includes(role));
}

/**
 * Name, email, roles and AI, for inviting someone or editing them. Changing the roles clears the AI choices, so the
 * roles' default shows again.
 */
export function PersonFields({
  draft,
  onChange,
  sideBySide = false,
}: {
  draft: PersonDraft;
  onChange: (draft: PersonDraft) => void;
  /** Name and email side by side, on a wide page. */
  sideBySide?: boolean;
}) {
  const id = useId();
  const set = (change: Partial<PersonDraft>) => onChange({ ...draft, ...change });
  return (
    <>
      <div className={cn("grid gap-5", sideBySide && "@xl:grid-cols-2")}>
        <Field id={`${id}-name`} label="Name">
          <Input
            id={`${id}-name`}
            value={draft.name}
            onChange={(event) => set({ name: event.target.value })}
            autoComplete="off"
          />
        </Field>
        <Field id={`${id}-email`} label="Email" note="Their sign-in. Each email belongs to one person only.">
          <Input
            id={`${id}-email`}
            type="email"
            value={draft.email}
            onChange={(event) => set({ email: event.target.value })}
            autoComplete="off"
          />
        </Field>
      </div>
      <RolePicker
        roles={roles}
        picked={draft.picked}
        onChange={(picked) => set({ picked, aiChoices: noAiFeatureChoices })}
      />
      <AiFeatureChoice
        picked={draft.picked}
        choices={draft.aiChoices}
        onChoice={(feature, choice) => set({ aiChoices: { ...draft.aiChoices, [feature]: choice } })}
      />
    </>
  );
}
