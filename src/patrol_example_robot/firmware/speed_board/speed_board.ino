/* EXAMPLE program for the motor board of a robot with two driven wheels. Counterpart: patrol_example_robot/speed_bridge.py
 *
 * Board: Arduino Mega 2560 (6 interrupt pins). An Uno has only 2 interrupt pins: use one encoder channel per wheel there.
 * Motor driver: any with one PWM and one direction input per motor. Encoders: two channels (A, B) per wheel.
 * It compiles, but was NOT tested on a real robot. First test with the wheels off the ground, and with a hardware
 * E-stop that cuts the motor power without this program.
 *
 * REPLACE: every number and pin in the block "THIS ROBOT".
 */

// ---------- THIS ROBOT --------------------------------------------------------------------------------------------------
const long  BAUD = 115200;                 // the same as baud in [stm32] of ~/patrol_config.ini
const float MM_PER_TICK = 0.1534;          // wheel circumference in mm / encoder edges per wheel turn. 125 mm wheel, 2560 edges
const float MAX_MM_S = 600;                // wheel speed at full PWM. Measure it with the wheels off the ground
const int   SIGN_L = 1, SIGN_R = -1;       // -1 if a positive number turns this wheel backwards (motors are mirrored)
const byte  ENC_L_A = 2, ENC_L_B = 3, ENC_R_A = 18, ENC_R_B = 19;
const byte  PWM_L = 5, DIR_L = 4, PWM_R = 6, DIR_R = 7;
const byte  ESTOP_PIN = 22;                // second contact of the E-stop, closed to GND in normal operation
const byte  BATTERY_PIN = A0;
const float MV_PER_STEP = 29.3;            // 5000 mV / 1024 x divider ratio 6 (50 kOhm and 10 kOhm)
const float KP = 0.4, KI = 2.0;            // speed controller: PWM steps per mm/s of error, and per mm of summed error
const float MAX_ACCEL = 800;               // mm/s2, protects gears
const unsigned long WATCHDOG_MS = 300;     // no message for this long = stop
const unsigned long STEP_MS = 10;          // 100 control steps per second
// ------------------------------------------------------------------------------------------------------------------------

volatile long ticksL = 0, ticksR = 0;
// Counts up when channel A changes before channel B. If a wheel counts the wrong way, swap its two encoder wires.
void edgeLA() { ticksL += digitalRead(ENC_L_A) != digitalRead(ENC_L_B) ? 1 : -1; }
void edgeLB() { ticksL += digitalRead(ENC_L_A) == digitalRead(ENC_L_B) ? 1 : -1; }
void edgeRA() { ticksR += digitalRead(ENC_R_A) != digitalRead(ENC_R_B) ? 1 : -1; }
void edgeRB() { ticksR += digitalRead(ENC_R_A) == digitalRead(ENC_R_B) ? 1 : -1; }

struct Wheel {
  byte pwm, dir;
  int sign;
  float wanted, ramp, sum, wrong;          // mm/s, mm/s, mm, s
  long last;
};
Wheel L = {PWM_L, DIR_L, SIGN_L, 0, 0, 0, 0, 0}, R = {PWM_R, DIR_R, SIGN_R, 0, 0, 0, 0, 0};
// Encoder wires swapped or broken = the controller would run away at full speed. Then everything stays off until a restart.
bool runaway = false;
unsigned long lastMessage = 0, lastStep = 0;
char line[48];
byte length = 0;

byte checksum(const char *from, const char *to) {
  byte x = 0;
  while (from < to) x ^= *from++;
  return x;
}

bool estop() { return digitalRead(ESTOP_PIN) == HIGH; }     // open contact or broken wire = pressed

void off(Wheel &w) {
  w.wanted = w.ramp = w.sum = 0;
  analogWrite(w.pwm, 0);
}

