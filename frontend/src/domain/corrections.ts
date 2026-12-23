// Replay of ordered corrections over an immutable starting marker set. Mirrors
// backend/src/petri/domain/corrections.py; both run tests/fixtures/corrections.json.
import { contains, type Ellipse, type Point } from "./roi";

export interface Marker extends Point {
  id: string;
}

export type Position = [number, number];

export interface Correction {
  id: string;
  action: "add" | "move" | "remove";
  marker_id: string;
  before?: Position | null;
  after?: Position | null;
}

export interface Counts {
  start: number;
  net_added: number;
  net_removed: number;
  current: number;
}

export interface ReviewState {
  active: Marker[];
  counts: Counts;
}

export class CorrectionError extends Error {}

export function replay(starting: Marker[], corrections: Correction[], roi: Ellipse): ReviewState {
  const startIds = new Set(starting.map((marker) => marker.id));
  const active = new Map(starting.map((marker) => [marker.id, marker]));
  const usedMarkerIds = new Set(startIds);
  const usedOperationIds = new Set<string>();

  for (const op of corrections) {
    if (usedOperationIds.has(op.id)) throw new CorrectionError(`Operation ${op.id} appears twice`);
    usedOperationIds.add(op.id);
    const before = op.before ?? null;
    const after = op.after ?? null;

    if (op.action === "add") {
      if (before || !after) throw new CorrectionError("An addition needs only an 'after' position");
      if (usedMarkerIds.has(op.marker_id)) {
        throw new CorrectionError(`Marker ID ${op.marker_id} was already used`);
      }
      usedMarkerIds.add(op.marker_id);
    } else {
      const current = active.get(op.marker_id);
      if (!current) throw new CorrectionError(`Marker ${op.marker_id} is not active`);
      if (!before || before[0] !== current.x || before[1] !== current.y) {
        throw new CorrectionError(`Marker ${op.marker_id} is not at its 'before' position`);
      }
      if ((after === null) !== (op.action === "remove")) {
        throw new CorrectionError(`Invalid 'after' position for ${op.action}`);
      }
    }

    if (after === null) {
      active.delete(op.marker_id);
    } else {
      const marker = { id: op.marker_id, x: after[0], y: after[1] };
      if (!contains(roi, marker)) throw new CorrectionError("Marker center is outside the outline");
      active.set(op.marker_id, marker);
    }
  }

  const added = [...active.keys()].filter((id) => !startIds.has(id)).length;
  const kept = active.size - added;
  return {
    active: [...active.values()],
    counts: {
      start: startIds.size,
      net_added: added,
      net_removed: startIds.size - kept,
      current: active.size,
    },
  };
}
