"""
Camera + person detection + door-line counting + LED serial output.

Runs in a background thread. app.py reads the results from the Engine object.
"""
import json
import os
import threading
import time

import cv2
import numpy as np
import onnxruntime as ort

import config
from tracker import LineCounter

try:
    import serial
except ImportError:        # pyserial not installed
    serial = None


class Engine:
    def __init__(self):
        self.lock = threading.Lock()
        self.frame_cond = threading.Condition()
        self.jpeg = None
        self.fps = 0.0
        self.people_in_frame = 0
        self.total_in = 0
        self.total_out = 0
        self.occupancy = 0
        self.camera_ok = False
        self.serial_ok = False
        self.last_update = time.time()
        self._ser = None
        self._last_sent = 0.0
        self._last_sent_val = None
        self._load_state()

        opts = ort.SessionOptions()
        opts.intra_op_num_threads = config.ONNX_THREADS
        self.session = ort.InferenceSession(
            config.MODEL_PATH, opts, providers=["CPUExecutionProvider"]
        )
        self.input_name = self.session.get_inputs()[0].name

        line_px = int(
            config.LINE_POSITION
            * (config.FRAME_HEIGHT if config.LINE_ORIENTATION == "horizontal"
               else config.FRAME_WIDTH)
        )
        self.line_px = line_px
        self.counter = LineCounter(
            config.LINE_ORIENTATION, line_px, config.LINE_DEADBAND_PX,
            config.IN_DIRECTION, config.TRACK_MAX_DISTANCE, config.TRACK_MAX_MISSING,
        )

    # ------------------------------------------------------------------ state
    def _load_state(self):
        try:
            with open(config.STATE_FILE) as f:
                d = json.load(f)
            self.occupancy = max(0, int(d.get("occupancy", 0)))
            self.total_in = int(d.get("total_in", 0))
            self.total_out = int(d.get("total_out", 0))
        except Exception:
            pass

    def _save_state(self):
        try:
            os.makedirs(os.path.dirname(config.STATE_FILE), exist_ok=True)
            tmp = config.STATE_FILE + ".tmp"
            with open(tmp, "w") as f:
                json.dump({"occupancy": self.occupancy, "total_in": self.total_in,
                           "total_out": self.total_out, "saved": time.time()}, f)
            os.replace(tmp, config.STATE_FILE)
        except Exception as e:
            print("[state] save failed:", e)

    def adjust(self, delta):
        with self.lock:
            self.occupancy = max(0, self.occupancy + int(delta))
            self.last_update = time.time()
            self._save_state()
        self._send_serial(force=True)

    def reset(self):
        with self.lock:
            self.occupancy = 0
            self.total_in = 0
            self.total_out = 0
            self.last_update = time.time()
            self._save_state()
        self._send_serial(force=True)

    def snapshot(self):
        with self.lock:
            occ = self.occupancy
            cap = config.MAX_CAPACITY
            pct = round(occ / cap * 100, 1) if cap else 0
            status = "low" if pct < 70 else "medium" if pct < 90 else "high"
            return {
                "count": occ,
                "max_capacity": cap,
                "available": max(cap - occ, 0),
                "percent": pct,
                "status": status,
                "total_in": self.total_in,
                "total_out": self.total_out,
                "people_in_frame": self.people_in_frame,
                "fps": round(self.fps, 1),
                "camera_ok": self.camera_ok,
                "led_connected": self.serial_ok,
                "updated": self.last_update,
            }

    # ----------------------------------------------------------------- serial
    def _open_serial(self):
        if not config.SERIAL_ENABLED or serial is None:
            return
        try:
            self._ser = serial.Serial(config.SERIAL_PORT, config.SERIAL_BAUD, timeout=1)
            time.sleep(2)            # Arduino resets when the port opens
            self.serial_ok = True
            print(f"[serial] connected on {config.SERIAL_PORT}")
        except Exception as e:
            self._ser = None
            self.serial_ok = False
            print(f"[serial] not available: {e}")

    def _send_serial(self, force=False):
        if not config.SERIAL_ENABLED:
            return
        now = time.time()
        with self.lock:
            val = self.occupancy
        if not force and val == self._last_sent_val and \
                now - self._last_sent < config.SERIAL_HEARTBEAT_S:
            return
        if self._ser is None:
            if now - self._last_sent < 5:      # retry every 5 s
                return
            self._last_sent = now
            self._open_serial()
            if self._ser is None:
                return
        try:
            self._ser.write(f"{val}\n".encode())
            self._last_sent = now
            self._last_sent_val = val
        except Exception as e:
            print("[serial] write failed:", e)
            self.serial_ok = False
            try:
                self._ser.close()
            except Exception:
                pass
            self._ser = None

    # -------------------------------------------------------------- detection
    def _detect(self, frame_bgr):
        """Return list of (x1, y1, x2, y2, conf) for people. frame is BGR."""
        h, w = frame_bgr.shape[:2]
        sz = config.MODEL_IMGSZ
        blob = cv2.dnn.blobFromImage(frame_bgr, 1 / 255.0, (sz, sz), swapRB=True)
        out = self.session.run(None, {self.input_name: blob})[0]   # (1, 84, N)
        preds = out[0].T                                           # (N, 84)
        scores = preds[:, 4]                                       # class 0 = person
        keep = scores > config.CONF_THRESHOLD
        preds, scores = preds[keep], scores[keep]
        if len(preds) == 0:
            return []

        sx, sy = w / sz, h / sz
        boxes = []
        for cx, cy, bw, bh in preds[:, :4]:
            x = int((cx - bw / 2) * sx)
            y = int((cy - bh / 2) * sy)
            boxes.append([x, y, int(bw * sx), int(bh * sy)])

        idx = cv2.dnn.NMSBoxes(boxes, scores.tolist(),
                               config.CONF_THRESHOLD, config.NMS_THRESHOLD)
        result = []
        for i in np.array(idx).flatten():
            x, y, bw, bh = boxes[i]
            result.append((max(x, 0), max(y, 0), min(x + bw, w - 1),
                           min(y + bh, h - 1), float(scores[i])))
        return result

    def _draw(self, frame, dets):
        for x1, y1, x2, y2, conf in dets:
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 200, 0), 2)
            cv2.putText(frame, f"person {conf:.2f}", (x1, max(y1 - 6, 12)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 200, 0), 1, cv2.LINE_AA)
        # counting line
        if config.LINE_ORIENTATION == "horizontal":
            cv2.line(frame, (0, self.line_px), (frame.shape[1], self.line_px), (0, 215, 255), 2)
        else:
            cv2.line(frame, (self.line_px, 0), (self.line_px, frame.shape[0]), (0, 215, 255), 2)
        with self.lock:
            occ, tin, tout = self.occupancy, self.total_in, self.total_out
        cv2.putText(frame, f"Occupancy {occ}/{config.MAX_CAPACITY}   IN {tin}  OUT {tout}",
                    (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2, cv2.LINE_AA)
        return frame

    # ------------------------------------------------------------------- loop
    def run(self):
        from picamera2 import Picamera2

        self._open_serial()
        cam = Picamera2()
        cam.configure(cam.create_video_configuration(
            main={"size": (config.FRAME_WIDTH, config.FRAME_HEIGHT), "format": "RGB888"}
        ))
        cam.start()
        time.sleep(1.5)
        self.camera_ok = True
        print("[camera] started")

        t_prev = time.time()
        while True:
            try:
                # NOTE: picamera2 "RGB888" is already BGR byte order, which is what OpenCV wants.
                frame = cam.capture_array()
                if frame.shape[2] == 4:
                    frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
                if config.ROTATE_180:
                    frame = cv2.rotate(frame, cv2.ROTATE_180)

                dets = self._detect(frame)
                centroids = [((d[0] + d[2]) // 2, (d[1] + d[3]) // 2) for d in dets]
                n_in, n_out = self.counter.update(centroids)

                with self.lock:
                    self.people_in_frame = len(dets)
                    if n_in or n_out:
                        self.total_in += n_in
                        self.total_out += n_out
                        self.occupancy = max(0, self.occupancy + n_in - n_out)
                        self.last_update = time.time()
                        self._save_state()

                annotated = self._draw(frame, dets)
                ok, buf = cv2.imencode(".jpg", annotated, [cv2.IMWRITE_JPEG_QUALITY, 75])
                if ok:
                    with self.frame_cond:
                        self.jpeg = buf.tobytes()
                        self.frame_cond.notify_all()

                self._send_serial()

                now = time.time()
                self.fps = 0.9 * self.fps + 0.1 * (1.0 / max(now - t_prev, 1e-3))
                t_prev = now
            except Exception as e:
                print("[engine] error:", e)
                time.sleep(1)

    def start(self):
        th = threading.Thread(target=self.run, daemon=True)
        th.start()
        return th

    def mjpeg(self):
        while True:
            with self.frame_cond:
                self.frame_cond.wait(timeout=2)
                jpg = self.jpeg
            if jpg:
                yield (b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpg + b"\r\n")
