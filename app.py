"""Flask web server: dashboard, camera preview page, JSON API, MJPEG stream."""
from flask import Flask, Response, jsonify, render_template, request

import config
from engine import Engine

app = Flask(__name__)
engine = Engine()
engine.start()


def _authorized():
    return (not config.ADMIN_KEY) or request.headers.get("X-Admin-Key") == config.ADMIN_KEY


@app.route("/")
def dashboard():
    return render_template("index.html")


@app.route("/camera")
def camera_page():
    return render_template("camera.html")


@app.route("/api/count")
def api_count():
    return jsonify(engine.snapshot())


@app.route("/video_feed")
def video_feed():
    return Response(engine.mjpeg(), mimetype="multipart/x-mixed-replace; boundary=frame")


@app.route("/api/adjust", methods=["POST"])
def api_adjust():
    if not _authorized():
        return jsonify({"error": "unauthorized"}), 401
    delta = int((request.get_json(silent=True) or {}).get("delta", 0))
    engine.adjust(delta)
    return jsonify(engine.snapshot())


@app.route("/api/reset", methods=["POST"])
def api_reset():
    if not _authorized():
        return jsonify({"error": "unauthorized"}), 401
    engine.reset()
    return jsonify(engine.snapshot())


if __name__ == "__main__":
    app.run(host=config.HOST, port=config.PORT, debug=False, threaded=True)
