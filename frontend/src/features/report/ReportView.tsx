import { Button, Group, Modal, Text, Title } from "@mantine/core";
import { useEffect, useState } from "react";
import type { Plate, Revision } from "../../api/client";
import { useLanguage, useMessages } from "../../state/languageStore";

interface Props {
  plate: Plate;
  /** A reviewed revision. Its own label and notes are printed, not the plate's current ones. */
  revision: Revision;
  sequence: number;
  /** The annotated photograph, the same file as the PNG export. */
  image: Blob;
  onClose: () => void;
}

export function ReportView({ plate, revision, sequence, image, onClose }: Props) {
  const t = useMessages();
  const language = useLanguage((state) => state.language);
  const [ready, setReady] = useState(false);
  const [address, setAddress] = useState<string>();
  useEffect(() => {
    const url = URL.createObjectURL(image);
    setAddress(url);
    return () => URL.revokeObjectURL(url);
  }, [image]);
  const facts: Array<[string, string | number | null]> = [
    [t.common.finalCount, revision.counts.final_count],
    [
      t.report.source,
      revision.source === "simulated" ? t.common.simulated : t.common.manualCount,
    ],
    [t.report.status, t.status.reviewed],
    [
      t.report.reviewDate,
      revision.reviewed_at && new Date(revision.reviewed_at).toLocaleString(language),
    ],
    [t.report.photograph, plate.filename],
    [t.report.revision, t.report.revisionValue(revision.id, sequence)],
  ];

  return (
    <Modal
      opened
      onClose={onClose}
      fullScreen
      title={t.report.preview}
      transitionProps={{ duration: 0 }}
      classNames={{ root: "report-dialog" }}
    >
      <Group className="report-controls" mb="md">
        <Button disabled={!ready} onClick={() => window.print()}>
          {t.report.printNow}
        </Button>
        <Button variant="default" onClick={onClose}>
          {t.common.close}
        </Button>
        <Text size="sm" c="dimmed">
          {t.report.pdfHint}
        </Text>
      </Group>
      <article className="report" aria-label={t.report.label}>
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
          src={address}
          alt={t.report.imageAlt}
          onLoad={() => setReady(true)}
        />
        {revision.notes && (
          <section>
            <Title order={2} size="h4">
              {t.common.notes}
            </Title>
            <p>{revision.notes}</p>
          </section>
        )}
      </article>
    </Modal>
  );
}
