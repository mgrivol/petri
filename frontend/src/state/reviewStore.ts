import { create } from "zustand";
import {
  api,
  CodedError,
  once,
  toProblem,
  unwrap,
  unwrapRevision,
  type Plate,
  type Revision,
  type RevisionSummary,
} from "../api/client";
import { replay, type Correction, type Marker, type ReviewState } from "../domain/corrections";
import { contains, defaultRoi, sameRoi, type Ellipse, type Point } from "../domain/roi";
import type { Problem } from "../i18n";
import { SaveQueue, type SaveStatus } from "./saveQueue";

const EMPTY: ReviewState = {
  active: [],
  counts: { start: 0, net_added: 0, net_removed: 0, current: 0 },
};

interface ReviewStore {
  plate: Plate | null;
  history: RevisionSummary[];
  revision: Revision | null;
  /** Outline being adjusted. Null once it is confirmed. */
  outline: Ellipse | null;
  applied: Correction[];
  undone: Correction[];
  state: ReviewState;
  save: SaveStatus;
  busy: boolean;
  /** Revision being exported. Changing it meanwhile could make the export fail. */
  exporting: string | null;
  error: Problem | null;

  open(plate: Plate | null, revisionId?: string): Promise<void>;
  setOutline(outline: Ellipse | null): void;
  confirmOutline(): Promise<void>;
  startManual(): Promise<void>;
  complete(confirmZero: boolean): Promise<void>;
  markUnreviewable(reason: string): Promise<void>;
  correct(): Promise<void>;

  addMarker(at: Point): boolean;
  moveMarker(marker: Marker, to: Point): boolean;
  removeMarker(marker: Marker): void;
  undo(): void;
  redo(): void;
  flush(): Promise<boolean>;
  /** Save pending edits and name the version an export should be based on. */
  savedVersion(): Promise<{ revision: Revision; sequence: number }>;
}

const pendingEdits = () => new CodedError("pending_edits", "Save the pending edits first.");

let queue: SaveQueue | null = null;
/** Called after a change that the plate list should reflect. */
let onReviewChanged: () => void = () => {};
export const setReviewListener = (listener: () => void) => {
  onReviewChanged = listener;
};

