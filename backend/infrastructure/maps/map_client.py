from __future__ import annotations

from collections.abc import Iterator

from backend.modules.flight.runtime.types import Coordinate


class MapClient:
    """Provider-independent route interpolation for flight planning."""

    def waypoints_between(
        self, start: Coordinate, end: Coordinate, steps: int = 5
    ) -> Iterator[Coordinate]:
        if steps <= 0:
            raise ValueError("steps must be > 0")
        dlat = (end.lat - start.lat) / steps
        dlon = (end.lon - start.lon) / steps
        for index in range(1, steps + 1):
            yield Coordinate(
                lat=start.lat + dlat * index,
                lon=start.lon + dlon * index,
                alt=end.alt,
            )
