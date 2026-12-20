# Digi Vincent – Backend 1 (local AI server)

EE471 Mini Project 4. This is the **local backend** of the *Digi Vincent* Flutter app.
It runs on the laptop and serves two local AI models to the phone over the Wi-Fi LAN:

| Feature | Model | Where it runs |
|---|---|---|
| Chat with **Vincent van Gogh** (persona chatbot) | [`HuggingFaceTB/SmolLM2-360M-Instruct`](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct) | CPU |
| Text-to-image ("Paint") | [`stabilityai/sd-turbo`](https://huggingface.co/stabilityai/sd-turbo) (Stable Diffusion Turbo, 512×512, 2 steps) | GPU (fp16), CPU fallback |

The cloud backend (image resolution / grayscale) lives in
[backend-cloud](https://github.com/ozeryilmaz0/backend-cloud) and the app in
[digi-vincent-flutter](https://github.com/ozeryilmaz0/digi-vincent-flutter).

```
 Phone (Flutter app)  --Wi-Fi LAN-->  http://<LAN_IP>:5000  (this repo, Flask)
                                         ├─ SmolLM2-360M-Instruct  (chat)
                                         └─ sd-turbo               (images)
```

## Endpoints

All responses are JSON. Errors are always `{"error": "..."}` with a 4xx/5xx status.

| Method | Path | Body | Response |
|---|---|---|---|
| GET | `/api/health` | – | `{status, service, device, models, timings}` |
| POST | `/api/chat` | `{"message": "...", "history": [{"role": "user"\|"assistant", "content": "..."}]}` | `{"reply": "...", "seconds": 2.9}` |
| POST | `/api/generate-image` | `{"prompt": "..."}` | `{"image_base64": "<PNG>", "width": 512, "height": 512, "seconds": 0.9}` |

**Persona.** The system prompt makes the bot answer as Vincent van Gogh in 1–3 short sentences.
When the user asks for an image prompt (e.g. *"Give me a prompt to draw a digital art image"*),
a one-shot example is added and the reply is cleaned to **one vivid prompt of at most 20 words**,
ready to be used with "Paint".

Every request is logged to the terminal (and `logs/backend1.log`):

```
10:31:02  [chat]  YOU:     Hello Vincent! Give me a prompt to draw a digital art image within 20 words.
10:31:05  [chat]  VINCENT: A sunrise over the ocean, vibrant hues, soft brush strokes, expressive digital art  (3.1s)
10:31:05  POST /api/chat             200     3120 ms  from 192.168.1.34
```

## Setup

Requirements: Windows, Python 3.11+, optionally an NVIDIA GPU (tested on an RTX 3050 Ti 4 GB).

```powershell
python -m venv venv
.\venv\Scripts\pip install torch --index-url https://download.pytorch.org/whl/cu128   # GPU build
.\venv\Scripts\pip install -r requirements.txt
.\venv\Scripts\python download_models.py     # ~3.3 GB into the Hugging Face cache, once
```

The server runs with `HF_HUB_OFFLINE=1`, so models are only read from the local cache.

## Run

```powershell
.\start_backend1.ps1
```

The script activates the venv (`.\venv`, `$env:BACKEND1_VENV` or the Mini Project 3 venv),
prints the **LAN IP** in big letters and starts the server on `0.0.0.0:5000`.
Loading takes ~30–60 s; then you see `Digi Vincent Backend 1 ready`.

## Connecting from the phone

1. Phone and laptop must be on the **same Wi-Fi** (campus networks such as eduroam often block
   device-to-device traffic – use a home router or the Windows *Mobile hotspot*, which gives the
   laptop `192.168.137.1`).
2. Allow port 5000 through the Windows firewall (once, as administrator):
   ```powershell
   New-NetFirewallRule -DisplayName "EE471 Backend1 5000" -Direction Inbound -Protocol TCP -LocalPort 5000 -Action Allow -Profile Private
   ```
   and make sure the Wi-Fi network profile is **Private**.
3. In the app, open **Settings (gear icon)** and set *Backend 1 URL* to `http://<LAN_IP>:5000`,
   then press **Test connection**.

## Tests

```powershell
.\venv\Scripts\python -m pytest -q                              # unit + API tests with fake models
.\venv\Scripts\python tests\live_smoke.py http://<LAN_IP>:5000  # live test with timings
```

Measured on the laptop (RTX 3050 Ti) over the LAN: health 0.06 s, chat ~3 s, image ~1 s.
