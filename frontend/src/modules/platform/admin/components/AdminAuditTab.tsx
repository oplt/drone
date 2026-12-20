import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Alert,
  Button,
  Chip,
  CircularProgress,
  MenuItem,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  TextField,
} from "@mui/material";

import {
  fetchOperationalAudit,
  type OperationalAuditFilters,
} from "../api/adminApi";
import type { OperationalAuditResponse } from "../adminTypes";

const EMPTY_FILTERS: OperationalAuditFilters = {};

export function AdminAuditTab() {
  const [draft, setDraft] = useState(EMPTY_FILTERS);
  const [filters, setFilters] = useState(EMPTY_FILTERS);
  const query = useQuery({
    queryKey: ["admin-operational-audit", filters],
    queryFn: () => fetchOperationalAudit<OperationalAuditResponse>(filters),
  });
  const update = (key: keyof OperationalAuditFilters, value: string) =>
    setDraft((current) => ({ ...current, [key]: value || undefined }));

  return (
    <Stack spacing={2}>
      <Stack component="form" direction={{ xs: "column", lg: "row" }} spacing={1} onSubmit={(event) => { event.preventDefault(); setFilters(draft); }}>
        <TextField label="Organization ID" size="small" type="number" value={draft.orgId ?? ""} onChange={(event) => update("orgId", event.target.value)} />
        <TextField label="User ID" size="small" type="number" value={draft.userId ?? ""} onChange={(event) => update("userId", event.target.value)} />
        <TextField label="Action" size="small" value={draft.action ?? ""} onChange={(event) => update("action", event.target.value)} />
        <TextField label="Resource type" size="small" value={draft.resourceType ?? ""} onChange={(event) => update("resourceType", event.target.value)} />
        <TextField select label="Outcome" size="small" value={draft.outcome ?? ""} onChange={(event) => update("outcome", event.target.value)} sx={{ minWidth: 130 }}>
          <MenuItem value="">Any</MenuItem>
          <MenuItem value="success">Success</MenuItem>
          <MenuItem value="failure">Failure</MenuItem>
          <MenuItem value="denied">Denied</MenuItem>
        </TextField>
        <TextField label="From" size="small" type="datetime-local" value={draft.occurredFrom ?? ""} onChange={(event) => update("occurredFrom", event.target.value)} slotProps={{ inputLabel: { shrink: true } }} />
        <TextField label="To" size="small" type="datetime-local" value={draft.occurredTo ?? ""} onChange={(event) => update("occurredTo", event.target.value)} slotProps={{ inputLabel: { shrink: true } }} />
        <Button type="submit" variant="contained">Search</Button>
      </Stack>
      {query.isLoading && <CircularProgress aria-label="Loading audit events" />}
      {query.error && <Alert severity="error">Failed to search operational audit events</Alert>}
      {query.data && query.data.events.length === 0 && <Alert severity="info">No audit events match these filters.</Alert>}
      {!!query.data?.events.length && (
        <Table size="small" aria-label="Operational audit timeline">
          <TableHead><TableRow><TableCell>Time</TableCell><TableCell>Org</TableCell><TableCell>User</TableCell><TableCell>Action</TableCell><TableCell>Resource</TableCell><TableCell>Outcome</TableCell><TableCell>Source</TableCell></TableRow></TableHead>
          <TableBody>
            {query.data.events.map((event) => (
              <TableRow key={event.id} hover>
                <TableCell sx={{ whiteSpace: "nowrap" }}>{new Date(event.occurred_at).toLocaleString()}</TableCell>
                <TableCell>{event.org_id ?? "—"}</TableCell><TableCell>{event.actor_user_id ?? "—"}</TableCell>
                <TableCell>{event.action}</TableCell><TableCell>{event.resource_type}{event.resource_id ? ` · ${event.resource_id}` : ""}</TableCell>
                <TableCell><Chip size="small" label={event.outcome} color={event.outcome === "success" ? "success" : event.outcome === "denied" ? "warning" : "error"} /></TableCell>
                <TableCell>{event.source}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </Stack>
  );
}
