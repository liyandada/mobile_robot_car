"""ROS 2 motion adapter.

Publishes Twist to the command topic (``/auto/cmd_vel`` by default) and tracks
the latest SystemStatus from the control layer for safety gating.
"""

from __future__ import annotations

import time
from typing import Optional

from geometry_msgs.msg import Twist
from mobile_base_interfaces.msg import SystemStatus
from rclpy.node import Node

from mobile_base_task_manager.adapters.base import MotionAdapter
from mobile_base_task_manager.config import Config


class RosMotionAdapter(MotionAdapter):
    """Drive a real mobile base over ROS 2 topics."""

    def __init__(self, node: Node, config: Config):
        self._node = node
        self._config = config
        self._cmd_pub = None
        self._status_sub = None
        self._latest_status: Optional[SystemStatus] = None
        self._latest_status_time: Optional[float] = None

    def connect(self) -> None:
        self._cmd_pub = self._node.create_publisher(
            Twist, self._config.topics.command_topic, 10
        )
        self._status_sub = self._node.create_subscription(
            SystemStatus,
            self._config.topics.status_topic,
            self._on_status,
            10,
        )

    def disconnect(self) -> None:
        # Node teardown destroys publishers/subscriptions; just stop the base.
        if self._cmd_pub is not None:
            self.stop()

    def _on_status(self, msg: SystemStatus) -> None:
        self._latest_status = msg
        self._latest_status_time = time.monotonic()

    def publish_velocity(self, linear_x: float, angular_z: float) -> None:
        if self._cmd_pub is None:
            return
        twist = Twist()
        twist.linear.x = float(linear_x)
        twist.angular.z = float(angular_z)
        self._cmd_pub.publish(twist)

    def get_status(self) -> Optional[dict]:
        if self._latest_status is None or self._latest_status_time is None:
            return None
        age = time.monotonic() - self._latest_status_time
        return {
            "emergency_stop": bool(self._latest_status.emergency_stop),
            "odom_ok": bool(self._latest_status.odom_ok),
            "fresh": age <= self._config.safety.status_timeout,
            "age": age,
        }
