"""Motion executor (the cerebellum).

Validates each command, gates motion on base status, then runs the sequence one
command at a time: hold the velocity for the (clamped) duration, then stop.
Timed motion is synchronous, so there is no event bus — progress is reported via
an optional callback.
"""

from __future__ import annotations

import time
from typing import Callable, List, Optional

from mobile_base_task_manager.adapters.base import MotionAdapter
from mobile_base_task_manager.config import Config
from mobile_base_task_manager.core.models import ALLOWED, Action, Command, MissionResult


ProgressCallback = Callable[[str], None]


class MotionExecutor:
    """Run a list of commands with local safety checks."""

    def __init__(
        self,
        adapter: MotionAdapter,
        config: Config,
        on_progress: Optional[ProgressCallback] = None,
    ):
        self._adapter = adapter
        self._config = config
        self._on_progress = on_progress

    def _report(self, message: str) -> None:
        if self._on_progress is not None:
            self._on_progress(message)

    def stop(self) -> None:
        """Halt the base immediately (used on errors and on exit)."""
        self._adapter.stop()

    def run_mission(self, commands: List[Command]) -> MissionResult:
        if not commands:
            return MissionResult(False, "no command parsed")

        # Reject the whole mission if any command is invalid.
        validated: List[Command] = []
        for command in commands:
            ok, reason, clamped = self._validate(command)
            if not ok:
                self._adapter.stop()
                return MissionResult(False, reason)
            validated.append(clamped)

        # Safety gate: only check once, before the first motion.
        if any(c.action != Action.STOP for c in validated):
            ok, reason = self._check_status()
            if not ok:
                self._adapter.stop()
                return MissionResult(False, reason)

        executed = 0
        for command in validated:
            self._execute_one(command)
            executed += 1

        return MissionResult(True, f"executed {executed} command(s)", executed)

    # -- validation -------------------------------------------------------
    def _validate(self, command: Command):
        action = command.action
        if action not in ALLOWED:
            return False, f"rejected action: {action}", command
        if command.confidence < self._config.motion.min_confidence:
            return False, f"rejected low confidence: {command.confidence:.2f}", command

        if action == Action.STOP:
            duration = 0.0
        else:
            duration = max(0.05, min(command.duration, self._config.motion.max_duration))

        return True, "", Command(action, duration, command.confidence)

    def _check_status(self):
        if not self._config.safety.require_status_ok:
            return True, ""
        status = self._adapter.get_status()
        if status is None:
            return False, "no base status received; refusing motion"
        if not status.get("fresh", False):
            return False, "base status is stale; refusing motion"
        if status.get("emergency_stop", False):
            return False, "emergency stop active; refusing motion"
        if not status.get("odom_ok", False):
            return False, "odom not ok; refusing motion"
        return True, ""

    # -- execution --------------------------------------------------------
    def _execute_one(self, command: Command) -> None:
        if command.action == Action.STOP:
            self._report("stop")
            self._adapter.stop()
            return

        linear_x, angular_z = self._velocity_for(command.action)
        self._report(
            f"{command.action} for {command.duration:.2f}s "
            f"(linear.x={linear_x:.3f}, angular.z={angular_z:.3f})"
        )

        period = 1.0 / max(1.0, self._config.motion.publish_rate)
        deadline = time.monotonic() + command.duration
        while time.monotonic() < deadline:
            self._adapter.publish_velocity(linear_x, angular_z)
            time.sleep(period)
        self._adapter.stop()

    def _velocity_for(self, action: str):
        motion = self._config.motion
        if action == Action.FORWARD:
            return motion.forward_speed, 0.0
        if action == Action.BACKWARD:
            return -motion.backward_speed, 0.0
        if action == Action.TURN_LEFT:
            return 0.0, motion.turn_speed
        if action == Action.TURN_RIGHT:
            return 0.0, -motion.turn_speed
        return 0.0, 0.0
