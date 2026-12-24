import { Button, Group, Modal, Text, Title } from "@mantine/core";
import { useState } from "react";
import type { Plate, Revision } from "../../api/client";

interface Props {
  plate: Plate;
  /** A reviewed revision. Its own label and notes are printed, not the plate's current ones. */
  revision: Revision;
  sequence: number;
  /** Address of the annotated photograph, the same file as the PNG export. */
  image: string;
  onClose: () => void;
}

export function ReportView({ plate, revision, sequence, image, onClose }: Props) {
  const [ready, setReady] = useState(false);
  const facts: Array<[string, string | number | null]> = [
    ["Final count", revision.counts.final_count],
    ["Source", revision.source === "simulated" ? "Simulated" : "Manual count"],
    ["Status", "Reviewed"],
    ["Review date", revision.reviewed_at && new Date(revision.reviewed_at).toLocaleString()],
    ["Photograph", plate.filename],
    ["Revision", `${revision.id}, save ${sequence}`],
  ];

  return (
    <Modal
      opened
      onClose={onClose}
      fullScreen
      title="Print preview"
      transitionProps={{ duration: 0 }}
      classNames={{ root: "report-dialog" }}
    >
      <Group className="report-controls" mb="md">
        <Button disabled={!ready} onClick={() => window.print()}>
          Print
        </Button>
        <Button variant="default" onClick={onClose}>
          Close
        </Button>
        <Text size="sm" c="dimmed">
          To keep a file, choose “Save as PDF” as the printer.
        </Text>
      </Group>
      <article className="report" aria-label="Report">
        <Title order={1} size="h2">
          {revision.label}
        </Title>
        <dl>
          {facts.map(([name, value]) => (
            <div key={name}>
              <dt>{name}</dt>
              <dd>{value}</dd>
            </div>
          ))}
        </dl>
        <img
          src={image}
          alt="Photograph with the outline and counted markers"
          onLoad={() => setReady(true)}
        />
        {revision.notes && (
          <section>
            <Title order={2} size="h4">
              Notes
            </Title>
            <p>{revision.notes}</p>
          </section>
        )}
      </article>
    </Modal>
  );
}
