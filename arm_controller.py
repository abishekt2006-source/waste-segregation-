"""
ESP32 USB-Serial Robotic Arm Controller
Communicates with ESP32 DevKit + PCA9685 over USB Serial (115200 baud).
Falls back to Simulation Mode if ESP32 is not connected.

Servo Channel Assignments:
  Channel 0: MG995 Base
  Channel 1: MG995 Shoulder
  Channel 2: MG995 Elbow
  Channel 3: SG90 Gripper
"""

import time
import threading

try:
    import serial
    import serial.tools.list_ports
    PYSERIAL_AVAILABLE = True
except ImportError:
    PYSERIAL_AVAILABLE = False

# ==============================================================================
# CONFIGURATION & JOINT LIMITS (0 - 180 Positional Servos)
# ==============================================================================
SERVO_BASE     = 0  # MG995 Base
SERVO_SHOULDER = 1  # MG995 Shoulder
SERVO_ELBOW    = 2  # MG995 Elbow
SERVO_GRIPPER  = 3  # SG90 Gripper

JOINT_NAMES = {
    SERVO_BASE:     "Base (MG995)",
    SERVO_SHOULDER: "Shoulder (MG995)",
    SERVO_ELBOW:    "Elbow (MG995)",
    SERVO_GRIPPER:  "Gripper (SG90)",
}

# Configurable [min_angle, max_angle] limits for each joint (degrees)
# Update these values after running servo_calibration.py
JOINT_LIMITS = {
    SERVO_BASE:     (0, 180),
    SERVO_SHOULDER: (15, 165),
    SERVO_ELBOW:    (15, 165),
    SERVO_GRIPPER:  (20, 120),
}

# Gripper presets
GRIPPER_OPEN  = 30
GRIPPER_CLOSE = 100

# Calibrated 4-DOF Poses: (base, shoulder, elbow, gripper)
POSE_HOME        = (90, 90, 90, GRIPPER_OPEN)
POSE_PICK_HOVER  = (90, 115, 70, GRIPPER_OPEN)
POSE_PICK_DOWN   = (90, 135, 55, GRIPPER_OPEN)
POSE_PICK_GRAB   = (90, 135, 55, GRIPPER_CLOSE)
POSE_PICK_LIFT   = (90, 95, 85, GRIPPER_CLOSE)

# Bin drop poses (Base angles across 0-180 positional range)
BIN_POSES = {
    "PLASTIC": (35,  105, 75, GRIPPER_CLOSE),
    "PAPER":   (65,  105, 75, GRIPPER_CLOSE),
    "METAL":   (120, 105, 75, GRIPPER_CLOSE),
    "E-WASTE": (155, 105, 75, GRIPPER_CLOSE),
}

# ==============================================================================
# SERIAL CONNECTION & THREAD SAFETY
# ==============================================================================
BAUD_RATE = 115200
SERIAL_TIMEOUT = 3.0

_serial_conn = None
_serial_lock = threading.Lock()
_motion_lock = threading.Lock()
HARDWARE_CONNECTED = False

current_angles = {
    SERVO_BASE: POSE_HOME[0],
    SERVO_SHOULDER: POSE_HOME[1],
    SERVO_ELBOW: POSE_HOME[2],
    SERVO_GRIPPER: POSE_HOME[3],
}


def _find_esp32_port():
    """Auto-detects ESP32 USB serial port on Linux (Jetson) or Windows."""
    if not PYSERIAL_AVAILABLE:
        return None
    ports = serial.tools.list_ports.comports()
    for p in ports:
        desc = (p.description or "").lower()
        dev = (p.device or "").lower()
        if any(k in desc for k in ["cp210", "ch340", "usb serial", "uart", "esp32"]) or \
           any(k in dev for k in ["ttyusb", "ttyacm"]):
            return p.device
    return ports[0].device if ports else None


def connect(port=None, baud=BAUD_RATE):
    """Connects to ESP32 over USB serial. Returns True if connected."""
    global _serial_conn, HARDWARE_CONNECTED
    if not PYSERIAL_AVAILABLE:
        print("[SIMULATION MODE] pyserial not installed. Running in Virtual Arm Mode.")
        HARDWARE_CONNECTED = False
        return False

    target_port = port or _find_esp32_port()
    if not target_port:
        print("[SIMULATION MODE] No ESP32 USB serial port found. Running in Virtual Arm Mode.")
        HARDWARE_CONNECTED = False
        return False

    try:
        conn = serial.Serial(target_port, baud, timeout=SERIAL_TIMEOUT)
        time.sleep(2.0)  # Wait for ESP32 reset on serial open
        conn.reset_input_buffer()
        conn.write(b"PING\n")
        resp = conn.readline().decode("utf-8", errors="ignore").strip()
        if "PONG" in resp or "READY" in resp:
            _serial_conn = conn
            HARDWARE_CONNECTED = True
            print(f"[HARDWARE] ESP32 connected on {target_port} ({baud} baud).")
            return True
        else:
            conn.close()
            print(f"[SIMULATION MODE] Port {target_port} did not respond to PING (got '{resp}').")
    except Exception as e:
        print(f"[SIMULATION MODE] Could not open {target_port}: {e}")

    HARDWARE_CONNECTED = False
    return False


def disconnect():
    """Closes the serial connection cleanly."""
    global _serial_conn, HARDWARE_CONNECTED
    if _serial_conn and _serial_conn.is_open:
        _serial_conn.close()
    _serial_conn = None
    HARDWARE_CONNECTED = False


