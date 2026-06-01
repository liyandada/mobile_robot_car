"""ROS 2 assembly entry point.

Mirrors the layered wiring of the offline app, but with the real ROS adapter:
declare parameters -> build Config -> RosMotionAdapter(node) -> parser ->
executor -> terminal (background thread). The node spins while the terminal
reads input; quitting the terminal shuts the node down.
"""

from __future__ import annotations

import threading

import rclpy
from rclpy.node import Node

from mobile_base_task_manager.adapters.ros_adapter import RosMotionAdapter
from mobile_base_task_manager.brain.parser import CommandParser
from mobile_base_task_manager.config import Config
from mobile_base_task_manager.executor.motion_executor import MotionExecutor
from mobile_base_task_manager.interaction.terminal import TerminalChannel


class MobileBaseTaskManagerNode(Node):
    """Owns the ROS adapter and drives the brain/executor/terminal stack."""

    def __init__(self):
        super().__init__("mobile_base_task_manager")

        config = self._load_config()
        self._adapter = RosMotionAdapter(self, config)
        self._adapter.connect()

        parser = CommandParser(config)
        self._executor = MotionExecutor(
            self._adapter,
            config,
            on_progress=lambda m: self.get_logger().info(m),
        )
        self._terminal = TerminalChannel(
            parser,
            self._executor,
            on_exit=self._request_shutdown,
            log=lambda m: self.get_logger().info(m),
        )
        self._terminal_thread = threading.Thread(target=self._terminal.run, daemon=True)

    def _load_config(self) -> Config:
        config = Config()

        # Topics
        config.topics.command_topic = self.declare_parameter(
            "command_topic", config.topics.command_topic
        ).value
        config.topics.status_topic = self.declare_parameter(
            "status_topic", config.topics.status_topic
        ).value

        # Motion
        config.motion.forward_speed = self.declare_parameter(
            "forward_speed", config.motion.forward_speed
        ).value
        config.motion.backward_speed = self.declare_parameter(
            "backward_speed", config.motion.backward_speed
        ).value
        config.motion.turn_speed = self.declare_parameter(
            "turn_speed", config.motion.turn_speed
        ).value
        config.motion.publish_rate = self.declare_parameter(
            "publish_rate", config.motion.publish_rate
        ).value
        config.motion.max_duration = self.declare_parameter(
            "max_duration", config.motion.max_duration
        ).value
        config.motion.min_confidence = self.declare_parameter(
            "min_confidence", config.motion.min_confidence
        ).value

        # Safety
        config.safety.require_status_ok = self.declare_parameter(
            "require_status_ok", config.safety.require_status_ok
        ).value
        config.safety.status_timeout = self.declare_parameter(
            "status_timeout", config.safety.status_timeout
        ).value

        # LLM credentials come from the environment, not ROS parameters.
        env = Config.from_env()
        config.llm = env.llm
        return config

    def start(self) -> None:
        self._terminal_thread.start()

    def _request_shutdown(self) -> None:
        self._executor.stop()
        if rclpy.ok():
            rclpy.shutdown()

    def stop(self) -> None:
        self._adapter.disconnect()


def main(args=None):
    rclpy.init(args=args)
    node = MobileBaseTaskManagerNode()
    node.start()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.stop()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
