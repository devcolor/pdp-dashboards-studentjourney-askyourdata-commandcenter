"use client";

import { ServerOff, Sparkles, UsersRound } from "lucide-react";
import { useState } from "react";

import {
  aiFeatureSource,
  formatMoment,
  PagedAnswerPager,
  PeopleSearch,
  RoleList,
  Switch,
} from "@/components/command-center/shared";
import { DataTable, type DataTableColumn } from "@/components/data-table";
import { EmptyState } from "@/components/empty-state";
import { LoadError } from "@/components/load-error";
import { Skeleton } from "@/components/ui/skeleton";
import { useAiSettings } from "@/hooks/use-ai-settings";
import { usePeople } from "@/hooks/use-people";
import { describeError } from "@/lib/errors";
import { cn } from "@/lib/utils";
import {
  type AiFeature,
  aiFeatureLabels,
  aiFeatures,
  aiFeaturesByRole,
  type AiFeatureSummary,
  type AiModel,
  type AiSettings as AiSettingsData,
  type AiSettingsChanges,
  type AiUseModels,
  type Person,
  roleLabels,
  setAiFeature,
} from "@/services/command-center";

/** What each AI switch opens, and who has it by default, under its count. */
const AI_FEATURE_NOTES: Record<AiFeature, string> = {
  askme_with_ai:
    "Opens Askme Analyst and Askme What-If. Analysts and SuperAdmins have it by default; anyone can be given it.",
};

/**
 * Command Center › AI Settings: AI on or off for the whole college, the models it allows, and who has Askme with AI,
 * given per person.
 */
export function AiSettings() {
  const ai = useAiSettings();
  if (ai.resource.status === "loading")
    return <Skeleton className="h-96 w-full rounded-2xl" aria-busy="true" aria-label="Loading AI Settings" />;
  if (ai.resource.status === "error")
    return (
      <LoadError
        title="AI Settings couldn't load."
        message={ai.resource.message}
        onRetry={ai.retry}
        className="min-h-72 rounded-2xl border p-6"
      />
    );

  const settings = ai.resource.data;
  return (
    <div className="flex flex-col gap-10">
      <div className="flex max-w-5xl flex-col gap-3">
        {!settings.server_ai_enabled && <ServerSwitchOff />}
        <CollegeSwitch settings={settings} saving={ai.saving} onChange={ai.change} />
        {ai.error && (
          <p role="alert" className="text-sm text-destructive">
            {ai.error}
          </p>
        )}
      </div>

      {/* While it's off, the choices stay as they were but can't be changed, so turning it on restores them. */}
      <div
        inert={!settings.ai_enabled}
        className={cn("flex flex-col gap-10 transition-opacity", !settings.ai_enabled && "opacity-40")}
      >
        <div className="grid max-w-3xl gap-4">
          {settings.ai_features.map((summary) => (
            <AiFeatureOverview key={summary.feature} summary={summary} settings={settings} />
          ))}
        </div>
        <AllowedModels settings={settings} saving={ai.saving} onChange={ai.change} />
        <PeopleWithAiFeatures onChanged={ai.refresh} />
      </div>
    </div>
  );
}

/** The server's own switch wins over the college's: say so, so a college that has AI on knows why it's quiet. */
function ServerSwitchOff() {
  return (
    <div className="flex gap-3 rounded-xl border p-4">
      <ServerOff className="mt-0.5 size-5 shrink-0" aria-hidden />
      <div className="flex flex-col gap-1">
        <p className="font-medium">AI is turned off on the server</p>
        <p className="text-sm text-muted-foreground">
          Nothing reaches a model while the server&rsquo;s switch (ASK_AI_ENABLED) is off, whatever is chosen here.
          These choices apply once it&rsquo;s on.
        </p>
      </div>
    </div>
  );
}

function CollegeSwitch({
  settings,
  saving,
  onChange,
}: {
  settings: AiSettingsData;
  saving: boolean;
  onChange: (changes: AiSettingsChanges) => void;
}) {
  const on = settings.ai_enabled;
  return (
    <section aria-labelledby="ai-switch-heading" className="flex flex-col gap-3 rounded-2xl border p-5 @xl:p-6">
      <div className="flex items-start justify-between gap-6">
        <div className="flex flex-col gap-1">
          <h2 id="ai-switch-heading" className="text-lg font-semibold tracking-tight">
            AI for the whole college
          </h2>
          <p className="text-sm text-muted-foreground">
            {on
              ? "On. Who has Askme with AI and the allowed models decide the rest. Turn it off to stop every AI answer at once."
              : "Off: no AI answers on any page, for anyone. The choices below are kept for when it's back on."}
          </p>
        </div>
        <Switch
          checked={on}
          disabled={saving}
          labelledBy="ai-switch-heading"
          onChange={() => onChange({ ai_enabled: !on })}
        />
      </div>
      <p className="text-xs text-muted-foreground">
        {settings.updated_at
          ? `Last changed ${formatMoment(settings.updated_at)} by ${settings.updated_by_label}.`
          : "Not changed yet: AI is on, with every model allowed."}
      </p>
    </section>
  );
}

