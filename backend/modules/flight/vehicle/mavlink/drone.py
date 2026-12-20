from __future__ import annotations

from backend.modules.flight.runtime.vehicle_port import DroneClient
from backend.modules.flight.vehicle.mavlink.commands import MavlinkCommandsMixin
from backend.modules.flight.vehicle.mavlink.connection import MavlinkConnectionMixin
from backend.modules.flight.vehicle.mavlink.heartbeat import MavlinkHeartbeatMixin
from backend.modules.flight.vehicle.mavlink.landing import MavlinkLandingMixin
from backend.modules.flight.vehicle.mavlink.local_control import MavlinkLocalControlMixin
from backend.modules.flight.vehicle.mavlink.navigation import MavlinkNavigationMixin
from backend.modules.flight.vehicle.mavlink.overlay import MavlinkOverlayMixin
from backend.modules.flight.vehicle.mavlink.takeoff import MavlinkTakeoffMixin
from backend.modules.flight.vehicle.mavlink.telemetry import MavlinkTelemetryMixin
from backend.modules.flight.vehicle.mavlink.waypoint_follow import MavlinkWaypointFollowMixin


class MavlinkDrone(
    MavlinkConnectionMixin,
    MavlinkOverlayMixin,
    MavlinkHeartbeatMixin,
    MavlinkTakeoffMixin,
    MavlinkNavigationMixin,
    MavlinkTelemetryMixin,
    MavlinkCommandsMixin,
    MavlinkWaypointFollowMixin,
    MavlinkLocalControlMixin,
    MavlinkLandingMixin,
    DroneClient,
):
    """Synchronous MAVLink SDK adapter.

    Methods intentionally remain blocking because DroneKit/PyMAVLink owns its
    polling model. Async services must invoke them through the shared
    ``run_blocking(..., boundary='mavlink')`` adapter.
    """
