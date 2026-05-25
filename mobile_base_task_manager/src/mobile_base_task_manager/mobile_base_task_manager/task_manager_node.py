#!/usr/bin/env python3
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request

import rclpy
from geometry_msgs.msg import Twist
from mobile_base_interfaces.msg import SystemStatus
from rclpy.node import Node


ALLOWED_ACTIONS = {
    "forward",
    "backward",
    "turn_left",
    "turn_right",
    "stop",
    "unknown",
}


SYSTEM_PROMPT = """You are a mobile robot command parser.
Return only one JSON object. Do not return markdown or explanations.
Allowed actions are: forward, backward, turn_left, turn_right, stop, unknown.
Use turn_left/turn_right for left/right because this robot cannot move sideways.
Do not output speed, ROS topics, or code.
If the command is unsafe, unclear, or not a short motion command, return unknown.
Duration must be between 0.0 and 1.0 seconds.
If the user asks to keep moving, run fast, rush, disable safety, or ignore obstacles, return unknown.
JSON schema:
{"action":"forward|backward|turn_left|turn_right|stop|unknown","duration":0.0,"confidence":0.0}
"""


class LlmClient:
    def __init__(self, node: Node):
        self.node = node
        self.api_key = os.environ.get("MOBILE_BASE_LLM_API_KEY") or os.environ.get("OPENAI_API_KEY")
        self.base_url = os.environ.get("MOBILE_BASE_LLM_BASE_URL", "https://api.openai.com/v1")
        self.model = os.environ.get("MOBILE_BASE_LLM_MODEL", "gpt-4o-mini")
        self.timeout = float(os.environ.get("MOBILE_BASE_LLM_TIMEOUT", "20.0"))

    def parse_command(self, text: str) -> dict:
        if not self.api_key:
            raise RuntimeError("Set MOBILE_BASE_LLM_API_KEY or OPENAI_API_KEY before running this node.")

        body = {
            "model": self.model,
            "temperature": 0.0,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": text},
            ],
        }
        url = self.base_url.rstrip("/") + "/chat/completions"
        request = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"LLM API HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"LLM API request failed: {exc}") from exc

        content = payload["choices"][0]["message"]["content"]
        return self._load_json(content)

    def _load_json(self, content: str) -> dict:
        content = content.strip()
        if content.startswith("```"):
            content = re.sub(r"^```(?:json)?\s*", "", content)
            content = re.sub(r"\s*```$", "", content)
        return json.loads(content)


