import { useEffect } from "react";
import { isEditable, useReview } from "../../state/reviewStore";
import { overlaysHidden, useView } from "../../state/viewStore";

const TEXT_FIELDS = "input:not([type=radio]), textarea, select, [contenteditable=true]";
const PRESSABLE = "button, a, input, [role=slider]";

export function useShortcuts() {
  useEffect(() => {
    const release = () => useView.setState({ peeking: false, spacePan: false });

    const keyDown = (event: KeyboardEvent) => {
      const target = event.target as Element;
      if (target.closest?.(TEXT_FIELDS) || document.querySelector("[role=dialog]")) return;
      const key = event.key.toLowerCase();

      if (event.ctrlKey || event.metaKey) {
        const undo = key === "z" && !event.shiftKey;
        const redo = key === "y" || (key === "z" && event.shiftKey);
        if (!undo && !redo) return;
        event.preventDefault();
        if (overlaysHidden(useView.getState())) return;
        if (undo) useReview.getState().undo();
        else useReview.getState().redo();
      } else if (event.altKey) {
        return;
      } else if (key === "h") {
        useView.setState({ peeking: true });
      } else if (key === " " && !target.closest?.(PRESSABLE)) {
        event.preventDefault();
        useView.setState({ spacePan: true });
      } else if (key === "delete") {
        removeSelected();
      }
    };
    const keyUp = (event: KeyboardEvent) => {
      if (event.key.toLowerCase() === "h") useView.setState({ peeking: false });
      if (event.key === " ") useView.setState({ spacePan: false });
    };

    window.addEventListener("keydown", keyDown);
    window.addEventListener("keyup", keyUp);
    window.addEventListener("blur", release);
    return () => {
      window.removeEventListener("keydown", keyDown);
      window.removeEventListener("keyup", keyUp);
      window.removeEventListener("blur", release);
    };
  }, []);
}

function removeSelected() {
  const view = useView.getState();
  const review = useReview.getState();
  const marker = review.state.active.find((item) => item.id === view.selectedMarker);
  if (!marker || !isEditable(review) || overlaysHidden(view)) return;
  review.removeMarker(marker);
  useView.setState({ selectedMarker: null });
}
