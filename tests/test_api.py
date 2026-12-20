"""Fast API tests with fake model services (no GPU or model download needed).

Run:  python -m pytest -q
"""

import base64
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app  # noqa: E402
from chat_service import build_messages, clean_image_prompt, is_prompt_request  # noqa: E402

PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGNgYGD4DwABBAEAwS2OUAAAAABJRU5ErkJggg=="
)


class FakeChat:
    def __init__(self):
        self.calls = []

    def reply(self, message, history):
        self.calls.append((message, history))
        return "Ah, the stars are singing tonight."


class FakeImage:
    device = "cpu"

    def generate(self, prompt):
        return PNG_1X1, 1, 1, 0.01


@pytest.fixture()
def client():
    app = create_app({"chat": FakeChat(), "image": FakeImage(), "timings": {}})
    return app.test_client()


def test_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.get_json()["status"] == "ok"


def test_chat_returns_reply(client):
    res = client.post("/api/chat", json={"message": "Hello Vincent!", "history": []})
    assert res.status_code == 200
    assert res.get_json()["reply"].startswith("Ah")


def test_chat_rejects_empty_message(client):
    res = client.post("/api/chat", json={"message": "  "})
    assert res.status_code == 400
    assert "error" in res.get_json()


def test_generate_image_returns_base64_png(client):
    res = client.post("/api/generate-image", json={"prompt": "sunflowers"})
    body = res.get_json()
    assert res.status_code == 200
    assert base64.b64decode(body["image_base64"]).startswith(b"\x89PNG")
    assert (body["width"], body["height"]) == (1, 1)


def test_generate_image_rejects_empty_prompt(client):
    assert client.post("/api/generate-image", json={}).status_code == 400


def test_prompt_request_detection():
    assert is_prompt_request("Hello Vincent! Give me a prompt to draw a digital art image within 20 words.")
    assert not is_prompt_request("How are you today?")


def test_clean_image_prompt_limits_to_20_words():
    raw = "Sure, here is a prompt: " + " ".join(f"word{i}," for i in range(40))
    assert len(clean_image_prompt(raw).split()) <= 20


def test_build_messages_caps_history_size():
    history = [{"role": "user", "content": "x" * 50_000}, {"role": "assistant", "content": "ok"}] * 500
    msgs = build_messages(history, "Hi")
    assert len(msgs) <= 8
    assert all(len(m["content"]) <= 1000 for m in msgs)


def test_build_messages_adds_persona_and_example():
    msgs = build_messages([{"role": "assistant", "content": "hi"}], "Give me a prompt for a picture")
    assert msgs[0]["role"] == "system" and "Vincent van Gogh" in msgs[0]["content"]
    assert msgs[-1] == {"role": "user", "content": "Give me a prompt for a picture"}
    assert len(msgs) == 4  # system + one-shot example pair + new message
