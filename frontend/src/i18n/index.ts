import { en, type Messages } from "./en";
import { ptBR, ptErrors } from "./pt-BR";

export type { Messages };
export type Language = "en-US" | "pt-BR";

/** Something that went wrong. Kept untranslated, so it can be shown in either language. */
export interface Problem {
  code: string;
  /** English, from the service or the interface. */
  message: string;
}

export const LANGUAGES: ReadonlyArray<{ value: Language; short: string; name: string }> = [
  { value: "en-US", short: "EN", name: "English (US)" },
  { value: "pt-BR", short: "PT", name: "Português (Brasil)" },
];

export const CATALOGS: Record<Language, Messages> = { "en-US": en, "pt-BR": ptBR };

/** An earlier choice, else the first supported language the browser prefers, else English. */
export function pickLanguage(stored: string | null, preferred: readonly string[]): Language {
  const chosen = LANGUAGES.find((item) => item.value === stored);
  if (chosen) return chosen.value;
  for (const tag of preferred) {
    const base = tag.toLowerCase().split("-")[0];
    if (base === "pt") return "pt-BR";
    if (base === "en") return "en-US";
  }
  return "en-US";
}

/** A code without a translation still explains itself in English. */
export function describeProblem({ code, message }: Problem, language: Language): string {
  if (language === "en-US" || !Object.hasOwn(ptErrors, code)) return message;
  const text = ptErrors[code]!;
  return typeof text === "string" ? text : text(message);
}
