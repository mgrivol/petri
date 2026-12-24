import type Konva from "konva";
import { useEffect, useMemo, useRef, useState } from "react";
import { Image as KonvaImage, Layer, Stage } from "react-konva";
import type { Marker } from "../../domain/corrections";
import type { Point } from "../../domain/roi";
import { toCanonical } from "../../domain/viewport";
import { useMessages } from "../../state/languageStore";
import { isEditable, useReview } from "../../state/reviewStore";
import { overlaysHidden, useView } from "../../state/viewStore";
import { MarkerLayer } from "./MarkerLayer";
import { OutlineLayer } from "./OutlineLayer";
import { VIEWER_ID } from "./Toolbar";
import { usePlateImage } from "./usePlateImage";

/** Pointer travel, in screen pixels, that separates a click from a drag. */
const CLICK_TRAVEL = 4;
const MIN_HIT_RADIUS = 10;

type Gesture =
  | { kind: "pan"; from: Point; origin: Point }
  | { kind: "click"; from: Point }
  | { kind: "drag"; from: Point; marker: Marker; moved: boolean };

export function Viewer() {
  const container = useRef<HTMLDivElement>(null);
  const imageLayer = useRef<Konva.Layer>(null);
  const gesture = useRef<Gesture | null>(null);
  const [dragged, setDragged] = useState<{ id: string; at: Point } | null>(null);
  const [panning, setPanning] = useState(false);

  const t = useMessages();
  const viewState = useView();
  const { view, stage, tool, spacePan, setStage, setTool } = viewState;
  const review = useReview();
  const { plate, revision, outline, state } = review;
  const hidden = overlaysHidden(viewState);
  const editable = isEditable(review) && !hidden;
  const { image, failed } = usePlateImage(plate, view.scale);
  const startingIds = useMemo(
    () => new Set(revision?.starting_markers.map((marker) => marker.id)),
    [revision],
  );

  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => {
      if (entry) setStage({ width: entry.contentRect.width, height: entry.contentRect.height });
    });
    observer.observe(container.current!);
    return () => observer.disconnect();
  }, [setStage]);

  // Filter the photograph's own canvas, leaving markers and outline untouched.
  const { brightness, contrast } = viewState;
  useEffect(() => {
    const canvas = imageLayer.current?.getNativeCanvasElement();
    if (canvas) canvas.style.filter = `brightness(${brightness}%) contrast(${contrast}%)`;
  }, [brightness, contrast, plate]);

  // Losing the ability to edit mid-gesture must not commit anything.
  const cancelGesture = () => {
    gesture.current = null;
    setDragged(null);
    setPanning(false);
  };
  useEffect(() => {
    if (!editable && gesture.current && gesture.current.kind !== "pan") cancelGesture();
  }, [editable]);

  // Editing tools only make sense while there is a count to edit.
  const counting = revision?.status === "draft" && outline === null;
  useEffect(() => {
    if (!counting) setTool("pan");
  }, [counting, setTool]);

  const screenPoint = (event: { clientX: number; clientY: number }): Point => {
    const box = container.current!.getBoundingClientRect();
    return { x: event.clientX - box.left, y: event.clientY - box.top };
  };

  const markerAt = (screen: Point): Marker | null => {
    const at = toCanonical(view, screen);
    let best: Marker | null = null;
    let limit = Math.max(viewState.markerSize / 2, MIN_HIT_RADIUS) / view.scale;
    for (const marker of state.active) {
      const distance = Math.hypot(marker.x - at.x, marker.y - at.y);
      if (distance <= limit) {
        best = marker;
        limit = distance;
      }
    }
    return best;
  };

  const pointerDown = ({ evt, target }: Konva.KonvaEventObject<PointerEvent>) => {
    if (!plate || gesture.current) return;
    const from = screenPoint(evt);
    const onStage = target === target.getStage();
    const wantsPan = evt.button === 1 || spacePan || (tool === "pan" && onStage);
    if (wantsPan) {
      evt.preventDefault();
      gesture.current = { kind: "pan", from, origin: { x: view.x, y: view.y } };
      setPanning(true);
    } else if (evt.button === 0 && editable && tool !== "pan") {
      viewState.notify(null);
      if (tool === "move") {
        const marker = markerAt(from);
        useView.setState({ selectedMarker: marker?.id ?? null });
        if (marker) gesture.current = { kind: "drag", from, marker, moved: false };
      } else {
        gesture.current = { kind: "click", from };
      }
    }
    if (gesture.current) container.current!.setPointerCapture(evt.pointerId);
  };

  const pointerMove = (event: React.PointerEvent) => {
    const active = gesture.current;
    if (!active) return;
    const now = screenPoint(event);
    const dx = now.x - active.from.x;
    const dy = now.y - active.from.y;
    if (active.kind === "pan") {
      viewState.panTo(active.origin.x + dx, active.origin.y + dy);
    } else if (active.kind === "drag") {
      active.moved ||= Math.hypot(dx, dy) > CLICK_TRAVEL;
      if (active.moved) setDragged({ id: active.marker.id, at: offset(active.marker, dx, dy) });
    }
  };

  const offset = (marker: Marker, dx: number, dy: number): Point => ({
    x: marker.x + dx / view.scale,
    y: marker.y + dy / view.scale,
  });

  const pointerUp = (event: React.PointerEvent) => {
    const active = gesture.current;
    cancelGesture();
    if (!active || active.kind === "pan" || !editable) return;
    const now = screenPoint(event);
    const dx = now.x - active.from.x;
    const dy = now.y - active.from.y;

    if (active.kind === "drag") {
      if (active.moved && !review.moveMarker(active.marker, offset(active.marker, dx, dy))) {
        viewState.notify("outside_returned");
      }
    } else if (Math.hypot(dx, dy) <= CLICK_TRAVEL) {
      if (tool === "add") {
        if (!review.addMarker(toCanonical(view, active.from))) viewState.notify("outside");
      } else if (tool === "remove") {
        const marker = markerAt(active.from);
        if (marker) review.removeMarker(marker);
      }
    }
  };

  // React attaches wheel listeners as passive, which cannot stop the page zooming.
  useEffect(() => {
    const element = container.current!;
    const wheel = (event: WheelEvent) => {
      event.preventDefault();
      const { view, zoomTo } = useView.getState();
      const pixels = event.deltaMode === WheelEvent.DOM_DELTA_LINE ? event.deltaY * 33 : event.deltaY;
      const step = Math.max(-200, Math.min(200, pixels));
      zoomTo(view.scale * Math.exp(-step * 0.0018), screenPoint(event));
    };
    element.addEventListener("wheel", wheel, { passive: false });
    return () => element.removeEventListener("wheel", wheel);
  }, []);

  const roi = outline ?? revision?.roi;
  const cursor = panning
    ? "grabbing"
    : spacePan || tool === "pan"
      ? "grab"
      : editable
        ? { add: "crosshair", move: "move", remove: "pointer" }[tool]
        : "default";

  return (
    <div
      ref={container}
      id={VIEWER_ID}
      className="viewer"
      style={{ cursor }}
      tabIndex={0}
      role="application"
      aria-label={plate ? t.viewer.photographOf(plate.label) : t.viewer.photograph}
      data-view={JSON.stringify(view)}
      data-image={image ? `${image.naturalWidth}x${image.naturalHeight}` : undefined}
      onPointerMove={pointerMove}
      onPointerUp={pointerUp}
      onPointerCancel={cancelGesture}
    >
      {plate && stage.width > 0 && (
        <Stage
          className="viewer-stage"
          width={stage.width}
          height={stage.height}
          x={view.x}
          y={view.y}
          scaleX={view.scale}
          scaleY={view.scale}
          onPointerDown={pointerDown}
        >
          <Layer ref={imageLayer} listening={false}>
            {/* Canonical size whatever the bitmap's resolution. */}
            <KonvaImage image={image} width={plate.width} height={plate.height} />
          </Layer>
          <MarkerLayer
            markers={state.active}
            startingIds={startingIds}
            selected={viewState.selectedMarker}
            dragged={dragged}
            size={viewState.markerSize}
            opacity={viewState.markerOpacity / 100}
            scale={view.scale}
            visible={!hidden && outline === null}
          />
          {roi && (
            <OutlineLayer
              key={`${plate.id}:${outline ? "edit" : "show"}`}
              roi={roi}
              image={plate}
              visible={!hidden}
              onChange={outline ? review.setOutline : null}
              draggable={!spacePan}
            />
          )}
        </Stage>
      )}
      <div className="viewer-notice" role="status">
        {failed
          ? t.viewer.loadFailed
          : viewState.notice && t.viewer.notices[viewState.notice]}
      </div>
    </div>
  );
}
