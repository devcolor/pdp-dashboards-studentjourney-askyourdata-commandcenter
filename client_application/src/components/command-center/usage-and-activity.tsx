"use client";

import { History, MessageCircleQuestion, Share2 } from "lucide-react";
import Link from "next/link";
import { type ReactNode, useCallback, useState } from "react";

import { formatMoment, PagedAnswerPager, PageRange } from "@/components/command-center/shared";
import { DataTable, type DataTableColumn } from "@/components/data-table";
import { EmptyState } from "@/components/empty-state";
import { LabeledSelect } from "@/components/labeled-select";
import { LoadError } from "@/components/load-error";
import { SearchInput } from "@/components/search-input";
import { SegmentedControl } from "@/components/segmented-control";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { activityPeriods, describeActivity } from "@/content/activity";
import { useActivity } from "@/hooks/use-activity";
import { useApiResource } from "@/hooks/use-api-resource";
import { describeError } from "@/lib/errors";
import { answerQuestionHref, INSIGHT_BUILDER_HREF } from "@/lib/insight-builder";
import {
  type ActiveSharedPage,
  type ActivityEntry,
  type ActivityGroup,
  fetchActiveSharedPages,
  fetchQuestions,
} from "@/services/command-center";
import { revokeSharedPage } from "@/services/shared-pages";

const QUESTIONS_PAGE_SIZE = 10;
const EVERYTHING = "all";

/** Command Center › Usage & Activity: share links that still open, questions for Student Insight Builder, and the log. */
export function UsageAndActivity() {
  const activity = useActivity();
  return (
    <div className="flex flex-col gap-10">
      {/* A revoke is logged, so the log below loads again to show it. */}
      <ActiveShareLinks onRevoked={activity.refresh} />
      <QuestionsForInsightBuilder />
      <ActivityLog activity={activity} />
    </div>
  );
}

