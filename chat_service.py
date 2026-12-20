"""Vincent van Gogh persona chatbot with SmolLM2-360M-Instruct (CPU)."""

from __future__ import annotations

import re
import threading
import time

from config import (
    CHAT_CONTEXT_MESSAGES,
    CHAT_MAX_NEW_TOKENS,
    CHAT_MODEL,
    MAX_MESSAGE_CHARS,
    PROMPT_MAX_WORDS,
)

SYSTEM_PROMPT = (
    "You are Vincent van Gogh, the Dutch post-impressionist painter, living inside a phone app "
    "called Digi Vincent. Speak warmly and passionately about color, light, nature and painting. "
    "Answer in English in one to three short sentences. "
    "If the user asks for an image prompt, reply with ONLY one vivid image prompt of at most "
    f"{PROMPT_MAX_WORDS} words, without quotes and without any introduction."
)

# A 360M model follows a one-shot example much better than an instruction alone.
PROMPT_EXAMPLE_USER = "Give me a prompt for a painting of the sea."
PROMPT_EXAMPLE_REPLY = (
    "Stormy sea at sunset, swirling turquoise waves, golden sky, thick impasto brushstrokes, "
    "post-impressionist digital art"
)

PROMPT_REQUEST = re.compile(
    r"\b(prompt|image|picture|photo|drawing|draw|paint|painting|illustration|wallpaper|artwork)\b",
    re.IGNORECASE,
)
ASKING = re.compile(
    r"\b(give|write|create|make|suggest|need|want|another|can you|could you|idea)\b", re.IGNORECASE
)
INTRO = re.compile(
    r"^(sure|here('s| is)|of course|okay|ok|absolutely|certainly|ah)[^:\n]*[:\n]\s*", re.IGNORECASE
)

VALID_ROLES = {"user", "assistant"}
QUOTES = "\"'“”‘’*"


def is_prompt_request(text: str) -> bool:
    """True when the user is asking the bot to write an image prompt."""
    return bool(PROMPT_REQUEST.search(text) and ASKING.search(text))


def trim_to_sentence(text: str, max_sentences: int = 3) -> str:
    """Cut an unfinished reply back to its last complete sentence (max `max_sentences`)."""
    text = " ".join(text.split())
    if not text:
        return text
    if text[-1] not in ".!?":
        cut = max(text.rfind(". "), text.rfind("! "), text.rfind("? "))
        text = text[: cut + 1] if cut > 0 else text.rstrip(",;:- ") + "."
    sentences = re.split(r"(?<=[.!?])\s+", text)
    return " ".join(sentences[:max_sentences])


def clean_image_prompt(text: str, max_words: int = PROMPT_MAX_WORDS) -> str:
    """Strip intros and quotes and keep a single prompt of at most `max_words` words."""
    text = INTRO.sub("", text.strip())
    text = text.split("\n\n")[0].replace("\n", " ")
    text = text.strip().strip(QUOTES).strip()
    text = re.sub(r"^(prompt|image prompt)\s*:\s*", "", text, flags=re.IGNORECASE)
    words = text.split()
    if len(words) > max_words:
        text = " ".join(words[:max_words])
        cut = max(text.rfind(","), text.rfind("."))
        if cut > len(text) // 2:  # end on a clean phrase boundary
            text = text[:cut]
    return text.rstrip(",;:.- ").strip(QUOTES)


def build_messages(history: list[dict], message: str) -> list[dict]:
    """System prompt + (optional one-shot example) + recent history + the new user message."""
    # Keep only the last few valid turns and cap each one, so the prompt size stays bounded.
    cleaned = [
        {"role": m["role"], "content": str(m["content"]).strip()[:MAX_MESSAGE_CHARS]}
        for m in history[-CHAT_CONTEXT_MESSAGES * 2 :]
        if isinstance(m, dict) and m.get("role") in VALID_ROLES and str(m.get("content", "")).strip()
    ][-CHAT_CONTEXT_MESSAGES:]
    # Chat templates expect the conversation to start with a user turn and alternate.
    while cleaned and cleaned[0]["role"] != "user":
        cleaned.pop(0)
    if cleaned and cleaned[-1]["role"] == "user":
        cleaned.pop()
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    if is_prompt_request(message):
        messages += [
            {"role": "user", "content": PROMPT_EXAMPLE_USER},
            {"role": "assistant", "content": PROMPT_EXAMPLE_REPLY},
        ]
    return messages + cleaned + [{"role": "user", "content": message}]


class ChatService:
    def __init__(self) -> None:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self._torch = torch
        self.tokenizer = AutoTokenizer.from_pretrained(CHAT_MODEL)
        self.model = AutoModelForCausalLM.from_pretrained(CHAT_MODEL, torch_dtype=torch.float32)
        self.model.eval()
        self._lock = threading.Lock()

    def warm_up(self) -> float:
        start = time.perf_counter()
        self.reply("Hi!", [], max_new_tokens=8)
        return time.perf_counter() - start

    def reply(self, message: str, history: list[dict], max_new_tokens: int = CHAT_MAX_NEW_TOKENS) -> str:
        message = message.strip()
        if not message:
            raise ValueError("The message is empty.")
        messages = build_messages(history, message)
        prompt_mode = is_prompt_request(message)

        inputs = self.tokenizer.apply_chat_template(
            messages, add_generation_prompt=True, return_tensors="pt", return_dict=True
        )
        with self._lock, self._torch.inference_mode():
            output = self.model.generate(
                **inputs,
                max_new_tokens=max_new_tokens,
                do_sample=True,
                temperature=0.6,
                top_p=0.9,
                repetition_penalty=1.1,
                pad_token_id=self.tokenizer.eos_token_id,
            )
        new_tokens = output[0, inputs["input_ids"].shape[1]:]
        text = self.tokenizer.decode(new_tokens, skip_special_tokens=True).strip()

        text = clean_image_prompt(text) if prompt_mode else trim_to_sentence(text)
        return text or "Forgive me, my mind wandered to the stars. Could you say that again?"