class MobileBaseTaskManager(Node):
    def __init__(self):
        super().__init__("mobile_base_task_manager")
        self.declare_parameter("command_topic", "/auto/cmd_vel")
        self.declare_parameter("status_topic", "/system/status")
        self.declare_parameter("publish_rate", 20.0)
        self.declare_parameter("max_duration", 1.0)
        self.declare_parameter("min_confidence", 0.7)
        self.declare_parameter("forward_speed", 0.15)
        self.declare_parameter("backward_speed", 0.10)
        self.declare_parameter("turn_speed", 0.5)
        self.declare_parameter("status_timeout", 2.0)
        self.declare_parameter("require_status_ok", True)

        self.command_topic = self.get_parameter("command_topic").value
        self.status_topic = self.get_parameter("status_topic").value
        self.publish_rate = float(self.get_parameter("publish_rate").value)
        self.max_duration = float(self.get_parameter("max_duration").value)
        self.min_confidence = float(self.get_parameter("min_confidence").value)
        self.forward_speed = float(self.get_parameter("forward_speed").value)
        self.backward_speed = float(self.get_parameter("backward_speed").value)
        self.turn_speed = float(self.get_parameter("turn_speed").value)
        self.status_timeout = float(self.get_parameter("status_timeout").value)
        self.require_status_ok = bool(self.get_parameter("require_status_ok").value)

        self.cmd_pub = self.create_publisher(Twist, self.command_topic, 10)
        self.status_sub = self.create_subscription(
            SystemStatus,
            self.status_topic,
            self._status_callback,
            10,
        )
        self.latest_status = None
        self.latest_status_time = None
        self.llm = LlmClient(self)
        self.input_thread = threading.Thread(target=self._input_loop, daemon=True)

    def start(self):
        self.get_logger().info("Task manager ready. Type Chinese or English commands. Type 'q' to quit.")
        self.get_logger().info(f"Publishing validated commands to {self.command_topic}")
        self.input_thread.start()

    def _status_callback(self, msg: SystemStatus):
        self.latest_status = msg
        self.latest_status_time = time.monotonic()

    def _input_loop(self):
        while rclpy.ok():
            try:
                text = input("mobile_base> ").strip()
            except EOFError:
                rclpy.shutdown()
                return

            if not text:
                continue
            if text.lower() in {"q", "quit", "exit"}:
                self.publish_stop()
                rclpy.shutdown()
                return

            try:
                parsed = self.llm.parse_command(text)
                command = self.validate_command(parsed)
            except Exception as exc:
                self.get_logger().error(str(exc))
                self.publish_stop()
                continue

            self.get_logger().info(f"LLM parsed command: {json.dumps(command, ensure_ascii=False)}")
            self.execute_command(command)

    def validate_command(self, parsed: dict) -> dict:
        if not isinstance(parsed, dict):
            raise ValueError("LLM output is not a JSON object.")

        action = str(parsed.get("action", "unknown")).strip()
        if action not in ALLOWED_ACTIONS:
            raise ValueError(f"Rejected unknown action: {action}")

        duration = self._as_float(parsed.get("duration", 0.0), "duration")
        confidence = self._as_float(parsed.get("confidence", 0.0), "confidence")

        if action == "unknown":
            raise ValueError("LLM could not map the command to a safe action.")
        if confidence < self.min_confidence:
            raise ValueError(f"Rejected low confidence command: {confidence:.2f}")
        if action == "stop":
            duration = 0.0
        else:
            duration = max(0.05, min(duration, self.max_duration))
            self._validate_robot_status()

        return {
            "action": action,
            "duration": duration,
            "confidence": confidence,
        }

    def _validate_robot_status(self):
        if not self.require_status_ok:
            return
        if self.latest_status is None or self.latest_status_time is None:
            raise ValueError(f"No status received from {self.status_topic}; refusing motion.")
        age = time.monotonic() - self.latest_status_time
        if age > self.status_timeout:
            raise ValueError(f"Status is stale ({age:.1f}s); refusing motion.")
        if self.latest_status.emergency_stop:
            raise ValueError("Emergency stop is active; refusing motion.")
        if not self.latest_status.odom_ok:
            raise ValueError("Odom is not OK; refusing motion.")

    def _as_float(self, value, name: str) -> float:
        try:
            return float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{name} must be a number.") from exc

    def execute_command(self, command: dict):
        action = command["action"]
        if action == "stop":
            self.publish_stop()
            return

        twist = self.twist_for_action(action)
        duration = command["duration"]
        period = 1.0 / max(1.0, self.publish_rate)
        deadline = time.monotonic() + duration

        while rclpy.ok() and time.monotonic() < deadline:
            self.cmd_pub.publish(twist)
            time.sleep(period)

        self.publish_stop()

    def twist_for_action(self, action: str) -> Twist:
        msg = Twist()
        if action == "forward":
            msg.linear.x = self.forward_speed
        elif action == "backward":
            msg.linear.x = -self.backward_speed
        elif action == "turn_left":
            msg.angular.z = self.turn_speed
        elif action == "turn_right":
            msg.angular.z = -self.turn_speed
        else:
            raise ValueError(f"No Twist mapping for action: {action}")
        return msg

    def publish_stop(self):
        stop = Twist()
        for _ in range(5):
            self.cmd_pub.publish(stop)
            time.sleep(0.02)


def main(args=None):
    rclpy.init(args=args)
    node = MobileBaseTaskManager()
    node.start()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        node.publish_stop()
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
