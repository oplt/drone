"""Provider-independent route interpolation and explicit elevation dependency."""

import pytest

from backend.infrastructure.maps.map_client import MapClient
from backend.modules.flight.missions.planning.terrain_follow import elevations_for_path_m
from backend.modules.flight.runtime.types import Coordinate


def test_waypoint_interpolation_keeps_destination_altitude():
    client = MapClient()
    start = Coordinate(lat=50.0, lon=4.0, alt=20)
    end = Coordinate(lat=50.02, lon=4.04, alt=30)
    points = list(client.waypoints_between(start, end, steps=2))
    assert points[0].lat == pytest.approx(50.01)
    assert points[0].lon == pytest.approx(4.02)
    assert points[1].lat == pytest.approx(50.02)
    assert points[1].lon == pytest.approx(4.04)
    assert [p.alt for p in points] == [30, 30]


@pytest.mark.asyncio
async def test_terrain_follow_requires_an_elevation_source():
    with pytest.raises(RuntimeError, match="No elevation provider"):
        await elevations_for_path_m(
            maps_client=MapClient(), path=[Coordinate(lat=50, lon=4)]
        )