function SectionHeading({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return (
    <div className="flex max-w-3xl flex-col gap-1">
      <h2 id={id} className="text-lg font-semibold tracking-tight">
        {title}
      </h2>
      <p className="text-sm text-muted-foreground">{children}</p>
    </div>
  );
}

function ActiveShareLinks({ onRevoked }: { onRevoked: () => void }) {
  const { resource, retry, refresh } = useApiResource(fetchActiveSharedPages);
  const revoked = useCallback(() => {
    refresh();
    onRevoked();
  }, [refresh, onRevoked]);

  const columns: DataTableColumn<ActiveSharedPage>[] = [
    {
      id: "page",
      label: "Page",
      renderCell: (link) => (
        <span className="flex flex-col">
          <span className="font-medium">{link.page}</span>
          <span className="text-xs text-muted-foreground">{link.college ?? "All colleges"}</span>
        </span>
      ),
    },
    {
      id: "shared",
      label: "Shared",
      renderCell: (link) => (
        <span className="flex flex-col">
          <time dateTime={link.created_at}>{formatMoment(link.created_at)}</time>
          {link.created_by && <span className="text-xs text-muted-foreground">by {link.created_by}</span>}
        </span>
      ),
    },
    {
      id: "opened",
      label: "Opened",
      renderCell: (link) => (
        <span className="flex flex-col">
          <span>{timesWord(link.opens) ?? "Not yet"}</span>
          {link.last_opened_at && (
            <span className="text-xs text-muted-foreground">last {formatMoment(link.last_opened_at)}</span>
          )}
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
      renderCell: (link) => <RevokeLink link={link} onRevoked={revoked} />,
    },
  ];

  return (
    <section aria-labelledby="share-links-heading" className="flex flex-col gap-4">
      <SectionHeading id="share-links-heading" title="Active share links">
        Dashboard pages shared by link that still open. Revoke one to stop it working at once: it then answers as if it
        had expired.
      </SectionHeading>
      {resource.status === "loading" && (
        <Skeleton className="h-40 w-full rounded-2xl" aria-busy="true" aria-label="Loading share links" />
      )}
      {resource.status === "error" && (
        <LoadError
          title="Share links couldn't load."
          message={resource.message}
          onRetry={retry}
          className="min-h-40 rounded-2xl border p-6"
        />
      )}
      {resource.status === "success" &&
        (resource.data.links.length === 0 ? (
          <EmptyState
            icon={Share2}
            title="Nothing shared right now"
            description="Links made with Share on a dashboard page show here until they expire or are revoked."
          />
        ) : (
          <DataTable columns={columns} rows={resource.data.links} />
        ))}
    </section>
  );
}

/** Revoke, then "Revoke now?" so one click can't close a link someone is using. */
function RevokeLink({ link, onRevoked }: { link: ActiveSharedPage; onRevoked: () => void }) {
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function revoke() {
    setBusy(true);
    setError(null);
    try {
      await revokeSharedPage(link.id);
      onRevoked();
    } catch (caught) {
      setError(describeError(caught, "The link couldn't be revoked."));
      setBusy(false);
    }
  }

  return (
    <span className="flex flex-col items-end gap-1">
      {confirming ? (
        <span className="flex items-center gap-1">
          <Button variant="ghost" size="sm" onClick={() => setConfirming(false)} disabled={busy}>
            Keep it
          </Button>
          <Button variant="destructive" size="sm" onClick={revoke} disabled={busy}>
            {busy ? "Revoking…" : "Revoke now"}
          </Button>
        </span>
      ) : (
        <Button
          variant="ghost"
          size="sm"
          onClick={() => setConfirming(true)}
          aria-label={`Revoke the share link to ${link.page}`}
        >
          Revoke
        </Button>
      )}
      {error && (
        <span role="alert" className="text-xs text-destructive">
          {error}
        </span>
      )}
    </span>
  );
}

/**
 * Questions Student Insights didn't answer, for analysts to answer in Student Insight Builder: each one turned into a Top
 * Insight is answered from the data from then on, without AI.
 */
function QuestionsForInsightBuilder() {
  const [page, setPage] = useState(1);
  const load = useCallback(() => fetchQuestions({ page, pageSize: QUESTIONS_PAGE_SIZE }), [page]);
  const { resource, retry } = useApiResource(load);

  return (
    <section aria-labelledby="questions-heading" className="flex flex-col gap-4 rounded-2xl border p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <SectionHeading id="questions-heading" title="Questions for Student Insight Builder">
          No Student Insight yet: people asked these and nothing in Student Insights matched, so they went to AI, or got
          no answer while AI was off. Each one turned into a Student Insight is answered from the data from then on.
        </SectionHeading>
        <Button variant="outline" size="sm" nativeButton={false} render={<Link href={INSIGHT_BUILDER_HREF} />}>
          <MessageCircleQuestion aria-hidden />
          Open Student Insight Builder
        </Button>
      </div>
      {resource.status === "loading" && (
        <Skeleton className="h-32 w-full rounded-xl" aria-busy="true" aria-label="Loading questions" />
      )}
      {resource.status === "error" && (
        <LoadError
          title="Questions couldn't load."
          message={resource.message}
          onRetry={retry}
          className="min-h-32 rounded-xl border p-6"
        />
      )}
      {resource.status === "success" &&
        (resource.data.questions.length === 0 ? (
          <EmptyState
            icon={MessageCircleQuestion}
            bordered={false}
            className="min-h-40"
            title="No questions waiting"
            description="Questions Student Insights can't answer show here, whether AI answered them or was off."
          />
        ) : (
          <div className="flex flex-col gap-3">
            <ul className="flex flex-col divide-y overflow-hidden rounded-xl border">
              {resource.data.questions.map((item) => (
                <li
                  key={item.question}
                  className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 px-4 py-2.5 text-sm"
                >
                  <span className="font-medium">{item.question}</span>
                  <span className="flex items-baseline gap-3">
                    <span className="text-xs whitespace-nowrap text-muted-foreground tabular-nums">
                      {timesWord(item.times)}
                      {item.ai_off_times > 0 && ` (${item.ai_off_times} while AI was off)`} · last{" "}
                      {formatMoment(item.last_asked_at)}
                    </span>
                    <Link
                      href={answerQuestionHref(item.question)}
                      aria-label={`Answer “${item.question}” in Student Insight Builder`}
                      className="text-xs font-medium whitespace-nowrap underline underline-offset-4"
                    >
                      Answer it
                    </Link>
                  </span>
                </li>
              ))}
            </ul>
            <div className="flex flex-col gap-3 @xl:flex-row @xl:items-center @xl:justify-between">
              <PageRange page={resource.data} noun={["question", "questions"]} />
              <PagedAnswerPager page={resource.data} onPageChange={setPage} />
            </div>
          </div>
        ))}
    </section>
  );
}

const activityColumns: DataTableColumn<ActivityEntry>[] = [
  {
    id: "when",
    label: "When",
    renderCell: (entry) => <time dateTime={entry.occurred_at}>{formatMoment(entry.occurred_at)}</time>,
  },
  { id: "who", label: "Who", renderCell: (entry) => <span className="font-medium">{entry.actor_label}</span> },
  { id: "what", label: "What", mayWrap: true, renderCell: (entry) => describeActivity(entry.action, entry.details) },
  { id: "college", label: "College", renderCell: (entry) => entry.organization ?? "" },
];

function ActivityLog({ activity }: { activity: ReturnType<typeof useActivity> }) {
  const { resource } = activity;
  const page = resource.status === "success" ? resource.data : null;
  const isFiltered = activity.reference !== null || activity.group !== null || activity.period !== "all";

  return (
    <section aria-labelledby="activity-heading" className="flex flex-col gap-4">
      <SectionHeading id="activity-heading" title="Activity">
        Who did what, and when, newest first. Until sign-in, everyone shows as Anonymous.
      </SectionHeading>
      <div className="flex flex-col gap-3 @xl:flex-row @xl:items-end @xl:justify-between">
        <div className="flex flex-col gap-3 @xl:flex-row @xl:items-end">
          {page && (
            <div className="@xl:w-56">
              <LabeledSelect
                label="About"
                items={[
                  { value: EVERYTHING, label: "Everything" },
                  ...page.groups.map((group) => ({ value: group.key, label: group.label })),
                ]}
                value={activity.group ?? EVERYTHING}
                onValueChange={(next) => activity.setGroup(next === EVERYTHING ? null : (next as ActivityGroup))}
              />
            </div>
          )}
          <SegmentedControl
            label="When"
            options={activityPeriods}
            value={activity.period}
            onChange={activity.setPeriod}
          />
          <label className="flex flex-col gap-1 text-xs text-muted-foreground @xl:w-80">
            Reference
            <SearchInput
              value={activity.referenceText}
              onChange={activity.setReferenceText}
              placeholder="Paste an error message's Reference"
              label="Find activity by Reference"
            />
          </label>
        </div>
        {page && <PageRange page={page} noun={["entry", "entries"]} />}
      </div>
      {activity.referenceText.trim() && (
        <p className="text-sm text-muted-foreground" aria-live="polite">
          {activity.reference
            ? "Showing only the activity about this Reference, whatever About and When say."
            : "That has no Reference in it. Paste the Reference from the error message, or the whole message."}
        </p>
      )}

      {resource.status === "loading" && (
        <Skeleton className="h-72 w-full rounded-2xl" aria-busy="true" aria-label="Loading activity" />
      )}
      {resource.status === "error" && (
        <LoadError
          title="Activity couldn't load."
          message={resource.message}
          onRetry={activity.retry}
          className="min-h-72 rounded-2xl border p-6"
        />
      )}
      {page &&
        (page.entries.length === 0 ? (
          <EmptyState
            icon={History}
            title={
              activity.reference
                ? "No activity has that Reference"
                : isFiltered
                  ? "Nothing matches"
                  : "Nothing logged yet"
            }
            description={
              activity.reference
                ? "Check that the full Reference was copied."
                : isFiltered
                  ? "Try another kind of activity, or a longer time."
                  : "Invite someone, change a setting or share a page, then come back."
            }
          />
        ) : (
          <div className="flex flex-col gap-3">
            <DataTable columns={activityColumns} rows={page.entries} />
            <PagedAnswerPager page={page} onPageChange={activity.setPage} className="self-end" />
          </div>
        ))}
    </section>
  );
}

/** "once", "3 times", or null for none. */
function timesWord(times: number): string | null {
  if (times === 0) return null;
  return times === 1 ? "once" : `${times.toLocaleString()} times`;
}
