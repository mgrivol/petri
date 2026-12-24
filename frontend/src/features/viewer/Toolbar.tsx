import { Button, Group, Popover, SegmentedControl, Slider, Stack, Text } from "@mantine/core";
import { useShallow } from "zustand/react/shallow";
import { useMessages } from "../../state/languageStore";
import { isEditable, useReview } from "../../state/reviewStore";
import { overlaysHidden, useView, type Tool } from "../../state/viewStore";

export const VIEWER_ID = "viewer";

const TOOLS: Tool[] = ["pan", "add", "move", "remove"];

export function Toolbar() {
  const t = useMessages();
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
      aria-label={t.toolbar.label}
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
        aria-label={t.toolbar.tool}
        value={tool}
        onChange={(next) => setTool(next as Tool)}
        data={TOOLS.map((value) => ({
          value,
          label: t.toolbar.tools[value],
          disabled: value !== "pan" && !canEdit,
        }))}
      />
      <Button.Group>
        <Button
          size="xs"
          variant="default"
          title={t.toolbar.undoHint}
          disabled={!canEdit || applied.length === 0}
          onClick={undo}
        >
          {t.toolbar.undo}
        </Button>
        <Button
          size="xs"
          variant="default"
          title={t.toolbar.redoHint}
          disabled={!canEdit || undone.length === 0}
          onClick={redo}
        >
          {t.toolbar.redo}
        </Button>
      </Button.Group>
      <Button.Group>
        <Button
          size="xs"
          variant="default"
          aria-label={t.toolbar.zoomOut}
          onClick={() => zoomBy(1 / 1.4)}
        >
          −
        </Button>
        <Button size="xs" variant="default" title={t.toolbar.fitHint} onClick={fit}>
          {t.toolbar.fit}
        </Button>
        <Button
          size="xs"
          variant="default"
          title={t.toolbar.actualSizeHint}
          onClick={() => zoomTo(1 / window.devicePixelRatio)}
        >
          1:1
        </Button>
        <Button
          size="xs"
          variant="default"
          aria-label={t.toolbar.zoomIn}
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
        title={t.toolbar.hideHint}
        onClick={() => useView.setState({ hidden: !hidden })}
      >
        {t.toolbar.hide}
      </Button>
      <DisplayMenu />
    </div>
  );
}

function ZoomLevel() {
  const t = useMessages();
  const scale = useView((state) => state.view.scale);
  return (
    <Text size="xs" w={48} ta="right" aria-label={t.toolbar.zoomLevel}>
      {Math.round(scale * window.devicePixelRatio * 100)}%
    </Text>
  );
}

function DisplayMenu() {
  const t = useMessages();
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
          {t.toolbar.display}
        </Button>
      </Popover.Target>
      <Popover.Dropdown w={260}>
        <Stack gap="sm">
          <Setting
            label={t.toolbar.markerSize}
            name="markerSize"
            value={markerSize}
            min={10}
            max={48}
          />
          <Setting
            label={t.toolbar.markerOpacity}
            name="markerOpacity"
            value={markerOpacity}
            min={20}
            max={100}
          />
          <div>
            <Text size="sm" fw={600}>
              {t.toolbar.displayOnly}
            </Text>
            <Text size="xs" c="dimmed">
              {t.toolbar.displayOnlyHint}
            </Text>
          </div>
          <Setting
            label={t.toolbar.brightness}
            name="brightness"
            value={brightness}
            min={40}
            max={250}
          />
          <Setting
            label={t.toolbar.contrast}
            name="contrast"
            value={contrast}
            min={40}
            max={250}
          />
          <Group justify="flex-end">
            <Button size="xs" variant="default" onClick={reset}>
              {t.toolbar.resetView}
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
