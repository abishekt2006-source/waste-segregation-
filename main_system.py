import cv2
import time
import json
import queue
import threading
import sys
from collections import Counter
from ultralytics import YOLO

# Import our modular controllers
import arm_controller
from voice_control import speak, parse_voice_command, audio_callback, recognizer, audio_queue
import sounddevice as sd

# 1. Load YOLO Detection Model
print("\n[AI VISION] Loading trained model (best.pt)...")
model = YOLO("best.pt")

# Map your model classes into 4 Segregation Bins
CATEGORY_MAPPING = {
    # 1. PLASTIC
    "Plastic-Bottle": "PLASTIC",
    "Disposable-Cup": "PLASTIC",
    "Plastic-Utensils": "PLASTIC",
    "Polypropylene": "PLASTIC",
    "Straw": "PLASTIC",

    # 2. METAL
    "Can": "METAL",
    
    # 3. PAPER
    "Book": "PAPER",
    "Used-Paper": "PAPER",

    # 4. E-WASTE
    "E-waste": "E-WASTE",

    # ORGANIC / OTHER
    "Egg-Shell": "ORGANIC",
    "Food-Waste": "ORGANIC",
    "Leaves": "ORGANIC",
    "Popsicle-Stick": "ORGANIC",
    "Syringe": "HAZARDOUS"
}

# Color palette for 4 Bins
CATEGORY_COLORS = {
    "PLASTIC": (0, 200, 0),     # Bright Green
    "METAL": (255, 140, 0),     # Sky Blue
    "PAPER": (0, 215, 255),     # Yellow / Gold
    "E-WASTE": (0, 0, 255),     # Crimson Red
    "ORGANIC": (0, 140, 255),   # Orange
    "OTHER": (180, 180, 180)
}

# System State Machine
STATE = "IDLE"  # "IDLE", "SCANNING", "SORTING"
state_lock = threading.Lock()
system_running = True

# Frame reference shared between camera loop and voice trigger
current_frame = None
frame_lock = threading.Lock()

def scan_and_segregate():
    """Performs 1-second multi-frame verification and commands arm to one of 4 bins."""
    global STATE
    if arm_controller.is_busy():
        print("[BUSY] Arm is currently executing a movement sequence.")
        return

    with state_lock:
        if STATE != "IDLE":
            print("[BUSY] System is currently executing another task.")
            return
        STATE = "SCANNING"

    print("\n[SCAN] Multi-frame verification started across 4 bins...")
    samples = []
    start_time = time.time()

    # Sample camera frames for 1.2 seconds for 100% stable identification
    while time.time() - start_time < 1.2:
        with frame_lock:
            if current_frame is None:
                continue
            frame_copy = current_frame.copy()

        frame_area = frame_copy.shape[0] * frame_copy.shape[1]
        results = model.predict(source=frame_copy, imgsz=416, conf=0.60, iou=0.45, verbose=False)
        for box in results[0].boxes:
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            box_area = (x2 - x1) * (y2 - y1)
            # Ignore oversized detections (e.g., human torso or background wall)
            if box_area / frame_area > 0.60:
                continue
            conf = float(box.conf[0])
            cls_id = int(box.cls[0])
            raw_label = model.names[cls_id]
            category = CATEGORY_MAPPING.get(raw_label, "OTHER")
            samples.append((category, raw_label, conf))
        time.sleep(0.08)

    if not samples:
        speak("I cannot see any segregable item on the table, Vssa.")
        with state_lock:
            STATE = "IDLE"
        return

    # Find dominant detected category and highest confidence item
    categories = [s[0] for s in samples]
    most_common_category, count = Counter(categories).most_common(1)[0]
    best_item = max([s for s in samples if s[0] == most_common_category], key=lambda x: x[2])

    category_name = best_item[0]
    class_name = best_item[1]
    confidence_pct = best_item[2] * 100.0

    print(f"\n[AI DECISION] Dominant Category: {category_name} ({class_name}) with {confidence_pct:.1f}% confidence")

    with state_lock:
        STATE = "SORTING"

    # Execute 4-Bin Dispatch
    if category_name == "PLASTIC":
        speak(f"Plastic detected with {confidence_pct:.0f} percent confidence. Segregating into plastic bin.")
        arm_controller.sort_to_plastic()
        speak("Plastic sorting complete, Vssa.")

    elif category_name == "METAL":
        speak(f"Metal detected with {confidence_pct:.0f} percent confidence. Segregating into metal bin.")
        arm_controller.sort_to_metal()
        speak("Metal sorting complete, Vssa.")

    elif category_name == "PAPER":
        speak(f"Paper detected with {confidence_pct:.0f} percent confidence. Segregating into paper bin.")
        arm_controller.sort_to_paper()
        speak("Paper sorting complete, Vssa.")

    elif category_name == "E-WASTE":
        speak(f"Electronic waste detected with {confidence_pct:.0f} percent confidence. Segregating into e-waste bin.")
        arm_controller.sort_to_ewaste()
        speak("E-waste sorting complete, Vssa.")

    else:
        speak(f"Item identified as {class_name}, but it does not match our 4 segregation bins, Vssa.")

    with state_lock:
        STATE = "IDLE"

