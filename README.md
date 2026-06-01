# mobile_robot_car

`mobile_robot_car` 是小车上层软件的组合目录，当前包含三个 ROS 2 工程：

- `ros2forcontrol`：底盘控制、安全过滤、micro-ROS agent 启动
- `mobile_base_navigation2`：Nav2 导航、地图、导航参数
- `mobile_base_task_manager`：命令行自然语言任务管理器，调用外网大模型解析动作

## 总体架构

```text
manual keyboard      -> /manual/cmd_vel
LLM task manager     -> /auto/cmd_vel
Nav2 navigation      -> /nav/cmd_vel

                      -> ros2forcontrol/control_mux
                      -> /selected/cmd_vel
                      -> ros2forcontrol/safety_filter
                      -> /cmd_vel
                      -> lower controller / micro-ROS base
```

底盘控制层 `ros2forcontrol` 是唯一应该直接输出 `/cmd_vel` 的工程。导航和任务管理器都只写入控制层预留的接口。

## 工程职责

### ros2forcontrol

负责底盘控制：

- 启动 micro-ROS agent
- 接收底盘 `/odom`、`/imu`
- 仲裁 `/manual/cmd_vel`、`/auto/cmd_vel`、`/nav/cmd_vel`
- 做急停、超时、限速、限加速度
- 最终发布 `/cmd_vel`
- 发布 `/system/status`、`/system/diagnostics`

### mobile_base_navigation2

负责 Nav2 导航：

- 加载静态地图 `mobile_base_map.yaml`
- 使用 `/odom`、`/scan`、TF 做定位和规划
- Nav2 最终速度输出配置为 `/nav/cmd_vel`

### mobile_base_task_manager

负责大模型任务入口，按「大脑 / 小脑 / 机体接口」分层：

- 命令行接收自然语言
- 大脑(brain)解析成指令序列：配了 LLM key 走 OpenAI-compatible API，没配则用关键词规则兜底
- 只产出 `forward/backward/turn_left/turn_right/stop` 五个动作，支持「前进然后左转」这类序列
- 小脑(executor)逐条本地校验动作、时长、置信度和底盘状态，限时运动后归零
- 机体接口(adapter)发布 `/auto/cmd_vel`；另有 mock 适配器可离线验证

详见 `mobile_base_task_manager/README.md`。

## 构建

建议先构建底盘控制工程，再构建依赖它接口的任务管理器：

```bash
source /opt/ros/jazzy/setup.bash

cd /home/li/mobile_robot_car/ros2forcontrol
colcon build

cd /home/li/mobile_robot_car/mobile_base_navigation2
colcon build

cd /home/li/mobile_robot_car/mobile_base_task_manager
source /home/li/mobile_robot_car/ros2forcontrol/install/setup.bash
colcon build
```

## 启动方式

### 1. 启动底盘控制链

```bash
cd /home/li/mobile_robot_car/ros2forcontrol
./src/mobile_base_bringup/scripts/start_robot.sh
```

该脚本会启动 micro-ROS agent，然后启动控制仲裁和安全过滤节点。

### 2. 启动导航

确认雷达、TF、地图相关节点已经可用后启动：

```bash
cd /home/li/mobile_robot_car/mobile_base_navigation2
source /opt/ros/jazzy/setup.bash
source /home/li/mobile_robot_car/ros2forcontrol/install/setup.bash
source install/setup.bash
ros2 launch mobile_base_navigation2 navigation2.launch.py
```

导航输出进入 `/nav/cmd_vel`，不会直接写 `/cmd_vel`。

### 3. 启动大模型任务管理器

先配置外网 API：

```bash
export MOBILE_BASE_LLM_API_KEY="your_api_key"
export MOBILE_BASE_LLM_BASE_URL="https://xxx"
export MOBILE_BASE_LLM_MODEL="gpt-4o-mini"
```

启动节点：

```bash
cd /home/li/mobile_robot_car/mobile_base_task_manager
source /opt/ros/jazzy/setup.bash
source /home/li/mobile_robot_car/ros2forcontrol/install/setup.bash
source install/setup.bash
ros2 run mobile_base_task_manager task_manager_node
```

示例输入：

```text
mobile_base> 前进一下
mobile_base> 前进然后左转
mobile_base> 后退一点
mobile_base> 右转
mobile_base> 停止
mobile_base> q
```

任务管理器输出进入 `/auto/cmd_vel`，仍然经过 `ros2forcontrol` 的仲裁和安全过滤。

未配置 API key 时会自动退回关键词规则解析。若不接真机、只想验证解析和指令序列，可跑离线 mock：

```bash
ros2 run mobile_base_task_manager task_manager_mock
```

## 常用检查

```bash
ros2 topic echo /odom
ros2 topic echo /system/status
ros2 topic echo /auto/cmd_vel
ros2 topic echo /nav/cmd_vel
ros2 topic echo /selected/cmd_vel
ros2 topic echo /cmd_vel
```
