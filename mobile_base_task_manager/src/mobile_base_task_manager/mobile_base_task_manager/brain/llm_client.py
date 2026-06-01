"""OpenAI-compatible LLM client.

Parses a natural-language instruction into a JSON object holding a *list* of
motion commands. The system prompt restricts output to the five neutral actions
and keeps durations short and safe.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from typing import Any, Dict

from mobile_base_task_manager.config import LLMConfig


SYSTEM_PROMPT = """You are a motion command parser for a mobile base.
Return only one JSON object. Do not return markdown or explanations.
Allowed actions are: forward, backward, turn_left, turn_right, stop, unknown.
Use turn_left/turn_right for left/right because this base cannot move sideways.
The user may ask for several motions in sequence; return them in order.
Do not output speed, ROS topics, or code.
Each duration must be between 0.0 and 1.0 seconds.
If a command is unsafe, unclear, or not a short motion command, use action "unknown".
If the user asks to keep moving, run fast, rush, disable safety, or ignore
obstacles, use action "unknown".
JSON schema:
{"commands":[{"action":"forward|backward|turn_left|turn_right|stop|unknown","duration":0.0,"confidence":0.0}]}
"""


class LLMClient:
    """Thin HTTP client for an OpenAI-compatible chat completions endpoint."""

    def __init__(self, config: LLMConfig):
        self._config = config

    @property
    def available(self) -> bool:
        return bool(self._config.api_key)

    def parse(self, text: str) -> Dict[str, Any]:
        """Call the API and return the parsed JSON object."""
        if not self.available:
            raise RuntimeError(
                "Set MOBILE_BASE_LLM_API_KEY or OPENAI_API_KEY to use the LLM parser."
            )

        body = {
            "model": self._config.model,
            "temperature": 0.0,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": text},
            ],
        }
        url = self._config.base_url.rstrip("/") + "/chat/completions"
        request = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self._config.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(request, timeout=self._config.timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"LLM API HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"LLM API request failed: {exc}") from exc

        content = payload["choices"][0]["message"]["content"]
        return self._load_json(content)

    @staticmethod
    def _load_json(content: str) -> Dict[str, Any]:
        content = content.strip()
        if content.startswith("```"):
            content = re.sub(r"^```(?:json)?\s*", "", content)
            content = re.sub(r"\s*```$", "", content)
        data = json.loads(content)
        if not isinstance(data, dict):
            raise ValueError("LLM output is not a JSON object.")
        return data
