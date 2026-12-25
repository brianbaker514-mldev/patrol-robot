// Point-to-line scan matching against a rolling local map. No ROS here.
#pragma once
#include <Eigen/Dense>
#include <algorithm>
#include <cmath>
#include <deque>
#include <unordered_map>
#include <vector>

namespace patrol
{
struct Pose2 {double x{0}, y{0}, a{0};};

inline double wrap(double a) {return std::atan2(std::sin(a), std::cos(a));}
inline Pose2 compose(const Pose2 & p, const Pose2 & q)
{
  const double c = std::cos(p.a), s = std::sin(p.a);
  return {p.x + c * q.x - s * q.y, p.y + s * q.x + c * q.y, wrap(p.a + q.a)};
}
inline Pose2 between(const Pose2 & p, const Pose2 & q)  // inverse(p) * q
{
  const double c = std::cos(p.a), s = std::sin(p.a), dx = q.x - p.x, dy = q.y - p.y;
  return {c * dx + s * dy, -s * dx + c * dy, wrap(q.a - p.a)};
}

struct PointN {Eigen::Vector2d p, n;};

struct MatchResult
{
  bool ok{false};
  Pose2 pose;
  double rms{0}, inliers{0}, weakest{0};  // weakest: smallest position information per point (0..0.5)
};

class ScanMatcher
{
public:
  // Stored scans that form the local map. A new one is stored every 0.25 m or 20 degrees (laser_odometry_node.cpp).
  // More = more exact in open space, more CPU.
  size_t max_keyframes{12};
  // max_dist  m: a point may be this far from its wall at the first step; must exceed the prediction error of 0.1 s
  // sigma     m: noise of the LiDAR. 0.02 suits S2/S3/A3; for an A1 about 0.03
  // prior_xy, prior_yaw   m, rad: how much the prediction (last speed, gyro) can be wrong. Without IMU use prior_yaw 0.05
  double max_dist{0.25}, sigma{0.02}, prior_xy{0.05}, prior_yaw{0.01};

  // Points must be in angular order. Points without a clear surface direction are dropped.
  static std::vector<PointN> with_normals(const std::vector<Eigen::Vector2d> & pts)
  {
    std::vector<PointN> out;
    const int n = static_cast<int>(pts.size()), k = 4;
    for (int i = 0; i < n; ++i) {
      Eigen::Vector2d m(0, 0);
      std::vector<Eigen::Vector2d> nb;
      const double reach = 0.06 + 0.06 * pts[i].norm();
      for (int j = -k; j <= k; ++j) {
        const auto & q = pts[(i + j + n) % n];
        if ((q - pts[i]).norm() < reach) {nb.push_back(q); m += q;}
      }
      if (nb.size() < 5) {continue;}
      m /= static_cast<double>(nb.size());
      Eigen::Matrix2d c = Eigen::Matrix2d::Zero();
      for (const auto & q : nb) {c += (q - m) * (q - m).transpose();}
      Eigen::SelfAdjointEigenSolver<Eigen::Matrix2d> es(c);
      if (es.eigenvalues()(0) > 0.25 * es.eigenvalues()(1)) {continue;}
      out.push_back({m, es.eigenvectors().col(0)});
    }
    return out;
  }

  bool empty() const {return frames_.empty();}

  void add_keyframe(const std::vector<PointN> & scan, const Pose2 & pose)
  {
    const Eigen::Rotation2Dd r(pose.a);
    std::vector<PointN> w;
    for (const auto & q : scan) {w.push_back({r * q.p + Eigen::Vector2d(pose.x, pose.y), r * q.n});}
    frames_.push_back(std::move(w));
    if (frames_.size() > max_keyframes) {frames_.pop_front();}
    grid_.clear();
    for (const auto & f : frames_) {
      for (const auto & q : f) {grid_[key(q.p)].push_back(q);}
    }
  }

  void clear() {frames_.clear(); grid_.clear();}

