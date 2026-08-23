import { Alert, Button, Stack, Typography } from "@mui/material";
import { useEffect, useState } from "react";
import { useBrowserOnline } from "../hooks/useBrowserOnline";
import { syncAgricultureOps } from "../workflows/phase11/api";
import {
  listOutbox,
  removeOutbox,
  replaceSyncConflicts,
} from "../workflows/phase11/offlineStore";
import { useAgricultureOutbox } from "../workflows/phase11/hooks";

export function AgricultureOfflineSyncBar() {
  const online = useBrowserOnline();
  const { ops, conflicts } = useAgricultureOutbox();
  const [pending, setPending] = useState(false);

  async function flush(): Promise<void> {
    if (!ops.length || pending) return;
    setPending(true);
    try {
      const result = await syncAgricultureOps(ops);
      removeOutbox([
        ...result.applied,
        ...result.conflicts.map((item) => item.op_id),
      ]);
      replaceSyncConflicts(result.conflicts);
    } finally {
      setPending(false);
    }
  }

  useEffect(() => {
    if (online && ops.length) void flush();
    // Flush when connectivity returns; manual retry remains on the button.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [online, ops.length]);

  if (!ops.length && !conflicts.length && online) return null;

  return (
    <Alert
      severity={conflicts.length ? "warning" : online ? "info" : "warning"}
      role="status"
      action={
        online && ops.length ? (
          <Button size="small" onClick={() => void flush()} disabled={pending}>
            Sync now
          </Button>
        ) : undefined
      }
      sx={{ borderRadius: 0 }}
    >
      <Stack spacing={0.25}>
        {!online ? (
          <Typography variant="body2">
            Offline. Review and zone actions stay queued.
          </Typography>
        ) : null}
        {ops.length ? (
          <Typography variant="body2">
            {ops.length} queued field action{ops.length === 1 ? "" : "s"}.
          </Typography>
        ) : null}
        {conflicts.map((item) => (
          <Typography key={item.op_id} variant="caption">
            Sync conflict on {item.kind.replaceAll("_", " ")} {item.target_id}:{" "}
            {item.reason.replaceAll("_", " ")}.
          </Typography>
        ))}
      </Stack>
    </Alert>
  );
}