void control(Wheel &w, long ticks, float dt) {
  float speed = w.sign * (ticks - w.last) * MM_PER_TICK / dt;
  w.last = ticks;
  // The wheel must turn the way it was told, and must not stand still at high power.
  bool wrong = (w.ramp * speed < 0 && fabs(speed) > 60) || (fabs(w.ramp) > 100 && fabs(speed) < 5);
  w.wrong = wrong ? w.wrong + dt : 0;
  if (w.wrong > 0.5) runaway = true;
  float step = MAX_ACCEL * dt;
  w.ramp += constrain(w.wanted - w.ramp, -step, step);
  if (w.ramp == 0 && w.wanted == 0) { w.sum = 0; analogWrite(w.pwm, 0); return; }
  float error = w.ramp - speed;
  w.sum = constrain(w.sum + error * dt, -60, 60);            // limited, or it would grow while the wheel is blocked
  float out = 255 * w.ramp / MAX_MM_S + KP * error + KI * w.sum;
  out = constrain(out, -255, 255) * w.sign;
  digitalWrite(w.dir, out >= 0 ? HIGH : LOW);
  analogWrite(w.pwm, (int)fabs(out));
}

void answer() {
  noInterrupts();
  long l = ticksL, r = ticksR;
  interrupts();
  char t[48];
  long mv = (long)(analogRead(BATTERY_PIN) * MV_PER_STEP);
  // flags: 1 = remote is driving (add it if your board receives a remote), 2 = E-stop pressed, 4 = encoder or motor fault
  snprintf(t, sizeof t, "S,%ld,%ld,%ld,%d", (long)(L.sign * l * MM_PER_TICK), (long)(R.sign * r * MM_PER_TICK), mv,
           (estop() ? 2 : 0) + (runaway ? 4 : 0));
  char end[6];
  snprintf(end, sizeof end, "*%02X", checksum(t, t + strlen(t)));
  Serial.print('$'); Serial.print(t); Serial.print(end); Serial.print('\n');
}

void message() {                                             // line = "$V,300,-150*7C"
  char *star = strchr(line, '*');
  if (line[0] != '$' || line[1] != 'V' || !star) return;
  if (strtol(star + 1, NULL, 16) != checksum(line + 1, star)) return;
  int l, r;
  if (sscanf(line + 2, ",%d,%d", &l, &r) != 2) return;
  L.wanted = constrain(l, -MAX_MM_S, MAX_MM_S);
  R.wanted = constrain(r, -MAX_MM_S, MAX_MM_S);
  lastMessage = millis();
  answer();
}

void setup() {
  Serial.begin(BAUD);
  const byte outputs[] = {PWM_L, DIR_L, PWM_R, DIR_R}, inputs[] = {ENC_L_A, ENC_L_B, ENC_R_A, ENC_R_B, ESTOP_PIN};
  for (byte p : outputs) pinMode(p, OUTPUT);
  for (byte p : inputs) pinMode(p, INPUT_PULLUP);
  off(L); off(R);
  attachInterrupt(digitalPinToInterrupt(ENC_L_A), edgeLA, CHANGE);
  attachInterrupt(digitalPinToInterrupt(ENC_L_B), edgeLB, CHANGE);
  attachInterrupt(digitalPinToInterrupt(ENC_R_A), edgeRA, CHANGE);
  attachInterrupt(digitalPinToInterrupt(ENC_R_B), edgeRB, CHANGE);
}

void loop() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n') { line[length] = 0; message(); length = 0; }
    else if (c == '$') { line[0] = c; length = 1; }          // a new message begins, whatever came before
    else if (length > 0 && length < sizeof line - 1) line[length++] = c;
  }
  unsigned long now = millis();
  if (now - lastStep < STEP_MS) return;
  float dt = (now - lastStep) / 1000.0;
  lastStep = now;
  noInterrupts();
  long l = ticksL, r = ticksR;
  interrupts();
  if (estop() || runaway) { off(L); off(R); L.last = l; R.last = r; return; }
  if (now - lastMessage > WATCHDOG_MS) L.wanted = R.wanted = 0;
  control(L, l, dt);
  control(R, r, dt);
}
