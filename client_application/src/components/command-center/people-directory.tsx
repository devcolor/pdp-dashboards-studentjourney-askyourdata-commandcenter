"use client";

import { ShieldAlert, UsersRound } from "lucide-react";
import { useId, useState } from "react";

import {
  aiFeatureChoicesOf,
  aiFeatureFor,
  Field,
  FormFooter,
  formatMoment,
  LinkReady,
  orderedRoles,
  PagedAnswerPager,
  PeopleSearch,
  type PersonDraft,
  PersonFields,
  isPersonDraftComplete,
  RoleList,
  useSubmit,
} from "@/components/command-center/shared";
import { DataTable, type DataTableColumn } from "@/components/data-table";
import { EmptyState } from "@/components/empty-state";
import { LoadError } from "@/components/load-error";
import { SegmentedControl } from "@/components/segmented-control";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetFooter, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { usePeople } from "@/hooks/use-people";
import {
  type AccessLinkCreated,
  type AccessLinkKind,
  aiFeatures,
  changePersonAccess,
  type PeoplePage,
  type Person,
  type PersonStatus,
  sendAccessLink,
  setAiFeature,
  updatePerson,
} from "@/services/command-center";

const STATUS_LABELS: Record<PersonStatus, string> = {
  pending: "Pending",
  active: "Active",
  deactivated: "Deactivated",
};

const STATUS_FILTERS = [
  { id: "all", label: "Everyone" },
  { id: "active", label: "Active" },
  { id: "pending", label: "Pending" },
  { id: "deactivated", label: "Deactivated" },
] as const;

/** The link a person can be sent: an invite until they've set a password, a reset after. None once deactivated. */
const LINK_FOR_STATUS: Record<PersonStatus, AccessLinkKind | null> = {
  pending: "invite",
  active: "reset",
  deactivated: null,
};

/** What's open over the list. */
type Action = {
  kind: "edit" | "deactivate" | "reactivate" | AccessLinkKind;
  person: Person;
};

/** Command Center › People Directory: everyone at the college, found by name or email, and what can be done for each. */
export function PeopleDirectory() {
  const people = usePeople();
  const [action, setAction] = useState<Action | null>(null);
  const { resource } = people;
  const page = resource.status === "success" ? resource.data : null;

  return (
    <div className="flex flex-col gap-4">
      {page && <SuperAdminMinimum page={page} />}
      <PeopleSearch search={people.search} onSearch={people.setSearch} page={page} />
      <SegmentedControl
        label="Show"
        options={STATUS_FILTERS}
        value={people.status ?? "all"}
        onChange={(next) => people.setStatus(next === "all" ? null : next)}
      />

      {resource.status === "loading" && (
        <Skeleton className="h-72 w-full rounded-2xl" aria-busy="true" aria-label="Loading people" />
      )}
      {resource.status === "error" && (
        <LoadError
          title="People couldn't load."
          message={resource.message}
          onRetry={people.reload}
          className="min-h-72 rounded-2xl border p-6"
        />
      )}
      {page && (
        <DirectoryTable
          page={page}
          isFiltered={people.search.trim() !== "" || people.status !== null}
          onPageChange={people.setPage}
          onAction={setAction}
        />
      )}

      {action && <ActionSheet action={action} onClose={() => setAction(null)} onChanged={people.reload} />}
    </div>
  );
}

function DirectoryTable({
  page,
  isFiltered,
  onPageChange,
  onAction,
}: {
  page: PeoplePage;
  isFiltered: boolean;
  onPageChange: (page: number) => void;
  onAction: (action: Action) => void;
}) {
  const columns: DataTableColumn<Person>[] = [
    {
      id: "name",
      label: "Name",
      renderCell: (person) => <span className="font-medium">{person.name}</span>,
    },
    {
      id: "email",
      label: "Email (sign-in)",
      renderCell: (person) => person.email,
    },
    {
      id: "roles",
      label: "Roles",
      mayWrap: true,
      renderCell: (person) => <RoleList roles={person.roles} />,
    },
    {
      id: "status",
      label: "Status",
      renderCell: (person) => <StatusCell person={person} />,
    },
    {
      id: "last-active",
      label: "Last active",
      renderCell: (person) =>
        person.last_active_at ? (
          <time dateTime={person.last_active_at}>{formatMoment(person.last_active_at)}</time>
        ) : (
          <span className="text-muted-foreground">Not yet</span>
        ),
    },
    {
      id: "actions",
      label: <span className="sr-only">Actions</span>,
      renderCell: (person) => <RowActions person={person} onAction={onAction} />,
    },
  ];

  if (page.people.length === 0)
    return (
      <EmptyState
        icon={UsersRound}
        title={isFiltered ? "No one matches" : "No one here yet"}
        description={
          isFiltered ? "Try another name or email, or show everyone." : "Invite people from the People page."
        }
      />
    );
  return (
    <div className="flex flex-col gap-3">
      <DataTable columns={columns} rows={page.people} />
      <div className="flex flex-col gap-3 text-xs text-muted-foreground @xl:flex-row @xl:items-center @xl:justify-between">
        <p>
          Last active is the later of their last sign-in and the last thing Usage &amp; Activity records them doing.
        </p>
        <PagedAnswerPager page={page} onPageChange={onPageChange} />
      </div>
    </div>
  );
}

