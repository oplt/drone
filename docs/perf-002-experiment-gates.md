# PERF-002 experiment gates

PERF-002 keeps the validated OpenCV decoder family as the default and gates
decoder *replacement* and batch-inference experiments through runtime
environment variables.

Decode-stride (`opencv_seek` on the existing OpenCV sequential decoder) is
the shipped default. Do not replace the decoder (`ffmpeg_pipe` / `pyav`) or
enable batch inference (`N > 1`) without a reproducible PERF-001 baseline and
a parity-passing experiment report.

## How to run the harness

From the repository root:

```bash
python backend/scripts/benchmarks/run_video_analysis_benchmark.py \
  backend/scripts/benchmarks/video_analysis_manifest.example.json \
  --fixture \
  --baseline-label baseline \
  --experiment-label decode-stride \
  --output /tmp/video-analysis-benchmark.json
```

`--fixture` uses synthetic stage timings and detection counts from the manifest
so CI and local machines without a GPU can still produce machine-readable JSON
and exercise parity stubs (frames / classes / counts). Live GPU runs remain
opt-in and must use the same manifest fields: `model_hash`, `hardware`,
`frame_stride_seconds`, `confidence_threshold`, SAHI/tracking flags, and
`parity_tolerances`.

Inspect `comparison.improvement_percent` and `parity.passed` before changing
decoder replacement or batch size. Record the artifact path and decision in
this document when promoting a GO.

## Prerequisite

Capture the PERF-001 baseline on the same video corpus, hardware, model
artifact hash, confidence threshold, and frame stride before enabling a gate.
Record throughput, stage latency, selected frame indices/timestamps, detection
count, classes, confidence, and bounding boxes.

## Gates

- `VIDEO_ANALYSIS_DECODE_STRIDE_ENABLED=true` seeks directly to the canonical
  sampled frame indices instead of decoding intervening frames. This stays on
  the OpenCV decoder family (`opencv_sequential` maps to `opencv_seek`).
  **Default: `true`.** Set `false` to roll back to full sequential decode.
- `VIDEO_ANALYSIS_INFERENCE_BATCH_SIZE=N` enables bounded standard-detector
  batches when `N > 1`. SAHI and tracking remain unbatched.
  **Default: `1`.**
- `VIDEO_ANALYSIS_DEFER_LOW_CONFIDENCE_CROPS=true` retains the existing policy
  of writing crops only above the configured confidence threshold or for
  tracked detections. **Default: `true` (validated baseline crop policy).**
- `VIDEO_ANALYSIS_DECODER` selects the decoder implementation.
  **Default: `opencv_sequential`.** Do not ship `ffmpeg_pipe` or `pyav` as
  the default without a measured GO.

## Parity and rollback

Selected frame indices and derived timestamps must match exactly. Detection
class/count must match; confidence and box coordinates may differ only by
`1e-5` to account for runtime numeric variation. Evidence checksums must match
when detections match.

Rollback for decode-stride: set `VIDEO_ANALYSIS_DECODE_STRIDE_ENABLED=false`
and restart video-analysis workers. Decoder replacement and batch size remain
opt-in.

## Measured GO log

| Date | Experiment | Manifest / report | Parity | Decision | Notes |
|------|------------|-------------------|--------|----------|-------|
| 2026-08-23 | decode-stride on OpenCV | `backend/tests/test_p2_optimize_consolidate.py`, `backend/tests/test_media_frame_decoders.py` | pass (indices/timestamps) | GO (stride default on) | Improves current decoder; does not replace it. `ffmpeg_pipe` / `pyav` and batch `N>1` remain off. Live GPU confirmation still recommended. |
