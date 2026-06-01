"""Abstract motion adapter (the body interface).

Keep this interface minimal so the same brain/executor can drive a real ROS
base, a mock, or some other backend. The executor never touches ROS directly.
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Optional


class MotionAdapter(ABC):
    """Minimal velocity + status interface for a mobile base."""

    @abstractmethod
    def connect(self) -> None:
        """Prepare the adapter (open publishers/subscribers, etc.)."""

    @abstractmethod
    def disconnect(self) -> None:
        """Release resources."""

    @abstractmethod
    def publish_velocity(self, linear_x: float, angular_z: float) -> None:
        """Send one velocity command (only forward/back and yaw are used)."""

    def stop(self) -> None:
        """Bring the base to a halt by sending a few zero-velocity frames."""
        for _ in range(5):
            self.publish_velocity(0.0, 0.0)
            time.sleep(0.02)

    @abstractmethod
    def get_status(self) -> Optional[dict]:
        """Return base health as a dict, or None when unknown.

        Expected keys: ``emergency_stop`` (bool), ``odom_ok`` (bool),
        ``fresh`` (bool — status recent enough to trust).
        """
