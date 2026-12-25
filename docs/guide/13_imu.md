# Connecting the IMU

## Why it is worth it

Between two scans the software must guess how far the robot has turned. The gyro measures it 100 times per second. In the simulator, with the IMU set to 100 Hz, the robot reached goals with heading errors of at most 4.5°. With 10 Hz the errors were 4° to 10°. Without IMU everything still runs, but fast turns can lose the position.

## The CMP10A, once

As delivered it sends 10 measurements per second. Change it to 100:

```bash
sudo systemctl stop patrol                                                # in a normal terminal
ros2 run patrol_imu_cmp10a imu_configure --port /dev/ttyUSB2 --check      # only look
ros2 run patrol_imu_cmp10a imu_configure --port /dev/ttyUSB2              # change
```

Pass: `now 100 Hz at 115200 baud`. Then set `baud = 115200` in section `[imu]`. The setting is stored in the IMU; this step is necessary only once.

## The three-second rule

Every gyro shows a small turning speed even when it stands still, for example 0.3° per second. Left alone, that would be 18° per minute. The software measures this error in the first seconds after the start. Therefore: **do not move the robot during the first 3 seconds after starting the software.** Later the value is corrected continuously by comparing it with the LiDAR.

## Checking

```bash
ros2 topic hz /imu/data                                   # about 100
ros2 topic echo /imu/data --field angular_velocity.z      # about 0 at rest; positive when turning left
```

If the sign is wrong, set `gyro_z_sign = -1`. If the value reacts to tilting instead of turning, the IMU is not mounted flat.

## Another IMU

Any program that publishes `sensor_msgs/msg/Imu` on `/imu/data` will do. Used are only `header.stamp` and `angular_velocity.z` in rad/s. Many IMUs have a finished ROS driver. In `robot.launch.py` replace the line with `patrol_imu_cmp10a`:

```python
Node(package='bno055', executable='bno055', name='imu', output='screen', respawn=True,
     parameters=['/home/me/imu.yaml'], remappings=[('/bno055/imu', '/imu/data')]),
```

If your IMU has an I²C connection and no driver exists, an own node is short. Chapter 28 shows the frame of a node; the part for the sensor looks like this:

```python
def read(self):                                     # called 100 times per second by a timer
    raw = self.bus.read_i2c_block_data(ADDRESS, GYRO_Z_REGISTER, 2)
    value = int.from_bytes(bytes(raw), 'big', signed=True)
    m = Imu()
    m.header.stamp = self.get_clock().now().to_msg()
    m.header.frame_id = 'imu_link'
    m.angular_velocity.z = math.radians(value / 131.0)       # 131 steps per degree/s: see the data sheet
    m.orientation_covariance[0] = -1.0                       # means: this IMU gives no orientation
    self.pub.publish(m)
```

## Without IMU

Do nothing. The driver reports that it cannot open the port, and `laser_odometry` prints `no IMU data: LiDAR-only odometry, expect more drift`. Then drive slowly, below 0.2 m/s, and limit turning: `max_yaw_rate = 0.5`. For a permanent solution without IMU, also change `prior_yaw` in `scan_matcher.hpp` from 0.01 to 0.05, as the comment there says, and build again.
