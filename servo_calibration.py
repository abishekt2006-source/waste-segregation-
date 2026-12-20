"""
Servo Calibration Tool for 4-DOF Robotic Arm (ESP32 + PCA9685)
Test and calibrate each servo individually to find safe min/max angle limits.
"""

import arm_controller as arm


def calibrate_servo(channel):
    name = arm.JOINT_NAMES[channel]
    min_lim, max_lim = arm.JOINT_LIMITS[channel]
    current = arm.current_angles[channel]

    print(f"\n--- Calibrating Channel {channel}: {name} ---")
    print(f"Current configured limits: {min_lim}° to {max_lim}°")
    print("Commands: '+' (+5°), '-' (-5°), '++' (+15°), '--' (-15°),")
    print("          or type an exact angle (0-180), 'done' to finish.")

    while True:
        cmd = input(f"[Ch {channel} @ {current}°] > ").strip().lower()
        if cmd == "done":
            break
        elif cmd == "+":
            current += 5
        elif cmd == "-":
            current -= 5
        elif cmd == "++":
            current += 15
        elif cmd == "--":
            current -= 15
        else:
            try:
                current = int(cmd)
            except ValueError:
                print("Invalid input. Enter +, -, ++, --, an angle, or 'done'.")
                continue

        current = max(0, min(180, current))
        # Temporarily bypass software limits? No, clamp to 0-180 in calibration
        arm._send_command(f"SET,{channel},{current}")
        arm.current_angles[channel] = current
        print(f"  -> Moved {name} to {current}°")


def main():
    print("=" * 60)
    print("  4-DOF ROBOTIC ARM - SERVO CALIBRATION UTILITY")
    print("=" * 60)
    print("Select a servo channel to test and calibrate:")
    for ch, name in arm.JOINT_NAMES.items():
        print(f"  [{ch}] {name} (Limits: {arm.JOINT_LIMITS[ch]})")
    print("  [h] Move all servos to HOME")
    print("  [q] Quit")

    while True:
        choice = input("\nSelect channel (0-3, h, q) > ").strip().lower()
        if choice == "q":
            break
        elif choice == "h":
            arm.go_home()
        elif choice in ("0", "1", "2", "3"):
            calibrate_servo(int(choice))
        else:
            print("Invalid selection.")

    arm.disconnect()


if __name__ == "__main__":
    main()
