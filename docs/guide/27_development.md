# Part VI: Change and extend {.part}

# The way of working

## Rules that save time

1. **Simulator first, then wheels in the air, then the floor.** Every change.
2. **One change at a time.** Otherwise you do not know which one helped.
3. **Write it down.** Git does that for you.
4. **Settings before code.** Look first whether a parameter exists.

## Where to edit

| You change | Afterwards |
|---|---|
| `~/patrol_config.ini` | Start again |
| YAML files, launch files, Python programs in `~/patrol_ws/src` | Start again |
| New file, new program name, `setup.py`, `CMakeLists.txt`, `package.xml` | Build, open a new terminal, start again |
| C++ (`.cpp`, `.hpp`) | Build, start again |
| Program of the motor board (`.ino`) | Upload to the board |

Why do Python files not need building? The option `--symlink-install` installs only a link to your file.

```bash
patrol                                                   # terminal with ROS
cd ~/patrol_ws
colcon build --symlink-install                           # everything; a few seconds if little has changed
colcon build --symlink-install --packages-select patrol_safety      # only one package
source install/setup.bash
python3 -m pytest -q src --ignore=src/third_party        # all tests, a few seconds
```

On the robot, stop the service before building: `sudo systemctl stop patrol`.

Any editor works. `nano` is installed. VS Code on the laptop is comfortable: open the folder `~/patrol_ws` from your normal system.

## Reading the messages of the compiler

Read the **first** error, not the last one. Frequent ones:

| Message | Meaning |
|---|---|
| `package 'x' not found` | Not built, or `source install/setup.bash` forgotten |
| `No executable found` | The name is missing in `console_scripts` of `setup.py`, or not built |
| `ModuleNotFoundError` | A Python file without `__init__.py` beside it, or a wrong import |
| `symbol lookup error`, strange crashes after an update | Delete `build` and `install` of the workspace and build again |

## Finding mistakes in a running system

| Question | Command |
|---|---|
| Which programs run? | `ros2 node list` |
| Who publishes, who listens? | `ros2 topic info -v /scan` |
| How often does it come? | `ros2 topic hz /scan` |
| What does it say? | `ros2 topic echo --once /odom` |
| Which value is really used? | `ros2 param get /amcl alpha1` |
| Which frames exist? | `ros2 run tf2_tools view_frames` |
| Picture of all connections (laptop) | `rqt_graph` |
| Curves over time (laptop) | `rqt_plot /odom/twist/twist/linear/x` |

**Starting one program alone, with your own print lines:**

```bash
ros2 run patrol_safety supervisor_node
```

**Message with time and level** in Python: `self.get_logger().info(f'value {x}')`. In a fast loop: `self.get_logger().info(text, throttle_duration_sec=1.0)`.

## Tests

A test is a small program that says "with this input, this result must come". Look at `src/patrol_safety/test/test_rules.py`:

```python
def test_healthy():
    assert health(OK, L) == ''
```

If you find a mistake, first write a test that shows it, then repair it. The mistake will never come back unnoticed.

Programs that communicate with hardware are tested by their pure part: `speed_protocol.py` has no ROS and no serial port, so the test can compare the bytes with the examples in the description.

For driving, use `evaluate` in the simulator (chapter 15).

## Keeping your changes: Git

Git stores every state of the project. It works without internet:

```bash
cd ~/patrol_ws
git init -b main                                  # only once, if "git status" says: not a git repository
git add src deploy scripts                        # which folders are stored
git commit -m "state before my changes"
git diff                                          # what have I changed since then?
git add src && git commit -m "slower at doors"
git log --oneline                                 # all states
git checkout -- src/patrol_robot_navigation/config/nav2.yaml     # undo changes in one file since the last commit
```

Git asks for a name and an e-mail address at the first commit. They are only stored in the project:

```bash
git config user.name "robot team"; git config user.email "robot@localhost"
```

## Copying changes to the robot

From the laptop to the robot, only the source:

```bash
rsync -av ~/patrol_ws/src/ USER@192.168.10.20:patrol_ws/src/
ssh -t USER@192.168.10.20
sudo systemctl stop patrol
patrol bash -c "cd ~/patrol_ws && colcon build --symlink-install"
sudo systemctl start patrol
```

`USER` is the user name on the robot. Changes made directly on the robot are overwritten by this command: always edit at one place.

## Adding software packages without internet

All Ubuntu and ROS packages come from the folder `offline/`. If you need another one, a computer **with** internet and Docker (Intel or AMD) must fetch it once. Work there in a clone of the Git project, not in `~/patrol_ws`:

1. Write the name into `scripts/packages.txt` (both computers) or `scripts/packages_vm.txt` (laptop only). ROS packages are called `ros-jazzy-...`, with `-` instead of `_`.
2. `scripts/make_offline_bundle.sh apt` fetches it with everything it needs, for both processors.
3. `scripts/verify_zip.sh` installs the last commit in a clean Ubuntu 22.04 without network. So commit first.
4. Bring the new ZIP to the robot, `bash install.sh`.

!!! warning "Every new fetch takes all new versions"
    Step 2 fetches the whole collection again, so the version of ROS packages can change too. Afterwards repeat the simulator tests. The history in Git also grows by the size of the changed files.

What is already there: `ros2 pkg list | grep NAME` in a terminal with ROS. All package files: `ls offline/apt/*/ | grep NAME` in the extracted project folder (`~/patrol_ws` does not contain `offline/`).

!!! note "Python packages from pip"
    They are avoided here, because they can collide with the versions for which ROS was built. Look first for an Ubuntu package `python3-...`.

### A ROS package as source code

If a package exists only as source code, for example the driver of a camera, put its folder into `src/third_party/` and build. Its needs are in its `package.xml`; packages that are missing are added as above.

## If you change C++ code for the robot

The offline folder contains two C++ packages already compiled for ARM, so that the Raspberry Pi does not have to do it. The installer compares a checksum of the source code. If you changed it, the Pi compiles itself (10 to 30 minutes, estimated). Nothing breaks. To renew the prepared version: `scripts/build_prebuilt.sh` on a computer with internet and Docker.

## Style of this project

- Functions without ROS where possible; the node only connects.
- All limits are parameters with a default value and a unit in the comment.
- Comments explain **why**, not what.
- Assumptions about the real robot are marked `REPLACE-WITH-REAL`.
- Metres, seconds, radians everywhere. Other units only at the serial port.
