export const ADMIN_ROLES = [
  "admin",
  "org_admin",
  "ops_manager",
  "pilot",
  "viewer",
  "operator",
] as const;

export const ADMIN_TABS = [
  "Users",
  "Organizations",
  "Usage",
  "Audit",
  "Mapping Jobs",
  "Export Jobs",
  "Worker Health",
  "Diagnostics",
] as const;

export type AdminUser = {
  id: number;
  email: string;
  role: string;
  org_id: number | null;
  full_name: string | null;
  created_at: string;
};

export type AdminUsersResponse = {
  users: AdminUser[];
};

export type AdminOrganization = {
  id: number;
  name: string;
  slug: string;
  user_count: number;
  created_at: string;
};

export type AdminOrganizationsResponse = {
  organizations: AdminOrganization[];
};

export type AdminMappingJob = {
  id: number;
  field_id: number;
  status: string;
  progress: number;
  created_at: string;
  finished_at: string | null;
};

export type AdminMappingJobsResponse = {
  jobs: AdminMappingJob[];
};

export type AdminExportJob = {
  id: number;
  org_id: number | null;
  flight_id: string;
  status: string;
  download_url: string | null;
  created_at: string;
};

export type AdminExportJobsResponse = {
  jobs: AdminExportJob[];
};

export type AdminWorkerHealthResponse = {
  error?: string;
  workers?: string[];
  active_tasks?: Record<string, number>;
  reserved_tasks?: Record<string, number>;
  total_active?: number;
};

export type AdminComputeUsage = {
  org_id: number;
  organization_name?: string | null;
  active_analyses: number;
  active_training_jobs: number;
  analyses_this_month: number;
  media_processed_this_month: number;
  gpu_minutes_today: number;
  gpu_minutes_this_month: number;
  training_minutes_this_month: number;
  storage_bytes: number;
  exports_this_month: number;
  api_requests_this_minute: number;
  api_requests_this_month: number;
  queued_requests: number;
};

export type AdminComputeOverview = {
  usage: AdminComputeUsage[];
  page: number;
  page_size: number;
  total_organizations: number;
};

export type OperationalAuditEvent = {
  id: string;
  org_id: number | null;
  actor_user_id: number | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  outcome: "success" | "failure" | "denied";
  source: string;
  metadata: Record<string, unknown>;
  occurred_at: string;
};

export type OperationalAuditResponse = {
  events: OperationalAuditEvent[];
  limit: number;
};