/** How many people have one AI switch, overall and by role, and the models each of its uses tries. Deactivated people don't count. */
function AiFeatureOverview({ summary, settings }: { summary: AiFeatureSummary; settings: AiSettingsData }) {
  const headingId = `${summary.feature}-heading`;
  return (
    <section aria-labelledby={headingId} className="flex flex-col gap-5 rounded-2xl border p-5 @xl:p-6">
      <div className="flex flex-1 flex-col gap-1">
        <h2 id={headingId} className="flex items-center gap-2 text-lg font-semibold tracking-tight">
          <Sparkles aria-hidden className="size-4" />
          {aiFeatureLabels[summary.feature]}
        </h2>
        <p className="text-sm text-muted-foreground">{AI_FEATURE_NOTES[summary.feature]}</p>
        {summary.uses.map((use) => (
          <ModelOrder key={use.label} use={use} named={summary.uses.length > 1} settings={settings} />
        ))}
      </div>
      <p className="flex items-baseline gap-2">
        <span className="text-4xl font-semibold tracking-tight tabular-nums">{summary.given}</span>
        <span className="text-sm text-muted-foreground">
          of {summary.total} {summary.total === 1 ? "person" : "people"}
        </span>
      </p>
      <ul className="grid gap-3 @xl:grid-cols-2">
        {summary.by_role.map(({ role, given, total }) => (
          <li key={role} className="flex flex-col gap-2">
            {/* The role and its count in one style, so each segment reads as one line. */}
            <span className="flex items-baseline justify-between text-sm font-medium tabular-nums">
              <span>{roleLabels[role]}</span>
              <span>
                {given} of {total}
              </span>
            </span>
            <span aria-hidden className="h-2 overflow-hidden rounded-full bg-muted">
              <span
                className="block h-full rounded-full bg-foreground"
                style={{ width: `${total ? (given / total) * 100 : 0}%` }}
              />
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}

/**
 * The models a use tries, in order, named when its switch opens several; one AI Settings doesn't allow is struck
 * through, so the next one answers.
 */
function ModelOrder({ use, named, settings }: { use: AiUseModels; named: boolean; settings: AiSettingsData }) {
  const { label, models } = use;
  const labels = new Map(settings.models.map((model) => [model.id, model.label]));
  return (
    <p className="text-xs text-muted-foreground">
      {named && <span className="font-medium text-foreground">{label.replace(/^Askme /, "")}: </span>}
      {models.length > 1 ? (named ? "tries " : "Tries ") : named ? "uses " : "Uses "}
      {models.map((id, place) => {
        const allowed = settings.allowed_models.includes(id);
        return (
          <span key={id}>
            {place > 0 && (place === models.length - 1 ? ", then " : ", ")}
            <span className={cn("font-medium text-foreground", !allowed && "text-muted-foreground line-through")}>
              {labels.get(id) ?? id}
            </span>
            {!allowed && " (not allowed)"}
          </span>
        );
      })}
    </p>
  );
}

function AllowedModels({
  settings,
  saving,
  onChange,
}: {
  settings: AiSettingsData;
  saving: boolean;
  onChange: (changes: AiSettingsChanges) => void;
}) {
  const allowed = settings.allowed_models;
  const toggle = (model: AiModel) =>
    onChange({
      allowed_models: allowed.includes(model.id) ? allowed.filter((id) => id !== model.id) : [...allowed, model.id],
    });
  const columns: DataTableColumn<AiModel>[] = [
    {
      id: "allowed",
      label: "Allowed",
      renderCell: (model) => (
        <input
          type="checkbox"
          aria-label={`Allow ${model.label}`}
          checked={allowed.includes(model.id)}
          disabled={saving}
          onChange={() => toggle(model)}
          className="size-4 accent-foreground"
        />
      ),
    },
    { id: "model", label: "Model", renderCell: (model) => <span className="font-medium">{model.label}</span> },
    { id: "note", label: "Good for", mayWrap: true, renderCell: (model) => model.note },
    {
      id: "used-by",
      label: "Used by",
      mayWrap: true,
      renderCell: (model) =>
        model.used_by.length ? model.used_by.join(", ") : <span className="text-muted-foreground">Nothing yet</span>,
    },
  ];
  return (
    <section aria-labelledby="models-heading" className="flex max-w-5xl flex-col gap-3">
      <h2 id="models-heading" className="text-lg font-semibold tracking-tight">
        Allowed models
      </h2>
      <p className="text-sm text-muted-foreground">
        Every AI feature may use only the models ticked here.
        {allowed.length === 0 && " None is ticked, so AI has no model to answer with."}
      </p>
      <DataTable columns={columns} rows={settings.models} />
    </section>
  );
}

/** Everyone, found by name or email, with Askme with AI to give or take. */
function PeopleWithAiFeatures({ onChanged }: { onChanged: () => void }) {
  const people = usePeople();
  const [busy, setBusy] = useState<string | null>(null);
  const [failure, setFailure] = useState<{ key: string; message: string } | null>(null);
  const { resource } = people;
  const page = resource.status === "success" ? resource.data : null;

  async function toggle(person: Person, feature: AiFeature) {
    const key = `${person.id}:${feature}`;
    setBusy(key);
    setFailure(null);
    try {
      people.showPerson(await setAiFeature(person.id, feature, !person[feature]));
      onChanged();
    } catch (caught) {
      setFailure({ key, message: describeError(caught, "The change couldn't be saved.") });
    } finally {
      setBusy(null);
    }
  }

  const featureColumn = (feature: AiFeature): DataTableColumn<Person> => ({
    id: feature,
    label: aiFeatureLabels[feature],
    mayWrap: true,
    renderCell: (person) => {
      const key = `${person.id}:${feature}`;
      const isSuperAdmin = person.roles.includes("SuperAdmin");
      const note = isSuperAdmin
        ? "SuperAdmins always have it"
        : aiFeatureSource(aiFeaturesByRole(person.roles), person[feature]);
      return (
        <span className="flex flex-col gap-1">
          <span className="flex items-center gap-3">
            <Switch
              size="sm"
              checked={person[feature]}
              disabled={isSuperAdmin || busy === key}
              label={`${aiFeatureLabels[feature]} for ${person.name}`}
              title={isSuperAdmin ? "SuperAdmins always keep it" : undefined}
              onChange={() => toggle(person, feature)}
            />
            <span className="text-xs text-muted-foreground">{note}</span>
          </span>
          {failure?.key === key && (
            <span role="alert" className="text-xs text-destructive">
              {failure.message}
            </span>
          )}
        </span>
      );
    },
  });

  const columns: DataTableColumn<Person>[] = [
    {
      id: "name",
      label: "Name",
      renderCell: (person) => (
        <span className="flex flex-col">
          <span className="font-medium">{person.name}</span>
          <span className="text-xs text-muted-foreground">
            {person.email}
            {person.status === "deactivated" && " · Deactivated"}
          </span>
        </span>
      ),
    },
    { id: "roles", label: "Roles", mayWrap: true, renderCell: (person) => <RoleList roles={person.roles} /> },
    ...aiFeatures.map(featureColumn),
  ];

  return (
    <section aria-labelledby="ai-people-heading" className="flex flex-col gap-4">
      <div className="flex flex-col gap-1">
        <h2 id="ai-people-heading" className="text-lg font-semibold tracking-tight">
          Who has Askme with AI
        </h2>
        <p className="text-sm text-muted-foreground">
          Give it to someone whose roles don&rsquo;t come with it, or take it from someone who doesn&rsquo;t need it.
          Each change is kept in Usage &amp; Activity.
        </p>
      </div>
      <PeopleSearch search={people.search} onSearch={people.setSearch} page={page} />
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
      {page && page.people.length === 0 && (
        <EmptyState
          icon={UsersRound}
          title={people.search.trim() ? "No one matches" : "No one here yet"}
          description={
            people.search.trim() ? "Try another name or email." : "Invite people from People, then decide here."
          }
        />
      )}
      {page && page.people.length > 0 && (
        <div className="flex flex-col gap-3">
          <DataTable columns={columns} rows={page.people} />
          <PagedAnswerPager page={page} onPageChange={people.setPage} className="self-end" />
        </div>
      )}
    </section>
  );
}
