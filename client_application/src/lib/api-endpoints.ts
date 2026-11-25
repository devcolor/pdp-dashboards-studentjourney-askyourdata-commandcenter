/** Turns the server's OpenAPI document into the endpoints the API explorer lists, and fills in their requests. */

import type { EndpointParam, ExplorerRequest } from "@/content/sandbox-requests";
import { type SectionId, sections } from "@/content/sections";
import { env } from "@/lib/env";
import { matchesWords, searchWords } from "@/lib/search";
import { aiStatusPath } from "@/services/ai-status";
import { askmeInsightsPath, askmePath } from "@/services/ask";
import { askmeAnalystSimilarPath, askmeAnalystStreamPath } from "@/services/askme-analyst";
import { askmeWithAiStatusPath } from "@/services/askme-with-ai";
import { mePath, signInPath, signOutPath } from "@/services/auth";
import { chartOptionsPath, chartQueryPath } from "@/services/charts";
import {
  accessLinkPath,
  commandCenterAccessPath,
  commandCenterActivityPath,
  commandCenterAiSettingsPath,
  commandCenterAiFeaturePath,
  commandCenterCancelLinkPath,
  commandCenterDeactivatePath,
  commandCenterInvitePath,
  commandCenterLinksPath,
  commandCenterPeoplePath,
  commandCenterPersonPath,
  commandCenterQuestionsPath,
  commandCenterReactivatePath,
  commandCenterResetPath,
  commandCenterSharedPagesPath,
} from "@/services/command-center";
import { dashboardPath, filterOptionsPath } from "@/services/dashboards";
import { insightsPath } from "@/services/insight-library";
import { healthPath } from "@/services/health";
import { sharedPageRevokePath, sharedPagesPath } from "@/services/shared-pages";
import { sqlQueryPath, sqlSchemaPath, sqlTableRowsPath } from "@/services/sql-workspace";
import { uploadOptionsPath, uploadsPath } from "@/services/uploads";
import { whatIfInsightDraftPath, whatIfMeasurePath, whatIfOptionsPath, whatIfUnderstandPath } from "@/services/what-if";

type SchemaObject = {
  $ref?: string;
  type?: string;
  default?: unknown;
  required?: string[];
  properties?: Record<string, SchemaObject>;
};

type OpenApiOperation = {
  summary?: string;
  description?: string;
  parameters?: { name: string; in: string; required?: boolean; schema?: SchemaObject }[];
  requestBody?: { content?: { "application/json"?: { schema?: SchemaObject } } };
};

export type OpenApiDocument = {
  paths: Record<string, Record<string, OpenApiOperation>>;
  components?: { schemas?: Record<string, SchemaObject> };
};

export type ApiEndpoint = ExplorerRequest & { group: string };

type EndpointGroup = { name: string; endpoints: ApiEndpoint[] };

/** A request a page makes, as "METHOD /path", and the name to list it under when the API's own won't do. */
type PageRequest = { key: string; label?: string };

type PageGroup = { name: string; requests: PageRequest[] };

const HTTP_METHODS = new Set(["get", "post", "put", "patch", "delete"]);

function requestKey(method: string, path: string): string {
  return `${method} ${path}`;
}

/** Askme Analyst's requests: in Askme with AI and in Analyst Workspace. */
const askmeAnalystRequests: PageRequest[] = [
  { key: requestKey("GET", askmeWithAiStatusPath) },
  { key: requestKey("POST", askmeAnalystSimilarPath) },
  { key: requestKey("POST", askmeAnalystStreamPath) },
  // Its "Save as draft".
  { key: requestKey("POST", insightsPath) },
];

/** Requests a page makes besides its tabs' dashboards. */
const extraPageRequests: Partial<Record<SectionId, PageRequest[]>> = {
  askme: [{ key: requestKey("GET", askmeInsightsPath) }, { key: requestKey("POST", askmePath) }],
  "askme-with-ai": [
    ...askmeAnalystRequests,
    { key: requestKey("GET", whatIfOptionsPath) },
    { key: requestKey("POST", whatIfMeasurePath) },
    // "Keep as a Student Insight": the draft, then its "Save as draft".
    { key: requestKey("POST", whatIfInsightDraftPath) },
    { key: requestKey("GET", chartOptionsPath) },
    { key: requestKey("POST", whatIfUnderstandPath) },
  ],
  "analyst-workspace": [
    ...askmeAnalystRequests,
    { key: requestKey("GET", chartOptionsPath) },
    { key: requestKey("POST", chartQueryPath) },
    { key: requestKey("GET", sqlSchemaPath) },
    { key: requestKey("POST", sqlQueryPath) },
    { key: requestKey("GET", sqlTableRowsPath) },
    { key: requestKey("GET", uploadOptionsPath) },
    { key: requestKey("GET", uploadsPath) },
    { key: requestKey("POST", uploadsPath) },
  ],
  "command-center": [
    { key: requestKey("GET", commandCenterPeoplePath) },
    { key: requestKey("PATCH", commandCenterPersonPath) },
    { key: requestKey("POST", commandCenterDeactivatePath) },
    { key: requestKey("POST", commandCenterReactivatePath) },
    { key: requestKey("POST", commandCenterInvitePath) },
    { key: requestKey("POST", commandCenterResetPath) },
    { key: requestKey("POST", commandCenterPeoplePath) },
    { key: requestKey("GET", commandCenterLinksPath) },
    { key: requestKey("POST", commandCenterCancelLinkPath) },
    { key: requestKey("GET", commandCenterAccessPath) },
    { key: requestKey("GET", commandCenterAiSettingsPath) },
    { key: requestKey("PATCH", commandCenterAiSettingsPath) },
    { key: requestKey("POST", commandCenterAiFeaturePath) },
    { key: requestKey("GET", commandCenterActivityPath) },
    { key: requestKey("GET", commandCenterSharedPagesPath) },
    { key: requestKey("POST", sharedPageRevokePath) },
    { key: requestKey("GET", commandCenterQuestionsPath) },
  ],
};

