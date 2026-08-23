import {
  Alert,
  Button,
  Chip,
  Collapse,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import ExpandLessIcon from "@mui/icons-material/ExpandLess";
import { useEffect, useId, useRef, useState } from "react";
import {
  useAgricultureObservationAudits,
  useAgricultureObservationFeedback,
  useAssignAgricultureObservation,
  useCreateAgricultureObservationAlert,
  useDecideAgricultureObservationFeedback,
  useReviewAgricultureObservation,
  useSubmitAgricultureObservationFeedback,
} from "../hooks";
import type { AgricultureObservation } from "../types";
import { EvidenceFrameCarousel } from "./EvidenceFrameCarousel";
import { AssignReviewerDialog } from "./AssignReviewerDialog";

export function ObservationReviewDrawer({
  observation,
  onClose,
  focusEvidence = false,
}: {
  observation: AgricultureObservation | null;
  onClose?: () => void;
  focusEvidence?: boolean;
}) {
  const [note, setNote] = useState("");
  const [correctionLabel, setCorrectionLabel] = useState("");
  const [correctionSeverity, setCorrectionSeverity] = useState("");
  const [assignOpen, setAssignOpen] = useState(false);
  const [showTechnicalDetails, setShowTechnicalDetails] = useState(false);
  const [labelingQueued, setLabelingQueued] = useState(false);
  const panelRef = useRef<HTMLDivElement | null>(null);
  const evidenceSectionRef = useRef<HTMLDivElement | null>(null);
  const headingId = useId();
  const review = useReviewAgricultureObservation();
  const assign = useAssignAgricultureObservation();
  const feedback = useAgricultureObservationFeedback(observation?.id ?? null);
  const submitFeedback = useSubmitAgricultureObservationFeedback();
  const decideFeedback = useDecideAgricultureObservationFeedback();
  const createAlert = useCreateAgricultureObservationAlert();
  const audit = useAgricultureObservationAudits(observation?.id ?? null);

  useEffect(() => {
    if (!observation) return;
    if (focusEvidence) {
      evidenceSectionRef.current?.scrollIntoView?.({
        behavior: "smooth",
        block: "nearest",
      });
      evidenceSectionRef.current?.focus();
      return;
    }
    const node = panelRef.current;
    if (!node) return;
    const focusable = node.querySelector<HTMLElement>(
      'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])',
    );
    focusable?.focus();
  }, [focusEvidence, observation]);

  useEffect(() => {
    if (!observation || !onClose) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      if (assignOpen) return;
      event.preventDefault();
      onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [assignOpen, observation, onClose]);

  useEffect(() => {
    setLabelingQueued(false);
  }, [observation?.id]);

  if (!observation) return null;
  return (
    <Stack
      ref={panelRef}
      component="aside"
      role="dialog"
      aria-modal={Boolean(onClose)}
      aria-labelledby={headingId}
      tabIndex={-1}
      spacing={1}
      sx={{ flex: 1, outline: "none" }}
    >
      <Stack direction="row" justifyContent="space-between" alignItems="center">
        <Typography id={headingId} variant="subtitle2">
          Review finding
        </Typography>
        {onClose ? (
          <Button size="small" onClick={onClose} aria-label="Close review drawer">
            Close
          </Button>
        ) : null}
      </Stack>
      <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
        <Chip
          size="small"
          label={(observation.observation_type || "finding").replaceAll("_", " ")}
        />
        <Chip
          size="small"
          label={`Severity ${Math.round(observation.severity * 100)}%`}
        />
        <Chip
          size="small"
          label={
            observation.georef_status === "resolved"
              ? "On field map"
              : "Location pending"
          }
          color={
            observation.georef_status === "resolved" ? "success" : "warning"
          }
        />
      </Stack>
      <Typography variant="caption" color="text.secondary">
        Confirm after checking the video evidence below. Corrections are saved
        for future model training once accepted.
      </Typography>
      {labelingQueued || review.isSuccess ? (
        <Alert severity="success">
          {labelingQueued
            ? "Queued for labeling — this correction will be reused in future training."
            : "Review saved — eligible for future model training."}
        </Alert>
      ) : null}
      <TextField
        size="small"
        label="Review note"
        multiline
        minRows={2}
        value={note}
        onChange={(event) => setNote(event.target.value)}
      />
      <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
        <Button
          size="small"
          variant="contained"
          onClick={() =>
            review.mutate(
              {
                id: observation.id,
                payload: { status: "confirmed", note },
              },
              { onSuccess: () => setLabelingQueued(true) },
            )
          }
        >
          Confirm
        </Button>
        <Button
          size="small"
          color="error"
          onClick={() =>
            review.mutate({
              id: observation.id,
              payload: { status: "rejected", note },
            })
          }
        >
          Reject
        </Button>
        <Button
          size="small"
          onClick={() =>
            review.mutate(
              {
                id: observation.id,
                payload: {
                  status: "relabelled",
                  label: "needs_agronomist_review",
                  note,
                },
              },
              { onSuccess: () => setLabelingQueued(true) },
            )
          }
        >
          Relabel
        </Button>
      </Stack>
      <Button size="small" variant="outlined" disabled={assign.isPending} onClick={() => setAssignOpen(true)}>Assign reviewer</Button>
      <AssignReviewerDialog
        open={assignOpen}
        pending={assign.isPending}
        onClose={() => setAssignOpen(false)}
        onAssign={(userId, dueAt) => assign.mutate({ id: observation.id, payload: { assigned_to_user_id: userId, review_due_at: dueAt, reason: "Signed-in reviewer assignment" } }, { onSuccess: () => setAssignOpen(false) })}
      />
      <Stack spacing={0.75} sx={{ p: 1, border: 1, borderColor: "divider", borderRadius: 1 }}>
        <Typography variant="caption" fontWeight={700}>Correction or disagreement</Typography>
        <Stack direction={{ xs: "column", sm: "row" }} spacing={1}>
          <TextField size="small" label="Corrected class" value={correctionLabel} onChange={(event) => setCorrectionLabel(event.target.value)} />
          <TextField size="small" label="Corrected severity 0–1" value={correctionSeverity} onChange={(event) => setCorrectionSeverity(event.target.value)} inputProps={{ inputMode: "decimal", min: 0, max: 1 }} />
        </Stack>
        <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
          <Button size="small" variant="outlined" disabled={!note.trim() || submitFeedback.isPending} onClick={() => submitFeedback.mutate({ id: observation.id, payload: { feedback_type: "correction", proposed_label: correctionLabel || null, proposed_severity: correctionSeverity === "" ? null : Number(correctionSeverity), proposed_zone_kind: null, proposed_geometry_geojson: {}, comment: note, evidence_ids: observation.evidence_ids } })}>Submit correction</Button>
          <Button size="small" variant="outlined" disabled={!note.trim() || submitFeedback.isPending} onClick={() => submitFeedback.mutate({ id: observation.id, payload: { feedback_type: "disagreement", proposed_label: correctionLabel || null, proposed_severity: correctionSeverity === "" ? null : Number(correctionSeverity), proposed_zone_kind: null, proposed_geometry_geojson: {}, comment: note, evidence_ids: observation.evidence_ids } })}>Submit disagreement</Button>
          <Button size="small" color="warning" disabled={createAlert.isPending} onClick={() => createAlert.mutate({ id: observation.id, payload: { title: `Agriculture observation: ${observation.observation_type}`, message: note || "Observation requires field follow-up.", severity: "warning" } })}>Create alert</Button>
        </Stack>
        {submitFeedback.isSuccess ? <Alert severity="success">Feedback submitted for reviewer decision.</Alert> : null}
        {createAlert.isSuccess ? <Alert severity="success">Linked operational alert created.</Alert> : null}
        {feedback.data?.map((item) => (
          <Stack key={item.id} direction={{ xs: "column", sm: "row" }} spacing={1} alignItems={{ sm: "center" }}>
            <Chip size="small" label={`${item.feedback_type} · ${item.status}`} />
            <Typography variant="caption" sx={{ flex: 1 }}>{item.comment}</Typography>
            {item.status === "submitted" ? (
              <>
                <Button
                  size="small"
                  onClick={() =>
                    decideFeedback.mutate(
                      { id: item.id, payload: { status: "accepted" } },
                      { onSuccess: () => setLabelingQueued(true) },
                    )
                  }
                >
                  Accept
                </Button>
                <Button size="small" color="error" onClick={() => decideFeedback.mutate({ id: item.id, payload: { status: "rejected" } })}>Reject</Button>
              </>
            ) : item.status === "accepted" ? (
              <Typography variant="caption" color="success.main">Queued for labeling</Typography>
            ) : null}
          </Stack>
        ))}
      </Stack>
      <div ref={evidenceSectionRef} tabIndex={-1} aria-label="Evidence carousel">
        <EvidenceFrameCarousel observationId={observation.id} />
      </div>
      <Button
        size="small"
        variant="text"
        onClick={() => setShowTechnicalDetails((current) => !current)}
        endIcon={showTechnicalDetails ? <ExpandLessIcon /> : <ExpandMoreIcon />}
        sx={{ alignSelf: "flex-start" }}
      >
        {showTechnicalDetails ? "Hide technical details" : "Show technical details"}
      </Button>
      <Collapse in={showTechnicalDetails}>
        <Stack spacing={0.5}>
          <Typography variant="caption">
            Detected: {observation.first_detected ?? "unknown"} →{" "}
            {observation.last_detected ?? "unknown"} · Model:{" "}
            {observation.model_version ?? "unknown"}
          </Typography>
          <Typography variant="caption" color="text.secondary">
            Confidence {Math.round(observation.confidence * 100)}% · claim status
            candidate-only · {String(observation.uncertainty?.policy ?? "Review evidence before operational use.")}
          </Typography>
          <Typography variant="caption" color="text.secondary">
            Evidence IDs: {observation.evidence_ids.join(", ") || "none"} · Trend:{" "}
            {observation.trend}
          </Typography>
          <Typography variant="caption" color="text.secondary">
            Audit history: {audit.isLoading ? "loading…" : `${audit.data?.length ?? 0} recorded change(s)`}
          </Typography>
        </Stack>
      </Collapse>
    </Stack>
  );
}
