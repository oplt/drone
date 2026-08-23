import { useEffect, useMemo, useState } from "react";
import { selectDetectionEvidence } from "../../../video-analysis/evidenceSelection";
import type {
  useAgricultureAnalysisRuns,
  useAgricultureComparisons,
  useAgricultureFieldPlans,
  useAgricultureFlight,
  useAgricultureTimeline,
  useComparableFlights,
  useCompareAgricultureFlight,
  useCreateAgricultureAnnotation,
  useCreateAgricultureReportSnapshot,
  useDuplicateAgriculturePlan,
  useReviewAgricultureObservation,
} from "../../hooks";
import type { AgricultureComparison } from "../../types";

const EMPTY_FLIGHTS: never[] = [];
const EMPTY_ROWS: never[] = [];

type Navigate = (path: string) => void;

export function useAgricultureTemporalWorkspace({
  fieldId,
  currentFlightId,
  navigate,
  timeline,
  changes,
  comparable,
  currentFlight,
  analysisRuns,
  fieldPlans,
  compare,
  review,
  annotate,
  decisionReport,
  duplicatePlan,
}: {
  fieldId: number | null;
  currentFlightId: string;
  navigate: Navigate;
  timeline: ReturnType<typeof useAgricultureTimeline>;
  changes: ReturnType<typeof useAgricultureComparisons>;
  comparable: ReturnType<typeof useComparableFlights>;
  currentFlight: ReturnType<typeof useAgricultureFlight>;
  analysisRuns: ReturnType<typeof useAgricultureAnalysisRuns>;
  fieldPlans: ReturnType<typeof useAgricultureFieldPlans>;
  compare: ReturnType<typeof useCompareAgricultureFlight>;
  review: ReturnType<typeof useReviewAgricultureObservation>;
  annotate: ReturnType<typeof useCreateAgricultureAnnotation>;
  decisionReport: ReturnType<typeof useCreateAgricultureReportSnapshot>;
  duplicatePlan: ReturnType<typeof useDuplicateAgriculturePlan>;
}) {
  const flights = timeline.data ?? EMPTY_FLIGHTS;
  const comparableRows = comparable.data ?? [];
  const references = useMemo(
    () => flights.filter((flight) => flight.id !== currentFlightId),
    [currentFlightId, flights],
  );
  const [referenceFlightId, setReferenceFlightId] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [timelineIndex, setTimelineIndex] = useState(0);
  const [annotationMode, setAnnotationMode] = useState(false);
  const [label, setLabel] = useState("agronomist_review");
  const [severity, setSeverity] = useState(0.5);
  const [notes, setNotes] = useState("");
  const [geometry, setGeometry] = useState("{}");
  const [comparisonId, setComparisonId] = useState<string | null>(null);
  const [lastComparison, setLastComparison] = useState<AgricultureComparison | null>(null);
  const [wizardStep, setWizardStep] = useState(0);
  const rows = lastComparison?.changes ?? changes.data ?? EMPTY_ROWS;
  const selected = rows.find((row) => row.id === selectedId) ?? rows[0] ?? null;
  const latestRunId = analysisRuns.data?.[0]?.id ?? null;
  const planId =
    (typeof currentFlight.data?.profile_snapshot?.plan_id === "string"
      ? currentFlight.data.profile_snapshot.plan_id
      : null) ??
    fieldPlans.data?.[0]?.id ??
    null;
  const selectedComparable = comparableRows.find(
    (row) => row.flight_id === (referenceFlightId || references[0]?.id),
  );
  const referenceBlocked =
    selectedComparable != null && selectedComparable.comparability.eligible === false;
  const activeReferenceFlightId = referenceFlightId || references[0]?.id || "";
  useEffect(() => {
    if (selected)
      selectDetectionEvidence(selected.evidence_ids[0] ?? null);
  }, [selected]);

  const createAnnotation = () => {
    if (!selected?.current_observation_id) return;
    let parsed: Record<string, unknown>;
    try {
      parsed = JSON.parse(geometry) as Record<string, unknown>;
    } catch {
      return;
    }
    annotate.mutate({
      observationId: selected.current_observation_id,
      payload: {
        status: "submitted",
        label,
        severity,
        geometry_geojson: parsed,
        evidence_ids: selected.evidence_ids,
        notes,
      },
    });
  };

  const timelineValue =
    timelineIndex ||
    Math.max(
      0,
      flights.findIndex((flight) => flight.id === currentFlightId),
    );

  const resetComparison = () => {
    setComparisonId(null);
    setLastComparison(null);
    setWizardStep(0);
  };

  return {
    flights,
    rows,
    wizardStep,
    comparisonId,
    referenceBlocked,
    lastComparison,
    changesError: changes.isError || compare.isError,
    onRetryChanges: () => void changes.refetch(),
    wizardControls: {
      wizardStep,
      onWizardStepChange: setWizardStep,
      comparisonId,
      comparableRows,
      references,
      activeReferenceFlightId,
      onReferenceChange: (flightId: string) => {
        setReferenceFlightId(flightId);
        resetComparison();
      },
      selectedComparable,
      referenceBlocked,
      onCompare: () =>
        activeReferenceFlightId &&
        compare.mutate(
          { flightId: currentFlightId, referenceFlightId: activeReferenceFlightId },
          {
            onSuccess: (result) => {
              setComparisonId(result.id);
              setLastComparison(result);
              setWizardStep(2);
            },
          },
        ),
      comparePending: compare.isPending,
    },
    decisionActions: {
      comparisonId,
      latestRunId,
      onCaptureDecisionReport: () =>
        latestRunId &&
        comparisonId &&
        decisionReport.mutate({ runId: latestRunId, templateKey: "decision", comparisonId }),
      decisionReportPending: decisionReport.isPending,
      planId,
      onRepeatMission: () =>
        planId &&
        duplicatePlan.mutate(planId, {
          onSuccess: (plan) => {
            navigate(
              `/dashboard/agriculture/fields/${plan.field_id}?repeatPlanId=${encodeURIComponent(plan.id)}`,
            );
          },
        }),
      duplicatePlanPending: duplicatePlan.isPending,
    },
    flightTimeline: {
      flights,
      value: timelineValue,
      onChange: (next: number) => {
        setTimelineIndex(next);
        if (flights[next]?.id && flights[next].id !== currentFlightId)
          setReferenceFlightId(flights[next].id);
        resetComparison();
      },
    },
    changeList: {
      rows,
      selectedId: selected?.id,
      onSelectRow: setSelectedId,
      onConfirm: (observationId: string) =>
        review.mutate({ id: observationId, payload: { status: "confirmed" } }),
      onReject: (observationId: string) =>
        review.mutate({ id: observationId, payload: { status: "rejected" } }),
    },
    annotationPanel: {
      annotationMode,
      onToggleAnnotationMode: () => setAnnotationMode((value) => !value),
      toggleDisabled: !selected?.current_observation_id,
      selected,
      label,
      onLabelChange: setLabel,
      severity,
      onSeverityChange: setSeverity,
      geometry,
      onGeometryChange: setGeometry,
      notes,
      onNotesChange: setNotes,
      onSubmit: createAnnotation,
      submitting: annotate.isPending,
      submitError: annotate.isError,
    },
  };
}
