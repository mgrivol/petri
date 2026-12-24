import { create } from "zustand";
import {
  CATALOGS,
  describeProblem,
  pickLanguage,
  type Language,
  type Messages,
  type Problem,
} from "../i18n";
import { recall, remember } from "./browserStorage";

const STORAGE_KEY = "petri.language";

interface LanguageStore {
  language: Language;
  setLanguage(language: Language): void;
}

/** Interface language, remembered in this browser. Never part of a review. */
export const useLanguage = create<LanguageStore>()((set) => ({
  language: pickLanguage(recall(STORAGE_KEY), navigator.languages),
  setLanguage(language) {
    remember(STORAGE_KEY, language);
    set({ language });
  },
}));

const announce = ({ language }: LanguageStore) => {
  document.documentElement.lang = language;
};
announce(useLanguage.getState());
useLanguage.subscribe(announce);

export const useMessages = (): Messages => CATALOGS[useLanguage((state) => state.language)];

/** Turns a stored problem into text in the current language. */
export function useDescribe(): (problem: Problem) => string {
  const language = useLanguage((state) => state.language);
  return (problem) => describeProblem(problem, language);
}
