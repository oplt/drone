import { httpRequest, resolveApiUrl } from "../../../../shared/api/httpClient";
import type {
  AnnotationInput,
  ExtractFramesResult,
  ModelEvaluation,
  VisionDataset,
  VisionImage,
  VisionImagePage,
  VisionModelVersion,
  VisionPrelabelJob,
  VisionProject,
  VisionTrainingRun,
  VisionUploadResult,
  ActiveLearningCandidate,
  ActiveLearningCandidatePage,
  CandidateMaterialization,
  ModelDriftFeedback,
  ReleaseGate,
  TrainingMetricSeries,
} from "./visionTypes";

export type CreateVisionProjectInput = {
  name: string;
  crop: string;
  description?: string;
  capability_id:
    | "object_detection"
    | "stand_count"
    | "weed_detection"
    | "crop_health"
    | "canopy_cover"
    | "row_detection"
    | "standing_water"
    | "fruit_counting"
    | "ripeness_classification";
  classes: Array<{ name: string }>;
};

export type StartTrainingInput = {
  dataset_id: string;
  base_model: "yolo26n.pt" | "yolo26s.pt";
  preset: "fast" | "balanced" | "high_accuracy";
};

export const listVisionProjects = () =>
  httpRequest<VisionProject[]>("/vision/projects");

export const createVisionProject = (payload: CreateVisionProjectInput) =>
  httpRequest<VisionProject>("/vision/projects", {
    method: "POST",
    body: payload,
  });

export const createVisionDataset = ({
  projectId,
  cloneFromDatasetId,
}: {
  projectId: string;
  cloneFromDatasetId?: string;
}) =>
  httpRequest<VisionDataset>(`/vision/projects/${projectId}/datasets`, {
    method: "POST",
    body: { clone_from_dataset_id: cloneFromDatasetId ?? null },
  });

export const listVisionDatasets = (projectId: string) =>
  httpRequest<VisionDataset[]>(`/vision/projects/${projectId}/datasets`);

export const getVisionDataset = (datasetId: string) =>
  httpRequest<VisionDataset>(`/vision/datasets/${datasetId}`);

export const listVisionImages = (datasetId: string, offset = 0, limit = 200) =>
  httpRequest<VisionImagePage>(
    `/vision/datasets/${datasetId}/images?offset=${offset}&limit=${limit}`,
  );

export const uploadVisionImages = (datasetId: string, files: File[]) => {
  const body = new FormData();
  files.forEach((file) => body.append("files", file));
  return httpRequest<VisionUploadResult>(
    `/vision/datasets/${datasetId}/images`,
    {
      method: "POST",
      body,
    },
  );
};

export const extractVisionFrames = (
  datasetId: string,
  payload: { video_id: string; interval_seconds: number; max_frames?: number },
) =>
  httpRequest<ExtractFramesResult>(
    `/vision/datasets/${datasetId}/extract-frames`,
    {
      method: "POST",
      body: payload,
    },
  );

export const saveVisionAnnotations = (
  imageId: string,
  annotations: AnnotationInput[],
  reviewed: boolean,
  expectedRevision: number,
) =>
  httpRequest<VisionImage>(`/vision/images/${imageId}/annotations`, {
    method: "PUT",
    body: { annotations, reviewed, expected_revision: expectedRevision },
  });

export const createVisionPrelabels = (
  imageId: string,
  payload: {
    model_version_id: string;
    confidence_threshold?: number;
    max_proposals?: number;
  },
) =>
  httpRequest<VisionPrelabelJob>(`/vision/images/${imageId}/prelabels`, {
    method: "POST",
    body: payload,
  });

export const getVisionPrelabelJob = (jobId: string) =>
  httpRequest<VisionPrelabelJob>(`/vision/prelabel-jobs/${jobId}`);

export const setVisionImageSelected = (imageId: string, selected: boolean) =>
  httpRequest<VisionImage>(`/vision/images/${imageId}`, {
    method: "PATCH",
    body: { selected },
  });

