import { Alert, Button, Divider, Stack, Text, Title } from "@mantine/core";
import type { Plate, Revision } from "../../api/client";
import { useDescribe, useMessages } from "../../state/languageStore";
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
  const t = useMessages();
  const describe = useDescribe();
  if (!plate) return <Text c="dimmed">{t.inspector.empty}</Text>;

  return (
    <Stack gap="md">
      {error && (
        <Alert color="red" role="alert">
          {describe(error)}
        </Alert>
      )}
      {save.state === "failed" && (
        <Alert color="red" title={t.save.failedTitle} role="alert">
          {describe(save.problem)} {t.save.failedBody}
        </Alert>
      )}
      {save.state === "conflict" && (
        <Alert color="red" title={t.save.conflictTitle} role="alert">
          <Text size="sm" mb="xs">
            {describe(save.problem)} {t.save.conflictBody}
          </Text>
          <Button size="compact-sm" color="red" onClick={() => void open(plate)}>
            {t.save.reload}
          </Button>
        </Alert>
      )}
      {!latest && (
        <Alert color="gray" title={t.inspector.earlierTitle}>
          <Text size="sm" mb="xs">
            {t.inspector.earlierBody}
          </Text>
          <Button size="compact-sm" variant="default" onClick={() => void open(plate)}>
            {t.inspector.backToLatest}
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
  const t = useMessages();
  const startManual = useReview((state) => state.startManual);
  const busy = useReview((state) => state.busy);

  return (
    <Stack gap="sm">
      {revision.status === "unstarted" ? (
        <>
          <Title order={2} size="h4">
            {t.inspector.countColonies}
          </Title>
          <Text size="sm">{t.inspector.notStarted}</Text>
          {latest && (
            <Button loading={busy} onClick={() => void startManual()}>
              {t.inspector.countManually}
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
