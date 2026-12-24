import { create } from "zustand";
import {
  api,
  importPlate,
  toProblem,
  unwrap,
  type Plate,
  type Project,
} from "../api/client";
import type { Problem } from "../i18n";
import { recall, remember } from "./browserStorage";
import { setReviewListener, useReview } from "./reviewStore";
import { useView } from "./viewStore";

const LAST_PROJECT = "petri.lastProject";

export interface ImportFailure {
  filename: string;
  problem: Problem;
}

interface ProjectStore {
  projects: Project[] | null;
  project: Project | null;
  plates: Plate[];
  importing: { done: number; total: number } | null;
  failures: ImportFailure[];
  error: Problem | null;
  /** A plate or project change waiting for a decision about unsaved edits. */
  blocked: (() => Promise<void>) | null;

  start(): Promise<void>;
  createProject(name: string): Promise<void>;
  openProject(project: Project): Promise<void>;
  closeProject(): Promise<void>;
  importFiles(files: File[]): Promise<void>;
  dismissFailures(): void;
  selectPlate(plate: Plate): Promise<void>;
  openRevision(revisionId: string): Promise<void>;
  updatePlate(plateId: string, changes: { label?: string; notes?: string }): Promise<void>;
  resolveBlocked(decision: "retry" | "discard" | "stay"): Promise<void>;
}

export const useProject = create<ProjectStore>()((set, get) => {
  async function reloadPlates() {
    const { project } = get();
    if (!project) return;
    const plates = await unwrap(
      api.GET("/api/projects/{project_id}/plates", {
        params: { path: { project_id: project.id } },
      }),
    );
    if (get().project?.id === project.id) set({ plates });
  }

  async function report(work: () => Promise<void>) {
    set({ error: null });
    try {
      await work();
    } catch (error) {
      set({ error: toProblem(error) });
    }
  }

  /** Leave the current plate only when its edits are saved or explicitly discarded. */
  async function leavingPlate(next: () => Promise<void>) {
    if (await useReview.getState().flush()) await next();
    else set({ blocked: next });
  }

  async function show(plate: Plate | null) {
    useView.getState().showImage(plate);
    useView.getState().setTool("pan");
    await useReview.getState().open(plate);
  }

  setReviewListener(() => void report(reloadPlates));

  return {
    projects: null,
    project: null,
    plates: [],
    importing: null,
    failures: [],
    error: null,
    blocked: null,

    start: () =>
      report(async () => {
        const projects = await unwrap(api.GET("/api/projects"));
        set({ projects });
        const lastId = recall(LAST_PROJECT);
        const last = projects.find((item) => item.id === lastId);
        if (last && !get().project) await get().openProject(last);
      }),

    createProject: (name) =>
      report(async () => {
        await get().openProject(await unwrap(api.POST("/api/projects", { body: { name } })));
      }),

    openProject: (project) =>
      report(async () => {
        remember(LAST_PROJECT, project.id);
        set({ project, plates: [], failures: [] });
        await reloadPlates();
        await show(get().plates[0] ?? null);
      }),

    closeProject: () =>
      leavingPlate(async () => {
        remember(LAST_PROJECT, null);
        await show(null);
        set({ project: null, plates: [], projects: null });
        await get().start();
      }),

    async importFiles(files) {
      const { project, importing } = get();
      if (!project || importing || files.length === 0) return;
      const failures: ImportFailure[] = [];
      let first: Plate | null = null;
      for (const [index, file] of files.entries()) {
        set({ importing: { done: index, total: files.length } });
        try {
          const plate = await importPlate(project.id, file);
          first ??= plate;
          set((state) => ({ plates: [...state.plates, plate] }));
        } catch (error) {
          failures.push({ filename: file.name, problem: toProblem(error) });
        }
      }
      set({ importing: null, failures });
      if (first && !useReview.getState().plate) await show(first);
    },

    dismissFailures: () => set({ failures: [] }),

    async selectPlate(plate) {
      if (plate.id !== useReview.getState().plate?.id) await leavingPlate(() => show(plate));
    },

    openRevision: (revisionId) =>
      leavingPlate(async () => {
        useView.getState().setTool("pan");
        await useReview.getState().open(useReview.getState().plate, revisionId);
      }),

    updatePlate: (plateId, changes) =>
      report(async () => {
        const plate = await unwrap(
          api.PATCH("/api/plates/{plate_id}", {
            params: { path: { plate_id: plateId } },
            body: changes,
          }),
        );
        set((state) => ({
          plates: state.plates.map((item) => (item.id === plateId ? plate : item)),
        }));
        if (useReview.getState().plate?.id === plateId) useReview.setState({ plate });
      }),

    async resolveBlocked(decision) {
      const { blocked } = get();
      set({ blocked: null });
      if (!blocked || decision === "stay") return;
      if (decision === "retry") await leavingPlate(blocked);
      else await blocked();
    },
  };
});
