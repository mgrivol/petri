import { expect, test } from "vitest";
import { exportName } from "./exportName";

const id = "0123456789abcdef";

test.each([
  ["plate.png", null, "draft", "plate draft 01234567.png"],
  ["Renamed", "Plaque é 1.JPG", "reviewed", "Plaque é 1 01234567.png"],
  ['a/b\\c:"d"', null, "unreviewable", "a_b_c__d_ 01234567.png"],
  [".jpg", null, "reviewed", "plate 01234567.png"],
  // Windows reserves device names, whatever follows the first dot.
  ["CON.1", null, "reviewed", "CON_1 01234567.png"],
  ["Lpt1 .a.b", null, "reviewed", "Lpt1_a.b 01234567.png"],
  ["Contact.1", null, "reviewed", "Contact.1 01234567.png"],
  // A character outside the basic plane is kept whole or left out.
  [`${"a".repeat(99)}🧫b`, null, "reviewed", `${"a".repeat(99)}🧫 01234567.png`],
] as const)("%s, recorded as %s, %s", (current, label, status, expected) => {
  expect(exportName({ label: current }, { id, label, status })).toBe(expected);
});
