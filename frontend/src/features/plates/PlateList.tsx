import { Alert, Badge, Button, FileButton, Group, List, Stack, Text, UnstyledButton } from "@mantine/core";
import type { Plate, Status } from "../../api/client";
import { useProject } from "../../state/projectStore";
import { useReview } from "../../state/reviewStore";

const STATUS: Record<Status, { label: string; color: string }> = {
  unstarted: { label: "Not started", color: "gray" },
  draft: { label: "In progress", color: "blue" },
  reviewed: { label: "Reviewed", color: "teal" },
  unreviewable: { label: "Unreviewable", color: "orange" },
};

export function StatusBadge({ status }: { status: Status }) {
  return (
    <Badge variant="light" color={STATUS[status].color} tt="none">
      {STATUS[status].label}
    </Badge>
  );
}

export function PlateList() {
  const { plates, importing, failures, importFiles, dismissFailures } = useProject();

  return (
    <Stack gap="xs">
      <FileButton
        multiple
        accept="image/jpeg,image/png"
        onChange={(files) => void importFiles(files)}
      >
        {(props) => (
          <Button {...props} loading={importing !== null}>
            Add photographs
          </Button>
        )}
      </FileButton>
      <Text size="xs" c="dimmed" aria-live="polite">
        {importing
          ? `Importing ${importing.done + 1} of ${importing.total}…`
          : "Or drop JPEG and PNG files anywhere in this window."}
      </Text>
      {failures.length > 0 && (
        <Alert
          color="red"
          role="alert"
          title={failures.length === 1 ? "1 file was not added" : `${failures.length} files were not added`}
          withCloseButton
          closeButtonLabel="Dismiss"
          onClose={dismissFailures}
        >
          <List size="sm" listStyleType="none">
            {failures.map((failure, index) => (
              <List.Item key={index}>
                <b>{failure.filename}</b>: {failure.reason}
              </List.Item>
            ))}
          </List>
        </Alert>
      )}
      {plates.map((plate, index) => (
        <PlateItem key={plate.id} plate={plate} number={index + 1} />
      ))}
    </Stack>
  );
}

function PlateItem({ plate, number }: { plate: Plate; number: number }) {
  const selected = useReview((state) => state.plate?.id === plate.id);
  const selectPlate = useProject((state) => state.selectPlate);
  const latest = plate.latest_revision;
  const finalCount = latest?.counts.final_count ?? null;

  return (
    <UnstyledButton
      className="plate-item"
      aria-current={selected}
      onClick={() => void selectPlate(plate)}
    >
      {/* The number tells apart plates that share a filename. */}
      <Text size="sm" fw={600} truncate title={plate.label}>
        {number}. {plate.label}
      </Text>
      {plate.label !== plate.filename && (
        <Text size="xs" c="dimmed" truncate title={plate.filename}>
          {plate.filename}
        </Text>
      )}
      <Group gap={6} mt={4}>
        <StatusBadge status={latest?.status ?? "unstarted"} />
        {finalCount !== null && (
          <Text size="sm" fw={600}>
            {finalCount}
          </Text>
        )}
        {latest?.source === "simulated" && <Badge color="grape">Simulated</Badge>}
        {!plate.image_available && <Badge color="red">Photograph missing</Badge>}
      </Group>
    </UnstyledButton>
  );
}
