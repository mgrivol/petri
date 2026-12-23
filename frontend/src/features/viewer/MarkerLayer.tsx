import type Konva from "konva";
import { Layer, Shape } from "react-konva";
import type { Marker } from "../../domain/corrections";
import type { Point } from "../../domain/roi";

const HALO = "rgba(0, 0, 0, 0.75)";
const MANUAL = "#ff6ee0";
const SUGGESTED = "#4fe3ff";
const SELECTED = "#ffffff";

const SPRITE_MARGIN = 3;
const sprites = new Map<string, HTMLCanvasElement>();

/** One marker drawn at screen resolution, then stamped wherever it is needed. */
function markerSprite(shape: "plus" | "circle", size: number): HTMLCanvasElement {
  const ratio = window.devicePixelRatio;
  const key = `${shape}:${size}:${ratio}`;
  const existing = sprites.get(key);
  if (existing) return existing;

  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = Math.ceil((size + 2 * SPRITE_MARGIN) * ratio);
  const context = canvas.getContext("2d")!;
  const center = canvas.width / 2;
  const r = (size / 2) * ratio;
  const path = new Path2D();
  if (shape === "circle") {
    path.arc(center, center, r, 0, 2 * Math.PI);
  } else {
    path.moveTo(center - r, center);
    path.lineTo(center + r, center);
    path.moveTo(center, center - r);
    path.lineTo(center, center + r);
  }
  // A dark halo under a light line stays legible on pale and black plates.
  for (const [width, color] of [[5, HALO], [2, shape === "circle" ? SUGGESTED : MANUAL]] as const) {
    context.lineWidth = width * ratio;
    context.strokeStyle = color;
    context.stroke(path);
  }
  sprites.set(key, canvas);
  return canvas;
}

interface Props {
  markers: Marker[];
  startingIds: Set<string>;
  selected: string | null;
  /** Marker being dragged and where it is now. */
  dragged: { id: string; at: Point } | null;
  /** Size in screen pixels, whatever the zoom. */
  size: number;
  opacity: number;
  scale: number;
  visible: boolean;
}

/**
 * All markers in one shape. Hit testing uses canonical coordinates in the viewer,
 * so thousands of markers need neither Konva nodes nor a hit canvas.
 */
export function MarkerLayer(props: Props) {
  const { markers, startingIds, selected, dragged, size, scale } = props;
  const pixel = 1 / scale;

  const draw = (context: Konva.Context) => {
    const canvas = context._context;
    const place = (marker: Marker): Point => (dragged?.id === marker.id ? dragged.at : marker);
    const r = (size / 2) * pixel;

    const plus = markerSprite("plus", size);
    const circle = markerSprite("circle", size);
    const width = (size + 2 * SPRITE_MARGIN) * pixel;
    for (const marker of markers) {
      const { x, y } = place(marker);
      const sprite = startingIds.has(marker.id) ? circle : plus;
      canvas.drawImage(sprite, x - width / 2, y - width / 2, width, width);
    }

    const active = markers.find((marker) => marker.id === selected);
    if (active) {
      const { x, y } = place(active);
      const half = r + 5 * pixel;
      for (const [width, color] of [[4, HALO], [2, SELECTED]] as const) {
        canvas.lineWidth = width * pixel;
        canvas.strokeStyle = color;
        canvas.strokeRect(x - half, y - half, 2 * half, 2 * half);
      }
    }
  };

  return (
    <Layer listening={false} visible={props.visible} opacity={props.opacity}>
      <Shape sceneFunc={draw} perfectDrawEnabled={false} />
    </Layer>
  );
}
