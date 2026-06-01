"""Shared data models.

The action set is intentionally tiny: forward / backward / turn_left /
turn_right / stop. ``unknown`` is the rejection marker the brain emits when it
cannot map an instruction to a safe motion.
"""

from __future__ import annotations

from dataclasses import dataclass


class Action:
    """Allowed motion actions (neutral, robot-agnostic vocabulary)."""

    FORWARD = "forward"
    BACKWARD = "backward"
    TURN_LEFT = "turn_left"
    TURN_RIGHT = "turn_right"
    STOP = "stop"
    UNKNOWN = "unknown"


# Actions the executor is willing to run. ``unknown`` is deliberately excluded.
ALLOWED = {
    Action.FORWARD,
    Action.BACKWARD,
    Action.TURN_LEFT,
    Action.TURN_RIGHT,
    Action.STOP,
}


@dataclass
class Command:
    """A single parsed motion command."""

    action: str
    duration: float = 0.0
    confidence: float = 0.0


@dataclass
class MissionResult:
    """Outcome of executing a command sequence, returned to the interaction layer."""

    ok: bool
    message: str
    executed: int = 0
