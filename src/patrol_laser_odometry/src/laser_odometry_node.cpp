// LiDAR + gyro odometry.
//   in : /scan_raw (driver), /imu/data
//   out: odom->base_link TF and /odom at IMU rate, /scan (de-skewed, stamped mid-sweep), /odom/health
//
// WHY: the robot has no wheel data that ROS could use while driving (the STM32 position is overwritten by every message).
// Between two scans (0.1 s) the gyro gives the turning; each scan is then matched with the last 12 stored scans.
//
// ANOTHER ROBOT WITH GOOD WHEEL ENCODERS: this package can be left out. Then something else has to publish /odom and the
// transform odom->base_link (for example robot_localization, which fuses wheels and IMU), and /scan must come directly from
// the LiDAR driver. The supervisor also wants /odom/health: publish it, or remove that check in patrol_safety/rules.py.
//
// PARAMETERS (set in robot.yaml or ~/patrol_config.ini, read once at the start)
//   lidar_x, lidar_y, lidar_yaw   place of the LiDAR on the robot; robot.launch.py takes them from [robot]
//   gyro_z_sign         1 or -1: turning left must be positive
//   max_rate            highest rate of /odom in Hz
//   output_beams        beams per turn in /scan. 720 = 0.5 degrees. The S2 has 3240; fewer save much CPU in Nav2 and SLAM
//   beam_time_reversed  order in which the driver stores the beams. Wrong value = walls smear while turning
//   view_degrees        360 = all round, 180 = front half only (when the robot itself hides the rear)
//   range_min/range_max m; points nearer or further are ignored. Raise range_min if the LiDAR sees parts of the robot
//   odom_frame, base_frame   names of the coordinate systems
#include <diagnostic_msgs/msg/diagnostic_status.hpp>
#include <geometry_msgs/msg/transform_stamped.hpp>
#include <nav_msgs/msg/odometry.hpp>
#include <rclcpp/rclcpp.hpp>
#include <sensor_msgs/msg/imu.hpp>
#include <sensor_msgs/msg/laser_scan.hpp>
#include <tf2_ros/transform_broadcaster.h>

#include <limits>
#include <memory>
#include <string>
#include <vector>

#include "scan_matcher.hpp"

using patrol::Pose2;
using sensor_msgs::msg::Imu;
using sensor_msgs::msg::LaserScan;

class LaserOdometry : public rclcpp::Node
{
public:
  LaserOdometry()
  : Node("laser_odometry"), tf_(this)
  {
    lidar_.x = declare_parameter("lidar_x", 0.0);
    lidar_.y = declare_parameter("lidar_y", 0.0);
    lidar_.a = declare_parameter("lidar_yaw", 0.0);
    gyro_sign_ = declare_parameter("gyro_z_sign", 1.0);
    min_period_ = 1.0 / declare_parameter("max_rate", 50.0) - 0.004;
    beams_ = declare_parameter("output_beams", 720);
    // REPLACE-WITH-REAL check: scan order, 720 beams and the range limits assume an RPLIDAR S2 (robot.yaml).
    // sllidar_ros2 (inverted=false) fills ranges backwards in time although time_increment > 0.
    reversed_ = declare_parameter("beam_time_reversed", true);
    view_ = declare_parameter("view_degrees", 360.0) * M_PI / 360.0;     // half of it, to each side of the front
    range_min_ = declare_parameter("range_min", 0.15);
    range_max_ = declare_parameter("range_max", 16.0);
    odom_frame_ = declare_parameter("odom_frame", "odom");
    base_frame_ = declare_parameter("base_frame", "base_link");
    odom_pub_ = create_publisher<nav_msgs::msg::Odometry>("/odom", 10);
    scan_pub_ = create_publisher<LaserScan>("/scan", rclcpp::SensorDataQoS().reliable());
    health_pub_ = create_publisher<diagnostic_msgs::msg::DiagnosticStatus>("/odom/health", 10);
    imu_sub_ = create_subscription<Imu>("/imu/data", rclcpp::SensorDataQoS().keep_last(50),
        [this](Imu::ConstSharedPtr m) {on_imu(*m);});
    scan_sub_ = create_subscription<LaserScan>("/scan_raw", rclcpp::SensorDataQoS().keep_last(2),
        [this](LaserScan::ConstSharedPtr m) {on_scan(*m);});
  }

private:
  struct Gyro {double t, w;};

  // Without IMU everything still works, from the last measured turning speed, but less exactly in fast turns.
  // Yaw turned between two times, from the gyro (or the last matched rate if the IMU is silent).
  double turn(double t0, double t1) const
  {
    if (t1 < t0) {return -turn(t1, t0);}
    double yaw = 0, t = t0;
    double w = gyro_.empty() ? w_ : gyro_.front().w - bias_;
    for (const auto & g : gyro_) {
      if (g.t <= t) {w = g.w - bias_; continue;}
      if (g.t >= t1) {break;}
      yaw += 0.5 * (w + g.w - bias_) * (g.t - t);
      t = g.t;
      w = g.w - bias_;
    }
    if (!gyro_.empty() && t1 - gyro_.back().t > 0.1) {w = w_;}
    return yaw + w * (t1 - t);
  }

