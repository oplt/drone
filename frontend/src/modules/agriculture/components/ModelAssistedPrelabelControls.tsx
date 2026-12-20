import { useMemo, useState } from "react";
import { Alert, Button, MenuItem, Stack, TextField, Typography } from "@mui/material";
import { useMutation } from "@tanstack/react-query";
import { createVisionPrelabels, getVisionPrelabelJob } from "../workflows/vision/visionApi";
import { useVisionModels } from "../hooks/useVisionModels";

const wait = (milliseconds: number) =>
  new Promise<void>((resolve) => window.setTimeout(resolve, milliseconds));

export function ModelAssistedPrelabelControls({
  imageId,
  projectId,
  disabled,
  onComplete,
}: {
  imageId: string;
  projectId: string;
  disabled: boolean;
  onComplete: () => Promise<void>;
}) {
  const models = useVisionModels();
  const eligible = useMemo(
    () =>
      (models.data ?? []).filter(
        (model) =>
          model.project_id === projectId &&
          ["candidate", "production"].includes(model.status),
      ),
    [models.data, projectId],
  );
  const [preferredModelVersionId, setPreferredModelVersionId] = useState("");
  const modelVersionId = eligible.some((model) => model.id === preferredModelVersionId)
    ? preferredModelVersionId
    : eligible[0]?.id ?? "";
  const generate = useMutation({
    mutationFn: async () => {
      let job = await createVisionPrelabels(imageId, {
        model_version_id: modelVersionId,
      });
      for (let attempt = 0; attempt < 600 && ["queued", "running"].includes(job.status); attempt += 1) {
        await wait(1000);
        job = await getVisionPrelabelJob(job.id);
      }
      if (job.status !== "completed") {
        throw new Error(job.error || "Model suggestions did not complete in time");
      }
      return job;
    },
    onSuccess: onComplete,
  });
  const selected = eligible.find((model) => model.id === modelVersionId);
  return (
    <Stack spacing={1} sx={{ px: 1.5, py: 1, borderBottom: 1, borderColor: "divider" }}>
      <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap" useFlexGap>
        <Typography variant="overline">Model-assisted labeling</Typography>
        <TextField
          select
          size="small"
          label="Eligible model"
          value={modelVersionId}
          onChange={(event) => setPreferredModelVersionId(event.target.value)}
          disabled={disabled || generate.isPending || eligible.length === 0}
          sx={{ minWidth: 240 }}
        >
          {eligible.map((model) => (
            <MenuItem key={model.id} value={model.id}>
              {model.name} v{model.version} · {model.status}
            </MenuItem>
          ))}
        </TextField>
        <Button
          variant="outlined"
          disabled={disabled || generate.isPending || !modelVersionId}
          onClick={() => generate.mutate()}
        >
          {generate.isPending ? "Generating suggestions…" : "Suggest boxes"}
        </Button>
        {selected ? (
          <Typography variant="caption" color="text.secondary">
            Suggestions remain unreviewed until you explicitly confirm this image.
          </Typography>
        ) : null}
      </Stack>
      {eligible.length === 0 && !models.isLoading ? (
        <Alert severity="info">No candidate or production model is available for this project.</Alert>
      ) : null}
      {generate.isError ? <Alert severity="error">{generate.error.message}</Alert> : null}
      {generate.data ? (
        <Alert severity="success" role="status">
          Added {generate.data.proposal_count} model suggestion{generate.data.proposal_count === 1 ? "" : "s"}. Review, edit, or delete each box before confirming.
        </Alert>
      ) : null}
    </Stack>
  );
}
