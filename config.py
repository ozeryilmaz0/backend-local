"""Shared configuration for the Digi Vincent local backend (Backend 1)."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "outputs"

# Models (loaded from the local Hugging Face cache, see download_models.py)
IMAGE_MODEL = "stabilityai/sd-turbo"
CHAT_MODEL = "HuggingFaceTB/SmolLM2-360M-Instruct"

# Image generation (sd-turbo: few steps, no classifier-free guidance)
IMAGE_SIZE = 512
IMAGE_STEPS = 2
IMAGE_GUIDANCE = 0.0
MAX_PROMPT_CHARS = 500

# Chat
CHAT_CONTEXT_MESSAGES = 6
CHAT_MAX_NEW_TOKENS = 120
MAX_MESSAGE_CHARS = 1000
PROMPT_MAX_WORDS = 20

# Server: listen on every interface so a phone on the same Wi-Fi can connect.
HOST = "0.0.0.0"
PORT = 5000
