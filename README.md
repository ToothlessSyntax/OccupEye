# OccupEye

Real-time occupancy counter for a mess (dining hall).

Counts people entering and leaving a mess (dining hall) with a Raspberry Pi camera,
shows the live number on a web dashboard, and on a P10 LED panel driven by an Arduino.

```
Pi Camera Module 2 -> picamera2 -> YOLOv8n (ONNX Runtime) -> line-crossing counter
                                                   |-> Flask: dashboard (/), camera preview (/camera), JSON (/api/count)
                                                   |-> USB serial -> Arduino -> P10 HUB12 panel
```

Occupancy = people who crossed the door line inward minus people who crossed outward.
The count is saved to `data/state.json`, so it survives restarts.

## Hardware
- Raspberry Pi 4 Model B (64-bit Raspberry Pi OS, Bookworm or Trixie)
- Camera Module 2 (ribbon cable into the Pi's CSI port), mounted above the door looking down or at an angle
- Arduino Uno (USB cable to the Pi)
- P10 HUB12 32x16 panel with its own 5 V supply (shared GND with the Arduino)

Note: Camera Module 2 works through libcamera / `picamera2`. The old "raspicam" stack does not exist on 64-bit Bookworm/Trixie.
Check the camera with `rpicam-hello --list-cameras` (or `libcamera-hello --list-cameras`).

## Setup on the Pi
```bash
git clone https://github.com/ToothlessSyntax/OccupEye.git && cd OccupEye
./setup_pi.sh
```
This installs `python3-picamera2` and `python3-opencv` with apt and creates a venv that can see them.
Log out and back in once (serial-port permission).

### Get the model
On a PC (easiest):
```bash
pip install ultralytics onnx
python export_model.py
scp models/yolov8n.onnx <pi-user>@<pi-ip>:~/OccupEye/models/
```

### Run
```bash
source venv/bin/activate
python app.py
```
- Dashboard: `http://<pi-ip>:5000/`
- Camera preview with boxes and the counting line: `http://<pi-ip>:5000/camera`
- API: `http://<pi-ip>:5000/api/count`

Find the Pi's IP with `hostname -I`.

## Arduino
Open `arduino/p10_display/p10_display.ino`, install the **DMD2** library, upload to the Uno.
Wiring is at the top of the sketch. Then set `SERIAL_PORT` in `config.py`
(`ls /dev/ttyACM* /dev/ttyUSB*` shows which one appeared).

## Tuning (`config.py`)
| Setting | What it does |
|---|---|
| `LINE_ORIENTATION`, `LINE_POSITION` | Where the virtual counting line sits in the frame |
| `IN_DIRECTION` | Which movement direction counts as entering. If IN/OUT look swapped, flip it |
| `ROTATE_180` | Camera mounted upside down |
| `CONF_THRESHOLD` | Raise if you get false detections, lower if people are missed |
| `MAX_CAPACITY` | Used for the percentage bar and colours |
| `SERIAL_PORT` | Arduino port |

Use the +1 / -1 / Reset buttons on `/camera` to correct drift. Set the environment variable
`OCCUPEYE_ADMIN_KEY` to require a password for those buttons.

## Start on boot
Edit paths/user in `occupeye.service`, then:
```bash
sudo cp occupeye.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now occupeye
journalctl -u occupeye -f      # logs
```

## Camera placement tips
- Put the camera above the doorway pointing down or slightly outward so that people cross the line one at a time.
- Good lighting matters more than anything else. Avoid strong backlight from the door.
- A person must be visible for a few frames before and after the line to be tracked.
