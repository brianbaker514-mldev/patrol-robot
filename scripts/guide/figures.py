"""Draws the figures of the guide:  python3 figures.py OUTPUT_FOLDER   (needs graphviz; called by scripts/build_guide.sh)

Block diagrams are Graphviz text (dictionary G), geometry is drawn by hand as SVG (dictionary S, unit: pixel, y points down).
"""
import math
import subprocess
import sys

BLUE, GREEN, ORANGE, RED, GREY, DARK = '#dbe9f6', '#dff0dc', '#fdebd0', '#f9dcd9', '#eeeeee', '#1f3b57'
HEAD = ('graph [fontname="DejaVu Sans", fontsize=11, bgcolor="white", pad=0.1, nodesep=0.3, ranksep=0.42, %s];'
        'node [shape=box, style="filled,rounded", fillcolor="' + BLUE + '", color="#5b7a99", fontname="DejaVu Sans", fontsize=11, margin="0.14,0.08"];'
        'edge [color="#44586c", fontname="DejaVu Sans", fontsize=9, arrowsize=0.7];')

G = {
'computers': ('rankdir=TB', '''
 subgraph cluster_l { label="Laptop (Windows, virtual machine)"; style="rounded"; color="#5b7a99"; rviz [label="RViz\\nmap, goals"]; sim [label="Simulator,\\ndevelopment"]; }
 subgraph cluster_r { label="Robot"; style="rounded"; color="#5b7a99";
   pi [label="Robot computer (Raspberry Pi)\\nposition, map, planning, supervision", fillcolor="%(G)s"];
   lidar [label="LiDAR", fillcolor="%(O)s"]; imu [label="IMU (gyro)", fillcolor="%(O)s"];
   board [label="Motor board\\nspeed control, watchdog", fillcolor="%(G)s"]; motors [label="Motors, encoders", fillcolor="%(O)s"];
   stop [label="Emergency stop", fillcolor="%(R)s"]; }
 remote [label="Remote control", fillcolor="%(E)s"];
 rviz -> pi [dir=both, label=" network cable"]; pi -> lidar [dir=back, label=" USB"]; pi -> imu [dir=back, label=" USB"];
 pi -> board [dir=both, label=" serial cable"]; board -> motors [dir=both]; stop -> motors [label=" cuts the power", color="#b03a2e", penwidth=1.6];
 remote -> board [style=dashed, label=" radio"]'''),
'dataflow': ('rankdir=TB', '''
 lidar [label="LiDAR driver", fillcolor="%(O)s"]; imu [label="IMU driver", fillcolor="%(O)s"]; map [label="Map (file)", fillcolor="%(E)s"];
 odo [label="laser_odometry"]; amcl [label="amcl"]; goal [label="Goal\\n(RViz, route, mission)", fillcolor="%(E)s"];
 nav [label="Nav2: planner, controller"]; smooth [label="velocity_smoother"]; col [label="collision_monitor"];
 sup [label="patrol_supervisor\\nmodes and checks", fillcolor="%(R)s"]; br [label="bridge"]; board [label="Motor board", fillcolor="%(G)s"];
 lidar -> odo [label=" /scan_raw"]; imu -> odo [label=" /imu/data"]; odo -> amcl [label=" /scan, /odom"]; map -> amcl [label=" /map"];
 amcl -> nav [label=" map → odom"]; odo -> nav [label=" /scan, /odom"]; map -> nav; goal -> nav; nav -> smooth [label=" /cmd_vel_nav"];
 smooth -> col [label=" /cmd_vel_smoothed"]; col -> sup [label=" /cmd_vel"]; odo -> sup [label=" /scan, /odom, /odom/health", constraint=false];
 sup -> br [label=" /cmd_vel_safe"]; br -> board [label=" serial", dir=both]; br -> sup [label=" /stm/status", constraint=false, style=dashed];'''),
'modes': ('rankdir=LR, ranksep=1.5, nodesep=0.8', '''
 I [label="INHIBITED\\nnobody drives", fillcolor="%(E)s"]; A [label="AUTO\\nNav2 drives", fillcolor="%(G)s"]; M [label="MANUAL\\nremote drives"]; F [label="FAULT\\nnobody drives", fillcolor="%(R)s"];
 start [shape=circle, label="start", fillcolor=white]; start -> I; I -> A [label="enable_auto\\n(only if healthy)"]; A -> I [label="stop"]; I -> M [label="enable_manual"]; M -> I [label="stop"];
 A -> M [label="remote noticed"]; M -> A [label="enable_auto"]; A -> F [label="a check fails"]; F -> I [label="stop (person has looked)"];'''),
'tf': ('rankdir=TB', '''
 map [label="map\\nthe building"]; odom [label="odom\\nstart of the measurement"]; base [label="base_link\\nturning point of the robot", fillcolor="%(G)s"]; laser [label="laser", fillcolor="%(O)s"]; imu [label="imu_link", fillcolor="%(O)s"];
 map -> odom [label=" AMCL or SLAM Toolbox: correction, may jump"]; odom -> base [label=" laser_odometry or wheel filter: smooth"]; base -> laser [label=" robot model: fixed "]; base -> imu [label=" robot model: fixed"];'''),
'power': ('rankdir=TB', '''
 bat [label="Battery 24 V", fillcolor="%(G)s"]; f1 [label="Main fuse 15 A"]; sw [label="Main switch"]; relay [label="Relay / contactor\\n(emergency stop)", fillcolor="%(R)s"]; f2 [label="Fuse 5 A"];
 drv [label="Motor driver"]; mot [label="Motors", fillcolor="%(O)s"]; c1 [label="Converter 5 V, 5 A"]; c2 [label="Converter 5 V, 2 A"]; pi [label="Robot computer", fillcolor="%(O)s"]; li [label="LiDAR", fillcolor="%(O)s"]; bo [label="Motor board (logic)", fillcolor="%(O)s"];
 edge [penwidth=2]; bat -> f1 -> sw; sw -> relay [label=" motor power", color="#b03a2e"]; relay -> drv [color="#b03a2e"]; drv -> mot [color="#b03a2e"];
 edge [penwidth=1]; sw -> f2 [label=" electronics: always on"]; f2 -> c1 -> pi; f2 -> c2 -> li; f2 -> bo;'''),
'estop': ('rankdir=LR', '''
 p [label="+24 V", shape=plaintext, style=""]; b1 [label="E-stop button\\ncontact 1 (NC)", fillcolor="%(R)s"]; r [label="Reset button with\\nself-holding contact"]; coil [label="Relay coil"]; m [label="minus", shape=plaintext, style=""];
 bp [label="+24 V motor", shape=plaintext, style=""]; k [label="Relay contact\\n(open without coil current)", fillcolor="%(R)s"]; d [label="Motor driver", fillcolor="%(O)s"];
 g [label="GND", shape=plaintext, style=""]; b2 [label="E-stop button\\ncontact 2 (NC)", fillcolor="%(R)s"]; pin [label="Motor board\\npin 22 (input with pull-up)", fillcolor="%(G)s"];
 edge [arrowhead=none, penwidth=1.6]; p -> b1 -> r -> coil -> m; bp -> k -> d; g -> b2 -> pin; coil -> k [style=dashed, arrowhead=normal, penwidth=1, label="closes", constraint=false];'''),
'chroot': ('rankdir=TB', '''
 subgraph cluster_h { label="Your system: Ubuntu 22.04, Raspberry Pi OS ... (unchanged)"; style="rounded"; color="#5b7a99";
  home [label="Home folder", fillcolor="%(G)s"]; usb [label="USB, serial ports", fillcolor="%(G)s"]; net [label="Network, screen", fillcolor="%(G)s"]; kern [label="Linux kernel", fillcolor="%(G)s"];
  subgraph cluster_c { label="/opt/patrol/ubuntu: private Ubuntu 24.04\nentered with the command  patrol"; color="#b9770e"; ros [label="ROS 2 Jazzy, Nav2,\\nSLAM Toolbox, RViz", fillcolor="%(O)s"]; proj [label="Programs of the project", fillcolor="%(O)s"]; } }
 ros -> proj [style=invis]; proj -> home [dir=both]; proj -> usb [dir=both]; proj -> net [dir=both]; proj -> kern [dir=both];'''),
'network': ('rankdir=LR, ranksep=1.0', '''
 subgraph cluster_w { label="Laptop with Windows"; style=rounded; color="#5b7a99"; nic [label="Network card", fillcolor="%(E)s"]; vm [label="Ubuntu in VMware\\n192.168.10.10\\nadapter: bridged"]; }
 pi [label="Robot computer\\n192.168.10.20\\nclock service", fillcolor="%(G)s"]; vm -> nic [dir=both]; nic -> pi [dir=both, label=" one cable\\nor a switch"];'''),
'config': ('rankdir=LR', '''
 a [label="1. Default value\\nin the program", fillcolor="%(E)s"]; b [label="2. YAML files\\nrobot.yaml, nav2.yaml"]; c [label="3. ~/patrol_config.ini", fillcolor="%(G)s"]; d [label="4. Simulator values\\n(only sim:=true)", fillcolor="%(O)s"]; r [label="Running program"];
 a -> b [label="wins over", dir=back]; b -> c [label="wins over", dir=back]; c -> d [label="wins over", dir=back]; d -> r;'''),
'bridge': ('rankdir=LR, ranksep=1.0', '''
 s [label="patrol_supervisor", fillcolor="%(R)s"]; b [label="bridge\\n(node stm_bridge)"]; m [label="Motor board\\nwith watchdog", fillcolor="%(G)s"]; r [label="Remote control", fillcolor="%(E)s"];
 s -> b [label="/cmd_vel_safe\\n/patrol/mode"]; b -> s [label="/stm/status"]; b -> m [label="commands\\n(serial)"]; m -> b [label="answers"]; r -> m [style=dashed, label="radio"];'''),
'bringup': ('rankdir=LR, nodesep=0.25', '''
 a [label="1 Emergency\\nstop", fillcolor="%(R)s"]; b [label="2 Each device\\nalone"]; c [label="3 Directions"]; d [label="4 Motors,\\nwheels in the air", fillcolor="%(O)s"]; e [label="5 Floor, test\\nprograms", fillcolor="%(O)s"]; f [label="6 Allow\\nautomatic start"]; g [label="7 Map"]; h [label="8 First metre\\nin AUTO", fillcolor="%(G)s"]; i [label="9 Faults", fillcolor="%(G)s"]; j [label="10 Endurance", fillcolor="%(G)s"];
 a -> b -> c -> d -> e; f -> g -> h -> i -> j; e -> f [constraint=false]; a -> f [style=invis]; {rank=same; a; f}'''),
'obstacle': ('rankdir=TB', '''
 s [label="Something is near the path"]; q1 [label="Is there room\\nto drive around?", shape=diamond, style=filled, fillcolor=white]; q2 [label="Touch within\\n1 second?", shape=diamond, style=filled, fillcolor=white];
 slow [label="collision_monitor slows down\\nor stops", fillcolor="%(O)s"]; new [label="Planner: new path around it", fillcolor="%(G)s"]; rec [label="Recovery: clear costmaps,\\nturn, wait 5 s, try again", fillcolor="%(O)s"]; q3 [label="Free now?", shape=diamond, style=filled, fillcolor=white]; go [label="Drives on", fillcolor="%(G)s"]; ab [label="ABORTED\\nstands still", fillcolor="%(R)s"];
 s -> q2; q2 -> slow [label=" yes"]; q2 -> q1 [label=" no"]; slow -> q1; q1 -> new [label=" yes"]; new -> go; q1 -> rec [label=" no"]; rec -> q3; q3 -> go [label=" yes"]; q3 -> ab [label=" no, after 6 attempts"];'''),
'laser_odometry': ('rankdir=TB', '''
 g [label="Gyro, 100 per second", fillcolor="%(O)s"]; l [label="LiDAR turn, 10 per second", fillcolor="%(O)s"]; p [label="Predict: where should\\nthe robot be now?"]; d [label="Straighten the scan"]; n [label="Directions of the walls"]; m [label="Match with the last\\n12 stored scans"]; q [label="Good enough?", shape=diamond, style=filled, fillcolor=white]; o [label="/odom, odom → base_link\\nup to 50 per second", fillcolor="%(G)s"]; s [label="/scan", fillcolor="%(G)s"]; h [label="/odom/health", fillcolor="%(G)s"]; k [label="Store the scan after\\n0.25 m or 20°"];
 g -> p; g -> d; l -> d -> n -> m; p -> m [label=" start value"]; d -> s; m -> q; q -> o [label=" yes: corrected position"]; q -> h; q -> k [label=" yes"]; k -> m [constraint=false]; p -> o [label=" between two scans"];'''),
'nav2': ('rankdir=TB', '''
 goal [label="Goal", fillcolor="%(E)s"]; bt [label="bt_navigator\\nbehaviour tree"]; pl [label="planner_server\\npath, 1 per second"]; co [label="controller_server\\nspeed, 20 per second"]; be [label="behavior_server\\nturn, wait"]; gc [label="global costmap\\nwhole map", fillcolor="%(O)s"]; lc [label="local costmap\\n3 x 3 m", fillcolor="%(O)s"]; map [label="/map", fillcolor="%(E)s"]; scan [label="/scan", fillcolor="%(E)s"]; vs [label="velocity_smoother"]; cm [label="collision_monitor"]; su [label="patrol_supervisor", fillcolor="%(R)s"];
 goal -> bt; bt -> pl; bt -> co; bt -> be; map -> gc -> pl [label=" "]; scan -> gc; scan -> lc -> co; pl -> co [label=" path", style=dashed, constraint=false]; co -> vs; be -> vs; vs -> cm -> su; scan -> cm;'''),
'trouble': ('rankdir=LR, nodesep=0.2, ranksep=0.35', '''
 a [label="Sensors\\n/scan_raw\\n/imu/data", fillcolor="%(O)s"]; b [label="Odometry\\n/odom/health"]; c [label="Position\\nmap → base_link"]; d [label="Nav2\\n/cmd_vel_nav"]; e [label="Supervisor\\n/patrol/status", fillcolor="%(R)s"]; f [label="Bridge\\n/stm/status"]; g [label="Motor board\\nwheels", fillcolor="%(G)s"]; a -> b -> c -> d -> e -> f -> g;'''),
}


