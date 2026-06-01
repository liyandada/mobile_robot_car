"""Mock motion adapter for offline testing (no ROS, no hardware).

Prints velocity commands and always reports a healthy base, so the brain and
executor can be exercised end-to-end without a robot.
"""

from __future__ import annotations

from typing import Optional

from mobile_base_task_manager.adapters.base import MotionAdapter


class MockMotionAdapter(MotionAdapter):
    """Simulated base that logs commands to stdout."""

    def connect(self) -> None:
        print("[mock] adapter connected")

    def disconnect(self) -> None:
        print("[mock] adapter disconnected")

    def publish_velocity(self, linear_x: float, angular_z: float) -> None:
        print(f"[mock] cmd_vel linear.x={linear_x:.3f} angular.z={angular_z:.3f}")

    def get_status(self) -> Optional[dict]:
        return {"emergency_stop": False, "odom_ok": True, "fresh": True, "age": 0.0}
