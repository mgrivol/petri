import { create } from "zustand";
import type { ImageSize, Point } from "../domain/roi";
import { fit, zoomAt, type Viewport } from "../domain/viewport";

export type Tool = "pan" | "add" | "move" | "remove";
/** Names a message in the catalogs. */
export type Notice = "outside" | "outside_returned";

const DISPLAY = { brightness: 100, contrast: 100 };

/** How the photograph is shown. Never saved with a review or exported. */
interface ViewState {
  view: Viewport;
  stage: ImageSize;
  image: ImageSize | null;
  /** Follow window resizes until the researcher zooms or pans. */
  fitted: boolean;
  tool: Tool;
  hidden: boolean;
  /** H is held down. */
  peeking: boolean;
  /** Space is held down. */
  spacePan: boolean;
  selectedMarker: string | null;
  markerSize: number;
  markerOpacity: number;
  brightness: number;
  contrast: number;
  notice: Notice | null;

  setStage(stage: ImageSize): void;
  showImage(image: ImageSize | null): void;
  fit(): void;
  reset(): void;
  zoomTo(scale: number, anchor?: Point): void;
  panTo(x: number, y: number): void;
  setTool(tool: Tool): void;
  notify(notice: Notice | null): void;
}

const center = (stage: ImageSize): Point => ({ x: stage.width / 2, y: stage.height / 2 });

export const useView = create<ViewState>()((set, get) => ({
  view: { scale: 1, x: 0, y: 0 },
  stage: { width: 0, height: 0 },
  image: null,
  fitted: true,
  tool: "pan",
  hidden: false,
  peeking: false,
  spacePan: false,
  selectedMarker: null,
  markerSize: 20,
  markerOpacity: 100,
  ...DISPLAY,
  notice: null,

  setStage(stage) {
    set({ stage });
    if (get().fitted) get().fit();
  },
  showImage(image) {
    set({ image, selectedMarker: null, notice: null });
    get().fit();
  },
  fit() {
    const { image, stage } = get();
    set({ fitted: true });
    if (image && stage.width > 0 && stage.height > 0) set({ view: fit(image, stage) });
  },
  reset() {
    set(DISPLAY);
    get().fit();
  },
  zoomTo(scale, anchor) {
    const { image, stage, view } = get();
    if (!image) return;
    set({ fitted: false, view: zoomAt(view, anchor ?? center(stage), scale, image, stage) });
  },
  panTo(x, y) {
    set({ fitted: false, view: { ...get().view, x, y } });
  },
  setTool: (tool) => set({ tool, selectedMarker: null, notice: null }),
  notify: (notice) => set({ notice }),
}));

export const overlaysHidden = (state: ViewState) => state.hidden || state.peeking;
