#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import tracemalloc
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class BenchmarkResult:
    checksum: str
    peak_bytes: int
    image_count: int


def _row(index: int, annotations_per_image: int) -> dict[str, Any]:
    return {
        "id": f"image-{index:08d}",
        "sha256": hashlib.sha256(f"image:{index}".encode()).hexdigest(),
        "split": ("train", "val", "test")[index % 3],
        "annotations": [
            {
                "class_id": f"class-{annotation % 5}",
                "x1": annotation * 2.0,
                "y1": annotation * 3.0,
                "x2": annotation * 2.0 + 20.0,
                "y2": annotation * 3.0 + 30.0,
            }
            for annotation in range(annotations_per_image)
        ],
    }


def _digest(rows: Iterable[dict[str, Any]]) -> str:
    digest = hashlib.sha256()
    for row in rows:
        digest.update(json.dumps(row, sort_keys=True, separators=(",", ":")).encode())
        digest.update(b"\n")
    return digest.hexdigest()


def measure_eager(image_count: int, annotations_per_image: int) -> BenchmarkResult:
    tracemalloc.start()
    rows = [_row(index, annotations_per_image) for index in range(image_count)]
    checksum = _digest(rows)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return BenchmarkResult(checksum=checksum, peak_bytes=peak, image_count=image_count)


def measure_paged(
    image_count: int, annotations_per_image: int, page_size: int
) -> BenchmarkResult:
    tracemalloc.start()
    digest = hashlib.sha256()
    for start in range(0, image_count, page_size):
        page = [
            _row(index, annotations_per_image)
            for index in range(start, min(image_count, start + page_size))
        ]
        for row in page:
            digest.update(json.dumps(row, sort_keys=True, separators=(",", ":")).encode())
            digest.update(b"\n")
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return BenchmarkResult(
        checksum=digest.hexdigest(), peak_bytes=peak, image_count=image_count
    )


def run_benchmark(
    *, image_count: int, annotations_per_image: int, page_size: int
) -> dict[str, Any]:
    eager = measure_eager(image_count, annotations_per_image)
    paged = measure_paged(image_count, annotations_per_image, page_size)
    if eager.checksum != paged.checksum:
        raise RuntimeError("Paged materialization changed the deterministic checksum")
    return {
        "fixture": {
            "image_count": image_count,
            "annotations_per_image": annotations_per_image,
            "page_size": page_size,
        },
        "before": {"strategy": "eager", "peak_bytes": eager.peak_bytes},
        "after": {"strategy": "keyset_paged", "peak_bytes": paged.peak_bytes},
        "peak_reduction_percent": round(
            (1 - paged.peak_bytes / max(1, eager.peak_bytes)) * 100, 2
        ),
        "checksum": eager.checksum,
        "checksum_preserved": True,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--images", type=int, default=10_000)
    parser.add_argument("--annotations", type=int, default=5)
    parser.add_argument("--page-size", type=int, default=200)
    args = parser.parse_args()
    result = run_benchmark(
        image_count=max(1, args.images),
        annotations_per_image=max(0, args.annotations),
        page_size=max(1, args.page_size),
    )
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
