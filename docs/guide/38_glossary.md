# Glossary

| Word | Meaning |
|---|---|
| **action** | ROS: an order that takes time, with progress and cancelling |
| **AMCL** | Program that finds the position on a map with many guesses |
| **AUTO** | Mode in which Nav2 may drive |
| **base_link** | Frame of the robot: middle of the turning point, on the floor |
| **baud** | Speed of a serial port. 115200 baud = about 11520 characters per second |
| **behaviour tree** | List of rules in what order to plan, drive and recover |
| **bias** | Constant error of a sensor, for example of the gyro at standstill |
| **bridge** | Program that translates between ROS and the motor board |
| **chroot** | A second Linux system inside a folder |
| **collision monitor** | Last check of a speed command with the fresh scan |
| **colcon** | Tool that builds ROS packages |
| **costmap** | Grid: how bad is it for the robot to be at this place? |
| **covariance** | Measure of the uncertainty of a value; square of the expected error |
| **DDS** | The way ROS 2 messages travel over the network |
| **de-skewing** | Removing the distortion that arises because the LiDAR moves during a turn |
| **domain ID** | Number that separates groups of ROS computers |
| **EKF** | Extended Kalman filter: combines several inexact measurements |
| **encoder** | Sensor that counts the rotation of a wheel |
| **feed-forward** | Part of a controller that estimates the output without waiting for an error |
| **footprint** | Outline of the robot on the floor |
| **frame** | Coordinate system with a name |
| **FAULT** | Mode after an error; a person must look first |
| **gyro** | Sensor for turning speed |
| **ICP** | Method that lays two scans on top of each other |
| **IMU** | Component with gyro, acceleration sensor and often a compass |
| **inflation** | Margin around obstacles in the costmap |
| **INHIBITED** | Mode without permission to drive |
| **launch file** | File that starts several nodes with their settings |
| **LiDAR** | Sensor that measures distances with a turning laser beam |
| **localization** | Finding the position on a known map |
| **lookahead** | Distance to the point on the path that the controller aims at |
| **loop closing** | Recognising a known place while mapping, and correcting the map |
| **MANUAL** | Mode in which a person drives |
| **Nav2** | Collection of ROS programs for navigation |
| **node** | A running ROS program |
| **odometry** | Measuring the movement step by step; it drifts slowly |
| **package** | Folder with ROS programs that belong together |
| **parameter** | Named value of a node |
| **particle** | One guess of the position in AMCL |
| **patrol** | The command that opens a terminal with ROS in this project |
| **planner** | Calculates the way on the map |
| **PWM** | Switching the motor quickly on and off, to control its power |
| **QoS** | Rules for sending a topic: reliable or fast, stored or not |
| **quaternion** | Four numbers that describe a rotation |
| **rosbag** | Record of topics |
| **RTSP** | Protocol for the video of network cameras |
| **RViz** | Program that shows the data of the robot |
| **scan** | All distances of one LiDAR turn |
| **service** | ROS: question with an answer |
| **SLAM** | Making a map and finding the position in it at the same time |
| **stale** | Too old |
| **STM32** | Family of microcontrollers; here the motor board of the existing robot |
| **supervisor** | Program that decides whether the robot may move |
| **TF** | System that knows where all frames are at any time |
| **topic** | Named stream of messages |
| **udev** | Part of Linux that gives names to connected devices |
| **URDF, xacro** | Description of a robot: parts and positions |
| **watchdog** | Function that stops when it hears nothing for a while |
| **waypoint** | Point of a route |
| **YAML** | Simple text format for settings |
| **yaw** | Rotation around the vertical axis; heading |
