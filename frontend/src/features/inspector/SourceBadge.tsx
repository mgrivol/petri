import { Badge } from "@mantine/core";
import type { Revision } from "../../api/client";
import { useMessages } from "../../state/languageStore";

export function SourceBadge({ source }: { source: Revision["source"] }) {
  const t = useMessages();
  if (!source) return null;
  return source === "simulated" ? (
    <Badge color="grape" tt="none">
      {t.common.simulated}
    </Badge>
  ) : (
    <Badge variant="light" color="gray" tt="none">
      {t.common.manualCount}
    </Badge>
  );
}