  MatchResult match(const std::vector<PointN> & scan, const Pose2 & guess) const
  {
    MatchResult res;
    res.pose = guess;
    if (scan.size() < 30 || frames_.empty()) {return res;}
    const double w0 = 1.0 / (sigma * sigma);
    for (int it = 0; it < 15; ++it) {
      const Eigen::Rotation2Dd rot(res.pose.a);
      const Eigen::Vector2d t(res.pose.x, res.pose.y);
      const double gate = std::max(0.08, max_dist * std::pow(0.75, it));
      Eigen::Matrix3d H = Eigen::Matrix3d::Zero();
      Eigen::Matrix2d info = Eigen::Matrix2d::Zero();
      Eigen::Vector3d b = Eigen::Vector3d::Zero();
      double sse = 0;
      int used = 0;
      for (const auto & q : scan) {
        const Eigen::Vector2d rp = rot * q.p, p = rp + t;
        const PointN * m = nearest(p, rot * q.n, gate);
        if (!m) {continue;}
        const double e = m->n.dot(p - m->p);
        const double hub = std::abs(e) < 2 * sigma ? 1.0 : 2 * sigma / std::abs(e);
        const Eigen::Vector3d J(m->n.x(), m->n.y(), m->n.dot(Eigen::Vector2d(-rp.y(), rp.x())));
        H += w0 * hub * J * J.transpose();
        b -= w0 * hub * J * e;
        info += m->n * m->n.transpose();
        sse += e * e;
        ++used;
      }
      res.inliers = static_cast<double>(used) / static_cast<double>(scan.size());
      if (used < 30) {return res;}
      res.rms = std::sqrt(sse / used);
      res.weakest = Eigen::SelfAdjointEigenSolver<Eigen::Matrix2d>(info / used).eigenvalues()(0);
      // Motion prior: matters only where the walls give no information (long corridor).
      const Eigen::Vector3d pw(1 / (prior_xy * prior_xy), 1 / (prior_xy * prior_xy),
        1 / (prior_yaw * prior_yaw));
      H += pw.asDiagonal();
      b -= pw.cwiseProduct(Eigen::Vector3d(res.pose.x - guess.x, res.pose.y - guess.y,
        wrap(res.pose.a - guess.a)));
      const Eigen::Vector3d d = H.ldlt().solve(b);
      res.pose = {res.pose.x + d(0), res.pose.y + d(1), wrap(res.pose.a + d(2))};
      if (it > 4 && d.head<2>().norm() < 1e-4 && std::abs(d(2)) < 1e-4) {break;}
    }
    // Accepted if at least 35 % of the points lie on known walls, 8 cm off at most on average.
    res.ok = res.inliers > 0.35 && res.rms < 0.08;
    return res;
  }

private:
  static constexpr double cell = 0.25;
  static int64_t key(int i, int j) {return (static_cast<int64_t>(i) << 32) ^ static_cast<uint32_t>(j);}
  static int64_t key(const Eigen::Vector2d & p)
  {
    return key(static_cast<int>(std::floor(p.x() / cell)), static_cast<int>(std::floor(p.y() / cell)));
  }
  const PointN * nearest(const Eigen::Vector2d & p, const Eigen::Vector2d & n, double gate) const
  {
    const int ci = static_cast<int>(std::floor(p.x() / cell)), cj = static_cast<int>(std::floor(p.y() / cell));
    const PointN * best = nullptr;
    double bd = gate * gate;
    for (int i = ci - 1; i <= ci + 1; ++i) {
      for (int j = cj - 1; j <= cj + 1; ++j) {
        const auto f = grid_.find(key(i, j));
        if (f == grid_.end()) {continue;}
        for (const auto & q : f->second) {
          const double d = (q.p - p).squaredNorm();
          if (d < bd && std::abs(q.n.dot(n)) > 0.8) {bd = d; best = &q;}
        }
      }
    }
    return best;
  }
  std::deque<std::vector<PointN>> frames_;
  std::unordered_map<int64_t, std::vector<PointN>> grid_;
};
}  // namespace patrol
