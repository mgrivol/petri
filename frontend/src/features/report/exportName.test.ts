import { expect, test } from "vitest";
import { exportName } from "./exportName";

const id = "0123456789abcdef";

test.each([
  ["plate.png", null, "draft", "plate draft 01234567.png"],
  ["Renamed", "Plaque é 1.JPG", "reviewed", "Plaque é 1 01234567.png"],
  ['a/b\\c:"d"', null, "unreviewable", "a_b_c__d_ 01234567.png"],
  [".jpg", null, "reviewed", "plate 01234567.png"],
] as const)("%s, recorded as %s, %s", (current, label, status, expected) => {
  expect(exportName({ label: current }, { id, label, status })).toBe(expected);
});
