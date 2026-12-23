import { Stack, Text, Textarea, TextInput, Title } from "@mantine/core";
import { useState } from "react";
import type { Plate, Revision } from "../../api/client";
import { useProject } from "../../state/projectStore";

export function PlateDetails({ plate, revision }: { plate: Plate; revision: Revision | null }) {
  const updatePlate = useProject((state) => state.updatePlate);
  const [label, setLabel] = useState(plate.label);
  const [notes, setNotes] = useState(plate.notes);
  const recorded = revision?.label;

  return (
    <Stack gap="xs">
      <Title order={2} size="h4">
        Plate
      </Title>
      <TextInput
        label="Identifier"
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
        label="Notes"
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
          This finished review keeps the identifier “{recorded}” and the notes it was completed
          with.
        </Text>
      )}
      <Text size="xs" c="dimmed">
        {plate.filename} · {plate.width} × {plate.height} pixels
      </Text>
    </Stack>
  );
}