def T(x, y, s, size=13, anchor='middle', color='#222', extra=''):
    return f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{color}" {extra}>{s}</text>'


def L(x1, y1, x2, y2, color='#44586c', w=1.6, arrow=False, dash=''):
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{w}"'
            + (f' stroke-dasharray="{dash}"' if dash else '') + ('/>' if not arrow else '/>' + head(x1, y1, x2, y2, color)))


def head(x1, y1, x2, y2, color):
    a, r = math.atan2(y2 - y1, x2 - x1), 9
    p = [(x2, y2)] + [(x2 - r * math.cos(a + s), y2 - r * math.sin(a + s)) for s in (0.4, -0.4)]
    return f'<polygon points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in p)}" fill="{color}"/>'


def R(x, y, w, h, fill=BLUE, stroke='#5b7a99', rx=4, extra=''):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="1.4" {extra}/>'


def C(x, y, r, fill='#c0392b', stroke='none', w=1.4, dash=''):
    return (f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{w}"'
            + (f' stroke-dasharray="{dash}"' if dash else '') + '/>')


def path(d, color='#44586c', w=1.8, dash='', fill='none'):
    return f'<path d="{d}" fill="{fill}" stroke="{color}" stroke-width="{w}"' + (f' stroke-dasharray="{dash}"' if dash else '') + '/>'


