# Waste Segregation using Robotic Arm & NVIDIA Jetson Nano

An automated waste segregation system powered by Computer Vision (YOLOv8) and an NVIDIA Jetson Nano to classify and sort recyclable materials (Plastic, Metal) using a 3D-printed robotic arm.

## 🚀 Features
- **AI Object Detection**: Custom YOLOv8 model trained to detect recyclable materials (plastic, metal).
- **Embedded Deployment**: ONNX and TensorRT optimization ready for NVIDIA Jetson Nano.
- **Microcontroller Integration**: Serial / PWM communication to control robotic arm servos.

## 📂 Project Structure
- `test_webcam.py` - Real-time webcam inference script to verify model detections.
- `best.pt` - Trained YOLOv8 PyTorch model weights.
- `best.onnx` - Exported ONNX model ready for TensorRT conversion on Jetson Nano.

## 🛠️ Getting Started
1. Install dependencies:
   ```bash
   pip install ultralytics opencv-python
   ```
2. Run the webcam detection:
   ```bash
   python test_webcam.py
   ```
