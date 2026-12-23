import { describe, expect, test } from "vitest";
import corrections from "../../../tests/fixtures/corrections.json";
import rois from "../../../tests/fixtures/roi.json";
import { CorrectionError, replay, type Correction, type Marker } from "./corrections";
import { contains, defaultRoi, roiProblem, toCircle, type Ellipse } from "./roi";
import { fit, toCanonical, toScreen, zoomAt } from "./viewport";

describe("shared ROI fixtures", () => {
  test.each(rois.contains)("$name", ({ roi, points }) => {
    for (const { inside, ...point } of points) {
      expect(contains(roi as Ellipse, point), JSON.stringify(point)).toBe(inside);
    }
  });
  test.each(rois.validity)("$name", ({ roi, width, height, problem }) => {
    expect(roiProblem(roi as Ellipse, { width, height })).toBe(problem);
  });
});

describe("shared correction fixtures", () => {
  test.each(corrections.valid)("$name", (item) => {
    const state = replay(
      item.starting as Marker[],
      item.corrections as Correction[],
      item.roi as Ellipse,
    );
    expect(state.counts).toEqual(item.counts);
    if ("active" in item) expect(state.active).toEqual(item.active);
  });
  test.each(corrections.invalid)("rejects: $name", (item) => {
    expect(() =>
      replay(item.starting as Marker[], item.corrections as Correction[], item.roi as Ellipse),
    ).toThrow(CorrectionError);
  });
});

test("default outline is valid and reset gives equal radii", () => {
  expect(roiProblem(defaultRoi({ width: 3455, height: 4000 }), { width: 3455, height: 4000 })).toBeNull();
  expect(toCircle({ type: "ellipse", cx: 1, cy: 2, rx: 40, ry: 10, angle_deg: 30 })).toEqual({
    type: "ellipse", cx: 1, cy: 2, rx: 20, ry: 20, angle_deg: 0,
  });
});

test("non-finite outlines are rejected", () => {
  const roi = { ...defaultRoi({ width: 10, height: 10 }), cx: NaN };
  expect(roiProblem(roi, { width: 10, height: 10 })).toBe("non_finite");
});

describe("viewport", () => {
  // data_model.md: preview scale 0.25, zoom 2, translation (40, 20).
  const view = { scale: 0.25 * 2, x: 40, y: 20 };

  test("maps canonical to screen", () => {
    expect(toScreen(view, { x: 1200, y: 800 })).toEqual({ x: 640, y: 420 });
  });
  test("maps screen to canonical", () => {
    expect(toCanonical(view, { x: 640, y: 420 })).toEqual({ x: 1200, y: 800 });
  });
  test("zoom keeps the anchored point fixed, without drift", () => {
    const image = { width: 4000, height: 3000 };
    const stage = { width: 1000, height: 800 };
    const anchor = { x: 321, y: 123 };
    let current = fit(image, stage);
    const before = toCanonical(current, anchor);
    for (let i = 0; i < 200; i++) {
      current = zoomAt(current, anchor, current.scale * (i % 2 ? 1 / 1.3 : 1.3), image, stage);
    }
    const after = toCanonical(current, anchor);
    expect(after.x).toBeCloseTo(before.x, 6);
    expect(after.y).toBeCloseTo(before.y, 6);
  });
});
