import { readdirSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { expect, test } from "vitest";
import { describeProblem, pickLanguage } from ".";
import { ptErrors } from "./pt-BR";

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

test("every error code of the service has a Portuguese text", () => {
  const folder = fileURLToPath(new URL("../../../backend/src/petri", import.meta.url));
  const source = readdirSync(folder, { recursive: true, encoding: "utf-8" })
    .filter((name) => name.endsWith(".py"))
    .map((name) => readFileSync(`${folder}/${name}`, "utf-8"))
    .join("\n");
  const raised = source.matchAll(/(?:Invalid|Conflict|NotFound|_problem)\(\s*(?:\d+,\s*)?"(\w+)"/g);
  const codes = new Set([...raised].map((match) => match[1]!));
  // Finding none would mean the pattern no longer matches the source.
  expect(codes).toContain("stale_sequence");
  expect(codes).toContain("storage_failed");
  expect([...codes].filter((code) => !Object.hasOwn(ptErrors, code))).toEqual([]);
});