def voice_listener_thread():
    """Continuously listens to microphone and triggers 4-bin actions."""
    global system_running
    print("[VOICE THREAD] Jarvis voice recognition listener active.")

    try:
        with sd.RawInputStream(samplerate=16000, blocksize=8000, dtype='int16',
                               channels=1, callback=audio_callback):
            while system_running:
                try:
                    data = audio_queue.get(timeout=0.5)
                except queue.Empty:
                    continue

                if recognizer.AcceptWaveform(data):
                    result = json.loads(recognizer.Result())
                    spoken = result.get("text", "").strip()

                    if spoken:
                        print(f"\n[MIC HEARD] : \"{spoken}\"")
                        action, response_msg = parse_voice_command(spoken)

                        if action == "GREETING":
                            speak(response_msg)

                        elif action == "SORT":
                            speak("Initiating sorting scan, Vssa.")
                            threading.Thread(target=scan_and_segregate, daemon=True).start()

                        # 4 Manual Overrides
                        elif action == "MANUAL_PLASTIC":
                            speak("Manual override: Moving to plastic bin.")
                            threading.Thread(target=arm_controller.sort_to_plastic, daemon=True).start()

                        elif action == "MANUAL_METAL":
                            speak("Manual override: Moving to metal bin.")
                            threading.Thread(target=arm_controller.sort_to_metal, daemon=True).start()

                        elif action == "MANUAL_PAPER":
                            speak("Manual override: Moving to paper bin.")
                            threading.Thread(target=arm_controller.sort_to_paper, daemon=True).start()

                        elif action == "MANUAL_EWASTE":
                            speak("Manual override: Moving to e-waste bin.")
                            threading.Thread(target=arm_controller.sort_to_ewaste, daemon=True).start()

                        elif action == "HOME":
                            speak("Resetting arm to home position.")
                            threading.Thread(target=arm_controller.go_home, daemon=True).start()

                        elif action == "EMERGENCY_STOP":
                            arm_controller.emergency_stop()
                            speak("Emergency stop! Arm motion halted.")

                        elif action == "STATUS":
                            speak(f"System status is currently {STATE}, Vssa.")
    except Exception as e:
        print(f"[Voice Thread Error]: {e}")

def main():
    global current_frame, system_running

    print("=" * 70)
    print("  JARVIS - 4-BIN Automated Waste Segregation System")
    print("=" * 70)
    print("Hardware Target: Jetson Nano + USB Serial -> ESP32 -> PCA9685 (3x MG995 + 1x SG90)")
    print("Bins: [1] PLASTIC  |  [2] METAL  |  [3] PAPER  |  [4] E-WASTE")
    print("Voice Commands: 'Hello Jarvis', 'Sort', 'Plastic', 'Metal', 'Paper', 'E-Waste'")
    print("Keyboard Controls: [S] = Scan & Sort, [H] = Home, [E] = Emergency Stop, [Q] = Quit")
    print("=" * 70)

    # 1. Reset arm to home position
    arm_controller.go_home()

    # 2. Start Voice Thread
    v_thread = threading.Thread(target=voice_listener_thread, daemon=True)
    v_thread.start()

    # 3. Open Camera Feed
    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

    if not cap.isOpened():
        print("[ERROR] Could not access camera.")
        return

    # Announce ready
    speak("Jarvis is online. 4-Bin segregation system is ready, Vssa.")

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        with frame_lock:
            current_frame = frame.copy()

        # Run Real-Time HUD Detection (higher conf=0.60 + area filter to reject humans/background)
        frame_area = frame.shape[0] * frame.shape[1]
        results = model.predict(source=frame, imgsz=416, conf=0.60, iou=0.45, verbose=False)

        active_category = None
        max_conf = 0.0

        for box in results[0].boxes:
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            if ((x2 - x1) * (y2 - y1)) / frame_area > 0.60:
                continue
            conf = float(box.conf[0])
            cls_id = int(box.cls[0])
            raw_label = model.names[cls_id]
            category = CATEGORY_MAPPING.get(raw_label, "OTHER")
            color = CATEGORY_COLORS.get(category, (200, 200, 200))

            if conf > max_conf:
                max_conf = conf
                active_category = category

            # Draw Box & Label with Category Color
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 3)
            label_text = f"[{category}] {raw_label}: {conf * 100:.1f}%"
            (tw, th), _ = cv2.getTextSize(label_text, cv2.FONT_HERSHEY_SIMPLEX, 0.65, 2)
            cv2.rectangle(frame, (x1, max(0, y1 - th - 10)), (x1 + tw + 10, y1), color, -1)
            cv2.putText(frame, label_text, (x1 + 5, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 0, 0), 2)

        # Top Status HUD
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (frame.shape[1], 65), (20, 20, 20), -1)
        frame = cv2.addWeighted(overlay, 0.75, frame, 0.25, 0)

        with state_lock:
            current_sys_state = STATE

        status_text = f"JARVIS: [{current_sys_state}]"
        if active_category:
            status_text += f" | IN VIEW: {active_category} ({max_conf*100:.1f}%)"
        else:
            status_text += " | READY (4 BINS ACTIVE)"

        cv2.putText(frame, status_text, (20, 42), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (0, 255, 255), 2)

        cv2.imshow("JARVIS 4-Bin Waste Segregation System", frame)

        key = cv2.waitKey(1) & 0xFF
        if key == ord('q'):
            break
        elif key == ord('s'):
            threading.Thread(target=scan_and_segregate, daemon=True).start()
        elif key == ord('h'):
            threading.Thread(target=arm_controller.go_home, daemon=True).start()
        elif key == ord('e'):
            arm_controller.emergency_stop()

    system_running = False
    arm_controller.disconnect()
    cap.release()
    cv2.destroyAllWindows()
    print("\n[SHUTDOWN] System terminated cleanly.")

if __name__ == "__main__":
    main()
