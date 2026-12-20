"""Digi Vincent - Backend 1 (local AI server for the Flutter app).

Routes
  GET  /api/health          -> {status, device, models, timings}
  POST /api/chat            -> {message, history: [{role, content}]} -> {reply, seconds}
  POST /api/generate-image  -> {prompt} -> {image_base64, width, height, seconds}

Run:  .\\start_backend1.ps1   (or: python app.py)
"""

from __future__ import annotations

import base64
import logging
import os
import time

os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
os.environ.setdefault("HF_HUB_OFFLINE", "1")  # models come from the local cache

from flask import Flask, g, jsonify, request  # noqa: E402
from werkzeug.exceptions import HTTPException  # noqa: E402

from config import HOST, MAX_MESSAGE_CHARS, MAX_PROMPT_CHARS, PORT  # noqa: E402

LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
os.makedirs(LOG_DIR, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(message)s",
    datefmt="%H:%M:%S",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(os.path.join(LOG_DIR, "backend1.log"), encoding="utf-8"),
    ],
)
logging.getLogger("werkzeug").setLevel(logging.WARNING)  # we print our own access log
log = logging.getLogger("backend1")


def short(text: str, limit: int = 70) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 3] + "..."


def create_app(services: dict) -> Flask:
    """Build the Flask app around already-loaded model services (fakes in tests)."""
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 1 * 1024 * 1024

    def error(message: str, status: int):
        return jsonify({"error": message}), status

    @app.before_request
    def start_timer():
        g.start = time.perf_counter()

    @app.after_request
    def access_log(response):
        ms = (time.perf_counter() - g.get("start", time.perf_counter())) * 1000
        log.info("%-4s %-20s %d  %7.0f ms  from %s", request.method, request.path,
                 response.status_code, ms, request.remote_addr)
        return response

    @app.errorhandler(HTTPException)
    def handle_http_error(exc: HTTPException):
        return error(exc.description or exc.name, exc.code or 500)

    @app.errorhandler(Exception)
    def handle_unexpected(exc: Exception):
        log.exception("Unhandled error")
        return error("Internal server error. See the Backend 1 terminal for details.", 500)

    @app.get("/api/health")
    def health():
        image = services.get("image")
        return jsonify({
            "status": "ok",
            "service": "digi-vincent-backend1",
            "device": getattr(image, "device", None),
            "models": ["HuggingFaceTB/SmolLM2-360M-Instruct", "stabilityai/sd-turbo"],
            "timings": services.get("timings", {}),
        })

    @app.post("/api/chat")
    def chat():
        data = request.get_json(silent=True) or {}
        message = str(data.get("message", "")).strip()
        history = data.get("history") or []
        if not message:
            return error("Please type or say a message first.", 400)
        if len(message) > MAX_MESSAGE_CHARS:
            return error(f"The message is too long (max {MAX_MESSAGE_CHARS} characters).", 400)
        if not isinstance(history, list):
            return error("'history' must be a list of {role, content}.", 400)
        log.info("[chat]  YOU:     %s", short(message))
        start = time.perf_counter()
        try:
            reply = services["chat"].reply(message, history)
        except ValueError as exc:
            return error(str(exc), 400)
        seconds = time.perf_counter() - start
        log.info("[chat]  VINCENT: %s  (%.1fs)", short(reply), seconds)
        return jsonify({"reply": reply, "seconds": round(seconds, 2)})

    @app.post("/api/generate-image")
    def generate_image():
        data = request.get_json(silent=True) or {}
        prompt = str(data.get("prompt", "")).strip()
        if not prompt:
            return error("Please enter a prompt first.", 400)
        if len(prompt) > MAX_PROMPT_CHARS:
            return error(f"The prompt is too long (max {MAX_PROMPT_CHARS} characters).", 400)
        log.info("[paint] prompt:  %s", short(prompt))
        png, width, height, seconds = services["image"].generate(prompt)
        log.info("[paint] %dx%d PNG, %d KB in %.1fs", width, height, len(png) // 1024, seconds)
        return jsonify({
            "image_base64": base64.b64encode(png).decode("ascii"),
            "width": width,
            "height": height,
            "seconds": round(seconds, 2),
        })

    return app


def load_models() -> dict:
    from chat_service import ChatService
    from image_service import ImageService

    services: dict = {"timings": {}}
    for name, cls in (("image", ImageService), ("chat", ChatService)):
        start = time.perf_counter()
        services[name] = cls()
        load = time.perf_counter() - start
        warm = services[name].warm_up()
        services["timings"][name] = {"load_s": round(load, 2), "warmup_s": round(warm, 2)}
        log.info("%s model loaded in %.1fs, warm-up %.1fs", name, load, warm)
    return services


if __name__ == "__main__":
    application = create_app(load_models())
    log.info("Digi Vincent Backend 1 ready on http://%s:%d", HOST, PORT)
    application.run(host=HOST, port=PORT, debug=False, threaded=True, use_reloader=False)
