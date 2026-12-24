import { Badge, Button, Group } from "@mantine/core";
import { useMessages } from "../../state/languageStore";
import { useReview } from "../../state/reviewStore";

const LABELS = {
  saved: { text: "saved", color: "teal" },
  saving: { text: "saving", color: "blue" },
  failed: { text: "notSaved", color: "red" },
  conflict: { text: "notSaved", color: "red" },
} as const;

export function SaveIndicator() {
  const t = useMessages();
  const save = useReview((state) => state.save);
  const hasRevision = useReview((state) => state.revision !== null);
  const flush = useReview((state) => state.flush);
  if (!hasRevision) return null;
  const { text, color } = LABELS[save.state];

  return (
    <Group gap={6} wrap="nowrap">
      <Badge variant="light" color={color} tt="none" role="status">
        {t.save[text]}
      </Badge>
      {save.state === "failed" && (
        <Button size="compact-xs" color="red" onClick={() => void flush()}>
          {t.common.retry}
        </Button>
      )}
    </Group>
  );
}
