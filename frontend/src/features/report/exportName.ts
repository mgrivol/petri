import type { Plate, Revision } from "../../api/client";

/** A file name that Windows accepts and that tells revisions of one plate apart. */
export function exportName(
  plate: Pick<Plate, "label">,
  revision: Pick<Revision, "id" | "label" | "status">,
): string {
  const label = (revision.label ?? plate.label)
    .replace(/\.(jpe?g|png)$/i, "")
    .replace(/[\\/:*?"<>|\u0000-\u001f]/g, "_")
    .slice(0, 100)
    .trim();
  const draft = revision.status === "draft" ? " draft" : "";
  return `${label || "plate"}${draft} ${revision.id.slice(0, 8)}.png`;
}
