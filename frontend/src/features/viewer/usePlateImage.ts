import { useEffect, useState } from "react";
import { imageUrl, type Plate } from "../../api/client";

interface Loaded {
  plateId: string;
  preview?: HTMLImageElement;
  full?: HTMLImageElement;
  failed?: boolean;
}

/** The preview at first, then the full-resolution image once the zoom needs it. */
export function usePlateImage(plate: Plate | null, scale: number) {
  const [loaded, setLoaded] = useState<Loaded | null>(null);
  const plateId = plate?.id;
  const current = loaded?.plateId === plateId ? loaded : null;

  const preview = current?.preview;
  const needsFull =
    plate !== null &&
    preview !== undefined &&
    preview.naturalWidth < plate.width &&
    scale * window.devicePixelRatio > (preview.naturalWidth / plate.width) * 1.05;

  useEffect(() => {
    if (plateId) return load(plateId, "preview", setLoaded);
  }, [plateId]);
  useEffect(() => {
    if (plateId && needsFull) return load(plateId, "full", setLoaded);
  }, [plateId, needsFull]);

  return { image: current?.full ?? preview, failed: current?.failed ?? false };
}

function load(
  plateId: string,
  variant: "preview" | "full",
  update: React.Dispatch<React.SetStateAction<Loaded | null>>,
) {
  let cancelled = false;
  const image = new Image();
  image.src = imageUrl(plateId, variant);
  const merge = (part: Partial<Loaded>) => {
    if (cancelled) return;
    update((previous) => ({ ...(previous?.plateId === plateId ? previous : { plateId }), ...part }));
  };
  image.decode().then(
    () => merge({ [variant]: image }),
    // A preview is still usable when the full image cannot be loaded.
    () => variant === "preview" && merge({ failed: true }),
  );
  return () => {
    cancelled = true;
  };
}
