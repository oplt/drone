import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { selectDetectionEvidence } from "../../../video-analysis/evidenceSelection";
import {
  useAgricultureAnalysisQuality,
  useAgricultureFindings,
  useAgricultureLayer,
  useAgricultureObservationPage,
  useAgricultureSpatialViewport,
  useAgricultureSpatialLayers,
} from "../../hooks";
import {
  ANALYSIS_REVIEW_EVIDENCE,
  ANALYSIS_REVIEW_OPEN,
  readAnalysisReviewState,
  writeObservationSelection,
} from "../analysisReviewState";

export function useAgricultureReviewWorkspace(runId: string | null) {
  const [searchParams, setSearchParams] = useSearchParams();
  const {
    observationId: linkedObservationId,
    reviewOpen,
    focusEvidence,
  } = readAnalysisReviewState(searchParams);
  const layer = searchParams.get("layer") || "all";
  const parsedConfidence = Number(searchParams.get("confidence") ?? "0.35");
  const threshold = Number.isFinite(parsedConfidence) ? parsedConfidence : 0.35;
  const [minSeverity, setMinSeverity] = useState(0);
  const quality = useAgricultureAnalysisQuality(runId);
  const findings = useAgricultureFindings(runId);
  const [pageCursors, setPageCursors] = useState<Array<string | undefined>>([undefined]);
  const pageCursor = pageCursors[pageCursors.length - 1];
  const observations = useAgricultureObservationPage(runId, {
    minConfidence: threshold,
    cursor: pageCursor,
    limit: 500,
  });
  const layerData = useAgricultureLayer(runId, layer === "all" ? null : layer);
  const spatial = useAgricultureSpatialViewport(runId, {
    layer,
    zoom: 15,
    minSeverity,
    minConfidence: threshold,
    maxFeatures: 5000,
  });
  const spatialLayers = useAgricultureSpatialLayers(runId);
  const prioritizedHotspots = useMemo(
    () => findings.data?.hotspots ?? null,
    [findings.data?.hotspots],
  );
  const rows = useMemo(
    () =>
      (observations.data?.items ?? []).filter(
        (row) =>
          (layer === "all" || row.observation_type === layer) &&
          row.severity >= minSeverity,
      ),
    [layer, minSeverity, observations.data?.items],
  );
  const selected = rows.find((row) => row.id === linkedObservationId) ?? null;
  const virtualized = rows.length > 100;
  const visibleRows = virtualized ? rows.slice(0, 100) : rows;

  const setFilter = (key: "layer" | "confidence", value: string) => {
    const params = new URLSearchParams(searchParams);
    params.set(key, value);
    setSearchParams(params, { replace: true });
  };
  const setLayer = (next: string) => setFilter("layer", next);
  const setThreshold = (next: number) => setFilter("confidence", String(next));

  const focusEvidenceObservation = (id: string) => {
    setSearchParams(
      writeObservationSelection(searchParams, id, {
        review: ANALYSIS_REVIEW_EVIDENCE,
      }),
      { replace: true },
    );
    const finding = findings.data?.items.find((item) => item.observation_id === id);
    const evidenceId = finding?.evidence_ids?.[0] ?? selected?.evidence_ids?.[0];
    if (evidenceId) selectDetectionEvidence(String(evidenceId));
  };

  const linkObservation = (id: string) => {
    focusEvidenceObservation(id);
  };

  const closeReview = () =>
    setSearchParams(
      writeObservationSelection(searchParams, linkedObservationId, { review: false }),
      { replace: true },
    );

  useEffect(() => {
    // Reset pagination whenever the confidence filter changes.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setPageCursors([undefined]);
  }, [threshold]);

  useEffect(() => {
    const topFinding = findings.data?.items?.[0];
    if (!runId || linkedObservationId || !topFinding?.observation_id) {
      return;
    }
    setSearchParams(
      writeObservationSelection(searchParams, topFinding.observation_id, {
        review: ANALYSIS_REVIEW_EVIDENCE,
      }),
      { replace: true },
    );
    const evidenceId = topFinding.evidence_ids?.[0];
    if (evidenceId) selectDetectionEvidence(String(evidenceId));
  }, [findings.data?.items, linkedObservationId, runId, searchParams, setSearchParams]);

  useEffect(() => {
    if (!selected?.evidence_ids.length) return;
    if (focusEvidence) {
      selectDetectionEvidence(selected.evidence_ids[0]);
    }
  }, [focusEvidence, selected]);

  return {
    layer,
    threshold,
    minSeverity,
    setMinSeverity,
    setLayer,
    setThreshold,
    quality,
    findings,
    observations,
    layerData,
    spatial,
    spatialLayers,
    prioritizedHotspots,
    rows,
    selected,
    virtualized,
    visibleRows,
    linkedObservationId,
    reviewOpen,
    focusEvidence,
    linkObservation,
    focusEvidenceObservation,
    closeReview,
    pageCursors,
    setPageCursors,
  };
}