  Pose2 motion(double t0, double t1) const
  {
    const double a = turn(t0, t1), d = v_ * (t1 - t0);
    return {d * std::cos(a / 2), d * std::sin(a / 2), a};
  }

  void on_imu(const Imu & m)
  {
    const double t = rclcpp::Time(m.header.stamp).seconds();
    if (!gyro_.empty() && t <= gyro_.back().t) {return;}
    gyro_.push_back({t, gyro_sign_ * m.angular_velocity.z});
    while (gyro_.front().t < t - 1.5) {gyro_.pop_front();}
    if (!started_) {
      still_sum_ += gyro_.back().w;
      ++still_n_;
      return;
    }
    if (t - pub_t_ < min_period_) {return;}
    const Pose2 p = compose(pose_, motion(pose_t_, t));
    publish(p, t, gyro_.back().w - bias_);
  }

  void on_scan(const LaserScan & m)
  {
    const auto wall0 = std::chrono::steady_clock::now();
    const size_t n = m.ranges.size();
    if (n < 100) {return;}
    const double t0 = rclcpp::Time(m.header.stamp).seconds();
    const double dt = m.scan_time > 0.02 && m.scan_time < 0.5 ? m.scan_time / static_cast<double>(n) : 0.0;
    const double mid = t0 + 0.5 * dt * static_cast<double>(n);
    if (mid <= pose_t_) {return;}
    if (!started_) {
      // The robot must stand still during the first 3 s: the average gyro value is its zero error (bias).
      if (still_n_ < 50 && ++waited_ < 30) {return;}
      bias_ = still_n_ ? still_sum_ / still_n_ : 0.0;
      if (!still_n_) {RCLCPP_WARN(get_logger(), "no IMU data: LiDAR-only odometry, expect more drift");}
      pose_t_ = mid;
    }

    // 1. De-skew: move every point to where it would be seen at mid-sweep.
    const Pose2 inv = between(lidar_, Pose2{});
    const Pose2 half = motion(mid, mid + 0.5 * dt * static_cast<double>(n));
    const double T = 0.5 * dt * static_cast<double>(n);
    std::vector<float> bins(static_cast<size_t>(beams_), std::numeric_limits<float>::infinity());
    for (size_t i = 0; i < n; ++i) {
      const double r = m.ranges[i];
      if (!std::isfinite(r) || r < std::max<double>(range_min_, m.range_min) ||
        r > std::min<double>(range_max_, m.range_max)) {continue;}
      const double a = m.angle_min + static_cast<double>(i) * m.angle_increment;
      if (view_ < M_PI && std::abs(std::remainder(a + lidar_.a, 2 * M_PI)) > view_) {continue;}
      double s = 0;
      if (T > 0) {
        const double k = static_cast<double>(reversed_ ? n - 1 - i : i);
        s = (k * dt - T) / T;
      }
      const Pose2 at{half.x * s, half.y * s, half.a * s};
      const Pose2 q = compose(inv, compose(at, compose(lidar_, {r * std::cos(a), r * std::sin(a), 0})));
      const double rr = std::hypot(q.x, q.y), aa = std::atan2(q.y, q.x) + M_PI;
      const auto b = std::min(static_cast<size_t>(aa / (2 * M_PI) * beams_), bins.size() - 1);
      bins[b] = std::min(bins[b], static_cast<float>(rr));
    }
    LaserScan out;
    out.header.frame_id = m.header.frame_id;
    out.header.stamp = rclcpp::Time(static_cast<int64_t>(mid * 1e9));
    out.angle_increment = static_cast<float>(2 * M_PI / beams_);
    out.angle_min = static_cast<float>(-M_PI + M_PI / beams_);
    out.angle_max = static_cast<float>(M_PI - M_PI / beams_);
    out.range_min = static_cast<float>(range_min_);
    out.range_max = static_cast<float>(range_max_);
    out.scan_time = m.scan_time;
    out.ranges = bins;

    // 2. Match against the local map, starting from the gyro prediction.
    std::vector<Eigen::Vector2d> pts;
    for (size_t b = 0; b < bins.size(); ++b) {
      if (!std::isfinite(bins[b])) {continue;}
      const double a = out.angle_min + static_cast<double>(b) * out.angle_increment;
      const Pose2 q = compose(lidar_, {bins[b] * std::cos(a), bins[b] * std::sin(a), 0});
      pts.emplace_back(q.x, q.y);
    }
    const auto scan = patrol::ScanMatcher::with_normals(pts);
    patrol::MatchResult res;
    const double step = mid - pose_t_;
    if (matcher_.empty()) {
      if (scan.size() < 50) {return;}
      matcher_.add_keyframe(scan, pose_);
      key_ = pose_;
      started_ = true;
      res.ok = true;
      res.inliers = 1;
      res.weakest = 0.5;
    } else {
      const Pose2 guess = compose(pose_, motion(pose_t_, mid));
      res = matcher_.match(scan, guess);
      const Pose2 next = res.ok ? res.pose : guess;
      if (res.ok && step > 0.02) {
        lost_ = 0;
        const Pose2 d = between(pose_, next);
        const double gyro_yaw = turn(pose_t_, mid);
        v_ += 0.6 * (d.x / step - v_);          // smoothed a little: 1.0 = no smoothing, more noise
        w_ = d.a / step;
        if (!gyro_.empty()) {bias_ += 0.01 * (gyro_yaw - d.a) / step;}
      } else {
        ++lost_;
        v_ *= 0.8;
      }
      pose_ = next;
      const Pose2 k = between(key_, pose_);
      if (res.ok && (std::hypot(k.x, k.y) > 0.25 || std::abs(k.a) > 0.35)) {
        matcher_.add_keyframe(scan, pose_);
        key_ = pose_;
      } else if (lost_ > 20 && scan.size() > 50) {        // 2 s without a match: restart the local map
        matcher_.clear();
        matcher_.add_keyframe(scan, pose_);
        key_ = pose_;
      }
    }
    pose_t_ = mid;
    if (gyro_.empty()) {publish(pose_, mid, w_);}
    scan_pub_->publish(out);

    diagnostic_msgs::msg::DiagnosticStatus h;
    h.name = "laser_odometry";
    // ERROR makes the supervisor stop the robot. weakest_axis near 0 = long corridor: no information along it.
    h.level = lost_ > 3 ? h.ERROR : (res.weakest < 0.03 || lost_ > 0 ? h.WARN : h.OK);
    auto kv = [&h](const char * k, double v) {
        diagnostic_msgs::msg::KeyValue x;
        x.key = k;
        x.value = std::to_string(v);
        h.values.push_back(x);
      };
    kv("inliers", res.inliers);
    kv("rms_m", res.rms);
    kv("weakest_axis", res.weakest);
    kv("lost_scans", lost_);
    kv("gyro_bias", bias_);
    kv("compute_ms", std::chrono::duration<double, std::milli>(
        std::chrono::steady_clock::now() - wall0).count());
    health_pub_->publish(h);
  }

