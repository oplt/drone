import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { agricultureKeys } from "../queryKeys";
import {
  assignAgricultureSolutionPack,
  executeAgricultureClosedLoopAction,
  getAgricultureClosedLoop,
  getAgricultureOutcomeLearning,
  listAgricultureSolutionPacks,
  refreshAgricultureOutcomeLearning,
  syncAgricultureOps,
} from "./api";
import {
  listOutbox,
  listSyncConflicts,
  removeOutbox,
  replaceSyncConflicts,
  subscribeAgricultureOutbox,
} from "./offlineStore";

export function useAgricultureSolutionPacks() {
  return useQuery({
    queryKey: agricultureKeys.solutionPacks(),
    queryFn: listAgricultureSolutionPacks,
    staleTime: 60_000,
  });
}

export function useAssignAgricultureSolutionPack() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ fieldId, packId }: { fieldId: number; packId: string | null }) =>
      assignAgricultureSolutionPack(fieldId, packId),
    onSuccess: (result) => {
      void client.invalidateQueries({ queryKey: agricultureKeys.profile(result.field_id) });
      void client.invalidateQueries({ queryKey: agricultureKeys.solutionPacks() });
    },
  });
}

export function useAgricultureOutcomeLearning(fieldId: number | null) {
  return useQuery({
    queryKey: agricultureKeys.outcomeLearning(fieldId),
    queryFn: () => getAgricultureOutcomeLearning(fieldId as number),
    enabled: fieldId != null,
    staleTime: 15_000,
  });
}

export function useRefreshAgricultureOutcomeLearning() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (fieldId: number) => refreshAgricultureOutcomeLearning(fieldId),
    onSuccess: (payload) => {
      void client.invalidateQueries({
        queryKey: agricultureKeys.outcomeLearning(payload.field_id),
      });
    },
  });
}

export function useAgricultureClosedLoop(fieldId: number | null) {
  return useQuery({
    queryKey: agricultureKeys.closedLoop(fieldId),
    queryFn: () => getAgricultureClosedLoop(fieldId as number),
    enabled: fieldId != null,
    staleTime: 15_000,
  });
}

export function useExecuteAgricultureClosedLoop() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (actionId: string) => executeAgricultureClosedLoopAction(actionId),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: agricultureKeys.closedLoop(null).slice(0, 2) });
    },
  });
}

export function useAgricultureOutbox() {
  const [ops, setOps] = useState(listOutbox);
  const [conflicts, setConflicts] = useState(listSyncConflicts);
  useEffect(() => {
    return subscribeAgricultureOutbox(() => {
      setOps(listOutbox());
      setConflicts(listSyncConflicts());
    });
  }, []);
  return { ops, conflicts };
}

export function useFlushAgricultureOutbox() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      const ops = listOutbox();
      if (!ops.length) return { applied: [], conflicts: [], ignored: [] };
      const result = await syncAgricultureOps(ops);
      removeOutbox([...result.applied, ...result.conflicts.map((item) => item.op_id)]);
      replaceSyncConflicts(result.conflicts);
      return result;
    },
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: agricultureKeys.all });
    },
  });
}