def robot(x, y, deg=0, s=1.0, wheels=True):
    """Top view; at 0 degrees it looks up."""
    w = ''.join(R(q, -13, 7, 26, '#555', '#333', 2) for q in (-34, 27)) if wheels else ''
    return (f'<g transform="translate({x},{y}) rotate({deg}) scale({s})">' + R(-27, -38, 54, 76, BLUE, '#5b7a99', 8) + w
            + '<polygon points="0,-33 -8,-20 8,-20" fill="#1f3b57"/>' + '</g>')


def axes():
    return 480, 250, ''.join([
        robot(130, 150, 0, 1.3), L(130, 150, 130, 40, '#c0392b', 2.4, True), L(130, 150, 30, 150, '#27803b', 2.4, True), C(130, 150, 4, '#222'),
        T(142, 48, 'x forward', anchor='start', color='#c0392b'), T(24, 140, 'y left', anchor='start', color='#27803b'),
        path('M 330 130 A 60 60 0 1 0 270 190', '#7d3c98', 2.4), head(255, 189, 274, 190, '#7d3c98'), T(270, 135, '+', 24, color='#7d3c98'),
        T(350, 90, 'turning left', anchor='start', color='#7d3c98'), T(350, 108, '= counter-clockwise', anchor='start', color='#7d3c98'), T(350, 126, '= positive', anchor='start', color='#7d3c98'),
        T(130, 236, 'seen from above', 11, color='#666')])


