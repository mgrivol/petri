// Mapping between canonical image coordinates and CSS pixels in the viewer.
import type { ImageSize, Point } from "./roi";

/** `scale` is CSS pixels per canonical pixel; `x`, `y` is the image origin on screen. */
export interface Viewport {
  scale: number;
  x: number;
  y: number;
}

const MAX_SCALE = 16;
const FIT_MARGIN = 0.96;

export const toScreen = (view: Viewport, p: Point): Point => ({
  x: p.x * view.scale + view.x,
  y: p.y * view.scale + view.y,
});

export const toCanonical = (view: Viewport, p: Point): Point => ({
  x: (p.x - view.x) / view.scale,
  y: (p.y - view.y) / view.scale,
});

function centered(image: ImageSize, stage: ImageSize, scale: number): Viewport {
  return {
    scale,
    x: (stage.width - image.width * scale) / 2,
    y: (stage.height - image.height * scale) / 2,
  };
}

export const fit = (image: ImageSize, stage: ImageSize): Viewport =>
  centered(
    image,
    stage,
    Math.min(stage.width / image.width, stage.height / image.height) * FIT_MARGIN,
  );

/** Zoom while keeping the canonical point under `anchor` fixed on screen. */
export function zoomAt(
  view: Viewport,
  anchor: Point,
  scale: number,
  image: ImageSize,
  stage: ImageSize,
): Viewport {
  const minimum = Math.min(fit(image, stage).scale / 2, 1);
  const next = Math.min(MAX_SCALE, Math.max(minimum, scale));
  const fixed = toCanonical(view, anchor);
  return { scale: next, x: anchor.x - fixed.x * next, y: anchor.y - fixed.y * next };
}
