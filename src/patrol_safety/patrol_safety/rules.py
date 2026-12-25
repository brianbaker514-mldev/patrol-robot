"""Supervisor decisions, free of ROS so every rule can be unit tested."""
from dataclasses import dataclass


# REPLACE-WITH-REAL values: found in simulation only. Every one can be set without changing this file, in robot.yaml:
#   /patrol_supervisor:
#     ros__parameters:
#       disagree_time: 2.5
# Smaller times stop earlier, but also for no reason (for example when the Pi is busy). Units: s, m/s, rad/s.
@dataclass
class Limits:
    scan_age: float = 0.35             # LiDAR sends every 0.1 s: three missing scans = FAULT
    odom_age: float = 0.25             # with a 10 Hz IMU this is two missing messages
    cmd_age: float = 0.30              # Nav2 sends every 0.05 s; older = stop, but no FAULT
    localization_age: float = 1.5      # AMCL position on the map
    bridge_age: float = 0.5            # the STM32 answers every 0.1 s
    max_speed: float = 0.35            # hard limit for every command, whatever Nav2 wants
    max_yaw_rate: float = 1.2
    # "Somebody else drives": movement although nothing was commanded. The remote goes directly to the STM32, so this is
    # the only way the Pi can notice it. -> MANUAL
    unexpected_speed: float = 0.08
    unexpected_yaw: float = 0.25
    unexpected_time: float = 0.6
    # "Commanded but not moving", or moving the wrong way -> FAULT. Raise it if the STM32 starts slowly.
    disagree_time: float = 1.2
    settle_time: float = 0.8           # normal rolling after a stop is not "somebody else"


@dataclass
class Inputs:
    now: float = 0.0
    scan: float = -1e9
    odom: float = -1e9
    odom_ok: bool = True
    localization: float = -1e9
    bridge: float = -1e9
    bridge_ok: bool = False
    v: float = 0.0
    w: float = 0.0


def health(i, lim):
    """Reason why autonomous motion is not allowed, or ''."""
    checks = (
        (i.now - i.scan > lim.scan_age, 'LiDAR scan is stale'),
        (i.now - i.odom > lim.odom_age, 'odometry is stale'),
        (not i.odom_ok, 'scan matching lost'),
        (i.now - i.localization > lim.localization_age, 'no localization (map->odom)'),
        (not i.bridge_ok or i.now - i.bridge > lim.bridge_age, 'STM32 does not answer'),
    )
    return next((msg for bad, msg in checks if bad), '')


class MotionCheck:
    """Compares measured motion with what was commanded.

    Needed because the remote talks to the STM32 directly: the Pi cannot see the operator
    take over, except through motion nobody on the Pi asked for.
    """

    def __init__(self, lim):
        self.lim = lim
        self.reset()

    def reset(self):
        self.t_unexpected = self.t_stall = self.t_wrong = None
        self.last_nonzero = -1e9

    @staticmethod
    def held(since, cond, now):
        return (since if since is not None else now) if cond else None

    def update(self, now, cv, cw, v, w):
        """Returns 'override', 'stall', 'wrong_way' or ''."""
        L = self.lim
        if abs(cv) > 0.02 or abs(cw) > 0.1:
            self.last_nonzero = now
        idle = now - self.last_nonzero > L.settle_time
        self.t_unexpected = self.held(
            self.t_unexpected,
            idle and (abs(v) > L.unexpected_speed or abs(w) > L.unexpected_yaw), now)
        self.t_stall = self.held(
            self.t_stall,
            (abs(cv) > 0.08 or abs(cw) > 0.35) and abs(v) < 0.02 and abs(w) < 0.06, now)
        self.t_wrong = self.held(
            self.t_wrong,
            (abs(cv) > 0.08 and v * cv < 0 and abs(v) > 0.05)
            or (abs(cw) > 0.35 and w * cw < 0 and abs(w) > 0.2), now)
        for t, limit, name in ((self.t_unexpected, L.unexpected_time, 'override'),
                               (self.t_wrong, 0.7, 'wrong_way'),
                               (self.t_stall, L.disagree_time, 'stall')):
            if t is not None and now - t > limit:
                return name
        return ''
