import { Stack, Text, Title, UnstyledButton, Group } from "@mantine/core";
import { useLanguage, useMessages } from "../../state/languageStore";
import { useProject } from "../../state/projectStore";
import { useReview } from "../../state/reviewStore";
import { StatusBadge } from "../plates/PlateList";
import { SourceBadge } from "./SourceBadge";

export function History() {
  const { history, revision } = useReview();
  const t = useMessages();
  const language = useLanguage((state) => state.language);
  const openRevision = useProject((state) => state.openRevision);
  // Outlines that were replaced before counting hold no work worth returning to.
  const items = history.filter((item, index) => index === 0 || item.status !== "unstarted");
  if (items.length < 2) return null;

  return (
    <Stack gap={4}>
      <Title order={2} size="h4">
        {t.inspector.history}
      </Title>
      {items.map((item) => (
        <UnstyledButton
          key={item.id}
          className="plate-item"
          aria-current={item.id === revision?.id}
          onClick={() => void openRevision(item.id)}
        >
          <Group gap={6}>
            <StatusBadge status={item.status} />
            {item.counts.final_count !== null && <b>{item.counts.final_count}</b>}
            <SourceBadge source={item.source} />
          </Group>
          <Text size="xs" c="dimmed">
            {new Date(item.reviewed_at ?? item.updated_at).toLocaleString(language)}
          </Text>
        </UnstyledButton>
      ))}
    </Stack>
  );
}