function RowActions({ person, onAction }: { person: Person; onAction: (action: Action) => void }) {
  const link = LINK_FOR_STATUS[person.status];
  return (
    <span className="flex justify-end gap-2">
      <Button variant="ghost" size="sm" onClick={() => onAction({ kind: "edit", person })}>
        Edit
      </Button>
      {link && (
        <Button variant="ghost" size="sm" onClick={() => onAction({ kind: link, person })}>
          {link === "invite" ? "New invite link" : "Reset password"}
        </Button>
      )}
      {person.status === "deactivated" ? (
        <Button variant="ghost" size="sm" onClick={() => onAction({ kind: "reactivate", person })}>
          Reactivate
        </Button>
      ) : (
        <Button variant="ghost" size="sm" onClick={() => onAction({ kind: "deactivate", person })}>
          Deactivate
        </Button>
      )}
    </span>
  );
}

/** Shown when the college is at its minimum of active SuperAdmins, so the refusals don't come as a surprise. */
function SuperAdminMinimum({ page }: { page: PeoplePage }) {
  if (page.active_super_admins > page.min_super_admins) return null;
  return (
    <div className="flex max-w-3xl gap-3 rounded-xl border border-foreground p-4">
      <ShieldAlert className="mt-0.5 size-5 shrink-0" aria-hidden />
      <div className="flex flex-col gap-1">
        <p className="font-medium">
          {page.active_super_admins} active SuperAdmin
          {page.active_super_admins === 1 ? "" : "s"}, the fewest a college can have
        </p>
        <p className="text-sm text-muted-foreground">
          Every college keeps at least {page.min_super_admins}, so nobody gets locked out of Command Center. Until there
          are more, none of them can be deactivated or lose the SuperAdmin role.
        </p>
      </div>
    </div>
  );
}

function StatusCell({ person }: { person: Person }) {
  return (
    <span className="flex flex-col gap-0.5">
      <Badge variant={person.status === "active" ? "default" : "outline"}>{STATUS_LABELS[person.status]}</Badge>
      {person.status === "pending" && (
        <span className="text-xs text-muted-foreground">Hasn&rsquo;t set a password yet</span>
      )}
      {person.deactivation && (
        <span className="max-w-56 truncate text-xs text-muted-foreground" title={person.deactivation.reason}>
          {person.deactivation.reason}
        </span>
      )}
    </span>
  );
}

const SHEET_TEXT: Record<Action["kind"], { title: string; description: (person: Person) => string }> = {
  edit: {
    title: "Edit person",
    description: (person) => `${person.name}'s name, email, roles and AI features.`,
  },
  deactivate: {
    title: "Deactivate",
    description: (person) => `${person.name} loses access. Their roles are kept, for if they come back.`,
  },
  reactivate: {
    title: "Reactivate",
    description: (person) => `${person.name} gets access back, with the roles they had.`,
  },
  invite: {
    title: "New invite link",
    description: (person) =>
      `A new link for ${person.name} to set their password. Their earlier invite link stops working.`,
  },
  reset: {
    title: "Reset password",
    description: (person) =>
      `A link for ${person.name} to choose a new password. Their current password keeps working until they do.`,
  },
};

/**
 * The panel for one action. Edits and access changes close it once the server takes them; a new link stays open
 * so it can be copied. Refusals show in the panel.
 */
