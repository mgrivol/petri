import { expect, test } from "vitest";
import { ApiError, type SaveEdits, type SaveReceipt } from "../api/client";
import type { Correction } from "../domain/corrections";
import { SaveQueue, type SaveStatus } from "./saveQueue";

const op = (id: string): Correction => ({ id, action: "add", marker_id: `m-${id}`, after: [1, 1] });
const [a, b, c] = [op("a"), op("b"), op("c")];

function setup(committed: Correction[] = []) {
  const requests: SaveEdits[] = [];
  const answers: Array<(outcome: "ok" | Error) => void> = [];
  const states: SaveStatus["state"][] = [];
  const queue = new SaveQueue(
    committed,
    2,
    (body) =>
      new Promise<SaveReceipt>((resolve, reject) => {
        requests.push(structuredClone(body));
        answers.push((outcome) =>
          outcome === "ok"
            ? resolve({ revision_id: "r", save_sequence: body.expected_sequence + 1 })
            : reject(outcome),
        );
      }),
    (status) => states.push(status.state),
  );
  const answer = async (outcome: "ok" | Error = "ok") => {
    answers.shift()!(outcome);
    await new Promise((resolve) => setTimeout(resolve));
  };
  return { queue, requests, states, answer };
}

test("an older acknowledgement does not mark a newer edit as saved", async () => {
  const { queue, requests, states, answer } = setup();
  queue.update([a]);
  queue.update([a, b]);
  expect(requests).toHaveLength(1);
  await answer();
  expect(states.at(-1)).toBe("saving");
  expect(requests[1]).toMatchObject({ expected_sequence: 3, keep: 1, append: [b] });
  await answer();
  expect(states.at(-1)).toBe("saved");
  expect(queue.sequence).toBe(4);
});

test("undo and branching are sent as a shorter prefix", async () => {
  const { queue, requests, answer } = setup([a, b]);
  queue.update([a]);
  expect(requests[0]).toMatchObject({ keep: 1, append: [] });
  await answer();
  queue.update([a, c]);
  expect(requests[1]).toMatchObject({ keep: 1, append: [c] });
});

test("a lost answer is retried unchanged before newer edits", async () => {
  const { queue, requests, states, answer } = setup();
  queue.update([a]);
  await answer(new ApiError(0, "unreachable", "offline"));
  expect(states.at(-1)).toBe("failed");
  expect(queue.pending).toBe(true);

  queue.update([a, b]);
  expect(requests[1]).toEqual(requests[0]);
  await answer();
  expect(requests[2]).toMatchObject({ expected_sequence: 3, keep: 1, append: [b] });
  await answer();
  expect(queue.pending).toBe(false);
});

test("a refused save stops the queue and keeps the edits", async () => {
  const { queue, requests, states, answer } = setup();
  queue.update([a]);
  await answer(new ApiError(409, "stale_sequence", "changed elsewhere"));
  expect(states.at(-1)).toBe("conflict");
  queue.update([a, b]);
  expect(await queue.flush()).toBe(false);
  expect(requests).toHaveLength(1);
  expect(queue.pending).toBe(true);
});
