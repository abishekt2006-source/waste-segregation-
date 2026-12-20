/*
 * ESP32 Servo Controller for 4-DOF Robotic Arm (PCA9685 via I2C)
 * Hardware:
 *   - ESP32 DevKit (I2C: SDA = GPIO 21, SCL = GPIO 22)
 *   - PCA9685 16-Channel PWM Driver (Default I2C Address: 0x40)
 *   - Channel 0: MG995 Base
 *   - Channel 1: MG995 Shoulder
 *   - Channel 2: MG995 Elbow
 *   - Channel 3: SG90 Gripper
 *
 * Required Library (Arduino Library Manager):
 *   - "Adafruit PWM Servo Driver Library"
 *
 * Serial Protocol (115200 baud, newline-terminated):
 *   PING                 -> PONG
 *   HOME                 -> Moves all servos to home pose, replies OK:HOME
 *   STOP                 -> Emergency stop (halts motion), replies OK:STOP
 *   SET,<ch>,<angle>     -> Moves channel <ch> (0-3) to <angle>, replies OK:SET,<ch>,<angle>
 *   POSE,<b>,<s>,<e>,<g> -> Moves all 4 servos smoothly, replies OK:POSE
 */

#include <Wire.h>
#include <Adafruit_PWMServoDriver.h>

Adafruit_PWMServoDriver pwm = Adafruit_PWMServoDriver(0x40);

// PWM frequency for standard positional servos (50 Hz)
#define SERVO_FREQ 50

// Pulse width limits in microseconds (standard 0-180 positional servos)
#define US_MIN 500
#define US_MAX 2500

// Number of active servo channels
const int NUM_SERVOS = 4;

// Configurable joint angle limits [min, max] in degrees
const int MIN_ANGLE[NUM_SERVOS] = {0,   15,  15,  20};   // Base, Shoulder, Elbow, Gripper
const int MAX_ANGLE[NUM_SERVOS] = {180, 165, 165, 120};  // Adjust after running servo_calibration.py

// Safe Home Pose [Base, Shoulder, Elbow, Gripper]
const int HOME_POSE[NUM_SERVOS] = {90, 90, 90, 30};

int currentAngles[NUM_SERVOS] = {90, 90, 90, 30};
volatile bool emergencyStopped = false;

String inputBuffer = "";

// Convert angle (0-180) to 12-bit PCA9685 tick value (0-4095)
uint16_t angleToTicks(int angle) {
  long us = map(angle, 0, 180, US_MIN, US_MAX);
  // 50Hz period = 20,000 us -> 4096 ticks
  return (uint16_t)((us * 4096L) / 20000L);
}

int clampAngle(int ch, int angle) {
  if (angle < MIN_ANGLE[ch]) return MIN_ANGLE[ch];
  if (angle > MAX_ANGLE[ch]) return MAX_ANGLE[ch];
  return angle;
}

void writeServoRaw(int ch, int angle) {
  if (ch < 0 || ch >= NUM_SERVOS) return;
  int safeAngle = clampAngle(ch, angle);
  pwm.setPWM(ch, 0, angleToTicks(safeAngle));
  currentAngles[ch] = safeAngle;
}

// Smoothly move a single servo to target angle
void moveServoSmooth(int ch, int targetAngle, int stepDelayMs = 12) {
  if (ch < 0 || ch >= NUM_SERVOS || emergencyStopped) return;
  int safeTarget = clampAngle(ch, targetAngle);
  int start = currentAngles[ch];
  int step = (safeTarget > start) ? 1 : -1;

  for (int pos = start; pos != safeTarget; pos += step) {
    if (Serial.available() > 0) {
      // Check for incoming STOP command mid-motion
      String peekStr = Serial.readStringUntil('\n');
      peekStr.trim();
      if (peekStr == "STOP") {
        emergencyStopped = true;
        Serial.println("OK:STOP");
        return;
      }
    }
    writeServoRaw(ch, pos);
    delay(stepDelayMs);
  }
  writeServoRaw(ch, safeTarget);
}

