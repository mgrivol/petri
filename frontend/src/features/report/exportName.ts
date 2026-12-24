import type { Plate, Revision } from "../../api/client";

/** A file name that Windows accepts and that tells revisions of one plate apart. */
export function exportName(
  plate: Pick<Plate, "label">,
  revision: Pick<Revision, "id" | "label" | "status">,
): string {
  const cleaned = (revision.label ?? plate.label)
    .replace(/\.(jpe?g|png)$/i, "")
    .replace(/[\\/:*?"<>|\u0000-\u001f]/g, "_")
    // Windows reserves device names even when a dot and more text follow.
    .replace(/^(con|prn|aux|nul|com\d|lpt\d)\s*\./i, "$1_");
  // By character, so that a surrogate pair is never split.
  const label = Array.from(cleaned).slice(0, 100).join("").trim();
  const draft = revision.status === "draft" ? " draft" : "";
  return `${label || "plate"}${draft} ${revision.id.slice(0, 8)}.png`;
}
