# mobile_base_task_manager

`mobile_base_task_manager` 是大模型任务管理工程：在命令行接收用户自然语言，解析成一串短动作，经过本地安全校验后逐条发布到 `/auto/cmd_vel`。

参照分层架构（大脑 / 小脑 / 机体接口）做了拆分，  **前进 / 后退 / 左转 / 右转 / 停止** 五个动作，并支持「先前进再左转」这种指令序列。

## 分层架构

```text
命令行文本
  -> interaction (终端)
  -> brain      解析意图 -> 指令序列 (LLM 或关键词兜底)
  -> executor   逐条安全校验 + 限时运动 + 停止
  -> adapter    机体接口 (ROS / mock)
  -> /auto/cmd_vel
  -> ros2forcontrol/control_mux
  -> ros2forcontrol/safety_filter
  -> /cmd_vel
```

各层职责清晰，互不混淆：

- `brain/`（大脑）只负责把文字理解成指令序列，不做安全决策。
  - 配了 LLM key 走 OpenAI-compatible API；没配则用关键词规则兜底。
- `executor/`（小脑）只负责安全执行：白名单、置信度、时长夹紧、底盘状态门禁、限时运动后归零。
- `adapters/`（机体接口）只负责和底盘对接：`RosMotionAdapter` 发真实话题，`MockMotionAdapter` 离线打印。
- `interaction/`（终端）、`config.py`（配置）、`core/`（数据模型）。

速度与时长由本地参数固定，不由大模型决定。

## 目录

```text
mobile_base_task_manager/
  config.py                # 配置 dataclass + 环境变量加载
  core/models.py           # Action / Command / MissionResult
  brain/llm_client.py      # OpenAI-compatible 客户端
  brain/parser.py          # CommandParser：文本 -> 指令序列 (LLM + 规则兜底)
  executor/motion_executor.py  # MotionExecutor：校验 + 顺序限时执行
  adapters/base.py         # MotionAdapter 抽象接口
  adapters/ros_adapter.py  # 真实 ROS 实现
  adapters/mock_adapter.py # 离线 mock 实现
  interaction/terminal.py  # 命令行循环
  app.py                   # 离线/mock 入口 (task_manager_mock)
  task_manager_node.py     # ROS2 装配入口 (task_manager_node)
```

## 支持动作

模型/规则只能产出以下动作：

- `forward`
- `backward`
- `turn_left`
- `turn_right`
- `stop`
- `unknown`（会被拒绝执行）

## 本地安全校验（executor 层）

执行每条运动指令前会检查：

- `action` 是否在白名单
- `confidence` 是否达到阈值
- `duration` 是否在允许范围内
- `/system/status` 是否可用
- 是否处于急停
- `/odom` 状态是否正常

任一条不通过，整个序列被拒绝并发停止。默认一次动作最长 `1.0` 秒。

## API 配置

支持 OpenAI-compatible `/chat/completions` API：

```bash
export MOBILE_BASE_LLM_API_KEY="your_api_key"
export MOBILE_BASE_LLM_BASE_URL="https://xxx"
export MOBILE_BASE_LLM_MODEL="gpt-4o-mini"
```

未设置 `MOBILE_BASE_LLM_API_KEY` 时会尝试读 `OPENAI_API_KEY`；都没有则自动退回**关键词规则解析**（前进/后退/左转/右转/停，支持「然后/再/，」切分序列）。

## 构建

依赖 `ros2forcontrol` 中的 `mobile_base_interfaces`。

```bash
cd /home/li/mobile_robot_car/mobile_base_task_manager
source /opt/ros/jazzy/setup.bash
source /home/li/mobile_robot_car/ros2forcontrol/install/setup.bash
colcon build
```

## 运行

### 1. 离线 / 仿真（无需 ROS、无需 key）

用于验证解析和指令序列，不连真机：

```bash
cd /home/li/mobile_robot_car/mobile_base_task_manager/src/mobile_base_task_manager
python3 -m mobile_base_task_manager.app
# 或构建并 source 后：ros2 run mobile_base_task_manager task_manager_mock
```

mock 适配器会把每条 `cmd_vel` 打印到终端，并返回健康底盘状态。

### 2. 真机

先启动底盘控制链：

```bash
cd /home/li/mobile_robot_car/ros2forcontrol
./src/mobile_base_bringup/scripts/start_robot.sh
```

再启动任务管理器：

```bash
cd /home/li/mobile_robot_car/mobile_base_task_manager
source /opt/ros/jazzy/setup.bash
source /home/li/mobile_robot_car/ros2forcontrol/install/setup.bash
source install/setup.bash
ros2 run mobile_base_task_manager task_manager_node
```

输入示例：

```text
mobile_base> 前进一下
mobile_base> 前进然后左转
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
- `status_timeout`：默认 `2.0`

（LLM 凭据走环境变量，不是 ROS 参数。）

## 和其他工程的关系

- 读取 `ros2forcontrol` 发布的 `/system/status`
- 发布 `/auto/cmd_vel` 给 `ros2forcontrol`
- 不直接发布 `/cmd_vel`
