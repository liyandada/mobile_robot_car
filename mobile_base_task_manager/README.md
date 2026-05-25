# mobile_base_task_manager

`mobile_base_task_manager` 是第一版大模型任务管理工程。现阶段只做一件事：在命令行接收用户自然语言，调用外网大模型 API 解析成短动作，经过本地校验后发布到 `/auto/cmd_vel`。

## 架构

```text
command line text
  -> OpenAI-compatible API
  -> JSON action
  -> local validation
  -> /auto/cmd_vel
  -> ros2forcontrol/control_mux
  -> ros2forcontrol/safety_filter
  -> /cmd_vel
```

大模型只负责解析指令，不允许直接决定速度、ROS topic 或底盘控制细节。

## 支持动作

模型只能返回以下动作：

- `forward`
- `backward`
- `turn_left`
- `turn_right`
- `stop`
- `unknown`

节点只会执行前五个动作。`unknown` 会被拒绝执行。

## 本地安全校验

节点会检查：

- `action` 是否在白名单
- `confidence` 是否达到阈值
- `duration` 是否在允许范围内
- `/system/status` 是否可用
- 是否处于急停
- `/odom` 状态是否正常

默认一次动作最长 `1.0` 秒，速度由本地参数固定，不由大模型决定。

## API 配置

支持 OpenAI-compatible `/chat/completions` API：

```bash
export MOBILE_BASE_LLM_API_KEY="your_api_key"
export MOBILE_BASE_LLM_BASE_URL="https://xxx"
export MOBILE_BASE_LLM_MODEL="gpt-4o-mini"
```

如果没有设置 `MOBILE_BASE_LLM_API_KEY`，节点会尝试读取 `OPENAI_API_KEY`。

## 构建

该工程依赖 `ros2forcontrol` 中的 `mobile_base_interfaces`。

```bash
cd /home/li/my_ros_robot/mobile_robot_car/mobile_base_task_manager
source /opt/ros/jazzy/setup.bash
source /home/li/my_ros_robot/mobile_robot_car/ros2forcontrol/install/setup.bash
colcon build
```

## 运行

先启动底盘控制链：

```bash
cd /home/li/my_ros_robot/mobile_robot_car/ros2forcontrol
./src/mobile_base_bringup/scripts/start_robot.sh
```

再启动任务管理器：

```bash
cd /home/li/my_ros_robot/mobile_robot_car/mobile_base_task_manager
source /opt/ros/jazzy/setup.bash
source /home/li/my_ros_robot/mobile_robot_car/ros2forcontrol/install/setup.bash
source install/setup.bash
ros2 run mobile_base_task_manager task_manager_node
```

输入示例：

```text
mobile_base> 前进一下
mobile_base> 后退一点
mobile_base> 左转
mobile_base> 右转
mobile_base> 停止
mobile_base> q
```

## 参数

```bash
ros2 run mobile_base_task_manager task_manager_node --ros-args \
  -p max_duration:=1.0 \
  -p min_confidence:=0.7 \
  -p forward_speed:=0.15 \
  -p backward_speed:=0.10 \
  -p turn_speed:=0.5
```

常用参数：

- `command_topic`：默认 `/auto/cmd_vel`
- `status_topic`：默认 `/system/status`
- `publish_rate`：默认 `20.0`
- `max_duration`：默认 `1.0`
- `min_confidence`：默认 `0.7`
- `require_status_ok`：默认 `true`

## 和其他工程的关系

- 读取 `ros2forcontrol` 发布的 `/system/status`
- 发布 `/auto/cmd_vel` 给 `ros2forcontrol`
- 不直接发布 `/cmd_vel`
