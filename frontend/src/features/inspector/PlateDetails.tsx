import { Stack, Text, Textarea, TextInput, Title } from "@mantine/core";
import { useState } from "react";
import type { Plate, Revision } from "../../api/client";
import { useMessages } from "../../state/languageStore";
import { useProject } from "../../state/projectStore";

export function PlateDetails({ plate, revision }: { plate: Plate; revision: Revision | null }) {
  const updatePlate = useProject((state) => state.updatePlate);
  const t = useMessages();
  const [label, setLabel] = useState(plate.label);
  const [notes, setNotes] = useState(plate.notes);
  const recorded = revision?.label;

  return (
    <Stack gap="xs">
      <Title order={2} size="h4">
        {t.details.title}
      </Title>
      <TextInput
        label={t.details.identifier}
        maxLength={200}
        value={label}
        onChange={(event) => setLabel(event.currentTarget.value)}
        onBlur={() => {
          const next = label.trim();
          if (!next) setLabel(plate.label);
          else if (next !== plate.label) void updatePlate(plate.id, { label: next });
        }}
      />
      <Textarea
        label={t.common.notes}
        autosize
        minRows={2}
        maxLength={5000}
        value={notes}
        onChange={(event) => setNotes(event.currentTarget.value)}
        onBlur={() => {
          if (notes !== plate.notes) void updatePlate(plate.id, { notes });
        }}
      />
      {recorded != null && (recorded !== plate.label || revision?.notes !== plate.notes) && (
        <Text size="xs" c="dimmed">
          {t.details.recorded(recorded)}
        </Text>
      )}
      <Text size="xs" c="dimmed">
        {t.details.file(plate.filename, plate.width, plate.height)}
      </Text>
    </Stack>
  );
}