function ActionSheet({ action, onClose, onChanged }: { action: Action; onClose: () => void; onChanged: () => void }) {
  const text = SHEET_TEXT[action.kind];
  const done = () => {
    onClose();
    onChanged();
  };
  return (
    <Sheet open onOpenChange={(isOpen) => !isOpen && onClose()}>
      <SheetContent side="right" className="@container w-full overflow-y-auto data-[side=right]:sm:max-w-md">
        <SheetHeader>
          <SheetTitle>{text.title}</SheetTitle>
          <SheetDescription>{text.description(action.person)}</SheetDescription>
        </SheetHeader>
        {action.kind === "edit" && <EditForm person={action.person} onCancel={onClose} onDone={done} />}
        {(action.kind === "deactivate" || action.kind === "reactivate") && (
          <ReasonForm change={action.kind} person={action.person} onCancel={onClose} onDone={done} />
        )}
        {(action.kind === "invite" || action.kind === "reset") && (
          <LinkForm kind={action.kind} person={action.person} onClose={onClose} />
        )}
      </SheetContent>
    </Sheet>
  );
}

function EditForm({ person, onCancel, onDone }: { person: Person; onCancel: () => void; onDone: () => void }) {
  // Their own AI choices, where they differ from their roles' defaults.
  const [draft, setDraft] = useState<PersonDraft>(() => ({
    name: person.name,
    email: person.email,
    picked: person.roles,
    aiChoices: aiFeatureChoicesOf(person),
  }));
  const { busy, error, submit } = useSubmit(async () => {
    const updated = await updatePerson(person.id, {
      name: draft.name,
      email: draft.email,
      roles: orderedRoles(draft.picked),
    });
    // Each AI feature is its own action on the server, logged on its own. Saving again after a refusal repeats
    // nothing.
    let saved = updated;
    for (const feature of aiFeatures) {
      const on = aiFeatureFor(draft.picked, draft.aiChoices[feature]);
      if (on !== saved[feature]) saved = await setAiFeature(person.id, feature, on);
    }
    return saved;
  }, onDone);
  const canSave = isPersonDraftComplete(draft) && !busy;

  return (
    <form onSubmit={submit} className="flex flex-1 flex-col">
      <div className="flex flex-col gap-5 px-4">
        <PersonFields draft={draft} onChange={setDraft} />
      </div>
      <FormFooter error={error} onCancel={onCancel}>
        <Button type="submit" disabled={!canSave}>
          {busy ? "Saving…" : "Save"}
        </Button>
      </FormFooter>
    </form>
  );
}

function ReasonForm({
  change,
  person,
  onCancel,
  onDone,
}: {
  change: "deactivate" | "reactivate";
  person: Person;
  onCancel: () => void;
  onDone: () => void;
}) {
  const id = useId();
  const [reason, setReason] = useState("");
  const { busy, error, submit } = useSubmit(() => changePersonAccess(person.id, change, reason), onDone);
  const label = change === "deactivate" ? "Deactivate" : "Reactivate";

  return (
    <form onSubmit={submit} className="flex flex-1 flex-col">
      <div className="flex flex-col gap-5 px-4">
        <Field
          id={id}
          label="Reason"
          note={
            change === "deactivate"
              ? "Kept with them while they're deactivated, and in Usage & Activity."
              : "Kept in Usage & Activity."
          }
        >
          <Textarea
            id={id}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            maxLength={500}
            required
          />
        </Field>
      </div>
      <FormFooter error={error} onCancel={onCancel}>
        <Button
          type="submit"
          variant={change === "deactivate" ? "destructive" : "default"}
          disabled={!reason.trim() || busy}
        >
          {busy ? "Saving…" : label}
        </Button>
      </FormFooter>
    </form>
  );
}

/** Makes the link on confirm, then shows it to copy: its token is never shown again. */
function LinkForm({ kind, person, onClose }: { kind: AccessLinkKind; person: Person; onClose: () => void }) {
  const [created, setCreated] = useState<AccessLinkCreated | null>(null);
  const { busy, error, submit } = useSubmit(() => sendAccessLink(person.id, kind), setCreated);

  if (created)
    return (
      <div className="flex flex-1 flex-col">
        <div className="px-4">
          <LinkReady created={created} />
        </div>
        <SheetFooter>
          <Button type="button" onClick={onClose}>
            Done
          </Button>
        </SheetFooter>
      </div>
    );
  return (
    <form onSubmit={submit} className="flex flex-1 flex-col">
      <p className="px-4 text-sm text-muted-foreground">
        You&rsquo;ll copy the link and send it to {person.email} yourself.
      </p>
      <FormFooter error={error} onCancel={onClose}>
        <Button type="submit" disabled={busy}>
          {busy ? "Making the link…" : "Make the link"}
        </Button>
      </FormFooter>
    </form>
  );
}
