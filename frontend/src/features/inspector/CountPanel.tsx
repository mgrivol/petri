import { Group, Table, Text, Title } from "@mantine/core";
import type { Revision } from "../../api/client";
import { useMessages } from "../../state/languageStore";
import { useReview } from "../../state/reviewStore";
import { StatusBadge } from "../plates/PlateList";
import { SourceBadge } from "./SourceBadge";

export function CountPanel({ revision }: { revision: Revision }) {
  const t = useMessages();
  const counts = useReview((state) => state.state.counts);
  const reviewed = revision.status === "reviewed";

  if (revision.status === "unreviewable") {
    return (
      <div>
        <Title order={2} size="h4">
          {t.status.unreviewable}
        </Title>
        <Text size="sm">{t.count.noCount}</Text>
        {revision.unreviewable_reason && (
          <Text size="sm" mt="xs">
            {t.count.reason(revision.unreviewable_reason)}
          </Text>
        )}
      </div>
    );
  }

  return (
    <div>
      <Group justify="space-between">
        <Title order={2} size="h4">
          {reviewed ? t.common.finalCount : t.count.current}
        </Title>
        <StatusBadge status={revision.status} />
      </Group>
      <Group align="center" gap="sm">
        <span className="total" data-testid="total">
          {counts.current}
        </span>
        <SourceBadge source={revision.source} />
      </Group>
      <Table withRowBorders={false} verticalSpacing={2} aria-label={t.count.breakdown}>
        <Table.Tbody>
          <Row label={t.count.start} value={counts.start} />
          <Row label={t.count.added} value={counts.net_added} />
          <Row label={t.count.removed} value={counts.net_removed} />
          <Row
            label={t.count.final}
            value={reviewed ? counts.current : t.count.notCompleted}
          />
        </Table.Tbody>
      </Table>
    </div>
  );
}

function Row({ label, value }: { label: string; value: number | string }) {
  return (
    <Table.Tr>
      <Table.Th fw={400}>{label}</Table.Th>
      <Table.Td ta="right">{value}</Table.Td>
    </Table.Tr>
  );
}
