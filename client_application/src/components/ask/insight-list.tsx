"use client";

import { SearchX } from "lucide-react";
import { useSearchParams } from "next/navigation";
import { useState } from "react";

import { EmptyState } from "@/components/empty-state";
import { LoadError } from "@/components/load-error";
import { SearchInput } from "@/components/search-input";
import { Skeleton } from "@/components/ui/skeleton";
import { useApiResource } from "@/hooks/use-api-resource";
import { useAsk } from "@/hooks/use-ask";
import { useOnChange } from "@/hooks/use-on-change";
import { searchFromLink } from "@/lib/ask";
import { matchesWords, searchWords } from "@/lib/search";
import { fetchInsights, type InsightSummary } from "@/services/ask";

/**
 * Askme › Top Student Insights: the published insights, grouped by category and searchable, each opening its full answer on
 * the canvas. The number is its place in the list, which follows the colleges' priority order.
 */
export function InsightList() {
  const { resource, retry } = useApiResource(fetchInsights);

  if (resource.status === "loading")
    return <Skeleton className="h-72 w-full rounded-2xl" aria-busy="true" aria-label="Loading Top Student Insights" />;
  if (resource.status === "error")
    return (
      <LoadError
        title="Top Student Insights couldn't load."
        message={resource.message}
        onRetry={retry}
        className="min-h-72"
      />
    );
  return <SearchableInsights insights={resource.data} />;
}

function SearchableInsights({ insights }: { insights: InsightSummary[] }) {
  const { submitQuestion, isAwaitingAnswer } = useAsk();
  const [search, setSearch] = useState("");
  // A link can fill the search: Askme Analyst's "Open it".
  useOnChange(searchFromLink(useSearchParams()), setSearch, "");

  const words = searchWords(search);
  const matches = insights
    .map((insight, index) => ({ ...insight, rank: index + 1 }))
    .filter((item) => matchesWords([item.question, item.title, item.category].join(" "), words));
  // Categories in the order the server lists them.
  const groups = [...new Set(insights.map((insight) => insight.category))]
    .map((category) => ({ category, items: matches.filter((item) => item.category === category) }))
    .filter((group) => group.items.length > 0);

  return (
    <section className="flex flex-col gap-4">
      <SearchInput
        value={search}
        onChange={setSearch}
        placeholder="Search questions, like “transfer” or “gateway”"
        label="Search the top insights"
        className="max-w-md"
      />
      {groups.length === 0 ? (
        <EmptyState
          icon={SearchX}
          title="No questions match"
          description="Try another word, or ask it in your own words in Askme."
        />
      ) : (
        groups.map((group) => (
          <section key={group.category} aria-label={group.category} className="flex flex-col gap-2">
            <h3 className="text-sm font-semibold">
              {group.category} <span className="font-normal text-muted-foreground">({group.items.length})</span>
            </h3>
            <ul className="flex flex-col divide-y overflow-hidden rounded-2xl border">
              {group.items.map((item) => (
                <li key={item.id}>
                  <button
                    type="button"
                    disabled={isAwaitingAnswer}
                    onClick={() => submitQuestion(item.question)}
                    className="flex w-full gap-3 px-4 py-3 text-left text-sm transition-colors hover:bg-brand/6 disabled:opacity-60"
                  >
                    <span
                      className="font-medium text-muted-foreground tabular-nums"
                      aria-label={`Priority ${item.rank}`}
                    >
                      {item.rank}
                    </span>
                    <span className="flex flex-col gap-0.5">
                      <span className="font-medium">{item.question}</span>
                      <span className="text-muted-foreground">{item.title}</span>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </section>
        ))
      )}
    </section>
  );
}
