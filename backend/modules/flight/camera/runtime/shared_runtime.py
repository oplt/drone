from __future__ import annotations

from backend.modules.flight.camera.runtime.runtime_core import RuntimeCoreMixin
from backend.modules.flight.camera.runtime.runtime_frames import RuntimeFramesMixin
from backend.modules.flight.camera.runtime.runtime_lifecycle import RuntimeLifecycleMixin
from backend.modules.flight.camera.runtime.runtime_recording import RuntimeRecordingMixin
from backend.modules.flight.camera.runtime.runtime_source import RuntimeSourceMixin
from backend.modules.flight.camera.runtime.runtime_worker import RuntimeWorkerMixin


class SharedVideoRuntime(
    RuntimeCoreMixin,
    RuntimeSourceMixin,
    RuntimeLifecycleMixin,
    RuntimeFramesMixin,
    RuntimeWorkerMixin,
    RuntimeRecordingMixin,
):
    """Process-wide shared MJPEG video runtime for drone camera feeds."""


shared_video_runtime = SharedVideoRuntime()
