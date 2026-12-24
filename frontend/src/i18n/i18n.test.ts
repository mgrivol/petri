import { readdirSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { expect, test } from "vitest";
import { describeProblem, pickLanguage } from ".";
import { ptBR, ptErrors } from "./pt-BR";

test.each([
  ["en-US", ["pt-BR"], "en-US"],
  ["pt-BR", ["en-US"], "pt-BR"],
  ["klingon", ["pt-BR"], "pt-BR"],
  [null, ["pt-PT", "en"], "pt-BR"],
  [null, ["fr-FR", "en-GB", "pt-BR"], "en-US"],
  [null, ["de"], "en-US"],
  [null, [], "en-US"],
] as const)("stored %s, browser prefers %j: %s", (stored, preferred, expected) => {
  expect(pickLanguage(stored, preferred)).toBe(expected);
});

test("problems are translated by code and keep technical details", () => {
  const full = { code: "storage_failed", message: "The workspace could not be written: disk full" };
  expect(describeProblem(full, "en-US")).toBe(full.message);
  expect(describeProblem(full, "pt-BR")).toMatch(/^Não foi possível gravar.*disk full\)\.$/);
});

test.each(["not_translated_yet", "constructor"])("unknown code %s keeps its message", (code) => {
  expect(describeProblem({ code, message: "Something new." }, "pt-BR")).toBe("Something new.");
});

/** The codes that match a pattern in the source files of a folder, tests excluded. */
function codesIn(path: string, extension: RegExp, pattern: RegExp): string[] {
  const folder = fileURLToPath(new URL(path, import.meta.url));
  return readdirSync(folder, { recursive: true, encoding: "utf-8" })
    .filter((name) => extension.test(name) && !name.includes(".test."))
    .flatMap((name) => [...readFileSync(`${folder}/${name}`, "utf-8").matchAll(pattern)])
    .map((match) => match[1]!);
}

test("the Portuguese error texts are exactly those of the codes in use", () => {
  const service = codesIn(
    "../../../backend/src/petri",
    /\.py$/,
    /(?:Invalid|Conflict|NotFound|_problem)\(\s*(?:\d+,\s*)?"(\w+)"/g,
  );
  const frontend = codesIn("..", /\.tsx?$/, /(?:CodedError|ApiError)\(\s*(?:\w+,\s*)?"(\w+)"/g);
  // The service builds these from the same problems that the outline panel explains.
  const outline = Object.keys(ptBR.outline.problems).map((problem) => `roi_${problem}`);
  // Finding none would mean a pattern no longer matches the source.
  expect(service).toContain("stale_sequence");
  expect(frontend).toContain("pending_edits");
  const codes = new Set([...service, ...frontend, ...outline]);
  expect(Object.keys(ptErrors).sort()).toEqual([...codes].sort());
});
