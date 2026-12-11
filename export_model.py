"""
One-time script: export YOLOv8n to ONNX.

Run this on a PC/laptop (easiest), then copy models/yolov8n.onnx to the Pi:
    pip install ultralytics onnx
    python export_model.py
    scp models/yolov8n.onnx <pi-user>@<pi-ip>:~/OccupEye/models/
"""
import os
import shutil

from ultralytics import YOLO

IMGSZ = 320     # keep in sync with MODEL_IMGSZ in config.py

os.makedirs("models", exist_ok=True)
path = YOLO("yolov8n.pt").export(format="onnx", imgsz=IMGSZ, simplify=True, opset=12)
shutil.move(path, os.path.join("models", "yolov8n.onnx"))
print("Saved models/yolov8n.onnx")
