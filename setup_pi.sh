#!/usr/bin/env bash
# Run once on the Raspberry Pi (Raspberry Pi OS 64-bit, Bookworm or Trixie).
set -e
cd "$(dirname "$0")"

sudo apt update
sudo apt install -y python3-venv python3-picamera2 python3-opencv

# --system-site-packages lets the venv see the apt-installed picamera2 and OpenCV
python3 -m venv --system-site-packages venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

sudo usermod -aG dialout "$USER"   # permission to use /dev/ttyACM0 (log out/in afterwards)

python -c "import flask, onnxruntime, cv2, picamera2, serial; print('All imports OK')"
echo
echo "Next: put models/yolov8n.onnx in place, then run:  source venv/bin/activate && python app.py"
