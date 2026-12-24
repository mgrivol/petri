import { Alert, Button, Group, NumberInput, SimpleGrid, Stack, Text, Title } from "@mantine/core";
import type { Plate } from "../../api/client";
import { roiProblem, sameRoi, toCircle, type Ellipse } from "../../domain/roi";
import { useMessages } from "../../state/languageStore";
import { useReview } from "../../state/reviewStore";

const FIELDS = ["cx", "cy", "rx", "ry", "angle_deg"] as const;

export function OutlinePanel({ plate, outline }: { plate: Plate; outline: Ellipse }) {
  const { revision, busy, setOutline, confirmOutline } = useReview();
  const t = useMessages();
  const problem = roiProblem(outline, plate);
  const unchanged = revision !== null && sameRoi(outline, revision.roi);

  return (
    <Stack gap="sm">
      <Title order={2} size="h4">
        {t.outline.title}
      </Title>
      <Text size="sm">
        {t.outline.help}
      </Text>
      <SimpleGrid cols={2} spacing="xs">
        {FIELDS.map((key) => (
          <NumberInput
            key={key}
            size="xs"
            label={t.outline.fields[key]}
            decimalScale={1}
            decimalSeparator={t.common.decimalSeparator}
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
        {t.outline.reset}
      </Button>
      {problem && (
        <Alert color="orange" role="alert">
          {t.outline.problems[problem]}
        </Alert>
      )}
      <Group grow>
        {revision && (
          <Button variant="default" onClick={() => setOutline(null)}>
            {t.common.cancel}
          </Button>
        )}
        <Button
          loading={busy}
          disabled={problem !== null || unchanged}
          onClick={() => void confirmOutline()}
        >
          {t.outline.confirm}
        </Button>
      </Group>
    </Stack>
  );
}