export const useReview = create<ReviewStore>()((set, get) => {
  let openCount = 0;

  function show(revision: Revision | null) {
    queue = null;
    if (revision?.status === "draft") {
      const { id } = revision;
      const own: SaveQueue = new SaveQueue(
        revision.corrections,
        revision.save_sequence,
        (body) =>
          unwrap(
            api.POST("/api/revisions/{revision_id}/edits", {
              params: { path: { revision_id: id } },
              body,
            }),
          ),
        (save) => {
          if (queue === own) set({ save });
        },
      );
      queue = own;
    }
    set({
      revision,
      applied: revision?.corrections ?? [],
      undone: [],
      state: revision
        ? replay(revision.starting_markers, revision.corrections, revision.roi)
        : EMPTY,
      save: { state: "saved" },
    });
  }

  function setApplied(applied: Correction[], undone: Correction[]) {
    const { revision } = get();
    if (!revision) return;
    set({ applied, undone, state: replay(revision.starting_markers, applied, revision.roi) });
    queue?.update(applied);
  }

  function edit(correction: Omit<Correction, "id">) {
    setApplied([...get().applied, { ...correction, id: crypto.randomUUID() }], []);
  }

  /** Save pending edits, change the review on the service, then show the result. */
  async function change(
    action: string,
    send: (requestId: string, sequence: number) => Promise<Revision>,
  ) {
    const { plate, revision, busy } = get();
    if (!plate || busy) return;
    set({ busy: true, error: null });
    try {
      if (!(await get().flush())) throw pendingEdits();
      const sequence = queue?.sequence ?? revision?.save_sequence ?? 0;
      const next = await once(`${action}:${plate.id}:${revision?.id}:${sequence}`, (requestId) =>
        send(requestId, sequence),
      );
      if (get().plate?.id === plate.id) {
        show(next);
        set({ outline: null, history: await loadHistory(plate.id) });
      }
      onReviewChanged();
    } catch (error) {
      set({ error: toProblem(error) });
    } finally {
      set({ busy: false });
    }
  }

  const path = () => ({ params: { path: { revision_id: get().revision!.id } } });

  return {
    plate: null,
    history: [],
    revision: null,
    outline: null,
    applied: [],
    undone: [],
    state: EMPTY,
    save: { state: "saved" },
    busy: false,
    exporting: null,
    error: null,

    async open(plate, revisionId) {
      const request = ++openCount;
      const samePlate = plate !== null && plate.id === get().plate?.id;
      if (!samePlate) {
        show(null);
        set({ plate, history: [], outline: null });
      }
      set({ error: null });
      if (!plate) return;
      set({ busy: true });
      try {
        const history = await loadHistory(plate.id);
        const id = revisionId ?? history[0]?.id;
        const revision = id
          ? await unwrapRevision(
              api.GET("/api/revisions/{revision_id}", { params: { path: { revision_id: id } } }),
            )
          : null;
        if (request !== openCount) return;
        show(revision);
        set({ history, outline: revision ? null : defaultRoi(plate) });
      } catch (error) {
        if (request === openCount) set({ error: toProblem(error) });
      } finally {
        if (request === openCount) set({ busy: false });
      }
    },

    setOutline: (outline) => set({ outline, error: null }),

    async confirmOutline() {
      const { outline, plate, revision } = get();
      if (!outline || !plate) return;
      if (revision && sameRoi(outline, revision.roi)) {
        set({ outline: null });
        return;
      }
      await change(`create:${JSON.stringify(outline)}`, (request_id) =>
        unwrapRevision(
          api.POST("/api/plates/{plate_id}/revisions", {
            params: { path: { plate_id: plate.id } },
            body: { request_id, roi: outline },
          }),
        ),
      );
    },

    startManual: () =>
      change("start-manual", (request_id, expected_sequence) =>
        unwrapRevision(
          api.POST("/api/revisions/{revision_id}/start-manual", {
            ...path(),
            body: { request_id, expected_sequence },
          }),
        ),
      ),

    complete: (confirm_zero) =>
      change(`complete:${confirm_zero}`, (request_id, expected_sequence) =>
        unwrapRevision(
          api.POST("/api/revisions/{revision_id}/complete", {
            ...path(),
            body: { request_id, expected_sequence, confirm_zero },
          }),
        ),
      ),

    markUnreviewable: (reason) =>
      change(`unreviewable:${reason}`, (request_id, expected_sequence) =>
        unwrapRevision(
          api.POST("/api/revisions/{revision_id}/unreviewable", {
            ...path(),
            body: { request_id, expected_sequence, reason },
          }),
        ),
      ),

    correct: () =>
      change("correct", (request_id) =>
        unwrapRevision(
          api.POST("/api/revisions/{revision_id}/correct", { ...path(), body: { request_id } }),
        ),
      ),

    addMarker(at) {
      const { revision } = get();
      if (!revision || !contains(revision.roi, at)) return false;
      edit({ action: "add", marker_id: crypto.randomUUID(), after: [at.x, at.y] });
      return true;
    },
    moveMarker(marker, to) {
      const { revision } = get();
      if (!revision || !contains(revision.roi, to)) return false;
      edit({
        action: "move",
        marker_id: marker.id,
        before: [marker.x, marker.y],
        after: [to.x, to.y],
      });
      return true;
    },
    removeMarker(marker) {
      edit({ action: "remove", marker_id: marker.id, before: [marker.x, marker.y] });
    },
    undo() {
      const { applied, undone } = get();
      const last = applied.at(-1);
      if (last && isEditable(get())) setApplied(applied.slice(0, -1), [...undone, last]);
    },
    redo() {
      const { applied, undone } = get();
      const next = undone.at(-1);
      if (next && isEditable(get())) setApplied([...applied, next], undone.slice(0, -1));
    },
    flush: async () => (queue ? queue.flush() : true),
    async savedVersion() {
      const { revision, flush } = get();
      if (!(await flush())) throw pendingEdits();
      if (!revision || get().revision?.id !== revision.id) {
        throw new CodedError("review_changed", "Another review was opened. Try again.");
      }
      return { revision, sequence: queue?.sequence ?? revision.save_sequence };
    },
  };
});

const loadHistory = (plateId: string) =>
  unwrap(
    api.GET("/api/plates/{plate_id}/revisions", { params: { path: { plate_id: plateId } } }),
  );

export const hasPendingEdits = () => queue?.pending ?? false;

/** An earlier revision stays readable but can no longer be edited. */
export const isLatest = (state: ReviewStore) =>
  !state.revision || state.revision.id === state.history[0]?.id;

export const isEditable = (state: ReviewStore) =>
  state.revision?.status === "draft" &&
  state.outline === null &&
  !state.busy &&
  state.save.state !== "conflict" &&
  isLatest(state);

