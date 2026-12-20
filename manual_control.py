"""
Manual Remote Control for 4-DOF Robotic Arm (ESP32 + PCA9685)
Allows direct control of all 4 servos, gripper open/close, home, and emergency stop.
"""

import sys
import arm_controller as arm


def print_status():
    angles = arm.current_angles
    mode = "HARDWARE (ESP32)" if arm.HARDWARE_CONNECTED else "SIMULATION"
    print("\n" + "=" * 60)
    print(f"  MANUAL ROBOTIC ARM CONTROL  |  Mode: {mode}")
    print("=" * 60)
    print(f"  [0] Base     (MG995): {angles[0]:3d}°  (Limits: {arm.JOINT_LIMITS[0]})")
    print(f"  [1] Shoulder (MG995): {angles[1]:3d}°  (Limits: {arm.JOINT_LIMITS[1]})")
    print(f"  [2] Elbow    (MG995): {angles[2]:3d}°  (Limits: {arm.JOINT_LIMITS[2]})")
    print(f"  [3] Gripper  (SG90) : {angles[3]:3d}°  (Limits: {arm.JOINT_LIMITS[3]})")
    print("-" * 60)
    print("  Commands:")
    print("    <ch> <angle>  -> Move servo (e.g. '0 120' moves Base to 120°)")
    print("    o             -> Open Gripper")
    print("    c             -> Close Gripper")
    print("    h             -> Home Position")
    print("    s             -> EMERGENCY STOP")
    print("    p / m / r / e -> Test Plastic / Metal / Paper / E-Waste sort")
    print("    q             -> Quit")
    print("=" * 60)


def main():
    print_status()
    while True:
        try:
            cmd = input("\nEnter command > ").strip().lower()
            if not cmd:
                continue

            if cmd == "q":
                break
            elif cmd == "h":
                arm.go_home()
            elif cmd == "s":
                arm.emergency_stop()
            elif cmd == "o":
                arm.open_gripper()
            elif cmd == "c":
                arm.close_gripper()
            elif cmd == "p":
                arm.sort_to_plastic()
            elif cmd == "m":
                arm.sort_to_metal()
            elif cmd == "r":
                arm.sort_to_paper()
            elif cmd == "e":
                arm.sort_to_ewaste()
            else:
                parts = cmd.split()
                if len(parts) == 2 and parts[0].isdigit():
                    ch = int(parts[0])
                    angle = int(parts[1])
                    if ch in arm.JOINT_NAMES:
                        arm.set_servo(ch, angle)
                    else:
                        print("Invalid channel. Use 0, 1, 2, or 3.")
                else:
                    print("Unknown command. Type '0 90', 'o', 'c', 'h', 's', or 'q'.")

            print_status()

        except ValueError:
            print("Invalid number format. Example: '1 110'")
        except KeyboardInterrupt:
            print("\nExiting manual control...")
            break
        except Exception as e:
            print(f"Error: {e}")

    arm.disconnect()


if __name__ == "__main__":
    main()