def measure():
    x, y, k = 190, 210, 9.0            # k px per cm, exaggerated sideways
    lx, ly = x + 34, y - 12 * k
    return 600, 340, ''.join([
        R(x - 80, y - 150, 160, 225, BLUE, '#5b7a99', 14), R(x - 98, y - 28, 16, 56, '#555', '#333'), R(x + 82, y - 28, 16, 56, '#555', '#333'),
        L(x - 90, y, x + 90, y, '#888', 1, dash='4 3'), C(x, y, 5, '#222'), T(x - 10, y + 20, 'base_link', 12, 'end'),
        C(lx, ly, 17, '#fdebd0', '#b9770e'), C(lx, ly, 3, '#b9770e'), T(lx + 6, ly - 24, 'LiDAR', 12),
        L(x, y, x, ly, '#c0392b', 2, True), L(x, ly, lx, ly, '#27803b', 2, True),
        L(lx + 22, ly, 340, ly, '#aaa', 1, dash='3 3'), L(x + 102, y, 340, y, '#aaa', 1, dash='3 3'), L(330, y, 330, ly, '#c0392b', 1.6, True),
        T(342, (y + ly) / 2 + 4, 'lidar_x = 0.12', anchor='start', color='#c0392b'), T(342, ly - 6, 'lidar_y = −0.02 (to the right)', anchor='start', color='#27803b'),
        T(342, y + 5, 'wheel axis', anchor='start', color='#666'), T(x, 45, 'front', 12, color='#666'), T(x, 318, 'sideways distances are drawn larger than they are', 10.5, color='#666')])


