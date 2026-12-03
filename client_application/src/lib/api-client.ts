import { env } from "@/lib/env";
import { signInPathFor } from "@/lib/sign-in";
import { measureDuration } from "@/lib/timing";

const DEFAULT_TIMEOUT_MS = 10_000;
/** Soft upper bound for one NDJSON record to avoid unbounded memory growth. */
const DEFAULT_NDJSON_MAX_RECORD_BYTES = 2_000_000;

/**
 * Sent with every request that changes something. A form on another site can't add a header, so once the API requires
 * it, a write without it is refused: a guard against requests forged from other sites.
 */
const WRITE_HEADER = { "X-Requested-By": "pdp-kit" } as const;
const READ_METHODS = new Set(["GET", "HEAD"]);

/** Thrown for any failed request. `status` is 0 when the server could not be reached at all. */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly body?: unknown,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

type RequestOptions = Omit<RequestInit, "body"> & {
  /** Plain object sent as JSON. */
  json?: unknown;
  /** A form with files, sent as multipart. The browser sets its Content-Type, with the boundary. */
  form?: FormData;
  /** Abort after this many milliseconds. Defaults to 10 seconds. */
  timeoutMs?: number;
};

type ApiRequestOptions = RequestOptions & {
  /**
   * On a 401 (no working session), go to /sign-in and come back to this page: the default. Sign-in's own request
   * turns it off, since its 401 means a wrong password.
   */
  signInOn401?: boolean;
};
function combineAbortSignals(signals: AbortSignal[]): AbortSignal {
  const active = signals.filter(Boolean);
  if (active.length === 0) return AbortSignal.timeout(DEFAULT_TIMEOUT_MS);
  if (active.length === 1) return active[0]!;
  if (typeof AbortSignal.any === "function") return AbortSignal.any(active);
  const controller = new AbortController();
  for (const signal of active) {
    if (signal.aborted) {
      controller.abort(signal.reason);
      return controller.signal;
    }
    signal.addEventListener("abort", () => controller.abort(signal.reason), { once: true });
  }
  return controller.signal;
}

function resolveRequestSignal(options: RequestOptions): AbortSignal {
  const timeoutMs = options.timeoutMs ?? DEFAULT_TIMEOUT_MS;
  const timeoutSignal = AbortSignal.timeout(timeoutMs);
  return options.signal ? combineAbortSignals([options.signal, timeoutSignal]) : timeoutSignal;
}

/** Send one request to the API. Throws ApiError (status 0) only when nothing answers. */
async function sendRequest(path: string, options: RequestOptions): Promise<Response> {
  const { json, form, timeoutMs = DEFAULT_TIMEOUT_MS, headers, signal: _ignoredCallerSignal, ...init } = options;
  void _ignoredCallerSignal;
  const signal = resolveRequestSignal({ ...options, timeoutMs });
  const isWrite = !READ_METHODS.has((init.method ?? "GET").toUpperCase());
  try {
    return await fetch(`${env.apiBaseUrl}${path}`, {
      ...init,
      headers: {
        Accept: "application/json",
        ...(json !== undefined && { "Content-Type": "application/json" }),
        ...(isWrite && WRITE_HEADER),
        ...headers,
      },
      body: form ?? (json !== undefined ? JSON.stringify(json) : undefined),
      signal,
    });
  } catch (error) {
    if (error instanceof Error && error.name === "AbortError") throw error;
    throw new ApiError(`Could not reach the API at ${env.apiBaseUrl}`, 0, error);
  }
}

/** The response body as JSON, or null when there is none (204) or it isn't JSON. */
async function readJsonBody(response: Response): Promise<unknown> {
  if (response.status === 204) return null;
  return response.json().catch(() => null);
}

/** The API sends every error as {"error": {"message": ...}}; pull out the readable message. */
function errorMessageFromBody(body: unknown): string | undefined {
  if (typeof body !== "object" || body === null || !("error" in body)) return undefined;
  const error = (body as { error: unknown }).error;
  if (typeof error !== "object" || error === null || !("message" in error)) return undefined;
  const message = (error as { message: unknown }).message;
  return typeof message === "string" ? message : undefined;
}

