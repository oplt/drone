import { useQuery } from "@tanstack/react-query";
import {
  Alert,
  CircularProgress,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
} from "@mui/material";

import { fetchAdminComputeOverview } from "../api/adminApi";
import type { AdminComputeOverview } from "../adminTypes";
import { formatAdminBytes } from "../utils/adminFormat";

export function AdminUsageTab() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["admin-organization-usage"],
    queryFn: () => fetchAdminComputeOverview<AdminComputeOverview>(),
    refetchInterval: 30_000,
  });

  if (isLoading) return <CircularProgress aria-label="Loading organization usage" />;
  if (error) return <Alert severity="error">Failed to load organization usage</Alert>;
  if (!data?.usage.length) return <Alert severity="info">No organization usage yet.</Alert>;

  return (
    <Table size="small" aria-label="Organization usage this month">
      <TableHead>
        <TableRow>
          <TableCell>Organization</TableCell>
          <TableCell>Storage</TableCell>
          <TableCell>Analyses</TableCell>
          <TableCell>Media</TableCell>
          <TableCell>GPU min</TableCell>
          <TableCell>Training min</TableCell>
          <TableCell>Exports</TableCell>
          <TableCell>API calls</TableCell>
        </TableRow>
      </TableHead>
      <TableBody>
        {data.usage.map((usage) => (
          <TableRow key={usage.org_id} hover>
            <TableCell>
              {usage.organization_name
                ? `${usage.organization_name} · ${usage.org_id}`
                : usage.org_id}
            </TableCell>
            <TableCell>{formatAdminBytes(usage.storage_bytes)}</TableCell>
            <TableCell>{usage.analyses_this_month}</TableCell>
            <TableCell>{usage.media_processed_this_month}</TableCell>
            <TableCell>{usage.gpu_minutes_this_month.toFixed(1)}</TableCell>
            <TableCell>{usage.training_minutes_this_month.toFixed(1)}</TableCell>
            <TableCell>{usage.exports_this_month}</TableCell>
            <TableCell>{usage.api_requests_this_month}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}