def amcl():
    import random
    rnd = random.Random(4)
    out = []
    for k, (title, sub) in enumerate((('1. Move', 'all guesses move and spread'), ('2. Compare', 'large = fits to the walls'), ('3. Select', 'new guesses near the good ones'))):
        ox = 10 + k * 190
        out += [R(ox, 40, 175, 130, 'white', '#222', 0), L(ox + 60, 40, ox + 60, 90, '#222', 2.5), T(ox + 87, 24, title, 14, extra='font-weight="bold"'), T(ox + 87, 192, sub, 11, color='#555')]
        for _ in range(38):
            if k < 2:
                x, y = rnd.uniform(-60, 60), rnd.uniform(-42, 42)
            else:
                x, y = rnd.gauss(18, 7), rnd.gauss(8, 7)
            d = math.hypot(x - 18, y - 8)
            r = 2.6 if k != 1 else max(1.2, 6.5 * math.exp(-(d / 24) ** 2))
            out.append(C(round(ox + 95 + x, 1), round(105 + y, 1), round(r, 1), '#c0392b'))
        out.append(C(ox + 113, 113, 11, 'none', '#1f6fb2', 2))
    out.append(T(290, 212, 'blue circle: true place of the robot', 11, color='#1f6fb2'))
    return 580, 222, ''.join(out)


