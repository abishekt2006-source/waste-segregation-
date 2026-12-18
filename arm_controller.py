import time
import sys

# Try importing real PCA9685 hardware library (available on Jetson Nano)
# If running on PC/Laptop for testing, falls back to Virtual Arm Mode
try:
    from adafruit_servokit import ServoKit
    kit = ServoKit(channels=16)
    
    # Configure channels 0, 1, 2 for 360-degree positional servos (500us to 2500us)
    for ch in [0, 1, 2]:
        kit.servo[ch].actuation_range = 360
        kit.servo[ch].set_pulse_width_range(500, 2500)
    HARDWARE_CONNECTED = True
    print("[HARDWARE] PCA9685 I2C Servo Controller connected successfully.")
except Exception as e:
    HARDWARE_CONNECTED = False
    kit = None
    print(f"[SIMULATION MODE] PCA9685 not detected ({e}). Running in Virtual Arm Mode.")

# Pin assignments on PCA9685 board
SERVO_BASE = 0  # Channel 0: Base rotation (Yaw)
SERVO_ARM  = 1  # Channel 1: Arm reach / elevation
SERVO_CLAW = 2  # Channel 2: Gripper claw

# 4-Bin Layout across 360-degree Base Rotation
# (Center pick zone is at 180 degrees)
BASE_HOME    = 180   # Center facing pickup zone
BASE_PLASTIC = 90    # Left: Plastic Bin
BASE_METAL   = 270   # Right: Metal Bin
BASE_PAPER   = 45    # Far Left: Paper Bin
BASE_EWASTE  = 315   # Far Right: E-Waste Bin

ARM_UP       = 90    # Upright / Transport elevation
ARM_DOWN     = 180   # Reaching down to the table surface

CLAW_OPEN    = 90    # Wide open to encircle item
CLAW_CLOSE   = 180   # Firmly clamped onto item

current_angles = {SERVO_BASE: BASE_HOME, SERVO_ARM: ARM_UP, SERVO_CLAW: CLAW_OPEN}

def move_smooth(channel, target_angle, speed_delay=0.01):
    """Gradually transitions servo to target angle to prevent sudden mechanical jerks."""
    global current_angles
    start_angle = current_angles.get(channel, target_angle)
    step = 2 if target_angle > start_angle else -2

    if HARDWARE_CONNECTED and kit is not None:
        try:
            for angle in range(int(start_angle), int(target_angle), step):
                kit.servo[channel].angle = angle
                time.sleep(speed_delay)
            kit.servo[channel].angle = target_angle
        except Exception as err:
            print(f"[PCA9685 Error]: {err}")
    else:
        # Virtual simulation delay
        time.sleep(abs(target_angle - start_angle) * 0.003)

    current_angles[channel] = target_angle

def go_home():
    """Sets arm to safe resting home position."""
    print("[ARM] Resetting to HOME position (180 deg)...")
    move_smooth(SERVO_CLAW, CLAW_OPEN)
    move_smooth(SERVO_ARM, ARM_UP)
    move_smooth(SERVO_BASE, BASE_HOME)

def pick_item():
    """Sequence to lower arm, grab item, and lift off table."""
    print("[ARM] 1. Aligning over item (180 deg)...")
    move_smooth(SERVO_BASE, BASE_HOME)
    move_smooth(SERVO_CLAW, CLAW_OPEN)
    time.sleep(0.3)

    print("[ARM] 2. Lowering reach to table...")
    move_smooth(SERVO_ARM, ARM_DOWN)
    time.sleep(0.4)

    print("[ARM] 3. Clamping claw firmly...")
    move_smooth(SERVO_CLAW, CLAW_CLOSE)
    time.sleep(0.5)

    print("[ARM] 4. Lifting item off table...")
    move_smooth(SERVO_ARM, ARM_UP)
    time.sleep(0.4)

def sort_to_plastic():
    """Complete sequence: Pick -> Rotate to Plastic Bin -> Drop -> Home"""
    pick_item()
    print(f"[ARM] 5. Rotating to PLASTIC bin ({BASE_PLASTIC} deg)...")
    move_smooth(SERVO_BASE, BASE_PLASTIC)
    time.sleep(0.4)

    print("[ARM] 6. Opening claw -> Dropping Plastic item...")
    move_smooth(SERVO_CLAW, CLAW_OPEN)
    time.sleep(0.5)

    go_home()
    print("[ARM] Plastic sorting cycle finished.\n")

def sort_to_metal():
    """Complete sequence: Pick -> Rotate to Metal Bin -> Drop -> Home"""
    pick_item()
    print(f"[ARM] 5. Rotating to METAL bin ({BASE_METAL} deg)...")
    move_smooth(SERVO_BASE, BASE_METAL)
    time.sleep(0.4)

    print("[ARM] 6. Opening claw -> Dropping Metal item...")
    move_smooth(SERVO_CLAW, CLAW_OPEN)
    time.sleep(0.5)

    go_home()
    print("[ARM] Metal sorting cycle finished.\n")

def sort_to_paper():
    """Complete sequence: Pick -> Rotate to Paper Bin -> Drop -> Home"""
    pick_item()
    print(f"[ARM] 5. Rotating to PAPER bin ({BASE_PAPER} deg)...")
    move_smooth(SERVO_BASE, BASE_PAPER)
    time.sleep(0.4)

    print("[ARM] 6. Opening claw -> Dropping Paper item...")
    move_smooth(SERVO_CLAW, CLAW_OPEN)
    time.sleep(0.5)

    go_home()
    print("[ARM] Paper sorting cycle finished.\n")

def sort_to_ewaste():
    """Complete sequence: Pick -> Rotate to E-Waste Bin -> Drop -> Home"""
    pick_item()
    print(f"[ARM] 5. Rotating to E-WASTE bin ({BASE_EWASTE} deg)...")
    move_smooth(SERVO_BASE, BASE_EWASTE)
    time.sleep(0.4)

    print("[ARM] 6. Opening claw -> Dropping E-Waste item...")
    move_smooth(SERVO_CLAW, CLAW_OPEN)
    time.sleep(0.5)

    go_home()
    print("[ARM] E-Waste sorting cycle finished.\n")

if __name__ == "__main__":
    print("Testing 4-Bin Robotic Arm Controller...")
    go_home()
    time.sleep(1)
    sort_to_plastic()
    sort_to_metal()
    sort_to_paper()
    sort_to_ewaste()
