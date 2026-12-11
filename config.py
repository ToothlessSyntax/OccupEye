"""All tunable settings live here. Edit this file, not the other code."""
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# ---- Model -----------------------------------------------------------------
MODEL_PATH = os.path.join(BASE_DIR, "models", "yolov8n.onnx")
MODEL_IMGSZ = 320          # must match the size used in export_model.py
CONF_THRESHOLD = 0.40      # min confidence to accept a "person"
NMS_THRESHOLD = 0.45
ONNX_THREADS = 4           # Pi 4 has 4 cores

# ---- Camera ----------------------------------------------------------------
FRAME_WIDTH = 640
FRAME_HEIGHT = 480
ROTATE_180 = False         # set True if the camera is mounted upside down

# ---- Counting line ---------------------------------------------------------
# The camera looks at the doorway. People who cross the virtual line are counted.
LINE_ORIENTATION = "horizontal"   # "horizontal" (people move up/down in the frame)
                                  # "vertical"   (people move left/right)
LINE_POSITION = 0.5               # 0.0 - 1.0, fraction of frame height/width
LINE_DEADBAND_PX = 12             # ignore jitter right on the line

# Which direction of movement means "entering the mess"?
#   horizontal line: "down" or "up"
#   vertical line:   "right" or "left"
IN_DIRECTION = "down"

# ---- Tracker ---------------------------------------------------------------
TRACK_MAX_DISTANCE = 110   # px: max centroid jump between frames to be the same person
TRACK_MAX_MISSING = 8      # frames a person may vanish before the track is dropped

# ---- Occupancy -------------------------------------------------------------
MAX_CAPACITY = 100
STATE_FILE = os.path.join(BASE_DIR, "data", "state.json")

# ---- Arduino / LED panel ---------------------------------------------------
SERIAL_ENABLED = True
SERIAL_PORT = "/dev/ttyACM0"   # Uno usually ACM0; clones (CH340) usually /dev/ttyUSB0
SERIAL_BAUD = 9600
SERIAL_HEARTBEAT_S = 2.0       # resend the count this often so the panel never times out

# ---- Web server ------------------------------------------------------------
HOST = "0.0.0.0"
PORT = 5000
# If set, /api/adjust and /api/reset require header  X-Admin-Key: <this value>
ADMIN_KEY = os.environ.get("OCCUPEYE_ADMIN_KEY", "")
