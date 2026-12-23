import type Konva from "konva";
import { useEffect, useRef } from "react";
import { Ellipse as KonvaEllipse, Layer, Transformer } from "react-konva";
import { roiProblem, type Ellipse, type ImageSize } from "../../domain/roi";

interface Props {
  roi: Ellipse;
  image: ImageSize;
  visible: boolean;
  /** Null when the outline is confirmed and only displayed. */
  onChange: ((roi: Ellipse) => void) | null;
  draggable: boolean;
}

/** A dark line under the light one. Cheaper than a blurred shadow on every frame. */
function drawWithHalo(context: Konva.Context, shape: Konva.Shape) {
  const canvas = context._context;
  const ellipse = shape as Konva.Ellipse;
  context.beginPath();
  canvas.ellipse(0, 0, ellipse.radiusX(), ellipse.radiusY(), 0, 0, 2 * Math.PI);
  canvas.save();
  // Clear the zoom so the line width is in screen pixels.
  canvas.setTransform(1, 0, 0, 1, 0, 0);
  canvas.lineWidth = 5 * window.devicePixelRatio;
  canvas.strokeStyle = "rgba(0, 0, 0, 0.6)";
  canvas.stroke();
  canvas.restore();
  context.fillStrokeShape(shape);
}

export function OutlineLayer({ roi, image, visible, onChange, draggable }: Props) {
  const shape = useRef<Konva.Ellipse>(null);
  const transformer = useRef<Konva.Transformer>(null);
  const editing = onChange !== null;
  const problem = roiProblem(roi, image);
  const drawable = problem === null || problem === "outside_image";

  useEffect(() => {
    if (editing && drawable && shape.current) transformer.current?.nodes([shape.current]);
  }, [editing, drawable]);

  if (!drawable) return null;

  const commit = () => {
    const node = shape.current!;
    // Fold the preview scale into the radii once, then clear it.
    const next: Ellipse = {
      type: "ellipse",
      cx: node.x(),
      cy: node.y(),
      rx: node.radiusX() * Math.abs(node.scaleX()),
      ry: node.radiusY() * Math.abs(node.scaleY()),
      angle_deg: node.rotation(),
    };
    node.scale({ x: 1, y: 1 });
    const result = roiProblem(next, image);
    if (result === null || result === "outside_image") {
      onChange?.(next);
    } else {
      node.setAttrs({ x: roi.cx, y: roi.cy, rotation: roi.angle_deg });
    }
  };

  const geometry = {
    x: roi.cx,
    y: roi.cy,
    radiusX: roi.rx,
    radiusY: roi.ry,
    rotation: roi.angle_deg,
    strokeScaleEnabled: false,
  };

  return (
    <Layer visible={visible} listening={editing}>
      <KonvaEllipse
        ref={shape}
        {...geometry}
        stroke={problem ? "#ff8a3d" : "#ffe45c"}
        strokeWidth={2}
        sceneFunc={drawWithHalo}
        // The transparent fill lets the whole dish be dragged, not only the line.
        fill={editing ? "transparent" : undefined}
        draggable={editing && draggable}
        listening={editing && draggable}
        onDragEnd={commit}
        onTransformEnd={commit}
      />
      {editing && (
        <Transformer
          ref={transformer}
          flipEnabled={false}
          ignoreStroke
          anchorSize={12}
          anchorCornerRadius={2}
          rotateAnchorOffset={28}
          boundBoxFunc={(previous, next) =>
            Math.abs(next.width) < 12 || Math.abs(next.height) < 12 ? previous : next
          }
        />
      )}
    </Layer>
  );
}