/**
 * The single place the client talks to server_application.
 * `path` is relative to the API base URL for the current environment, e.g. "/health".
 * Throws ApiError for any response that isn't 2xx.
 */
export async function apiRequest<T>(path: string, apiOptions: ApiRequestOptions = {}): Promise<T> {
  const { signInOn401 = true, ...options } = apiOptions;
  const response = await sendRequest(path, options);
  const body = await readJsonBody(response);

  if (!response.ok) {
    if (response.status === 401 && signInOn401 && typeof window !== "undefined") {
      // The session ended (signed out elsewhere, expired, deactivated): a full trip, so nothing of it stays on screen.
      window.location.assign(signInPathFor(`${window.location.pathname}${window.location.search}`));
    }
    const fallbackMessage = `${options.method ?? "GET"} ${path} failed with ${response.status}`;
    throw new ApiError(errorMessageFromBody(body) ?? fallbackMessage, response.status, body);
  }
  return body as T;
}

export type CapturedResponse = {
  status: number;
  statusText: string;
  durationMs: number;
  body: unknown;
};

/**
 * Send a request and return whatever comes back, 4xx and 5xx included, instead of throwing.
 * Used by the sandbox's API explorer to show real responses. Throws ApiError only when the API
 * cannot be reached at all.
 */
export async function captureApiResponse(method: string, path: string, json?: unknown): Promise<CapturedResponse> {
  const { result: response, durationMs } = await measureDuration(() =>
    sendRequest(path, { method, json, cache: "no-store" }),
  );
  return {
    status: response.status,
    statusText: response.statusText,
    durationMs,
    body: await readJsonBody(response),
  };
}

export type NdjsonStreamOptions = ApiRequestOptions & {
  /** Maximum decoded UTF-8 bytes allowed for a single NDJSON record. */
  maxRecordBytes?: number;
  /** Called for each successfully parsed JSON record. */
  onRecord: (record: unknown) => void | Promise<void>;
  /** When true, stop reading after this record (default: complete, or error except phase "quick"). */
  isTerminalRecord?: (record: unknown) => boolean;
};

/**
 * POST/GET an NDJSON body and deliver each complete line as a parsed JSON value.
 * Handles split UTF-8 chunks, bounded record size, HTTP errors, abort, and unexpected EOF.
 * Total timeout covers headers and body reading. Does not fall back to another endpoint.
 */
export async function apiNdjsonStream(path: string, options: NdjsonStreamOptions): Promise<void> {
  const {
    onRecord,
    signInOn401 = true,
    maxRecordBytes = DEFAULT_NDJSON_MAX_RECORD_BYTES,
    isTerminalRecord = isDefaultTerminalStreamRecord,
    headers,
    ...request
  } = options;
  // One signal for connect + body so timeoutMs is a total budget, not headers-only.
  const signal = resolveRequestSignal(request);
  const response = await sendRequest(path, {
    ...request,
    signal,
    timeoutMs: request.timeoutMs,
    cache: "no-store",
    headers: {
      Accept: "application/x-ndjson, application/json",
      ...headers,
    },
  });

  if (!response.ok) {
    if (response.status === 401 && signInOn401 && typeof window !== "undefined") {
      window.location.assign(signInPathFor(`${window.location.pathname}${window.location.search}`));
    }
    const body = await readJsonBody(response);
    const fallbackMessage = `${request.method ?? "GET"} ${path} failed with ${response.status}`;
    throw new ApiError(errorMessageFromBody(body) ?? fallbackMessage, response.status, body);
  }

  if (!response.body) {
    throw new ApiError(`${request.method ?? "GET"} ${path} returned an empty stream body`, response.status);
  }

  await readNdjsonStream(response.body, { maxRecordBytes, onRecord, isTerminalRecord, signal });
}

type NdjsonReadOptions = {
  maxRecordBytes?: number;
  onRecord: (record: unknown) => void | Promise<void>;
  isTerminalRecord?: (record: unknown) => boolean;
  signal?: AbortSignal;
};

