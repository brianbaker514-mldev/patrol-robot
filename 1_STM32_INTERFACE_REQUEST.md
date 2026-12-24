# STM32 interface request

The Pi sends one movement vector (X, Y) over RS232. The Pi software already supports several formats;
only settings change. Please answer the questions and confirm the four required behaviours.

## A. Required for safe autonomous driving
| # | Behaviour | Why |
|---|---|---|
| 1 | **Command watchdog:** stop the motors if no valid Pi command arrives for 300 ms | In simulation without it, a pulled cable let the robot drive 2.7 m further and hit a wall. The Pi cannot prevent this |
| 2 | **Remote has priority:** any remote input overrides the Pi at once, and the Pi stays ignored for at least 0.5 s after the last remote input | The remote does not pass through the Pi |
| 3 | **Remote link loss = stop:** if Zigbee stops while driving by remote, stop within 500 ms | Same risk as 1 |
| 4 | **Start-up = stop:** motors stay off after power-up, reset or E-stop release until a new non-zero command | Prevents sudden motion |

An emergency stop that cuts motor power in hardware, independent of both computers, is also required.

## B. Questions
1. Port: baud rate, data bits, parity, stop bits? True RS232 levels (+/-) or 3.3 V UART?
   **True RS232 must never be connected directly to Raspberry Pi GPIO pins.**
2. Exact bytes of one command? Please send 3 real examples: stop, forward, turn left.
3. Which axis is forward? Which sign is left?
4. What does a length of 100 mean in m/s? Minimum length that moves the robot? Maximum?
5. What does the sideways part do?
   - **"mix" (preferred):** X = forward speed, Y = turning speed; X=0, Y>0 turns left on the spot
   - **"heading":** the robot steers until its nose points along the vector
6. Is a vector executed until the next one arrives, or for a fixed time or distance?
7. How often may the Pi send? (Planned: 20 times per second)
8. Can the STM32 send its status? Even mode + measured speed at 20 Hz helps a lot.

## C. Proposed frames, if the format is still open
115200 8N1, little endian, CRC-8 (polynomial 0x07, start 0) over all bytes after `AA 55`.

**Pi -> STM32, 10 bytes, 20 Hz**
| Byte | 0-1 | 2 | 3 | 4-5 | 6-7 | 8 | 9 |
|---|---|---|---|---|---|---|---|
| | AA 55 | 01 | sequence | X int16, mm/s | Y int16 | 1 = drive, 0 = stop | CRC |

**STM32 -> Pi, 13 bytes, 20 Hz**
| Byte | 0-1 | 2 | 3 | 4 | 5 | 6-7 | 8-9 | 10-11 | 12 |
|---|---|---|---|---|---|---|---|---|---|
| | AA 55 | 81 | sequence | mode: 0 idle, 1 remote, 2 Pi, 3 fault | fault code | speed int16 mm/s | yaw rate int16 mrad/s | battery mV | CRC |

Example, X = 100, Y = 0, drive: `AA 55 01 01 64 00 00 00 01 D2`

With status feedback, the Pi noticed a remote takeover in 0.3 s in simulation, instead of 1.25 s.
