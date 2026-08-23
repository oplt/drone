import {
  Alert,
  Button,
  CircularProgress,
  Drawer,
  Stack,
  Typography,
} from "@mui/material";
import type { Dispatch, SetStateAction } from "react";
import type { UseQueryResult } from "@tanstack/react-query";
import type { AgricultureObservation, AgricultureObservationPage } from "../workflows/review/types";
import { OBSERVATION_LAYERS } from "../workflows/review/buildReviewMapGeojson";
import { ObservationReviewDrawer } from "./ObservationReviewDrawer";

export function AgricultureObservationReviewList({
  layer,
  observations,
  rows,
  visibleRows,
  virtualized,
  linkedObservationId,
  linkObservation,
  reviewOpen,
  selected,
  focusEvidence,
  closeReview,
  pageCursors,
  setPageCursors,
}: {
  layer: string;
  observations: UseQueryResult<AgricultureObservationPage>;
  rows: AgricultureObservation[];
  visibleRows: AgricultureObservation[];
  virtualized: boolean;
  linkedObservationId: string | null;
  linkObservation: (id: string) => void;
  reviewOpen: boolean;
  selected: AgricultureObservation | null;
  focusEvidence: boolean;
  closeReview: () => void;
  pageCursors: Array<string | undefined>;
  setPageCursors: Dispatch<SetStateAction<Array<string | undefined>>>;
}) {
  if (!OBSERVATION_LAYERS.has(layer)) return null;

  return (
    <>
      {observations.isLoading ? (
        <Stack role="status" aria-live="polite">
          <CircularProgress size={18} />
        </Stack>
      ) : observations.isError ? (
        <Alert
          severity="warning"
          action={
            <Button
              size="small"
              onClick={() => void observations.refetch()}
            >
              Retry
            </Button>
          }
        >
          Observation layer unavailable.
        </Alert>
      ) : (
        <Stack direction={{ xs: "column", md: "row" }} spacing={1.5}>
          <Stack
            component="ul"
            aria-label="Observation review list"
            spacing={0.75}
            sx={{
              minWidth: { md: 320 },
              maxHeight: 300,
              overflow: "auto",
              listStyle: "none",
              p: 0,
              m: 0,
            }}
          >
            {visibleRows.length ? (
              visibleRows.map((row) => (
                <li key={row.id}>
                  <Button
                    fullWidth
                    variant={
                      linkedObservationId === row.id ? "contained" : "outlined"
                    }
                    color={
                      row.review_state === "confirmed"
                        ? "success"
                        : "primary"
                    }
                    onClick={() => linkObservation(row.id)}
                    aria-label={`Review ${row.observation_type.replaceAll("_", " ")}`}
                    sx={{
                      justifyContent: "space-between",
                      textTransform: "none",
                    }}
                  >
                    <span>{row.observation_type.replaceAll("_", " ")}</span>
                    <span>
                      {Math.round(row.confidence * 100)}% ·{" "}
                      {row.area_m2 == null
                        ? "unresolved"
                        : `${row.area_m2.toFixed(1)}m²`}
                    </span>
                  </Button>
                </li>
              ))
            ) : (
              <Alert component="li" severity="info">
                No observations match this layer and confidence threshold.
              </Alert>
            )}
          </Stack>
          {virtualized ? (
            <Typography variant="caption" color="text.secondary">
              Showing first 100 of {rows.length} matches. Narrow layer or
              confidence, or use paging below.
            </Typography>
          ) : null}
          <Drawer
            anchor="right"
            open={reviewOpen && Boolean(selected)}
            onClose={closeReview}
            PaperProps={{ sx: { width: { xs: "100%", sm: 420 }, p: 2 } }}
          >
            <ObservationReviewDrawer
              observation={selected}
              focusEvidence={focusEvidence}
              onClose={closeReview}
            />
          </Drawer>
        </Stack>
      )}
      {observations.data ? (
        <Stack
          direction="row"
          justifyContent="space-between"
          alignItems="center"
          flexWrap="wrap"
          useFlexGap
          spacing={1}
          aria-label="Observation page navigation"
        >
          <Typography variant="caption" color="text.secondary">
            Showing up to 500 observations in the current viewport page;
            use page navigation for large runs.
          </Typography>
          <Stack direction="row" spacing={1}>
            <Button
              size="small"
              variant="outlined"
              disabled={pageCursors.length === 1 || observations.isFetching}
              onClick={() =>
                setPageCursors((current) => current.slice(0, -1))
              }
            >
              Previous page
            </Button>
            <Button
              size="small"
              variant="outlined"
              disabled={!observations.data.next_cursor || observations.isFetching}
              onClick={() =>
                observations.data?.next_cursor &&
                setPageCursors((current) => [
                  ...current,
                  observations.data?.next_cursor as string,
                ])
              }
            >
              Next page
            </Button>
          </Stack>
        </Stack>
      ) : null}
    </>
  );
}
