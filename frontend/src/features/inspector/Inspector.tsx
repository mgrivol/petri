import { Alert, Button, Divider, Stack, Text, Title } from "@mantine/core";
import type { Plate, Revision } from "../../api/client";
import { isLatest, useReview } from "../../state/reviewStore";
import { ExportActions } from "../report/ExportActions";
import { CountPanel } from "./CountPanel";
import { FinishActions } from "./FinishActions";
import { History } from "./History";
import { OutlinePanel } from "./OutlinePanel";
import { PlateDetails } from "./PlateDetails";

export function Inspector() {
  const { plate, revision, outline, save, error, open } = useReview();
  const latest = useReview(isLatest);
  if (!plate) return <Text c="dimmed">Add photographs, then select a plate to review it.</Text>;

  return (
    <Stack gap="md">
      {error && (
        <Alert color="red" role="alert">
          {error}
        </Alert>
      )}
      {save.state === "failed" && (
        <Alert color="red" title="Edits not saved yet" role="alert">
          {save.message} Your edits are still here.
        </Alert>
      )}
      {save.state === "conflict" && (
        <Alert color="red" title="Edits could not be saved" role="alert">
          <Text size="sm" mb="xs">
            {save.message} Reloading shows the last saved version and drops the unsaved edits.
          </Text>
          <Button size="compact-sm" color="red" onClick={() => void open(plate)}>
            Reload saved version
          </Button>
        </Alert>
      )}
      {!latest && (
        <Alert color="gray" title="Earlier review">
          <Text size="sm" mb="xs">
            You are looking at a previous review of this plate.
          </Text>
          <Button size="compact-sm" variant="default" onClick={() => void open(plate)}>
            Back to the latest
          </Button>
        </Alert>
      )}
      {outline ? (
        <OutlinePanel plate={plate} outline={outline} />
      ) : (
        revision && <ReviewPanel plate={plate} revision={revision} latest={latest} />
      )}
      <Divider />
      <PlateDetails key={plate.id} plate={plate} revision={revision} />
      <History />
    </Stack>
  );
}

function ReviewPanel(props: { plate: Plate; revision: Revision; latest: boolean }) {
  const { plate, revision, latest } = props;
  const startManual = useReview((state) => state.startManual);
  const busy = useReview((state) => state.busy);

  return (
    <Stack gap="sm">
      {revision.status === "unstarted" ? (
        <>
          <Title order={2} size="h4">
            Count colonies
          </Title>
          <Text size="sm">The outline is confirmed. No count has been started.</Text>
          {latest && (
            <Button loading={busy} onClick={() => void startManual()}>
              Count manually
            </Button>
          )}
        </>
      ) : (
        <CountPanel revision={revision} />
      )}
      {latest && <FinishActions revision={revision} />}
      {revision.status !== "unstarted" && (
        <ExportActions key={revision.id} plate={plate} revision={revision} />
      )}
    </Stack>
  );
}