def clamp_angle(channel, angle):
    """Clamps angle to configured joint limits."""
    min_a, max_a = JOINT_LIMITS.get(channel, (0, 180))
    return max(min_a, min(max_a, int(angle)))


def _send_command(cmd):
    """Sends a single command line to ESP32 and waits for acknowledgment."""
    if not HARDWARE_CONNECTED or _serial_conn is None:
        time.sleep(0.15)
        return "OK:SIM"

    with _serial_lock:
        try:
            _serial_conn.reset_input_buffer()
            _serial_conn.write((cmd.strip() + "\n").encode("utf-8"))
            resp = _serial_conn.readline().decode("utf-8", errors="ignore").strip()
            if resp.startswith("ERR"):
                print(f"[ESP32 ERROR] Command '{cmd}' -> {resp}")
            return resp
        except Exception as e:
            print(f"[SERIAL ERROR] Lost connection during '{cmd}': {e}")
            return f"ERR:{e}"


# ==============================================================================
# SERVO & POSE CONTROL API
# ==============================================================================
def set_servo(channel, angle):
    """Moves a single servo (0-3) to target angle within configured limits."""
    if channel not in JOINT_NAMES:
        raise ValueError(f"Invalid servo channel: {channel}. Must be 0-3.")
    safe_angle = clamp_angle(channel, angle)
    resp = _send_command(f"SET,{channel},{safe_angle}")
    current_angles[channel] = safe_angle
    return resp


def set_all_servos(base, shoulder, elbow, gripper):
    """Moves all 4 servos smoothly to the specified angles."""
    b = clamp_angle(SERVO_BASE, base)
    s = clamp_angle(SERVO_SHOULDER, shoulder)
    e = clamp_angle(SERVO_ELBOW, elbow)
    g = clamp_angle(SERVO_GRIPPER, gripper)
    resp = _send_command(f"POSE,{b},{s},{e},{g}")
    current_angles[SERVO_BASE] = b
    current_angles[SERVO_SHOULDER] = s
    current_angles[SERVO_ELBOW] = e
    current_angles[SERVO_GRIPPER] = g
    return resp


def open_gripper():
    print("[ARM] Opening gripper...")
    return set_servo(SERVO_GRIPPER, GRIPPER_OPEN)


def close_gripper():
    print("[ARM] Closing gripper...")
    return set_servo(SERVO_GRIPPER, GRIPPER_CLOSE)


def emergency_stop():
    """Immediately sends STOP command to ESP32 (bypasses motion lock)."""
    print("[ARM] !!! EMERGENCY STOP !!!")
    return _send_command("STOP")


def go_home():
    """Moves arm to safe resting home position."""
    with _motion_lock:
        print("[ARM] Moving to HOME pose...")
        resp = _send_command("HOME")
        current_angles[SERVO_BASE] = POSE_HOME[0]
        current_angles[SERVO_SHOULDER] = POSE_HOME[1]
        current_angles[SERVO_ELBOW] = POSE_HOME[2]
        current_angles[SERVO_GRIPPER] = POSE_HOME[3]
        return resp


def is_busy():
    """Returns True if a movement sequence is currently running."""
    return _motion_lock.locked()


def _pick_and_place(bin_name):
    """Thread-safe pick-and-place sequence for a target bin."""
    if not _motion_lock.acquire(blocking=False):
        print(f"[ARM BUSY] Ignoring '{bin_name}' request: another sequence is in progress.")
        return False

    try:
        if bin_name not in BIN_POSES:
            print(f"[ARM ERROR] Unknown bin '{bin_name}'.")
            return False

        print(f"[ARM] Starting pick-and-place for {bin_name}...")
        set_all_servos(*POSE_PICK_HOVER)
        time.sleep(0.2)
        set_all_servos(*POSE_PICK_DOWN)
        time.sleep(0.2)
        set_all_servos(*POSE_PICK_GRAB)
        time.sleep(0.3)
        set_all_servos(*POSE_PICK_LIFT)
        time.sleep(0.2)

        drop_pose = BIN_POSES[bin_name]
        print(f"[ARM] Rotating to {bin_name} bin...")
        set_all_servos(*drop_pose)
        time.sleep(0.3)

        print(f"[ARM] Releasing item into {bin_name} bin...")
        set_servo(SERVO_GRIPPER, GRIPPER_OPEN)
        time.sleep(0.3)

        print("[ARM] Returning to HOME pose...")
        _send_command("HOME")
        current_angles.update({
            SERVO_BASE: POSE_HOME[0],
            SERVO_SHOULDER: POSE_HOME[1],
            SERVO_ELBOW: POSE_HOME[2],
            SERVO_GRIPPER: POSE_HOME[3],
        })
        print(f"[ARM] {bin_name} sorting cycle complete.\n")
        return True
    except Exception as e:
        print(f"[ARM ERROR] Sequence failed: {e}")
        return False
    finally:
        _motion_lock.release()


def sort_to_plastic():
    return _pick_and_place("PLASTIC")


def sort_to_metal():
    return _pick_and_place("METAL")


def sort_to_paper():
    return _pick_and_place("PAPER")


def sort_to_ewaste():
    return _pick_and_place("E-WASTE")


# Auto-connect on import
connect()

if __name__ == "__main__":
    print("Testing 4-DOF ESP32 Robotic Arm Controller...")
    go_home()
    time.sleep(0.5)
    sort_to_plastic()
    sort_to_metal()
    disconnect()