def slam():
    def ring(off):
        p, n = [], 14
        for i in range(n):
            t = i / (n - 1) * 2 * math.pi * 0.985
            p.append((95 * math.cos(t) + off * i / (n - 1) * 30, 62 * math.sin(t) + off * i / (n - 1) * 26))
        return p
    out = []
    for ox, off, title in ((140, 1, 'before'), (420, 0, 'after closing the round')):
        p = [(ox + x, 125 + y) for x, y in ring(off)]
        out += [L(round(a[0], 1), round(a[1], 1), round(b[0], 1), round(b[1], 1)) for a, b in zip(p, p[1:])]
        out += [C(round(x, 1), round(y, 1), 5, '#1f6fb2') for x, y in p] + [T(ox, 22, title, 14, extra='font-weight="bold"')]
        a, b = p[0], p[-1]
        if off:
            out += [L(a[0], a[1], b[0], b[1], '#c0392b', 2, dash='4 3'), T(ox + 60, 108, 'error of', 11, color='#c0392b'), T(ox + 60, 122, 'the round', 11, color='#c0392b')]
        else:
            out += [L(a[0], a[1], b[0], b[1], '#27803b', 3)]
    out += [T(280, 226, 'each dot = one stored scan, each line = a measured connection', 11, color='#555')]
    return 570, 238, ''.join(out)


def costmap():
    out, n, s = [], 26, 9
    names = ('static: walls of the map', 'obstacle: seen by the LiDAR', 'inflation: distance')
    wall = [(i, 4) for i in range(n) if not 11 <= i <= 14] + [(4, j) for j in range(4, 16)]
    obst = [(18, 12), (19, 12), (18, 13), (19, 13)]
    for k, name in enumerate(names):
        ox = 8 + k * (n * s * 0.8 + 14)
        q = s * 0.8
        out.append(T(ox + n * q / 2, 16, name, 11.5))
        for i in range(n):
            for j in range(18):
                hit = wall if k == 0 else wall + obst
                col = 'white'
                if (i, j) in wall or (k and (i, j) in obst):
                    col = '#222' if (i, j) in wall else '#c0392b'
                elif k == 2:
                    d = min(math.hypot(i - a, j - b) for a, b in hit) * 0.05 * 1.6
                    if d < 0.16:
                        col = '#7fd6e0'
                    elif d < 0.45:
                        f = math.exp(-5 * (d - 0.16))
                        col = f'rgb({int(225 + 30 * (1 - f))},{int(120 + 135 * (1 - f))},{int(150 + 105 * (1 - f))})'
                out.append(f'<rect x="{ox + i * q:.1f}" y="{26 + j * q:.1f}" width="{q:.1f}" height="{q:.1f}" fill="{col}" stroke="#ddd" stroke-width="0.4"/>')
    return 612, 168, ''.join(out)


def pursuit():
    x, y = 150, 230
    px, py = 78, 130                                   # lookahead point relative: 72 left, 100 ahead
    lx, ly = x - px, y - py
    d2 = px ** 2 + py ** 2
    r = d2 / (2 * px)
    return 560, 290, ''.join([
        path(f'M {x + 40} 285 C {x + 60} 200, {x - 40} 190, {lx} {ly} S {lx - 20} 40, {lx + 30} 20', '#27803b', 2.4), T(lx + 40, 26, 'planned path', anchor='start', color='#27803b'),
        robot(x, y, 0, 0.75), path(f'M {x} {y} A {r:.1f} {r:.1f} 0 0 0 {lx} {ly}', '#c0392b', 2.4), C(lx, ly, 6), T(lx - 12, ly - 8, 'lookahead point', anchor='start', color='#c0392b', extra=f'transform="translate(22,0)"'),
        L(x, y, x, ly, '#888', 1.2, dash='4 3'), L(x, ly, lx, ly, '#1f6fb2', 1.8, True), T(x - 30, ly + 16, 'y', 14, color='#1f6fb2'),
        L(x, y, lx, ly, '#888', 1.2, dash='4 3'), T(x - 58, ly + 80, 'L', 14, color='#555'),
        T(260, 110, 'The robot drives the red circle.', anchor='start', size=12.5), T(260, 130, 'Large y: tight curve.', anchor='start', size=12.5), T(260, 150, 'Large L: gentle curve.', anchor='start', size=12.5),
        T(260, 176, 'It never reaches the point: the point', anchor='start', size=12.5), T(260, 194, 'moves on along the path.', anchor='start', size=12.5)])


