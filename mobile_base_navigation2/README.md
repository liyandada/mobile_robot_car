# mobile_base_navigation2

`mobile_base_navigation2` 是小车 Nav2 导航工程。它负责地图加载、定位、路径规划、局部避障和导航速度生成。

## 架构

```text
/map + /scan + /odom + TF
        -> Nav2 localization / planner / controller / collision monitor
        -> /nav/cmd_vel
        -> ros2forcontrol/control_mux
        -> ros2forcontrol/safety_filter
        -> /cmd_vel
```

本工程不直接发布 `/cmd_vel`。Nav2 的最终速度出口已配置为 `/nav/cmd_vel`，由 `ros2forcontrol` 作为统一出口

## 内容

```text
src/mobile_base_navigation2/
  launch/navigation2.launch.py
  config/nav2_params.yaml
  maps/mobile_base_map.yaml
  maps/mobile_base_map.pgm
```

## 关键配置

参数文件：

```text
src/mobile_base_navigation2/config/nav2_params.yaml
```

重要配置：

- `amcl.scan_topic: scan`
- `bt_navigator.odom_topic: /odom`
- `robot_base_frame: base_link`
- `odom_frame_id: odom`
- `collision_monitor.cmd_vel_out_topic: /nav/cmd_vel`

地图文件：

```text
src/mobile_base_navigation2/maps/mobile_base_map.yaml
```

## 依赖

运行前需要外部系统提供：

- `/odom`
- `/scan`
- `map -> odom -> base_footprint -> base_link -> laser_frame` 相关 TF
- `ros2forcontrol` 的控制链

## 构建

```bash
cd /home/li/my_ros_robot/mobile_robot_car/mobile_base_navigation2
source /opt/ros/jazzy/setup.bash
colcon build
```

## 启动

先启动底盘控制链，再启动雷达、TF 和导航。

```bash
cd /home/li/my_ros_robot/mobile_robot_car/mobile_base_navigation2
source /opt/ros/jazzy/setup.bash
source /home/li/my_ros_robot/mobile_robot_car/ros2forcontrol/install/setup.bash
source install/setup.bash
ros2 launch mobile_base_navigation2 navigation2.launch.py
```

如果要指定地图：

```bash
ros2 launch mobile_base_navigation2 navigation2.launch.py \
  map:=/absolute/path/to/map.yaml
```

如果要指定参数文件：

```bash
ros2 launch mobile_base_navigation2 navigation2.launch.py \
  params_file:=/absolute/path/to/nav2_params.yaml
```

## 检查

```bash
ros2 topic echo /nav/cmd_vel
ros2 topic echo /scan
ros2 topic echo /odom
ros2 run tf2_ros tf2_echo map base_link
```

## 和其他工程的关系

- 从雷达/TF 系统读取 `/scan` 和 TF
- 从底盘读取 `/odom`
- 输出 `/nav/cmd_vel` 给 `ros2forcontrol`
- 不直接控制 `/cmd_vel`
