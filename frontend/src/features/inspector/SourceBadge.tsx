import { Badge } from "@mantine/core";
import type { Revision } from "../../api/client";

export function SourceBadge({ source }: { source: Revision["source"] }) {
  if (!source) return null;
  return source === "simulated" ? (
    <Badge color="grape" tt="none">
      Simulated
    </Badge>
  ) : (
    <Badge variant="light" color="gray" tt="none">
      Manual count
    </Badge>
  );
}
