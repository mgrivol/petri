import { ApiError, type SaveEdits, type SaveReceipt } from "../api/client";
import type { Correction } from "../domain/corrections";

export type SaveStatus =
  | { state: "saved" | "saving" }
  /** `failed` can be retried. `conflict` means the service refused the change. */
  | { state: "failed" | "conflict"; message: string };

interface InFlight {
  body: SaveEdits;
  result: Correction[];
}

/**
 * Autosave for one revision.
 *
 * Compares the operations the service has with those the researcher sees and sends
 * the difference: how many to keep, then what to append. One request is open at a
 * time, and an unanswered one is repeated unchanged before anything newer is sent.
 */
export class SaveQueue {
  private desired: Correction[];
  private inFlight: InFlight | null = null;
  private running: Promise<void> | null = null;
  private status: SaveStatus = { state: "saved" };

  constructor(
    private committed: Correction[],
    private currentSequence: number,
    private readonly send: (body: SaveEdits) => Promise<SaveReceipt>,
    private readonly onStatus: (status: SaveStatus, sequence: number) => void,
  ) {
    this.desired = committed;
  }

  get sequence() {
    return this.currentSequence;
  }

  get pending() {
    return this.inFlight !== null || !sameOperations(this.committed, this.desired);
  }

  update(desired: Correction[]) {
    this.desired = desired;
    void this.flush();
  }

  /** Save everything pending. Resolves to whether all of it was committed. */
  async flush(): Promise<boolean> {
    if (this.status.state === "conflict") return false;
    this.running ??= this.run().finally(() => {
      this.running = null;
    });
    await this.running;
    return !this.pending;
  }

  private async run() {
    while (this.pending) {
      this.inFlight ??= this.nextRequest();
      this.report({ state: "saving" });
      try {
        const receipt = await this.send(this.inFlight.body);
        this.currentSequence = receipt.save_sequence;
        this.committed = this.inFlight.result;
        this.inFlight = null;
      } catch (error) {
        const refused = error instanceof ApiError && error.refused;
        const message = error instanceof Error ? error.message : String(error);
        this.report({ state: refused ? "conflict" : "failed", message });
        return;
      }
    }
    this.report({ state: "saved" });
  }

  private nextRequest(): InFlight {
    const { committed, desired } = this;
    let keep = 0;
    while (keep < committed.length && committed[keep]?.id === desired[keep]?.id) keep++;
    return {
      result: desired,
      body: {
        request_id: crypto.randomUUID(),
        expected_sequence: this.currentSequence,
        keep,
        append: desired.slice(keep),
      },
    };
  }

  private report(status: SaveStatus) {
    this.status = status;
    this.onStatus(status, this.currentSequence);
  }
}

// Operations are immutable once created, so equal IDs mean equal content.
const sameOperations = (a: Correction[], b: Correction[]) =>
  a.length === b.length && a.every((op, index) => op.id === b[index]?.id);
