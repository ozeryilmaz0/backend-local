"""Live smoke test against a running Backend 1 (prints response times).

Usage:  python tests/smoke_test.py http://192.168.1.20:5000 [out.png]
"""

import base64
import sys
import time

import requests

base = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5000").rstrip("/")
out = sys.argv[2] if len(sys.argv) > 2 else None


def timed(method, path, **kwargs):
    start = time.perf_counter()
    res = requests.request(method, base + path, timeout=180, **kwargs)
    res.raise_for_status()
    return res.json(), time.perf_counter() - start


health, t = timed("GET", "/api/health")
print(f"health         {t:6.2f}s  {health['status']} device={health['device']}")

msg = "Hello Vincent! Give me a prompt to draw a digital art image within 20 words."
chat, t = timed("POST", "/api/chat", json={"message": msg, "history": []})
print(f"chat           {t:6.2f}s  {chat['reply']!r} ({len(chat['reply'].split())} words)")

hello, t = timed("POST", "/api/chat", json={"message": "Who are you?", "history": []})
print(f"chat (persona) {t:6.2f}s  {hello['reply']!r}")

img, t = timed("POST", "/api/generate-image", json={"prompt": chat["reply"]})
png = base64.b64decode(img["image_base64"])
print(f"generate-image {t:6.2f}s  {img['width']}x{img['height']} {len(png) // 1024} KB")
if out:
    with open(out, "wb") as f:
        f.write(png)
    print(f"saved {out}")
