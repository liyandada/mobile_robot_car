"""Command parser (the brain).

Turns a natural-language line into an ordered list of :class:`Command`.
Uses the LLM when an API key is configured, otherwise falls back to a small
keyword matcher so the system still works offline. The parser only *understands*
the request — all safety validation happens in the executor.
"""

from __future__ import annotations

import re
from typing import List

from mobile_base_task_manager.brain.llm_client import LLMClient
from mobile_base_task_manager.config import Config
from mobile_base_task_manager.core.models import Action, Command


# Keyword table for the offline fallback. Order within each list does not
# matter; the action priority below decides ties within one segment.
_KEYWORDS = {
    Action.STOP: ["停止", "停下", "停车", "停", "stop", "halt"],
    Action.BACKWARD: ["后退", "向后", "往后", "倒退", "backward", "back"],
    Action.FORWARD: ["前进", "向前", "往前", "forward", "go"],
    Action.TURN_LEFT: ["左转", "向左", "往左", "turn left", "left", "左"],
    Action.TURN_RIGHT: ["右转", "向右", "往右", "turn right", "right", "右"],
}

# Checked in this order so e.g. "停止" wins over a stray "止", and "后退"
# is considered before "前进" when both somehow appear.
_PRIORITY = [
    Action.STOP,
    Action.BACKWARD,
    Action.FORWARD,
    Action.TURN_LEFT,
    Action.TURN_RIGHT,
]

# Sequence separators: "然后" / "再" / "接着" and common punctuation.
_SPLIT = re.compile(r"然后|接着|再|[,，;；、]|\band\b")

_FALLBACK_DURATION = 0.5
_FALLBACK_CONFIDENCE = 0.9


class CommandParser:
    """Parse user text into a list of motion commands."""

    def __init__(self, config: Config, llm: LLMClient | None = None):
        self._config = config
        self._llm = llm if llm is not None else LLMClient(config.llm)

    @property
    def uses_llm(self) -> bool:
        return self._llm.available

    def parse(self, text: str) -> List[Command]:
        text = (text or "").strip()
        if not text:
            return []
        if self._llm.available:
            return self._parse_with_llm(text)
        return self._parse_with_rules(text)

    # -- LLM path ---------------------------------------------------------
    def _parse_with_llm(self, text: str) -> List[Command]:
        data = self._llm.parse(text)
        raw = data.get("commands")
        if not isinstance(raw, list):
            raise ValueError("LLM output missing 'commands' list.")

        commands: List[Command] = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            commands.append(
                Command(
                    action=str(item.get("action", Action.UNKNOWN)).strip(),
                    duration=self._as_float(item.get("duration", 0.0)),
                    confidence=self._as_float(item.get("confidence", 0.0)),
                )
            )
        return commands

    # -- Rule fallback ----------------------------------------------------
    def _parse_with_rules(self, text: str) -> List[Command]:
        commands: List[Command] = []
        for segment in _SPLIT.split(text):
            action = self._match_action(segment)
            if action is None:
                continue
            duration = 0.0 if action == Action.STOP else _FALLBACK_DURATION
            commands.append(
                Command(
                    action=action,
                    duration=duration,
                    confidence=_FALLBACK_CONFIDENCE,
                )
            )
        return commands

    @staticmethod
    def _match_action(segment: str) -> str | None:
        text = segment.strip().lower()
        if not text:
            return None
        for action in _PRIORITY:
            for keyword in _KEYWORDS[action]:
                if keyword.lower() in text:
                    return action
        return None

    @staticmethod
    def _as_float(value) -> float:
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0.0