  void publish(const Pose2 & p, double t, double w)
  {
    if (t <= pub_t_) {return;}
    pub_t_ = t;
    nav_msgs::msg::Odometry o;
    o.header.stamp = rclcpp::Time(static_cast<int64_t>(t * 1e9));
    o.header.frame_id = odom_frame_;
    o.child_frame_id = base_frame_;
    o.pose.pose.position.x = p.x;
    o.pose.pose.position.y = p.y;
    o.pose.pose.orientation.z = std::sin(p.a / 2);
    o.pose.pose.orientation.w = std::cos(p.a / 2);
    o.twist.twist.linear.x = v_;
    o.twist.twist.angular.z = w;
    const double s = lost_ ? 0.25 : 4e-4;
    o.pose.covariance[0] = o.pose.covariance[7] = s;
    o.pose.covariance[35] = s;
    o.twist.covariance[0] = o.twist.covariance[35] = s;
    odom_pub_->publish(o);
    geometry_msgs::msg::TransformStamped f;
    f.header = o.header;
    f.child_frame_id = base_frame_;
    f.transform.translation.x = p.x;
    f.transform.translation.y = p.y;
    f.transform.rotation = o.pose.pose.orientation;
    tf_.sendTransform(f);
  }

  patrol::ScanMatcher matcher_;
  tf2_ros::TransformBroadcaster tf_;
  Pose2 lidar_, pose_, key_;
  std::deque<Gyro> gyro_;
  std::string odom_frame_, base_frame_;
  double pose_t_{0}, pub_t_{0}, v_{0}, w_{0}, bias_{0}, gyro_sign_{1}, still_sum_{0};
  double view_, range_min_, range_max_, min_period_{0};
  int64_t beams_;
  int still_n_{0}, waited_{0}, lost_{0};
  bool reversed_, started_{false};
  rclcpp::Publisher<nav_msgs::msg::Odometry>::SharedPtr odom_pub_;
  rclcpp::Publisher<LaserScan>::SharedPtr scan_pub_;
  rclcpp::Publisher<diagnostic_msgs::msg::DiagnosticStatus>::SharedPtr health_pub_;
  rclcpp::Subscription<Imu>::SharedPtr imu_sub_;
  rclcpp::Subscription<LaserScan>::SharedPtr scan_sub_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<LaserOdometry>());
  rclcpp::shutdown();
  return 0;
}
