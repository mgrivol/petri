import { Group, Table, Text, Title } from "@mantine/core";
import type { Revision } from "../../api/client";
import { useReview } from "../../state/reviewStore";
import { StatusBadge } from "../plates/PlateList";
import { SourceBadge } from "./SourceBadge";

export function CountPanel({ revision }: { revision: Revision }) {
  const counts = useReview((state) => state.state.counts);
  const reviewed = revision.status === "reviewed";

  if (revision.status === "unreviewable") {
    return (
      <div>
        <Title order={2} size="h4">
          Unreviewable
        </Title>
        <Text size="sm">This photograph has no count.</Text>
        {revision.unreviewable_reason && (
          <Text size="sm" mt="xs">
            Reason: {revision.unreviewable_reason}
          </Text>
        )}
      </div>
    );
  }

  return (
    <div>
      <Group justify="space-between">
        <Title order={2} size="h4">
          {reviewed ? "Final count" : "Current count"}
        </Title>
        <StatusBadge status={revision.status} />
      </Group>
      <Group align="center" gap="sm">
        <span className="total" data-testid="total">
          {counts.current}
        </span>
        <SourceBadge source={revision.source} />
      </Group>
      <Table withRowBorders={false} verticalSpacing={2} aria-label="Count breakdown">
        <Table.Tbody>
          <Row label="Start" value={counts.start} />
          <Row label="Added" value={counts.net_added} />
          <Row label="Removed" value={counts.net_removed} />
          <Row
            label="Final"
            value={reviewed ? counts.current : "Not completed"}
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
