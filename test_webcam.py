import cv2
import time
from collections import deque
from ultralytics import YOLO

# 1. Load your trained model
model = YOLO("best.pt")

# Map your 14 dataset classes into main Segregation Categories
CATEGORY_MAPPING = {
    # METAL
    "Can": "METAL",
    
    # PLASTIC
    "Plastic-Bottle": "PLASTIC",
    "Disposable-Cup": "PLASTIC",
    "Plastic-Utensils": "PLASTIC",
    "Polypropylene": "PLASTIC",
    "Straw": "PLASTIC",
    
    # OTHER RECYCLABLES / ORGANIC
    "Book": "PAPER",
    "Used-Paper": "PAPER",
    "Egg-Shell": "ORGANIC",
    "Food-Waste": "ORGANIC",
    "Leaves": "ORGANIC",
    "Popsicle-Stick": "WOOD/ORGANIC",
    "E-waste": "E-WASTE",
    "Syringe": "MEDICAL/HAZARDOUS"
}

# Color palette for categories (BGR format)
CATEGORY_COLORS = {
    "PLASTIC": (0, 200, 0),     # Bright Green
    "METAL": (255, 140, 0),     # Deep Sky Blue
    "PAPER": (0, 215, 255),     # Yellow / Gold
    "ORGANIC": (0, 140, 255),   # Orange
    "OTHER": (180, 180, 180)    # Gray
}

# 2. Open laptop webcam
cap = cv2.VideoCapture(0)

# Set resolution for crisp capture
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

if not cap.isOpened():
    print("Error: Could not open webcam.")
    exit()

print("Webcam feed running! Press 'q' to quit.")

# Variables for FPS calculation and stability
prev_time = time.time()
detection_history = deque(maxlen=8)  # Smooth detection over last 8 frames

while True:
    ret, frame = cap.read()
    if not ret:
        break

    # Calculate FPS
    curr_time = time.time()
    fps = 1.0 / (curr_time - prev_time) if (curr_time - prev_time) > 0 else 30.0
    prev_time = curr_time

    # 3. Model Inference with optimized parameters:
    # - imgsz=416: Matches training resolution for maximum feature accuracy
    # - conf=0.45: Eliminates low-confidence false positives
    # - iou=0.45: Non-maximum suppression to prevent duplicate overlapping boxes
    frame_area = frame.shape[0] * frame.shape[1]
    results = model.predict(source=frame, imgsz=416, conf=0.60, iou=0.45, verbose=False)

    active_target_bin = None
    max_confidence = 0.0

    # 4. Draw Custom High-Visibility Bounding Boxes & Accuracy
    for box in results[0].boxes:
        # Get coordinates
        x1, y1, x2, y2 = map(int, box.xyxy[0])
        if ((x2 - x1) * (y2 - y1)) / frame_area > 0.60:
            continue
        conf = float(box.conf[0])
        cls_id = int(box.cls[0])
        raw_label = model.names[cls_id]
        
        # Categorize
        category = CATEGORY_MAPPING.get(raw_label, "OTHER")
        color = CATEGORY_COLORS.get(category, CATEGORY_COLORS["OTHER"])

        # Track primary item for segregation bin recommendation
        if conf > max_confidence:
            max_confidence = conf
            active_target_bin = category

        # Draw box with rounded corners / thick border
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 3)

        # Label text: Category + Specific Class + Accuracy Percentage
        accuracy_pct = conf * 100.0
        label_text = f"[{category}] {raw_label}: {accuracy_pct:.1f}%"

        # Background text banner for readability
        (text_w, text_h), baseline = cv2.getTextSize(label_text, cv2.FONT_HERSHEY_SIMPLEX, 0.65, 2)
        cv2.rectangle(frame, (x1, max(0, y1 - text_h - 12)), (x1 + text_w + 10, y1), color, -1)
        cv2.putText(frame, label_text, (x1 + 5, y1 - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 0, 0), 2)

    # 5. Top Status Dashboard Overlay
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (frame.shape[1], 65), (20, 20, 20), -1)
    frame = cv2.addWeighted(overlay, 0.75, frame, 0.25, 0)

    # Segregation Target Banner
    if active_target_bin:
        status_color = CATEGORY_COLORS.get(active_target_bin, (255, 255, 255))
        status_text = f"TARGET BIN: >> {active_target_bin} << (Conf: {max_confidence*100:.1f}%)"
    else:
        status_color = (160, 160, 160)
        status_text = "STATUS: WAITING FOR ITEM IN VIEW..."

    cv2.putText(frame, status_text, (20, 42), cv2.FONT_HERSHEY_SIMPLEX, 0.9, status_color, 2)
    cv2.putText(frame, f"FPS: {fps:.1f}", (frame.shape[1] - 150, 42), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 255, 255), 2)

    # 6. Display Output
    cv2.imshow("Waste Segregation AI - High Accuracy HUD", frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()