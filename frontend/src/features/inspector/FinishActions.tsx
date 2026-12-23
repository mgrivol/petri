import { Button, Group, Modal, Stack, Text, Textarea } from "@mantine/core";
import { useState } from "react";
import type { Revision } from "../../api/client";
import { useReview } from "../../state/reviewStore";

type Dialog = "zero" | "unreviewable" | "outline" | null;

export function FinishActions({ revision }: { revision: Revision }) {
  const { state, busy, complete, markUnreviewable, correct, setOutline } = useReview();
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
          onClick={() => (state.counts.current === 0 ? setDialog("zero") : void complete(false))}
        >
          Complete review
        </Button>
      )}
      {frozen ? (
        <Button variant="default" loading={busy} onClick={() => void correct()}>
          Correct this review
        </Button>
      ) : (
        <Button variant="default" disabled={busy} onClick={() => setDialog("unreviewable")}>
          Mark unreviewable
        </Button>
      )}
      <Button
        variant="subtle"
        disabled={busy}
        onClick={() => (hasWork ? setDialog("outline") : setOutline(revision.roi))}
      >
        Change outline
      </Button>

      <Modal opened={dialog === "zero"} onClose={close} title="Report zero colonies?">
        <Text mb="md">
          There are no markers on this plate. Completing the review records a final count of 0.
        </Text>
        <Group justify="flex-end">
          <Button variant="default" onClick={close}>
            Keep reviewing
          </Button>
          <Button
            onClick={() => {
              close();
              void complete(true);
            }}
          >
            Confirm zero
          </Button>
        </Group>
      </Modal>

      <Modal opened={dialog === "unreviewable"} onClose={close} title="Mark as unreviewable?">
        <Text mb="sm">The plate will have no count. This is different from a count of zero.</Text>
        <Textarea
          label="Reason (optional)"
          autosize
          minRows={2}
          maxLength={5000}
          value={reason}
          onChange={(event) => setReason(event.currentTarget.value)}
        />
        <Group justify="flex-end" mt="md">
          <Button variant="default" onClick={close}>
            Cancel
          </Button>
          <Button
            color="orange"
            onClick={() => {
              close();
              void markUnreviewable(reason.trim());
            }}
          >
            Mark unreviewable
          </Button>
        </Group>
      </Modal>

      <Modal opened={dialog === "outline"} onClose={close} title="Start over with a new outline?">
        <Text mb="md">
          Confirming a different outline starts a new, empty review. The current one is kept under
          Earlier reviews, but its markers are not carried over.
        </Text>
        <Group justify="flex-end">
          <Button variant="default" onClick={close}>
            Cancel
          </Button>
          <Button
            onClick={() => {
              close();
              setOutline(revision.roi);
            }}
          >
            Adjust the outline
          </Button>
        </Group>
      </Modal>
    </Stack>
  );
}
