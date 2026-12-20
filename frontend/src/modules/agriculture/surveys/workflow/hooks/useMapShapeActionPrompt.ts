import { useCallback, useState } from "react";

export function useMapShapeActionPrompt() {
  const [open, setOpen] = useState(false);
  const [flatBoundarySelected, setFlatBoundarySelected] = useState(false);
  const openPrompt = useCallback(() => setOpen(true), []);
  const closePrompt = useCallback(() => setOpen(false), []);
  const resetBoundaryDrawSession = useCallback(() => setFlatBoundarySelected(false), []);
  const notifyBoundaryDrawStarted = useCallback(() => {
    setFlatBoundarySelected(true);
    setOpen(true);
  }, []);
  const handleFlatBoundaryClick = notifyBoundaryDrawStarted;
  return { open, flatBoundarySelected, openPrompt, closePrompt, resetBoundaryDrawSession,
    notifyBoundaryDrawStarted, handleFlatBoundaryClick };
}