/**
 * The requests the app makes, under the page that makes them in sidebar and tab order, then those shared by
 * several pages: the dashboards' filter menus and the sidebar's connection status. Requests no page makes, such
 * as the starter kit's documents, aren't listed.
 */
const pageGroups: PageGroup[] = [
  ...sections.map((section) => ({
    name: section.label,
    requests: [
      ...section.tabs.flatMap((tab) =>
        tab.dashboard ? [{ key: requestKey("GET", dashboardPath(tab.dashboard)), label: `${tab.label} tab` }] : [],
      ),
      ...(extraPageRequests[section.id] ?? []),
    ],
  })),
  // The sidebar's "AI off" tag reads /ai-status on every page.
  {
    name: "Shared",
    requests: [
      { key: requestKey("GET", filterOptionsPath) },
      { key: requestKey("GET", healthPath) },
      { key: requestKey("GET", aiStatusPath) },
    ],
  },
  // Every dashboard page's Share button, and the page a shared link opens.
  {
    name: "Share by link",
    requests: [{ key: requestKey("POST", sharedPagesPath) }, { key: requestKey("GET", `${sharedPagesPath}/{token}`) }],
  },
  // The page an invite or reset link opens.
  {
    name: "Invite and reset links",
    requests: [{ key: requestKey("GET", accessLinkPath) }, { key: requestKey("POST", accessLinkPath) }],
  },
  // The sign-in page, and the top bar's name and Sign out.
  {
    name: "Sign-in",
    requests: [
      { key: requestKey("POST", signInPath) },
      { key: requestKey("POST", signOutPath) },
      { key: requestKey("GET", mePath) },
    ],
  },
];

function resolveSchema(schema: SchemaObject | undefined, document: OpenApiDocument): SchemaObject | undefined {
  if (!schema?.$ref) return schema;
  return document.components?.schemas?.[schema.$ref.split("/").pop() ?? ""];
}

/** A starting body: the required fields and any with a default, ready to edit. */
function exampleBody(schema: SchemaObject | undefined): unknown {
  if (!schema?.properties) return {};
  const fields = Object.entries(schema.properties).flatMap(([name, property]): [string, unknown][] => {
    if (property.default !== undefined) return [[name, property.default]];
    if (!schema.required?.includes(name)) return [];
    if (property.type === "integer" || property.type === "number") return [[name, 1]];
    if (property.type === "boolean") return [[name, true]];
    return [[name, "example"]];
  });
  return Object.fromEntries(fields);
}

function toParams(operation: OpenApiOperation): EndpointParam[] {
  return (operation.parameters ?? [])
    .filter((param) => param.in === "path" || param.in === "query")
    .map((param) => ({
      name: param.name,
      location: param.in as EndpointParam["location"],
      required: Boolean(param.required),
      defaultValue: param.schema?.default === undefined ? "" : String(param.schema.default),
    }));
}

/** Every endpoint under the API base URL, with paths relative to it. */
function readEndpoints(document: OpenApiDocument): ExplorerRequest[] {
  // The base is a path ("/api/v1") unless NEXT_PUBLIC_API_BASE_URL is a full URL; the stand-in origin is never used.
  const apiBasePath = new URL(env.apiBaseUrl, "http://localhost").pathname;
  return Object.entries(document.paths).flatMap(([fullPath, operations]) =>
    Object.entries(operations)
      .filter(([method]) => HTTP_METHODS.has(method) && fullPath.startsWith(apiBasePath))
      .map(([method, operation]) => {
        const label = operation.summary ?? fullPath;
        const bodySchema = operation.requestBody?.content?.["application/json"]?.schema;
        return {
          id: `${method} ${fullPath}`,
          label,
          method: method.toUpperCase(),
          path: fullPath.slice(apiBasePath.length),
          body: bodySchema ? exampleBody(resolveSchema(bodySchema, document)) : undefined,
          note: operation.description?.split("\n")[0] ?? label,
          params: toParams(operation),
        };
      }),
  );
}

/** The requests the app makes, grouped by the page that makes them. */
export function toApiEndpoints(document: OpenApiDocument): ApiEndpoint[] {
  const byKey = new Map(readEndpoints(document).map((request) => [requestKey(request.method, request.path), request]));
  return pageGroups.flatMap((group) =>
    group.requests.flatMap(({ key, label }) => {
      const request = byKey.get(key);
      return request ? [{ ...request, label: label ?? request.label, group: group.name }] : [];
    }),
  );
}

/** The endpoints matching a search, grouped by page in sidebar order. */
export function groupEndpoints(endpoints: ApiEndpoint[], search: string): EndpointGroup[] {
  const words = searchWords(search);
  const matches = (text: string) => matchesWords(text, words);
  const byGroup = new Map<string, ApiEndpoint[]>();
  for (const endpoint of endpoints) {
    if (!matches(`${endpoint.method} ${endpoint.path} ${endpoint.label} ${endpoint.group}`)) continue;
    byGroup.set(endpoint.group, [...(byGroup.get(endpoint.group) ?? []), endpoint]);
  }
  return pageGroups.flatMap(({ name }): EndpointGroup[] => {
    const groupEndpoints = byGroup.get(name);
    return groupEndpoints ? [{ name, endpoints: groupEndpoints }] : [];
  });
}

/** A read with nothing to fill in is safe to send straight away. Anything else waits for Send. */
export function sendsOnSelect(request: ExplorerRequest): boolean {
  return request.method === "GET" && !request.params?.some((param) => param.required);
}
