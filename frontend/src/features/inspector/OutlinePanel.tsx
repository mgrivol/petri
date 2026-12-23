import { Alert, Button, Group, NumberInput, SimpleGrid, Stack, Text, Title } from "@mantine/core";
import type { Plate } from "../../api/client";
import { roiProblem, sameRoi, toCircle, type Ellipse, type RoiProblem } from "../../domain/roi";
import { useReview } from "../../state/reviewStore";

const PROBLEMS: Record<RoiProblem, string> = {
  outside_image:
    "Part of the outline is outside the photograph. Move it or make it smaller to continue.",
  degenerate: "The outline is too small. Make both widths larger to continue.",
  non_finite: "Every field needs a number.",
};

const FIELDS = [
  { key: "cx", label: "Center X" },
  { key: "cy", label: "Center Y" },
  { key: "rx", label: "Radius 1" },
  { key: "ry", label: "Radius 2" },
  { key: "angle_deg", label: "Rotation (°)" },
] as const;

export function OutlinePanel({ plate, outline }: { plate: Plate; outline: Ellipse }) {
  const { revision, busy, setOutline, confirmOutline } = useReview();
  const problem = roiProblem(outline, plate);
  const unchanged = revision !== null && sameRoi(outline, revision.roi);

  return (
    <Stack gap="sm">
      <Title order={2} size="h4">
        Fit the dish
      </Title>
      <Text size="sm">
        Drag the outline over the dish and resize it with the handles. Side handles stretch it into
        an ellipse; the top handle rotates it. Colonies count when their center is inside or on the
        line.
      </Text>
      <SimpleGrid cols={2} spacing="xs">
        {FIELDS.map(({ key, label }) => (
          <NumberInput
            key={key}
            size="xs"
            label={label}
            decimalScale={1}
            value={Number.isFinite(outline[key]) ? outline[key] : ""}
            onChange={(value) => {
              const next = value === "" ? NaN : Number(value);
              // The field shows a rounded value; keep the exact one unless it was edited.
              if (next !== Math.round(outline[key] * 10) / 10) {
                setOutline({ ...outline, [key]: next });
              }
            }}
          />
        ))}
      </SimpleGrid>
      <Button
        variant="default"
        disabled={problem === "non_finite" || problem === "degenerate"}
        onClick={() => setOutline(toCircle(outline))}
      >
        Reset to circle
      </Button>
      {problem && (
        <Alert color="orange" role="alert">
          {PROBLEMS[problem]}
        </Alert>
      )}
      <Group grow>
        {revision && (
          <Button variant="default" onClick={() => setOutline(null)}>
            Cancel
          </Button>
        )}
        <Button
          loading={busy}
          disabled={problem !== null || unchanged}
          onClick={() => void confirmOutline()}
        >
          Confirm outline
        </Button>
      </Group>
    </Stack>
  );
}
