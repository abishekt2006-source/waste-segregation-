import cv2
from ultralytics import YOLO

# 1. Load your newly trained model
model = YOLO("best.pt")

# Print the classes your model was trained on
print("Trained Classes:", model.names)

# 2. Open laptop webcam
cap = cv2.VideoCapture(0)

if not cap.isOpened():
    print("Error: Could not open webcam.")
    exit()

print("Webcam feed running! Press 'q' to quit.")

while True:
    ret, frame = cap.read()
    if not ret:
        break

    # 3. Detect objects in the current frame
    # conf=0.4 filters out detections below 40% confidence
    results = model.predict(source=frame, conf=0.4, show=False)

    # 4. Draw bounding boxes on screen
    annotated_frame = results[0].plot()

    # Print detections to terminal
    for box in results[0].boxes:
        cls_id = int(box.cls[0])
        label = model.names[cls_id]
        confidence = float(box.conf[0])
        print(f"Detected: {label} ({confidence * 100:.1f}%)")

    # 5. Display window
    cv2.imshow("Waste Segregation AI - Live Test", annotated_frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()