/** Decode a byte stream as newline-delimited JSON. */
async function readNdjsonStream(
  body: ReadableStream<Uint8Array>,
  {
    maxRecordBytes = DEFAULT_NDJSON_MAX_RECORD_BYTES,
    onRecord,
    isTerminalRecord = isDefaultTerminalStreamRecord,
    signal,
  }: NdjsonReadOptions,
): Promise<void> {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let pending = "";
  let sawTerminal = false;
  let cancelledReader = false;
  let completedNormally = false;

  const cancelReader = (reason?: unknown) => {
    if (cancelledReader) return;
    cancelledReader = true;
    void reader.cancel(reason).catch(() => undefined);
  };

  const release = () => {
    try {
      reader.releaseLock();
    } catch {
      /* already released */
    }
  };

  const throwIfAborted = () => {
    if (!signal?.aborted) return;
    const abortError = new Error("The stream was cancelled.");
    abortError.name = "AbortError";
    throw abortError;
  };

  const onAbort = () => cancelReader(signal?.reason);
  signal?.addEventListener("abort", onAbort, { once: true });

  try {
    while (!sawTerminal) {
      throwIfAborted();
      const { done, value } = await reader.read();
      // Abort can land while read() is pending — check again before processing bytes.
      throwIfAborted();
      if (done) break;
      pending += decoder.decode(value, { stream: true });
      const lines = pending.split("\n");
      pending = lines.pop() ?? "";
      for (const rawLine of lines) {
        const line = rawLine.replace(/\r$/, "");
        if (!line.trim()) continue;
        if (byteLengthUtf8(line) > maxRecordBytes) {
          throw new ApiError("Stream record exceeded the allowed size limit", 0);
        }
        let record: unknown;
        try {
          record = JSON.parse(line);
        } catch {
          throw new ApiError("Stream returned a malformed NDJSON record", 0, line.slice(0, 200));
        }
        await onRecord(record);
        throwIfAborted();
        if (isTerminalRecord(record)) {
          sawTerminal = true;
          // Stop consuming the body once the contract is complete.
          cancelReader("terminal stream event");
          break;
        }
      }
      if (!sawTerminal && byteLengthUtf8(pending) > maxRecordBytes) {
        throw new ApiError("Stream record exceeded the allowed size limit", 0);
      }
    }
    // Only inspect trailing buffer when we have not already completed via a terminal event.
    if (!sawTerminal) {
      pending += decoder.decode();
      const trailing = pending.replace(/\r$/, "");
      if (trailing.trim()) {
        if (byteLengthUtf8(trailing) > maxRecordBytes) {
          throw new ApiError("Stream record exceeded the allowed size limit", 0);
        }
        let record: unknown;
        try {
          record = JSON.parse(trailing);
        } catch {
          throw new ApiError("Stream ended with a partial NDJSON record", 0, trailing.slice(0, 200));
        }
        await onRecord(record);
        if (isTerminalRecord(record)) {
          sawTerminal = true;
          cancelReader("terminal stream event");
        }
      }
    }
    if (!sawTerminal) {
      throw new ApiError("Stream ended before a terminal event", 0);
    }
    completedNormally = true;
  } catch (error) {
    // Cancel on parse/size/onRecord/abort/EOF so costly upstream work is not left hanging.
    cancelReader(error);
    throw error;
  } finally {
    signal?.removeEventListener("abort", onAbort);
    if (!completedNormally) cancelReader("stream cleanup");
    release();
  }
}

function byteLengthUtf8(value: string): number {
  return new TextEncoder().encode(value).length;
}

/** complete is always terminal; error is terminal unless phase is the nonterminal "quick". */
function isDefaultTerminalStreamRecord(record: unknown): boolean {
  if (typeof record !== "object" || record === null || !("type" in record)) return false;
  const type = (record as { type: unknown }).type;
  if (type === "complete") return true;
  if (type !== "error") return false;
  const phase = "phase" in record ? (record as { phase: unknown }).phase : undefined;
  return phase !== "quick";
}
