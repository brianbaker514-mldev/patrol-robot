# STM32 interface

**Source:** the program that runs on the robot today, `main_.py` (dated 2026/09/01), pages 24-29 of the printout. The
STM32 program itself was not available. No change to the STM32 is needed.

## 1. Messages (known)
`/dev/SGUTTL`, 19200 baud, 8N1, no checksum. One reply for every message. Numbers are 2 bytes, high byte first.

**Pi -> STM32, 16 bytes: "you are here, drive there"**
| Byte | 0 | 1-2 | 3-4 | 5-6 | 7-8 | 9-10 | 11-12 | 13 | 14 | 15 |
|---|---|---|---|---|---|---|---|---|---|---|
| | 55 | X now | Y now | heading now | X target | Y target | heading target | control | light | AA |

**STM32 -> Pi, 22 bytes**
| Byte | 0 | 1 | 2-3 | 4 | 5-6 | 7-8 | 9 | 10 | 11-20 | 21 |
|---|---|---|---|---|---|---|---|---|---|---|
| | 55 | ? | X | ? | Y | heading | 1 = stopped | battery | ? | AA |

X, Y in cm; heading in 0.001 rad, 0 to 6283, counter-clockwise. Negative numbers are impossible.

## 2. How the Pi uses them
| Situation | Message |
|---|---|
| Driving | A target up to 0.5 m ahead, 10 times per second. It moves ahead at the speed Nav2 wants |
| Stop | **New target = the present position.** The old program has no stop command; this uses the existing message |
| Standing | Control 0: only asks for the position |

The STM32 chooses its own speed. The Pi can only keep the average speed down.

## 3. Worked out from the old program, not confirmed
| Assumption | Checked in the researcher guide |
|---|---|
| Control 0 = only ask, 1 = new target, 2 = same target with corrected position | Step 4, `ask` and `forward` |
| Target = present position stops the wheels | Step 4, `stop` |
| The STM32 turns to the target heading, also on the spot | Step 4, `left` |
| Without messages it drives on to the last target | Step 4, cable test |
| The remote has priority, and the robot does not return to an old target afterwards | Step 5 |

## 4. If the STM32 program is ever changed
Most useful first: stop the motors when no message arrives for 0.5 s; stop at once on a control value of its own (for
example 3); report "remote active"; accept a speed limit; add a checksum.

An emergency stop that cuts motor power in hardware, independent of both computers, is required in any case.
