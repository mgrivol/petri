import createClient from "openapi-fetch";
import type { Problem } from "../i18n";
import type { components, paths } from "./schema.gen";

type Schemas = components["schemas"];
export type Project = Schemas["Project"];
export type Plate = Schemas["Plate"];
export type Revision = Schemas["Revision"];
export type RevisionSummary = Schemas["RevisionSummary"];
export type SaveEdits = Schemas["SaveEdits"];
export type SaveReceipt = Schemas["SaveReceipt"];
export type Status = RevisionSummary["status"];

export const api = createClient<paths>();

/** A failure the interface can explain. `message` is English; `code` finds its translation. */
export class CodedError extends Error {
  constructor(
    readonly code: string,
    message: string,
  ) {
    super(message);
  }
}

export class ApiError extends CodedError {
  constructor(
    /** HTTP status, or 0 when no answer arrived and the outcome is unknown. */
    readonly status: number,
    code: string,
    message: string,
  ) {
    super(code, message);
  }

  /** The service understood and refused the request, so repeating it cannot help. */
  get refused() {
    return this.status >= 400 && this.status < 500;
  }
}

const UNREACHABLE = "petri is not responding. Check that it is still running.";

/** Return the response data or throw an ApiError with a readable message. */
export async function unwrap<T>(
  request: Promise<{ data?: T; error?: unknown; response: Response }>,
): Promise<T> {
  let result;
  try {
    result = await request;
  } catch {
    throw new ApiError(0, "unreachable", UNREACHABLE);
  }
  if (result.response.ok) return result.data as T;
  throw toApiError(result.response.status, result.error);
}

/** openapi-fetch widens the `[x, y]` tuples in a response to arrays; restore them. */
export const unwrapRevision = (request: Parameters<typeof unwrap<unknown>>[0]) =>
  unwrap(request) as Promise<Revision>;

function toApiError(status: number, body: unknown): ApiError {
  if (body && typeof body === "object" && "code" in body && "message" in body) {
    return new ApiError(status, String(body.code), String(body.message));
  }
  return new ApiError(status, "service_error", UNREACHABLE);
}

export function importPlate(projectId: string, file: File): Promise<Plate> {
  const form = new FormData();
  form.append("file", file);
  return unwrap(
    fetch(`/api/projects/${projectId}/plates`, { method: "POST", body: form }).then(
      async (response) => {
        const body: unknown = await response.json().catch(() => null);
        return response.ok ? { data: body as Plate, response } : { error: body, response };
      },
    ),
  );
}

export const imageUrl = (plateId: string, variant: "preview" | "full") =>
  `/api/plates/${plateId}/image/${variant}`;

/** The annotated photograph of one saved version. Fails rather than return another version. */
export const annotatedImage = (revisionId: string, sequence: number): Promise<Blob> =>
  unwrap(
    api.GET("/api/revisions/{revision_id}/annotated.png", {
      params: { path: { revision_id: revisionId }, query: { sequence } },
      parseAs: "blob",
    }),
  );

const openRequests = new Map<string, string>();

/**
 * Send a change under a request ID that stays the same until the service answers,
 * so repeating an action whose answer was lost cannot apply it twice.
 */
export async function once<T>(action: string, send: (requestId: string) => Promise<T>): Promise<T> {
  const requestId = openRequests.get(action) ?? crypto.randomUUID();
  openRequests.set(action, requestId);
  try {
    const result = await send(requestId);
    openRequests.delete(action);
    return result;
  } catch (error) {
    if (error instanceof ApiError && error.refused) openRequests.delete(action);
    throw error;
  }
}

export const toProblem = (error: unknown): Problem => ({
  code: error instanceof CodedError ? error.code : "unexpected",
  message: error instanceof Error ? error.message : String(error),
});
