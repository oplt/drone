import { Stack, Typography } from "@mui/material";
import type { AgricultureFindingProvenance } from "../workflows/review/types";

export function AgricultureProvenanceCitation({
  citation,
  variant = "technical",
}: {
  citation?: AgricultureFindingProvenance | null;
  variant?: "technical" | "operator";
}) {
  if (!citation) return null;
  if (variant === "operator") {
    const time =
      citation.timestamp_seconds == null
        ? null
        : `${Math.round(citation.timestamp_seconds)}s into flight video`;
    return (
      <Typography variant="caption" color="text.secondary" aria-label="Evidence source">
        {time ? `Video ${time}` : "Video evidence available"}
        {citation.geolocation.georef_status === "resolved" ? " · mapped on field" : " · location pending"}
      </Typography>
    );
  }
  const decision = citation.reviewer_decision;
  const frame =
    citation.frame_index == null ? "no frame" : `frame ${citation.frame_index}`;
  const time =
    citation.timestamp_seconds == null
      ? "no timestamp"
      : `${citation.timestamp_seconds.toFixed(3)}s`;
  return (
    <Stack component="dl" spacing={0.25} aria-label="Finding provenance citation">
      <Typography variant="caption" color="text.secondary" component="div">
        Flight {citation.flight_id ?? "unknown"} · media{" "}
        {citation.media_id ?? "unknown"} · {time} · {frame}
      </Typography>
      <Typography variant="caption" color="text.secondary" component="div">
        Georef {citation.geolocation.georef_status ?? "unknown"} · model{" "}
        {citation.model_version ?? "unknown"}
        {citation.model_checksum ? ` · checksum ${citation.model_checksum}` : ""}
      </Typography>
      <Typography variant="caption" color="text.secondary" component="div">
        Profile {citation.aggregation_version ?? "unspecified"} · review{" "}
        {decision.review_state ?? "unreviewed"}
      </Typography>
    </Stack>
  );
}
