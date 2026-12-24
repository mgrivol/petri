import { Alert, Badge, Button, FileButton, Group, List, Stack, Text, UnstyledButton } from "@mantine/core";
import type { Plate, Status } from "../../api/client";
import { useDescribe, useMessages } from "../../state/languageStore";
import { useProject } from "../../state/projectStore";
import { useReview } from "../../state/reviewStore";

const COLORS: Record<Status, string> = {
  unstarted: "gray",
  draft: "blue",
  reviewed: "teal",
  unreviewable: "orange",
};

export function StatusBadge({ status }: { status: Status }) {
  const t = useMessages();
  return (
    <Badge variant="light" color={COLORS[status]} tt="none">
      {t.status[status]}
    </Badge>
  );
}

export function PlateList() {
  const { plates, importing, failures, importFiles, dismissFailures } = useProject();
  const t = useMessages();
  const describe = useDescribe();

  return (
    <Stack gap="xs">
      <FileButton
        multiple
        accept="image/jpeg,image/png"
        onChange={(files) => void importFiles(files)}
      >
        {(props) => (
          <Button {...props} loading={importing !== null}>
            {t.plates.add}
          </Button>
        )}
      </FileButton>
      <Text size="xs" c="dimmed" aria-live="polite">
        {importing
          ? t.plates.importing(importing.done + 1, importing.total)
          : t.plates.drop}
      </Text>
      {failures.length > 0 && (
        <Alert
          color="red"
          role="alert"
          title={t.plates.failures(failures.length)}
          withCloseButton
          closeButtonLabel={t.common.dismiss}
          onClose={dismissFailures}
        >
          <List size="sm" listStyleType="none">
            {failures.map((failure, index) => (
              <List.Item key={index}>
                <b>{failure.filename}</b>: {describe(failure.problem)}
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
  const t = useMessages();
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
        {latest?.source === "simulated" && <Badge color="grape">{t.common.simulated}</Badge>}
        {!plate.image_available && <Badge color="red">{t.plates.missing}</Badge>}
      </Group>
    </UnstyledButton>
  );
}
