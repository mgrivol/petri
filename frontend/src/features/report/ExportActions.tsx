import { Alert, Button, Stack, Title } from "@mantine/core";
import { useEffect, useState } from "react";
import { annotatedImage, toProblem, type Plate, type Revision } from "../../api/client";
import type { Problem } from "../../i18n";
import { useDescribe, useMessages } from "../../state/languageStore";
import { useReview } from "../../state/reviewStore";
import { exportName } from "./exportName";
import { ReportView } from "./ReportView";

export function ExportActions({ plate, revision }: { plate: Plate; revision: Revision }) {
  const savedVersion = useReview((state) => state.savedVersion);
  const t = useMessages();
  const describe = useDescribe();
  const [working, setWorking] = useState<"image" | "report" | null>(null);
  const [error, setError] = useState<Problem | null>(null);
  const [report, setReport] = useState<{ image: string; sequence: number } | null>(null);
  useEffect(() => () => void (report && URL.revokeObjectURL(report.image)), [report]);

  // An export refused because of unsaved edits can go ahead once they are saved.
  const saveState = useReview((state) => state.save.state);
  useEffect(() => {
    if (saveState === "saved") setError(null);
  }, [saveState]);

  const run = async (
    kind: "image" | "report",
    use: (image: Blob, saved: { revision: Revision; sequence: number }) => void,
  ) => {
    setWorking(kind);
    setError(null);
    try {
      const saved = await savedVersion();
      use(await annotatedImage(saved.revision.id, saved.sequence), saved);
    } catch (failure) {
      setError(toProblem(failure));
    } finally {
      setWorking(null);
    }
  };

  return (
    <Stack gap="xs">
      <Title order={2} size="h4">
        {t.report.export}
      </Title>
      {error && (
        <Alert color="red" role="alert" title={t.report.nothingExported}>
          {describe(error)}
        </Alert>
      )}
      {revision.status === "reviewed" && (
        <Button
          variant="default"
          loading={working === "report"}
          disabled={working !== null}
          onClick={() =>
            void run("report", (image, { sequence }) =>
              setReport({ image: URL.createObjectURL(image), sequence }),
            )
          }
        >
          {t.report.print}
        </Button>
      )}
      <Button
        variant="default"
        loading={working === "image"}
        disabled={working !== null}
        onClick={() =>
          void run("image", (image, saved) => download(image, exportName(plate, saved.revision)))
        }
      >
        {revision.status === "draft" ? t.report.saveDraft : t.report.saveImage}
      </Button>
      {report && (
        <ReportView
          plate={plate}
          revision={revision}
          sequence={report.sequence}
          image={report.image}
          onClose={() => setReport(null)}
        />
      )}
    </Stack>
  );
}

function download(content: Blob, name: string) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(content);
  link.download = name;
  link.click();
  // The browser reads the address after this function returns.
  setTimeout(() => URL.revokeObjectURL(link.href), 60_000);
}
