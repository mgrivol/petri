import { Badge, Button, Group } from "@mantine/core";
import { useReview } from "../../state/reviewStore";

const LABELS = {
  saved: { text: "Saved", color: "teal" },
  saving: { text: "Saving…", color: "blue" },
  failed: { text: "Not saved", color: "red" },
  conflict: { text: "Not saved", color: "red" },
};

export function SaveIndicator() {
  const save = useReview((state) => state.save);
  const hasRevision = useReview((state) => state.revision !== null);
  const flush = useReview((state) => state.flush);
  if (!hasRevision) return null;
  const { text, color } = LABELS[save.state];

  return (
    <Group gap={6} wrap="nowrap">
      <Badge variant="light" color={color} tt="none" role="status">
        {text}
      </Badge>
      {save.state === "failed" && (
        <Button size="compact-xs" color="red" onClick={() => void flush()}>
          Retry
        </Button>
      )}
    </Group>
  );
}
