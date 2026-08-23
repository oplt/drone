# Agriculture API contract v1

All `/agriculture` responses carry `X-Agriculture-Schema-Version: agriculture.v1`.
Successful resources use typed OpenAPI schemas; cursor lists use the stable envelope
`{schema_version, items, next_cursor, total}`. Errors use the application envelope
`{error: {code, message, details}, request_id}` with machine-readable codes.

Queued mission starts, analysis work, replays and comparisons return HTTP 202.
Immutable layers and signed artifacts return quoted ETags and private immutable cache
headers. Clients must send `Idempotency-Key` for telemetry batches; manifest ingestion
includes an idempotency key and canonical JSON SHA-256 checksum in its body.

Compatibility aliases remain available (`/flights/{id}/compare`,
`/flights/{id}/comparisons`, and `/fields/{id}/temporal-timeline`) while clients move
to field-scoped comparisons and `/comparisons/{id}` resources.

Phase 11 field evolution is available at `GET /agriculture/fields/{field_id}/evolution`.
It rolls comparable repeat flights into weed-pressure, stand-gap, and anomaly series,
cites capture/model provenance, and compares approved intervention zones against
follow-up flights. Incompatible model/sensor/calibration pairs are listed as gaps and
never presented as exact change. Outputs are candidate geospatial-temporal summaries,
not agronomic diagnoses.

Phase 11 also exposes crop/program solution packs (`GET /agriculture/solution-packs`,
`PUT /agriculture/fields/{field_id}/solution-pack`), intervention-outcome learning
(`GET`/`POST .../outcome-learning[/refresh]`, never auto-retrain), offline sync with
explicit conflicts (`POST /agriculture/sync`), and governed closed-loop status plus
digital-only execution (`GET .../closed-loop`, `POST /agriculture/closed-loop/actions/{id}/execute`).
Closed-loop execute records authorization only; it never actuates drones or sprayers.

Operational findings cite `finding_provenance.v1` from review evidence,
report exports, temporal comparison uncertainty, ranked findings, and
agent recommendation observation refs. Citations include source flight,
media, timestamp/frame, geolocation, model version/checksum, inference
profile, aggregation version, and reviewer decision. The citation is
assembled on read and does not require a stored-schema migration.

Request examples are published in the OpenAPI component schemas for telemetry,
media, manifests, comparison, review and export payloads. Mission-start payloads reuse
the documented `MissionCreateIn` schema.

Phase 5 analytics add a research-only crop/weed segmentation evaluation endpoint
at `/analysis-runs/{run_id}/analytics/segmentation-experiment`. Operational
stand-gap, plant-spacing, and weed-density outputs use the existing immutable
layer and observation contracts. Calibrated fusion accepts `ndvi`, `gndvi`, and
`ndre`; thermal results require ambient environmental context. The full safety
and applicability rules are documented in `docs/agriculture-analytics-phase5.md`.

Phase 6 lifecycle streams are available at
`GET /agriculture/analysis-runs/{run_id}/events` and
`GET /vision/projects/{project_id}/training-events`. They use `text/event-stream`,
durable numeric event IDs, browser `Last-Event-ID` replay, and organization scope
(or creator scope for non-organization resources). Clients must retain polling as
a fallback. Analysis execution uses versioned, independently replayable Celery
stages; export creation returns HTTP 202 with a queued `ExportOut`, and clients
observe it until `ready` or `failed`. Queue and worker guidance is documented in
`docs/agriculture-stage-scaling.md`.