export const listVisionTrainingRuns = (projectId: string) =>
  httpRequest<VisionTrainingRun[]>(
    `/vision/projects/${projectId}/training-runs`,
  );

export const startVisionTraining = (
  projectId: string,
  payload: StartTrainingInput,
) =>
  httpRequest<VisionTrainingRun>(
    `/vision/projects/${projectId}/training-runs`,
    {
      method: "POST",
      body: payload,
    },
  );

export const getVisionTraining = (runId: string) =>
  httpRequest<VisionTrainingRun>(`/vision/training-runs/${runId}`);

export const getVisionTrainingMetrics = (runId: string) =>
  httpRequest<TrainingMetricSeries>(`/vision/training-runs/${runId}/metrics`);

export const cancelVisionTraining = (runId: string) =>
  httpRequest<VisionTrainingRun>(`/vision/training-runs/${runId}/cancel`, {
    method: "POST",
  });

export const listVisionModels = () =>
  httpRequest<VisionModelVersion[]>("/vision/models");

export const getModelEvaluation = (versionId: string) =>
  httpRequest<ModelEvaluation>(
    `/vision/model-versions/${versionId}/evaluation`,
  );

export const deployModelVersion = (
  versionId: string,
  payload?: { override?: boolean; reason?: string },
) =>
  httpRequest<VisionModelVersion>(
    `/vision/model-versions/${versionId}/deploy`,
    {
      method: "POST",
      body: payload,
    },
  );

export const archiveModelVersion = (versionId: string) =>
  httpRequest<VisionModelVersion>(
    `/vision/model-versions/${versionId}/archive`,
    {
      method: "POST",
    },
  );

export const resolveVisionMediaUrl = (path: string) => resolveApiUrl(path);

export type ActiveLearningFilters = {
  review_state?: string;
  reason?: string;
  observation_class?: string;
  model_version?: string;
  field_id?: number;
  created_from?: string;
  created_to?: string;
};

export const listActiveLearningCandidates = (
  filters: ActiveLearningFilters,
) => {
  const query = new URLSearchParams();
  Object.entries(filters).forEach(([key, value]) => {
    if (value !== undefined && value !== "") query.set(key, String(value));
  });
  return httpRequest<ActiveLearningCandidatePage>(
    `/vision/active-learning/candidates?${query.toString()}`,
  );
};

export const scoreActiveLearningRun = (runId: string) =>
  httpRequest<{
    source_run_id: string;
    scored: number;
    created: number;
    updated: number;
  }>(`/vision/active-learning/runs/${encodeURIComponent(runId)}/score`, {
    method: "POST",
  });

export const dismissActiveLearningCandidates = (payload: {
  candidate_ids: string[];
  reason: string;
  confirm_bulk: boolean;
}) =>
  httpRequest<ActiveLearningCandidate[]>(
    "/vision/active-learning/candidates/dismiss",
    { method: "POST", body: payload },
  );

export const materializeActiveLearningCandidates = (payload: {
  candidate_ids: string[];
  target_project_id: string;
  dataset_id?: string;
  clone_from_dataset_id?: string;
  confirm_bulk: boolean;
}) =>
  httpRequest<CandidateMaterialization>(
    "/vision/active-learning/candidates/materialize",
    { method: "POST", body: payload },
  );

export const getModelReleaseGate = (versionId: string) =>
  httpRequest<ReleaseGate>(`/vision/model-versions/${versionId}/release-gate`);

export const reviewModelRelease = (
  versionId: string,
  payload: { approved: boolean; leakage_reviewed: boolean; note: string },
) =>
  httpRequest<ReleaseGate>(
    `/vision/model-versions/${versionId}/release-review`,
    {
      method: "PUT",
      body: payload,
    },
  );

export const getModelDriftFeedback = (modelVersion: string) =>
  httpRequest<ModelDriftFeedback>(
    `/vision/active-learning/models/${encodeURIComponent(modelVersion)}/drift`,
  );
