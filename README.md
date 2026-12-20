# Waste Segregation using 4-DOF Robotic Arm, ESP32 & NVIDIA Jetson Nano

An automated 4-bin waste segregation system powered by **YOLOv8** computer vision on an **NVIDIA Jetson Nano**, offline **Vosk** voice commands ("JARVIS"), and an **ESP32 + PCA9685** servo controller driving a 3D-printed robotic arm (**3 × MG995 + 1 × SG90**).

---

## 🏗️ System Architecture

```
[USB Webcam] ──> [Jetson Nano: YOLOv8 + Voice (JARVIS)]
                        │
                 (USB Serial 115200)
                        ▼
                 [ESP32 DevKit] ──(I2C: GPIO 21/22)──> [PCA9685 Driver] <── [External 5V/6V 3A Power]
                                                             │
                                        ┌────────────────────┼────────────────────┐
                                      Ch 0                 Ch 1                 Ch 2                 Ch 3
                                  MG995 Base          MG995 Shoulder       MG995 Elbow          SG90 Gripper
```

---

## 🔌 Wiring Diagram

### 1. Jetson Nano ↔ ESP32
- Connect **ESP32 DevKit** to any **USB port** on the Jetson Nano using a data-capable Micro-USB / USB-C cable.

### 2. ESP32 ↔ PCA9685 (I2C)
| PCA9685 Pin | ESP32 Pin | Function |
| :--- | :--- | :--- |
| **GND** | **GND** | Common Ground |
| **VCC** | **3.3V** (or **5V/VIN**) | Logic Power |
| **SDA** | **GPIO 21** | I2C Data |
| **SCL** | **GPIO 22** | I2C Clock |

### 3. PCA9685 ↔ Servos & External Power
> [!CAUTION]
> **Never power the servos from the ESP32 or Jetson Nano!** Always connect an **external 5V–6V (3A+) power supply** to the PCA9685 blue screw terminal (`V+` and `GND`).

| PCA9685 Channel | Servo Motor | Joint Role |
| :--- | :--- | :--- |
| **Channel 0** | MG995 | Base Rotation |
| **Channel 1** | MG995 | Shoulder |
| **Channel 2** | MG995 | Elbow |
| **Channel 3** | SG90 | Gripper |

---

## 📂 Project Files
- `esp32/esp32_servo_controller.ino` — ESP32 firmware receiving USB serial commands and driving PCA9685 over I2C.
- `arm_controller.py` — Jetson USB-serial arm controller with configurable joint limits, thread-safe motion locking, and simulation fallback.
- `servo_calibration.py` — Interactive utility to test and calibrate each servo (0–180°) individually.
- `manual_control.py` — Remote keyboard control for all 4 servos, gripper open/close, home, and emergency stop.
- `main_system.py` — Full autonomous pipeline (YOLOv8 vision + JARVIS voice + ESP32 arm control).
- `test_webcam.py` — Standalone YOLOv8 webcam detection test.
- `voice_control.py` — Offline Vosk STT + TTS voice assistant ("JARVIS").
- `best.pt` / `best.onnx` — Trained YOLOv8 waste detection weights.

---

## 🛠️ Installation & Setup

### Step 1: Flash the ESP32
1. Open `esp32/esp32_servo_controller.ino` in **Arduino IDE**.
2. Install **Adafruit PWM Servo Driver Library** from the Arduino Library Manager.
3. Select your **ESP32 Dev Module** board and COM/USB port, then click **Upload**.

### Step 2: Install Python Dependencies (Jetson Nano / PC)
```bash
pip3 install pyserial ultralytics opencv-python sounddevice vosk pyttsx3
```
*(On Linux/Jetson, grant USB serial permissions if needed: `sudo usermod -aG dialout $USER` and reboot).*

---

## 🚀 Execution Steps (Recommended Order)

1. **Calibrate Each Servo** (find safe min/max angles for your 3D-printed arm):
   ```bash
   python3 servo_calibration.py
   ```
   Update `JOINT_LIMITS` in `arm_controller.py` and `MIN_ANGLE`/`MAX_ANGLE` in `esp32/esp32_servo_controller.ino` if needed.

2. **Test Manual Remote Control**:
   ```bash
   python3 manual_control.py
   ```
   Verify all 4 servos, gripper open/close (`o`/`c`), home (`h`), and emergency stop (`s`).

3. **Run the Full Autonomous System (YOLO + Voice + Arm)**:
   ```bash
   python3 main_system.py
   ```
   - Say **"Hello Jarvis"** or **"Sort"** (or press `S` on the keyboard) to scan and sort items into **Plastic, Metal, Paper, or E-Waste** bins.