def lead():
    def car(cx):
        return f'<g transform="translate({cx},85) rotate(90)">' + robot(0, 0, 0, 0.8) + '</g>'
    return 580, 175, ''.join([
        L(20, 85, 560, 85, '#ccc', 1), car(110), C(250, 85, 7), T(250, 65, 'target', color='#c0392b'),
        L(110, 135, 250, 135, '#44586c', 1.4, True), T(180, 153, 'd ≈ 0.16 m', 12), L(262, 85, 330, 85, '#c0392b', 2, True), T(300, 107, '0.3 m/s', 11.5, color='#c0392b'),
        L(450, 40, 450, 130, '#7d3c98', 2, dash='5 4'), T(450, 30, 'limit max_lead = 0.5 m', 12, color='#7d3c98'), T(450, 153, 'never further ahead than this', 11, color='#7d3c98')])


def robot_b():
    x, y, k = 250, 200, 7.0                             # px per cm
    P = [R(x - 19 * k, y - 23 * k, 38 * k, 46 * k, BLUE, '#5b7a99', 26)]
    for s in (-1, 1):
        P.append(R(x + s * 17 * k - 10, y - 6.25 * k, 20, 12.5 * k, '#555', '#333'))
    for s in (-1, 1):
        P.append(C(x, y + s * 19 * k, 12, '#bbb', '#666'))
    P += [C(x, y - 12 * k, 25, '#fdebd0', '#b9770e'), T(x, y - 12 * k + 4, 'LiDAR', 11), R(x - 62, y - 32, 124, 74, '#dff0dc', '#5a8f5a'), T(x, y + 9, 'battery', 12),
          C(x, y, 0.1), L(x - 17 * k, y, x + 17 * k, y, '#888', 1, dash='4 3'), T(x + 18, y + 19 * k + 4, 'caster on a spring', 11, 'start'), T(x + 18, y - 19 * k + 4, 'caster', 11, 'start'),
          L(x - 17 * k, 378, x + 17 * k, 378, '#c0392b', 1.4, True), L(x + 17 * k, 378, x - 17 * k, 378, '#c0392b', 1.4, True), T(x, 394, 'wheel distance 0.34 m', 12, color='#c0392b'),
          L(430, y + 23 * k, 430, y - 23 * k, '#1f6fb2', 1.4, True), L(430, y - 23 * k, 430, y + 23 * k, '#1f6fb2', 1.4, True), T(440, y + 4, '0.46 m', 12, 'start', '#1f6fb2'),
          L(90, y, 90, y - 12 * k, '#b9770e', 1.4, True), L(90, y - 12 * k, x - 26, y - 12 * k, '#b9770e', 0.8, dash='3 3'), L(90, y, x - 17 * k - 12, y, '#b9770e', 0.8, dash='3 3'), T(82, y - 6 * k + 4, '0.12 m', 12, 'end', '#b9770e'),
          T(x, 24, 'front', 12, color='#666')]
    return 520, 404, ''.join(P)


S = {f.__name__: f for f in (axes, measure, amcl, slam, costmap, pursuit, lead, robot_b)}


def main(out):
    col = {'B': BLUE, 'G': GREEN, 'O': ORANGE, 'R': RED, 'E': GREY}
    for name, (attr, body) in G.items():
        dot = 'digraph {' + HEAD % attr + body % col + '}'
        subprocess.run(['dot', '-Tsvg', '-o', f'{out}/{name}.svg'], input=dot.encode(), check=True)
    for name, f in S.items():
        w, h, body = f()
        with open(f'{out}/{name}.svg', 'w') as g:
            g.write(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="DejaVu Sans, sans-serif">'
                    f'<rect width="{w}" height="{h}" fill="white"/>{body}</svg>\n')


main(sys.argv[1])