// Smoothly move all 4 servos together
void movePoseSmooth(int b, int s, int e, int g, int stepDelayMs = 15) {
  if (emergencyStopped) return;
  int targets[NUM_SERVOS] = {
    clampAngle(0, b),
    clampAngle(1, s),
    clampAngle(2, e),
    clampAngle(3, g)
  };

  bool moving = true;
  while (moving && !emergencyStopped) {
    moving = false;
    if (Serial.available() > 0) {
      String cmd = Serial.readStringUntil('\n');
      cmd.trim();
      if (cmd == "STOP") {
        emergencyStopped = true;
        Serial.println("OK:STOP");
        return;
      }
    }
    for (int ch = 0; ch < NUM_SERVOS; ch++) {
      if (currentAngles[ch] < targets[ch]) {
        writeServoRaw(ch, currentAngles[ch] + 1);
        moving = true;
      } else if (currentAngles[ch] > targets[ch]) {
        writeServoRaw(ch, currentAngles[ch] - 1);
        moving = true;
      }
    }
    delay(stepDelayMs);
  }
}

void goHome() {
  emergencyStopped = false;
  movePoseSmooth(HOME_POSE[0], HOME_POSE[1], HOME_POSE[2], HOME_POSE[3]);
}

void processCommand(String cmd) {
  cmd.trim();
  if (cmd.length() == 0) return;

  if (cmd == "PING") {
    Serial.println("PONG");
  }
  else if (cmd == "STOP") {
    emergencyStopped = true;
    Serial.println("OK:STOP");
  }
  else if (cmd == "HOME") {
    goHome();
    Serial.println("OK:HOME");
  }
  else if (cmd.startsWith("SET,")) {
    emergencyStopped = false;
    int firstComma = cmd.indexOf(',');
    int secondComma = cmd.indexOf(',', firstComma + 1);
    if (secondComma == -1) {
      Serial.println("ERR:BAD_FORMAT");
      return;
    }
    int ch = cmd.substring(firstComma + 1, secondComma).toInt();
    int angle = cmd.substring(secondComma + 1).toInt();
    if (ch < 0 || ch >= NUM_SERVOS) {
      Serial.println("ERR:INVALID_CHANNEL");
      return;
    }
    moveServoSmooth(ch, angle);
    Serial.print("OK:SET,");
    Serial.print(ch);
    Serial.print(",");
    Serial.println(currentAngles[ch]);
  }
  else if (cmd.startsWith("POSE,")) {
    emergencyStopped = false;
    int idx1 = cmd.indexOf(',');
    int idx2 = cmd.indexOf(',', idx1 + 1);
    int idx3 = cmd.indexOf(',', idx2 + 1);
    int idx4 = cmd.indexOf(',', idx3 + 1);
    if (idx1 == -1 || idx2 == -1 || idx3 == -1 || idx4 == -1) {
      Serial.println("ERR:BAD_FORMAT");
      return;
    }
    int b = cmd.substring(idx1 + 1, idx2).toInt();
    int s = cmd.substring(idx2 + 1, idx3).toInt();
    int e = cmd.substring(idx3 + 1, idx4).toInt();
    int g = cmd.substring(idx4 + 1).toInt();
    movePoseSmooth(b, s, e, g);
    Serial.println("OK:POSE");
  }
  else {
    Serial.println("ERR:UNKNOWN_CMD");
  }
}

void setup() {
  Serial.begin(115200);
  Wire.begin(21, 22); // ESP32 default SDA=21, SCL=22

  pwm.begin();
  pwm.setOscillatorFrequency(27000000);
  pwm.setPWMFreq(SERVO_FREQ);
  delay(10);

  // Initialize to safe home pose
  for (int ch = 0; ch < NUM_SERVOS; ch++) {
    writeServoRaw(ch, HOME_POSE[ch]);
  }

  Serial.println("ESP32_PCA9685_READY");
}

void loop() {
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\n') {
      processCommand(inputBuffer);
      inputBuffer = "";
    } else if (c != '\r') {
      inputBuffer += c;
    }
  }
}
