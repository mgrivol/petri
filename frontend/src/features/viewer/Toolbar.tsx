import { Button, Group, Popover, SegmentedControl, Slider, Stack, Text } from "@mantine/core";
import { useShallow } from "zustand/react/shallow";
import { isEditable, useReview } from "../../state/reviewStore";
import { overlaysHidden, useView, type Tool } from "../../state/viewStore";

export const VIEWER_ID = "viewer";

const TOOLS: Array<{ value: Tool; label: string }> = [
  { value: "pan", label: "Pan" },
  { value: "add", label: "Add" },
  { value: "move", label: "Move" },
  { value: "remove", label: "Remove" },
];

export function Toolbar() {
  // Not the viewport: it changes on every frame of a pan or zoom.
  const tool = useView((state) => state.tool);
  const hidden = useView((state) => state.hidden);
  const covered = useView(overlaysHidden);
  const { setTool, fit, zoomTo } = useView.getState();
  const zoomBy = (factor: number) => zoomTo(useView.getState().view.scale * factor);
  const editable = useReview(isEditable);
  const { applied, undone, undo, redo, plate } = useReview();
  const canEdit = editable && !covered;
  if (!plate) return null;

  return (
    <div
      className="toolbar"
      role="toolbar"
      aria-label="Viewer tools"
      onClick={(event) => {
        // After a mouse click, hand the keyboard to the viewer so Space pans
        // instead of pressing the button again. Keyboard users keep their place.
        const control = (event.target as Element).closest("button, label");
        if (event.detail > 0 && control && !control.hasAttribute("aria-haspopup")) {
          document.getElementById(VIEWER_ID)?.focus();
        }
      }}
    >
      <SegmentedControl
        size="xs"
        aria-label="Tool"
        value={tool}
        onChange={(next) => setTool(next as Tool)}
        data={TOOLS.map((item) => ({ ...item, disabled: item.value !== "pan" && !canEdit }))}
      />
      <Button.Group>
        <Button
          size="xs"
          variant="default"
          title="Undo (Ctrl+Z)"
          disabled={!canEdit || applied.length === 0}
          onClick={undo}
        >
          Undo
        </Button>
        <Button
          size="xs"
          variant="default"
          title="Redo (Ctrl+Y)"
          disabled={!canEdit || undone.length === 0}
          onClick={redo}
        >
          Redo
        </Button>
      </Button.Group>
      <Button.Group>
        <Button
          size="xs"
          variant="default"
          aria-label="Zoom out"
          onClick={() => zoomBy(1 / 1.4)}
        >
          −
        </Button>
        <Button size="xs" variant="default" title="Fit the photograph" onClick={fit}>
          Fit
        </Button>
        <Button
          size="xs"
          variant="default"
          title="One image pixel per screen pixel"
          onClick={() => zoomTo(1 / window.devicePixelRatio)}
        >
          1:1
        </Button>
        <Button
          size="xs"
          variant="default"
          aria-label="Zoom in"
          onClick={() => zoomBy(1.4)}
        >
          +
        </Button>
      </Button.Group>
      <ZoomLevel />
      <Button
        size="xs"
        variant={hidden ? "filled" : "default"}
        aria-pressed={hidden}
        title="Hold H to hide them briefly"
        onClick={() => useView.setState({ hidden: !hidden })}
      >
        Hide overlays
      </Button>
      <DisplayMenu />
    </div>
  );
}

function ZoomLevel() {
  const scale = useView((state) => state.view.scale);
  return (
    <Text size="xs" w={48} ta="right" aria-label="Zoom level">
      {Math.round(scale * window.devicePixelRatio * 100)}%
    </Text>
  );
}

function DisplayMenu() {
  const { markerSize, markerOpacity, brightness, contrast, reset } = useView(
    useShallow(({ markerSize, markerOpacity, brightness, contrast, reset }) => ({
      markerSize,
      markerOpacity,
      brightness,
      contrast,
      reset,
    })),
  );
  return (
    <Popover position="bottom-end" trapFocus>
      <Popover.Target>
        <Button size="xs" variant="default">
          Display
        </Button>
      </Popover.Target>
      <Popover.Dropdown w={260}>
        <Stack gap="sm">
          <Setting label="Marker size" name="markerSize" value={markerSize} min={10} max={48} />
          <Setting
            label="Marker opacity"
            name="markerOpacity"
            value={markerOpacity}
            min={20}
            max={100}
          />
          <div>
            <Text size="sm" fw={600}>
              Display only
            </Text>
            <Text size="xs" c="dimmed">
              Changes how the photograph looks here, not the image or the count.
            </Text>
          </div>
          <Setting label="Brightness" name="brightness" value={brightness} min={40} max={250} />
          <Setting label="Contrast" name="contrast" value={contrast} min={40} max={250} />
          <Group justify="flex-end">
            <Button size="xs" variant="default" onClick={reset}>
              Reset view
            </Button>
          </Group>
        </Stack>
      </Popover.Dropdown>
    </Popover>
  );
}

function Setting(props: {
  label: string;
  name: "markerSize" | "markerOpacity" | "brightness" | "contrast";
  value: number;
  min: number;
  max: number;
}) {
  return (
    <div>
      <Text size="sm">{props.label}</Text>
      <Slider
        thumbLabel={props.label}
        min={props.min}
        max={props.max}
        value={props.value}
        onChange={(value) => useView.setState({ [props.name]: value })}
      />
    </div>
  );
}
