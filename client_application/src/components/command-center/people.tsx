"use client";

import { Link2 } from "lucide-react";
import { useState } from "react";

import {
  aiFeatureFor,
  emptyPersonDraft,
  formatMoment,
  isPersonDraftComplete,
  LinkReady,
  orderedRoles,
  PersonFields,
  useSubmit,
} from "@/components/command-center/shared";
import { DataTable, type DataTableColumn } from "@/components/data-table";
import { EmptyState } from "@/components/empty-state";
import { LoadError } from "@/components/load-error";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useApiResource } from "@/hooks/use-api-resource";
import { describeError } from "@/lib/errors";
import {
  type AccessLink,
  type AccessLinkCreated,
  cancelAccessLink,
  fetchOpenLinks,
  invitePerson,
} from "@/services/command-center";

/** Command Center › People: invite someone, and follow the invite and reset links that are still open. */
export function People() {
  const { resource, retry } = useApiResource(fetchOpenLinks);
  const [created, setCreated] = useState<AccessLinkCreated | null>(null);

  return (
    <div className="flex flex-col gap-10">
      <section aria-labelledby="invite-heading" className="flex max-w-2xl flex-col gap-4">
        <h2 id="invite-heading" className="text-lg font-semibold tracking-tight">
          New User Invitation
        </h2>
        <InviteForm
          onInvited={(next) => {
            setCreated(next);
            retry();
          }}
        />
        {created && <LinkReady created={created} />}
      </section>

      <section aria-labelledby="open-links-heading" className="flex flex-col gap-4">
        <div className="flex flex-col gap-1">
          <h2 id="open-links-heading" className="text-lg font-semibold tracking-tight">
            Open links
          </h2>
          <p className="text-sm text-muted-foreground">
            Invite and reset links nobody has used yet. Each works once and stops working when it expires.
          </p>
        </div>
        {resource.status === "loading" && (
          <Skeleton className="h-48 w-full rounded-2xl" aria-busy="true" aria-label="Loading open links" />
        )}
        {resource.status === "error" && (
          <LoadError
            title="Open links couldn't load."
            message={resource.message}
            onRetry={retry}
            className="min-h-48 rounded-2xl border p-6"
          />
        )}
        {resource.status === "success" && <OpenLinks links={resource.data} onCancelled={retry} />}
      </section>
    </div>
  );
}

function InviteForm({ onInvited }: { onInvited: (created: AccessLinkCreated) => void }) {
  const [draft, setDraft] = useState(emptyPersonDraft);

  const { busy, error, submit } = useSubmit(
    () =>
      invitePerson({
        name: draft.name,
        email: draft.email,
        roles: orderedRoles(draft.picked),
        askme_with_ai: aiFeatureFor(draft.picked, draft.aiChoices.askme_with_ai),
      }),
    (next) => {
      setDraft(emptyPersonDraft);
      onInvited(next);
    },
  );
  const canInvite = isPersonDraftComplete(draft) && !busy;

  return (
    <form onSubmit={submit} className="flex flex-col gap-5 rounded-2xl border bg-card p-5">
      <PersonFields draft={draft} onChange={setDraft} sideBySide />
      <div className="flex flex-col gap-2 @xl:flex-row @xl:items-center @xl:justify-between">
        {error ? (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        ) : (
          <span />
        )}
        <Button type="submit" disabled={!canInvite}>
          {busy ? "Inviting…" : "Invite and make a link"}
        </Button>
      </div>
    </form>
  );
}

function OpenLinks({ links, onCancelled }: { links: AccessLink[]; onCancelled: () => void }) {
  const columns: DataTableColumn<AccessLink>[] = [
    {
      id: "person",
      label: "For",
      renderCell: (link) => (
        <span className="flex flex-col">
          <span className="font-medium">{link.person_name}</span>
          <span className="text-xs text-muted-foreground">{link.person_email}</span>
        </span>
      ),
    },
    {
      id: "kind",
      label: "Link",
      renderCell: (link) => <Badge variant="outline">{link.kind === "invite" ? "Invite" : "Password reset"}</Badge>,
    },
    {
      id: "made",
      label: "Made",
      renderCell: (link) => (
        <span className="flex flex-col">
          <time dateTime={link.created_at}>{formatMoment(link.created_at)}</time>
          <span className="text-xs text-muted-foreground">by {link.created_by_label}</span>
        </span>
      ),
    },
    {
      id: "expires",
      label: "Stops working",
      renderCell: (link) => <time dateTime={link.expires_at}>{formatMoment(link.expires_at)}</time>,
    },
    {
      id: "actions",
      label: <span className="sr-only">Actions</span>,
      renderCell: (link) => <CancelLink link={link} onCancelled={onCancelled} />,
    },
  ];

  if (links.length === 0)
    return (
      <EmptyState
        icon={Link2}
        title="No open links"
        description="Invite someone above, or send a reset link from People Directory."
      />
    );
  return <DataTable columns={columns} rows={links} />;
}

function CancelLink({ link, onCancelled }: { link: AccessLink; onCancelled: () => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  async function cancel() {
    setBusy(true);
    setError(null);
    try {
      await cancelAccessLink(link.id);
      onCancelled();
    } catch (caught) {
      setError(describeError(caught, "The link couldn't be cancelled."));
      setBusy(false);
    }
  }
  return (
    <span className="flex flex-col items-end gap-1">
      <Button variant="ghost" size="sm" onClick={cancel} disabled={busy}>
        {busy ? "Cancelling…" : "Cancel link"}
      </Button>
      {error && (
        <span role="alert" className="text-xs text-destructive">
          {error}
        </span>
      )}
    </span>
  );
}
