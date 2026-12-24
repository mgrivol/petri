import { Button, Group, Modal, Stack, Text, Textarea } from "@mantine/core";
import { useState } from "react";
import type { Revision } from "../../api/client";
import { useMessages } from "../../state/languageStore";
import { useReview } from "../../state/reviewStore";

type Dialog = "zero" | "unreviewable" | "outline" | null;

export function FinishActions({ revision }: { revision: Revision }) {
  const { state, busy, complete, markUnreviewable, correct, setOutline } = useReview();
  const exporting = useReview((store) => store.exporting === revision.id);
  const t = useMessages();
  const [dialog, setDialog] = useState<Dialog>(null);
  const [reason, setReason] = useState("");
  const close = () => setDialog(null);
  const frozen = revision.status === "reviewed" || revision.status === "unreviewable";
  const hasWork = revision.status !== "unstarted";

  return (
    <Stack gap="xs">
      {revision.status === "draft" && (
        <Button
          loading={busy}
          disabled={exporting}
          onClick={() => (state.counts.current === 0 ? setDialog("zero") : void complete(false))}
        >
          {t.finish.complete}
        </Button>
      )}
      {frozen ? (
        <Button
          variant="default"
          loading={busy}
          disabled={exporting}
          onClick={() => void correct()}
        >
          {t.finish.correct}
        </Button>
      ) : (
        <Button
          variant="default"
          disabled={busy || exporting}
          onClick={() => setDialog("unreviewable")}
        >
          {t.finish.unreviewable}
        </Button>
      )}
      <Button
        variant="subtle"
        disabled={busy || exporting}
        onClick={() => (hasWork ? setDialog("outline") : setOutline(revision.roi))}
      >
        {t.finish.changeOutline}
      </Button>

      <Modal opened={dialog === "zero"} onClose={close} title={t.finish.zeroTitle}>
        <Text mb="md">
          {t.finish.zeroBody}
        </Text>
        <Group justify="flex-end">
          <Button variant="default" onClick={close}>
            {t.finish.keepReviewing}
          </Button>
          <Button
            onClick={() => {
              close();
              void complete(true);
            }}
          >
            {t.finish.confirmZero}
          </Button>
        </Group>
      </Modal>

      <Modal opened={dialog === "unreviewable"} onClose={close} title={t.finish.unreviewableTitle}>
        <Text mb="sm">{t.finish.unreviewableBody}</Text>
        <Textarea
          label={t.finish.reason}
          autosize
          minRows={2}
          maxLength={5000}
          value={reason}
          onChange={(event) => setReason(event.currentTarget.value)}
        />
        <Group justify="flex-end" mt="md">
          <Button variant="default" onClick={close}>
            {t.common.cancel}
          </Button>
          <Button
            color="orange"
            onClick={() => {
              close();
              void markUnreviewable(reason.trim());
            }}
          >
            {t.finish.unreviewable}
          </Button>
        </Group>
      </Modal>

      <Modal opened={dialog === "outline"} onClose={close} title={t.finish.outlineTitle}>
        <Text mb="md">
          {t.finish.outlineBody}
        </Text>
        <Group justify="flex-end">
          <Button variant="default" onClick={close}>
            {t.common.cancel}
          </Button>
          <Button
            onClick={() => {
              close();
              setOutline(revision.roi);
            }}
          >
            {t.finish.adjustOutline}
          </Button>
        </Group>
      </Modal>
    </Stack>
  );
}
