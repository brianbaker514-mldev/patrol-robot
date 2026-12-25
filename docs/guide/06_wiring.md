# Power, wiring and the emergency stop

!!! danger "Work on the battery"
    Switch off and pull the battery plug before you change a cable. Never work on a lithium battery with metal rings or an uninsulated tool.

## The power plan

![Power supply with emergency stop](img/power.svg)

Three rules make this plan safe and reliable:

1. **The emergency stop cuts only the motor power.** Computer, LiDAR and motor board continue to run. So the software sees what happens, and the robot does not have to be started again.
2. **Computer and LiDAR get their own converters.** A motor that starts pulls the voltage down. If a Raspberry Pi gets less than 4.8 V, it becomes slow or restarts.
3. **One star point for minus.** All minus cables meet at one point near the battery. Motor current that flows through the minus cable of the computer disturbs USB.

## Cable sizes

| Current | Copper cross section up to 1 m | Use |
|---|---|---|
| 3 A | 0.5 mm² | electronics |
| 10 A | 1.5 mm² | motors |
| 20 A | 2.5 mm² | battery main cable |
| 35 A | 4 mm² | larger robots |

The fuse protects the cable, not the device. Its value must be lower than what the cable can carry.

## The emergency stop

![Emergency stop circuit](img/estop.svg)

How it works:

- The button has two contacts that are **closed** in the normal state (NC = normally closed) and open when pressed. A broken wire has the same effect as pressing.
- The first contact interrupts the current of the relay coil. The relay opens and separates the motor driver from the battery.
- The relay must stay off after the button is released. This needs a self-holding circuit or a reset button. **The robot must not start again just because the button was released.**
- The second contact goes to an input of the motor board. The board then sets its speed controllers to zero and reports "E-stop" to the computer.

Requirements for the relay: contacts for **direct current** at the battery voltage and at least the stall current of both motors. A relay made for 230 V alternating current can weld together when it switches 24 V direct current.

When the motor power is cut, the motors roll out. How far depends on gears and weight. If this way is too long, use a driver with a brake function or motors with a holding brake, and measure the way.

!!! note "Good to know"
    For machines that work around people, standards apply (for example ISO 13849 for safety controls, ISO 3691-4 for driverless industrial vehicles). This guide does not replace them. If the robot is to be used by a company, ask a safety expert before the first drive among people.

### Testing the emergency stop

| Test | Pass |
|---|---|
| Press while the wheels turn in the air | Motors without power at once |
| Release | Wheels stay still |
| Pull one wire of the button | Same as pressing |
| Press, restart the computer, release | Wheels stay still |
| Press while driving with full load on the floor | Write down the way in cm |

Repeat this test before every working day. It takes one minute.

## Data cables

| Connection | Cable | Remark |
|---|---|---|
| LiDAR → computer | USB or its own adapter | separate 5 V supply; short cable |
| IMU → computer | USB | away from motors and power cables, at least 10 cm |
| Motor board → computer | USB, or UART 3.3 V, or RS232 with adapter | see below |
| Laptop → robot | Ethernet cable | a normal cable is enough, crossed cables are not necessary |

**UART levels.** A Raspberry Pi pin tolerates 3.3 V. An Arduino Mega sends 5 V, an RS232 connector up to ±12 V. Both destroy the Pi if connected directly. Use a USB adapter, or a level converter.

**Common minus.** Two devices that talk over a serial cable need a common minus. With USB it is in the cable. With UART, connect it.

**Twist and fix.** Twist the two wires of each motor. Fix every plug with a clip or tape: vibration loosens USB plugs, and the driver then reports "port not available".

### USB on the Raspberry Pi 4

All four USB ports together deliver at most 1.2 A. An S2 LiDAR draws about 1.5 A for a moment when it starts. Connected without its own supply, it may stop, or the Pi restarts. Use a powered USB hub or a separate 5 V converter.

Check whether the Pi has had too little voltage:

```bash
vcgencmd get_throttled         # Raspberry Pi OS. 0x0 = good; anything else: supply or heat problem
```

## Before the first power-on

| Check | How |
|---|---|
| Plus and minus of every converter | Multimeter, before the computer is connected |
| 5 V output under load | 5.0 to 5.2 V |
| No connection between plus and minus | Resistance measurement with the battery disconnected |
| Fuses inserted with the right values | Look |
| E-stop pressed | The motor driver has no voltage |
| Wheels off the ground | A box under the robot |
