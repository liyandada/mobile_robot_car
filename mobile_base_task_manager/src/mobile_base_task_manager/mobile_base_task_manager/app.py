"""Offline / mock entry point.

Wires config -> mock adapter -> parser -> executor -> terminal, with no ROS
dependency. Runs fully offline (rule-based parser) when no LLM key is set, or
uses the LLM when one is configured. Useful for validating parsing and the
command sequence without a robot.
"""

from __future__ import annotations

from mobile_base_task_manager.adapters.mock_adapter import MockMotionAdapter
from mobile_base_task_manager.brain.parser import CommandParser
from mobile_base_task_manager.config import Config
from mobile_base_task_manager.executor.motion_executor import MotionExecutor
from mobile_base_task_manager.interaction.terminal import TerminalChannel


def main() -> None:
    config = Config.from_env()

    adapter = MockMotionAdapter()
    adapter.connect()

    parser = CommandParser(config)
    executor = MotionExecutor(adapter, config, on_progress=lambda m: print(f"  -> {m}"))

    def on_exit() -> None:
        executor.stop()
        adapter.disconnect()

    TerminalChannel(parser, executor, on_exit=on_exit).run()


if __name__ == "__main__":
    main()
