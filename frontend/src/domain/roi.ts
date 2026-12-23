// Ellipse geometry in canonical image coordinates. Mirrors
// backend/src/petri/domain/geometry.py; both run tests/fixtures/roi.json.

export interface Point {
  x: number;
  y: number;
}

export interface Ellipse {
  type: "ellipse";
  cx: number;
  cy: number;
  rx: number;
  ry: number;
  /** Clockwise, because y points down. */
  angle_deg: number;
}

export interface ImageSize {
  width: number;
  height: number;
}

export type RoiProblem = "non_finite" | "degenerate" | "outside_image";

// Rounding allowance only, not a visual tolerance.
const INCLUSION_EPSILON = 1e-9;
const EXTENT_EPSILON = 1e-6;
const MIN_RADIUS = 1;

const radians = (degrees: number) => (degrees * Math.PI) / 180;

export function contains(roi: Ellipse, { x, y }: Point): boolean {
  const angle = radians(roi.angle_deg);
  const dx = x - roi.cx;
  const dy = y - roi.cy;
  const u = dx * Math.cos(angle) + dy * Math.sin(angle);
  const v = -dx * Math.sin(angle) + dy * Math.cos(angle);
  return (u / roi.rx) ** 2 + (v / roi.ry) ** 2 <= 1 + INCLUSION_EPSILON;
}

/** Half width and half height of the axis-aligned bounding box. */
export function halfExtents(roi: Ellipse): { halfWidth: number; halfHeight: number } {
  const cos = Math.cos(radians(roi.angle_deg));
  const sin = Math.sin(radians(roi.angle_deg));
  return {
    halfWidth: Math.hypot(roi.rx * cos, roi.ry * sin),
    halfHeight: Math.hypot(roi.rx * sin, roi.ry * cos),
  };
}

/** Why an outline cannot be confirmed, or null when it is valid. */
export function roiProblem(roi: Ellipse, image: ImageSize): RoiProblem | null {
  if (![roi.cx, roi.cy, roi.rx, roi.ry, roi.angle_deg].every(Number.isFinite)) return "non_finite";
  if (roi.rx < MIN_RADIUS || roi.ry < MIN_RADIUS) return "degenerate";
  const { halfWidth, halfHeight } = halfExtents(roi);
  if (
    roi.cx - halfWidth < -EXTENT_EPSILON ||
    roi.cy - halfHeight < -EXTENT_EPSILON ||
    roi.cx + halfWidth > image.width + EXTENT_EPSILON ||
    roi.cy + halfHeight > image.height + EXTENT_EPSILON
  ) {
    return "outside_image";
  }
  return null;
}

export function defaultRoi({ width, height }: ImageSize): Ellipse {
  const radius = Math.min(width, height) * 0.42;
  return { type: "ellipse", cx: width / 2, cy: height / 2, rx: radius, ry: radius, angle_deg: 0 };
}

/** Equal radii with the same area, so the outline does not jump in size. */
export function toCircle(roi: Ellipse): Ellipse {
  const radius = Math.sqrt(roi.rx * roi.ry);
  return { ...roi, rx: radius, ry: radius, angle_deg: 0 };
}

export const sameRoi = (a: Ellipse, b: Ellipse) =>
  a.cx === b.cx && a.cy === b.cy && a.rx === b.rx && a.ry === b.ry && a.angle_deg === b.angle_deg;
