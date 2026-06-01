"""Terminal channel.

Reads natural-language lines, hands them to the parser, then to the executor,
and prints the outcome. Loops until the user types q/quit/exit or sends EOF.
"""

from __future__ import annotations

from typing import Callable, Optional

from mobile_base_task_manager.brain.parser import CommandParser
from mobile_base_task_manager.executor.motion_executor import MotionExecutor


_QUIT_WORDS = {"q", "quit", "exit", "退出"}
_PROMPT = "mobile_base> "


class TerminalChannel:
    """Drive parse -> execute from command-line input."""

    def __init__(
        self,
        parser: CommandParser,
        executor: MotionExecutor,
        on_exit: Optional[Callable[[], None]] = None,
        log: Callable[[str], None] = print,
    ):
        self._parser = parser
        self._executor = executor
        self._on_exit = on_exit
        self._log = log

    def run(self) -> None:
        mode = "LLM" if self._parser.uses_llm else "rule-based"
        self._log(f"Task manager ready ({mode} parser). Type q to quit.")
        while True:
            try:
                text = input(_PROMPT).strip()
            except EOFError:
                break

            if not text:
                continue
            if text.lower() in _QUIT_WORDS:
                break

            try:
                commands = self._parser.parse(text)
            except Exception as exc:  # parsing/LLM failure -> stay safe
                self._log(f"parse error: {exc}")
                self._executor.stop()
                continue

            if not commands:
                self._log("no motion command recognized")
                continue

            self._log("parsed: " + ", ".join(self._describe(c) for c in commands))
            result = self._executor.run_mission(commands)
            self._log(("OK: " if result.ok else "rejected: ") + result.message)

        self._log("stopping base and exiting")
        if self._on_exit is not None:
            self._on_exit()

    @staticmethod
    def _describe(command) -> str:
        if command.action == "stop":
            return "stop"
        return f"{command.action}({command.duration:.2f}s)"
