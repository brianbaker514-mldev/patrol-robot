# The motor board and its program

## What the board must do

The computer says how fast the wheels shall turn. The board makes it happen. Whatever hardware you use, the board needs these six functions:

| Function | Why |
|---|---|
| Read commands from the serial port and check them | A damaged message must never move the robot |
| Hold the wheel speed with a controller | Battery voltage and load change; without control the robot does not drive straight |
| Count the encoders and report the distance | For the controller, for tests and for wheel odometry |
| **Watchdog:** stop when no valid command came for about 0.3 s | The cable can break, the computer can crash |
| Read the emergency stop contact | So that the controllers do not wind up while the power is off |
| Limit the acceleration | Protects gears, prevents tipping |

If your board is a finished product (many base boards are), look in its manual for the serial protocol. You then need only the bridge of chapter 14 and 29.

## The messages of the example board

The project contains a complete example: messages, board program, bridge and simulator. The messages are lines of text, so you can read them and type them by hand.

**Computer → board:** wanted speeds of the left and the right wheel in mm/s

```
$V,300,-150*7C
```

**Board → computer:** distance that each wheel has rolled since the start in mm, battery in mV, flags

```
$S,1500,1480,24100,0*5D
```

| Part | Meaning |
|---|---|
| `$` | Beginning of a message |
| `V` or `S` | Kind of message |
| Numbers | Whole numbers, separated by commas |
| `*` | End of the content |
| `7C` | Checksum: all characters between `$` and `*` combined with XOR, as two hexadecimal digits |
| line end | `\n` |

The flags are added: 1 = the remote control is driving, 2 = the emergency stop is pressed, 4 = encoder or motor fault. A value of 3 means 1 and 2.

The board answers every valid `$V` message with one `$S` message. If it hears nothing for 0.3 s, it stops the wheels.

**Why these choices?**

- *Text instead of bytes:* 16 characters at 115200 baud take 1.4 ms. That is fast enough, and you can test the board with a serial terminal.
- *Checksum:* without it, a disturbed digit turns 100 into 900.
- *Distance instead of speed in the answer:* if one answer is lost, nothing is lost. The next one contains the whole distance.
- *Wheel speeds instead of robot speed:* the board then does not need to know the size of the robot.

## The board program

The program is in `src/patrol_example_robot/firmware/speed_board/speed_board.ino`, and printed in the appendix. It is written for an Arduino Mega 2560 and a motor driver with one PWM and one direction input per motor.

!!! warning "What was tested"
    The program compiles, and it was run on a PC against two simulated motors: speed control, watchdog, emergency stop, and the protection against wrongly connected encoders worked. It has not driven a real motor yet.

### Settings for your robot

At the top of the program there is a block named `THIS ROBOT`:

| Name | Meaning | How to find it |
|---|---|---|
| `MM_PER_TICK` | mm per encoder edge | wheel circumference ÷ edges per wheel turn: 3.1416 × 125 / 2560 = 0.1534 |
| `MAX_MM_S` | wheel speed at full PWM | measured with the wheels in the air, see below |
| `SIGN_L`, `SIGN_R` | −1 if a positive number turns this wheel backwards | test, see below |
| `ENC_…`, `PWM_…`, `DIR_…` | pin numbers | your wiring |
| `ESTOP_PIN` | input of the second contact of the E-stop | closed to minus in the normal state |
| `MV_PER_STEP` | battery measurement | 5000 / 1024 × divider ratio |
| `KP`, `KI` | speed controller | tuning, see below |
| `MAX_ACCEL` | mm/s² | 800 is a soft start for 25 kg |

The battery voltage is too high for the analog input. Two resistors divide it: 50 kΩ from the battery to the pin, 10 kΩ from the pin to minus. Ratio (50 + 10) / 10 = 6; 25.6 V become 4.3 V. Calculate it for the highest voltage that can occur, including charging.

### Wiring of the board

| Board pin | To |
|---|---|
| 5, 4 | left motor: PWM, direction |
| 6, 7 | right motor: PWM, direction |
| 2, 3 | left encoder: channel A, channel B |
| 18, 19 | right encoder: channel A, channel B |
| 22 | emergency stop, second contact; other side to GND |
| A0 | battery through the divider |
| GND | driver, encoders, battery minus (star point) |
| 5 V | encoder supply |

### How the program works

- **Encoder interrupts.** Each change of a channel calls a tiny function that adds or subtracts 1. Two channels, both changes: four edges per pulse.
- **Control step**, 100 times per second. The measured speed is compared with the wanted speed.

$$ PWM = 255 \cdot \frac{wanted}{MAX} + K_P \cdot error + K_I \cdot \sum error \cdot dt $$

The first part ("feed-forward") is the estimate, the other two correct the rest. The sum is limited; otherwise it would grow while the wheel is blocked and the robot would jump away afterwards.

