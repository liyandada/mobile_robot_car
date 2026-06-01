"""Configuration models for the task manager.

Defaults match the original ROS parameters. The ROS node fills a ``Config`` from
its declared parameters; the offline/mock entry uses :meth:`Config.from_env`.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass
class LLMConfig:
    """OpenAI-compatible LLM access. Empty api_key means rule-based fallback."""

    api_key: str = ""
    base_url: str = "https://api.openai.com/v1"
    model: str = "gpt-4o-mini"
    timeout: float = 20.0


@dataclass
class MotionConfig:
    """Speeds and limits for the five supported motions."""

    forward_speed: float = 0.15
    backward_speed: float = 0.10
    turn_speed: float = 0.5
    publish_rate: float = 20.0
    max_duration: float = 1.0
    min_confidence: float = 0.7


@dataclass
class SafetyConfig:
    """Pre-motion safety gating."""

    require_status_ok: bool = True
    status_timeout: float = 2.0


@dataclass
class TopicConfig:
    """ROS topics the adapter talks to."""

    command_topic: str = "/auto/cmd_vel"
    status_topic: str = "/system/status"


@dataclass
class Config:
    """Full task manager configuration."""

    llm: LLMConfig = field(default_factory=LLMConfig)
    motion: MotionConfig = field(default_factory=MotionConfig)
    safety: SafetyConfig = field(default_factory=SafetyConfig)
    topics: TopicConfig = field(default_factory=TopicConfig)

    @classmethod
    def from_env(cls) -> "Config":
        """Build a config from environment variables (used by the offline entry)."""
        config = cls()

        config.llm.api_key = (
            os.environ.get("MOBILE_BASE_LLM_API_KEY")
            or os.environ.get("OPENAI_API_KEY")
            or ""
        )
        config.llm.base_url = os.environ.get(
            "MOBILE_BASE_LLM_BASE_URL", config.llm.base_url
        )
        config.llm.model = os.environ.get("MOBILE_BASE_LLM_MODEL", config.llm.model)
        config.llm.timeout = float(
            os.environ.get("MOBILE_BASE_LLM_TIMEOUT", config.llm.timeout)
        )
        return config
