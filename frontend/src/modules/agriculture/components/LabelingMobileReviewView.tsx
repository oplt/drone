import type { Dispatch, SetStateAction } from "react";
import { Alert, Box, Button, CircularProgress, Paper, Stack, Typography } from "@mui/material";
import type { NavigateFunction } from "react-router-dom";
import type { useLabelingPersistence } from "../hooks/useLabelingPersistence";
import type { VisionImage } from "../workflows/vision/visionTypes";
import { resolveVisionMediaUrl } from "../workflows/vision/visionApi";
import { AgricultureAccessibilityBoundary } from "./AgricultureAccessibilityBoundary";

type Labeling = Pick<
  ReturnType<typeof useLabelingPersistence>,
  "annotations" | "reviewed" | "persist" | "saveState" | "saveError"
>;

/** Phone-width review-only path: no draw canvas, just review + mark reviewed. */
export function LabelingMobileReviewView({
  items,
  activeIndex,
  setActiveIndex,
  pageOffset,
  imagesTotal,
  isLoading,
  labeling,
  navigate,
  datasetId,
  onRefetchImages,
}: {
  items: VisionImage[];
  activeIndex: number;
  setActiveIndex: Dispatch<SetStateAction<number>>;
  pageOffset: number;
  imagesTotal: number | undefined;
  isLoading: boolean;
  labeling: Labeling;
  navigate: NavigateFunction;
  datasetId: string;
  onRefetchImages: () => Promise<unknown>;
}) {
  const reviewImage = items[activeIndex] ?? null;
  const markReviewed = async () => {
    if (!reviewImage) return;
    await labeling.persist(labeling.annotations, !labeling.reviewed);
    await onRefetchImages();
  };
  return (
    <AgricultureAccessibilityBoundary component="div">
      <Stack spacing={2} sx={{ p: 2, pb: "calc(16px + env(safe-area-inset-bottom, 0px))" }}>
        <Alert severity="info">
          Drawing annotations needs a tablet or laptop. On phone you can review
          frames and mark them reviewed, then continue labeling on a larger display.
        </Alert>
        <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
          <Button
            variant="outlined"
            onClick={() => navigate("/dashboard/agriculture/vision-models")}
          >
            Back to vision projects
          </Button>
          <Button
            variant="text"
            href={`/dashboard/agriculture/vision-models/datasets/${datasetId}/label`}
            target="_blank"
            rel="noreferrer"
          >
            Open labeling on desktop
          </Button>
        </Stack>
        {isLoading ? (
          <CircularProgress aria-label="Loading review queue" />
        ) : items.length === 0 ? (
          <Alert severity="warning">No images in this dataset yet.</Alert>
        ) : (
          <Stack spacing={2}>
            {reviewImage ? (
              <Paper variant="outlined" sx={{ p: 1.5 }}>
                <Stack spacing={1.5}>
                  <Box
                    component="img"
                    src={resolveVisionMediaUrl(reviewImage.content_url)}
                    alt={`Frame ${pageOffset + activeIndex + 1}`}
                    sx={{
                      width: "100%",
                      maxHeight: 280,
                      objectFit: "contain",
                      borderRadius: 1,
                      bgcolor: "action.hover",
                    }}
                  />
                  <Typography variant="subtitle2">
                    Frame {pageOffset + activeIndex + 1} of {imagesTotal ?? items.length}
                    {labeling.reviewed ? " · reviewed" : " · pending review"}
                  </Typography>
                  <Stack direction="row" spacing={1}>
                    <Button
                      size="small"
                      variant="outlined"
                      disabled={activeIndex <= 0}
                      onClick={() => setActiveIndex((value) => Math.max(0, value - 1))}
                    >
                      Previous
                    </Button>
                    <Button
                      size="small"
                      variant="outlined"
                      disabled={activeIndex >= items.length - 1}
                      onClick={() =>
                        setActiveIndex((value) => Math.min(items.length - 1, value + 1))
                      }
                    >
                      Next
                    </Button>
                    <Button
                      size="small"
                      variant={labeling.reviewed ? "outlined" : "contained"}
                      color={labeling.reviewed ? "success" : "primary"}
                      disabled={labeling.saveState === "saving"}
                      onClick={() => void markReviewed()}
                      sx={{ ml: "auto", minHeight: 44 }}
                    >
                      {labeling.reviewed ? "Reviewed" : "Mark reviewed"}
                    </Button>
                  </Stack>
                  {labeling.saveError ? (
                    <Alert severity="error">{labeling.saveError}</Alert>
                  ) : null}
                </Stack>
              </Paper>
            ) : null}
            <Typography variant="caption" color="text.secondary">
              Review queue (tap to select)
            </Typography>
            <Stack
              direction="row"
              spacing={1}
              sx={{ overflowX: "auto", pb: 0.5 }}
              component="ul"
              aria-label="Dataset review queue"
            >
              {items.slice(0, 40).map((item, index) => (
                <Box
                  key={item.id}
                  component="li"
                  sx={{ listStyle: "none", m: 0, p: 0 }}
                >
                  <Button
                    onClick={() => setActiveIndex(index)}
                    aria-pressed={index === activeIndex}
                    aria-label={`Select frame ${pageOffset + index + 1}`}
                    sx={{
                      p: 0.5,
                      minWidth: 72,
                      border: "2px solid",
                      borderColor: index === activeIndex ? "primary.main" : "divider",
                      borderRadius: 1,
                    }}
                  >
                    <Box
                      component="img"
                      src={resolveVisionMediaUrl(item.content_url)}
                      alt=""
                      sx={{ width: 64, height: 64, objectFit: "cover", borderRadius: 0.75 }}
                    />
                  </Button>
                </Box>
              ))}
            </Stack>
          </Stack>
        )}
      </Stack>
    </AgricultureAccessibilityBoundary>
  );
}
