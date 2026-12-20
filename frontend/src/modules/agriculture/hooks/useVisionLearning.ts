import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  dismissActiveLearningCandidates,
  getModelDriftFeedback,
  getModelReleaseGate,
  getVisionTrainingMetrics,
  listActiveLearningCandidates,
  materializeActiveLearningCandidates,
  reviewModelRelease,
  scoreActiveLearningRun,
  type ActiveLearningFilters,
} from "../workflows/vision/visionApi";
import { visionKeys } from "./visionQueryKeys";

export const useVisionTrainingMetrics = (runId: string | null) =>
  useQuery({
    queryKey: visionKeys.trainingMetrics(runId ?? ""),
    queryFn: () => getVisionTrainingMetrics(runId as string),
    enabled: Boolean(runId),
  });

export const useActiveLearningCandidates = (filters: ActiveLearningFilters) =>
  useQuery({
    queryKey: visionKeys.activeLearning(filters),
    queryFn: () => listActiveLearningCandidates(filters),
  });

export function useScoreActiveLearningRun() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: scoreActiveLearningRun,
    onSuccess: () =>
      client.invalidateQueries({ queryKey: ["vision", "active-learning"] }),
  });
}

export function useDismissActiveLearningCandidates() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: dismissActiveLearningCandidates,
    onSuccess: () =>
      client.invalidateQueries({ queryKey: ["vision", "active-learning"] }),
  });
}

export function useMaterializeActiveLearningCandidates() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: materializeActiveLearningCandidates,
    onSuccess: () =>
      Promise.all([
        client.invalidateQueries({ queryKey: ["vision", "active-learning"] }),
        client.invalidateQueries({ queryKey: visionKeys.datasetLists() }),
        client.invalidateQueries({ queryKey: visionKeys.projects() }),
      ]),
  });
}

export const useModelReleaseGate = (versionId: string | null) =>
  useQuery({
    queryKey: visionKeys.releaseGate(versionId ?? ""),
    queryFn: () => getModelReleaseGate(versionId as string),
    enabled: Boolean(versionId),
    retry: false,
  });

export function useReviewModelRelease() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({
      versionId,
      ...payload
    }: {
      versionId: string;
      approved: boolean;
      leakage_reviewed: boolean;
      note: string;
    }) => reviewModelRelease(versionId, payload),
    onSuccess: (gate) =>
      client.setQueryData(visionKeys.releaseGate(gate.model_version_id), gate),
  });
}

export const useModelDriftFeedback = (modelVersion: string | null) =>
  useQuery({
    queryKey: visionKeys.drift(modelVersion ?? ""),
    queryFn: () => getModelDriftFeedback(modelVersion as string),
    enabled: Boolean(modelVersion),
  });
