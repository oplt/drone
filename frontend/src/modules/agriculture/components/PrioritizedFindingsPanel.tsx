import { Stack, Typography } from "@mui/material";
import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { selectDetectionEvidence } from "../../video-analysis/evidenceSelection";
import {
  useAgricultureFindings,
  useCreateAgricultureFieldOutcome,
  useMergeAgricultureFindings,
  useReviewAgricultureObservation,
  useSplitAgricultureFinding,
} from "../hooks";
import type { RankedFinding } from "../types";
import {
  ANALYSIS_REVIEW_EVIDENCE,
  readAnalysisReviewState,
  writeObservationSelection,
} from "../workflows/analysisReviewState";
import { AgricultureGeoJsonPreview } from "./AgricultureGeoJsonPreview";
import { PrioritizedFindingActions } from "./PrioritizedFindingActions";
import { PrioritizedFindingRow } from "./PrioritizedFindingRow";
import { PrioritizedFindingsMergeBar } from "./PrioritizedFindingsMergeBar";
import { FeatureState } from "../../../shared/ui/FeatureState";

export function PrioritizedFindingsPanel({
  runId,
  showHotspotMap = true,
}: {
  runId: string;
  showHotspotMap?: boolean;
}) {
  const [searchParams, setSearchParams] = useSearchParams();
  const { observationId } = readAnalysisReviewState(searchParams);
  const findings = useAgricultureFindings(runId);
  const review = useReviewAgricultureObservation();
  const merge = useMergeAgricultureFindings();
  const split = useSplitAgricultureFinding();
  const outcome = useCreateAgricultureFieldOutcome();
  const [mergeSelection, setMergeSelection] = useState<string[]>([]);

  const items = findings.data?.items ?? [];
  const selected =
    items.find((item) => item.observation_id === observationId) ?? null;
  const hotspots = useMemo(
    () => findings.data?.hotspots ?? { type: "FeatureCollection", features: [] },
    [findings.data?.hotspots],
  );

  const reviewOnMap = (item: RankedFinding) => {
    setSearchParams(
      writeObservationSelection(searchParams, item.observation_id, {
        review: ANALYSIS_REVIEW_EVIDENCE,
      }),
      { replace: true },
    );
    const evidenceId = item.evidence_ids?.[0];
    if (evidenceId) selectDetectionEvidence(String(evidenceId));
  };

  const toggleMergeMember = (id: string) => {
    setMergeSelection((current) =>
      current.includes(id) ? current.filter((item) => item !== id) : [...current, id],
    );
  };

  return (
    <Stack component="section" aria-labelledby="prioritized-findings-heading" spacing={1.5}>
      <div>
        <Typography id="prioritized-findings-heading" variant="h6">
          Prioritized findings
        </Typography>
        <Typography variant="caption" color="text.secondary">
          Highest-priority issues first · confirm or dismiss after reviewing evidence
        </Typography>
      </div>
      <FeatureState
        loading={findings.isLoading}
        error={findings.isError ? "Unable to load prioritized findings." : null}
        onRetry={() => void findings.refetch()}
        empty={
          !findings.isLoading && !items.length
            ? {
                title: "No ranked findings",
                description: "No ranked findings for this run yet.",
              }
            : undefined
        }
      >
      {showHotspotMap ? (
        <AgricultureGeoJsonPreview
          geojson={hotspots}
          selectedId={observationId}
          onSelect={(id) =>
            setSearchParams(
              writeObservationSelection(searchParams, id, {
                review: ANALYSIS_REVIEW_EVIDENCE,
              }),
              { replace: true },
            )
          }
        />
      ) : null}
      <Stack spacing={1}>
        {items.map((item) => (
          <PrioritizedFindingRow
            key={item.finding_id}
            item={item}
            isSelected={observationId === item.observation_id}
            isMergeChecked={mergeSelection.includes(item.observation_id)}
            onToggleMerge={() => toggleMergeMember(item.observation_id)}
            onReviewOnMap={() => reviewOnMap(item)}
            onConfirm={() => review.mutate({ id: item.observation_id, payload: { status: "confirmed" } })}
            onDismiss={() => review.mutate({ id: item.observation_id, payload: { status: "rejected" } })}
            reviewPending={review.isPending}
          />
        ))}
      </Stack>
      {selected ? (
        <PrioritizedFindingActions
          runId={runId}
          selected={selected}
          mergeSelection={mergeSelection}
          outcome={outcome}
          split={split}
          onReviewOnMap={() => reviewOnMap(selected)}
        />
      ) : null}
      <PrioritizedFindingsMergeBar
        runId={runId}
        items={items}
        mergeSelection={mergeSelection}
        clearMergeSelection={() => setMergeSelection([])}
        merge={merge}
      />
      </FeatureState>
    </Stack>
  );
}