- **Ramp.** The wanted speed changes only by `MAX_ACCEL` per second.
- **Protection.** If a wheel turns the wrong way or stands still at a high command for 0.5 s, the motors go off and stay off until the board is restarted. This catches swapped encoder wires. Without the protection, such a mistake makes the wheel run at full speed. It really happened in the simulated test of this program.

## First start of the board, step by step

Wheels off the ground. Hand at the emergency stop.

**1. Load the program** with the Arduino software (board: Mega 2560) on a computer that has it. The robot computer does not need it.

**2. Talk to the board.** Connect it by USB and start a terminal:

```bash
patrol minicom -b 115200 -D /dev/ttyACM0       # quit: Ctrl+A, then X
```

A new Arduino may be called `/dev/ttyACM0` or `/dev/ttyUSB0`; see chapter 11. If nothing appears when you type, that is normal: only valid messages are answered. In minicom, typing a whole line within 0.3 s again and again is not practical. Use this small Python program instead. It sends a speed for a few seconds and prints the answers:

```python
# save as ~/board_test.py    start:  patrol python3 ~/board_test.py /dev/ttyACM0 100 100
import sys, time, serial
def message(l, r):
    t = f'V,{l},{r}'
    x = 0
    for c in t.encode():
        x ^= c
    return f'${t}*{x:02X}\n'.encode()
s = serial.Serial(sys.argv[1], 115200, timeout=0.05)
time.sleep(2)                                   # an Arduino restarts when the port is opened
end = time.time() + 4
while time.time() < end:
    s.write(message(int(sys.argv[2]), int(sys.argv[3])))
    print(s.readline().decode(errors='replace').strip())
    time.sleep(0.05)
```

**3. Test with speed 0** (`0 0`). Pass: answers like `$S,0,0,25300,0*..` arrive and the battery value is right (compare with a multimeter).

**4. Turn each wheel by hand forward** while the program runs with `0 0`. Pass: its number increases by about 393 per turn (125 mm wheel).

| Result | Cause |
|---|---|
| Number decreases | Swap the two encoder wires A and B of this wheel (or change the sign, see step 5) |
| Number jumps by 1 up and down | One encoder channel is not connected |
| Wrong distance | `MM_PER_TICK` |

**5. Slow speed:** `100 100`. Pass: both wheels turn **forward** and both numbers increase by about 100 per second.

| Result | Cause |
|---|---|
| A wheel stops after half a second, flag 4 | Motor and encoder disagree. If the wheel turned backwards: change its `SIGN` **and** repeat step 4, the number must still increase when you turn it forward |
| Nothing turns, flag 2 | The emergency stop contact is open |
| Nothing turns, flag 0 | Motor driver without power, or PWM and DIR swapped |

`SIGN` changes the direction of the motor *and* of the counting together. If only the counting is wrong, swap the encoder wires. If only the motor is wrong, swap the motor wires.

**6. Watchdog.** Start `100 100` and pull the USB plug. Pass: the wheels stop within half a second. (If the board gets its power from USB, supply it separately; otherwise you test something else.)

**7. Emergency stop** during `100 100`: wheels stop, flag 2 appears.

**8. Measure `MAX_MM_S`.** Set it temporarily to a value that is too low (300), command 300, and read the real speed from the answers with `KP` and `KI` = 0. This is the speed at full PWM. Enter it.

## Tuning the speed controller

With the wheels in the air, then again on the floor with full weight:

1. `KI` = 0, `KP` = 0. The wheels reach roughly the wanted speed (feed-forward only). If they are more than 20 % off, correct `MAX_MM_S`.
2. Increase `KP` in steps of 0.2 until the wheel begins to vibrate or hum. Take half of that value.
3. Increase `KI` in steps of 1 until the speed reaches the wanted value within about half a second. If it swings above it and back, take less.
4. Hold a wheel gently: it must push harder. Let go: it must return to its speed without a jump.

Good values are found when `300 300` drives 3 m straight on the floor with less than 5 cm sideways error.

## Using another board

| Board | What to change |
|---|---|
| Arduino Uno | Only 2 interrupt pins: use one encoder channel per wheel and take the direction from the command |
| ESP32 | PWM with `ledcWrite`, encoders with the PCNT unit; Bluetooth and Wi-Fi off |
| STM32 (for example a "Nucleo" board) | Timers in encoder mode count without interrupts. Best choice for fast motors |
| Finished driver with serial or CAN protocol (RoboClaw, ODrive, VESC …) | No own program necessary: the bridge speaks its protocol. Check that its watchdog is switched on |

At more than about 20 000 edges per second an Arduino Mega spends most of its time with counting. Calculate: 0.5 m/s ÷ 0.153 mm = 3270 edges per second and wheel. That is fine.
