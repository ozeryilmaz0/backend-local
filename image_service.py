"""Text-to-image with Stable Diffusion Turbo (fp16 on the GPU, fp32 on the CPU)."""

from __future__ import annotations

import io
import re
import threading
import time
from datetime import datetime

from config import IMAGE_GUIDANCE, IMAGE_MODEL, IMAGE_SIZE, IMAGE_STEPS, OUTPUT_DIR


class ImageService:
    """Loads sd-turbo once and turns prompts into 512x512 PNG images."""

    def __init__(self) -> None:
        import torch
        from diffusers import AutoPipelineForText2Image

        self._torch = torch
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        dtype = torch.float16 if self.device == "cuda" else torch.float32
        self.pipe = AutoPipelineForText2Image.from_pretrained(
            IMAGE_MODEL, torch_dtype=dtype, variant="fp16", use_safetensors=True
        )
        self.pipe.set_progress_bar_config(disable=True)
        self.offloaded = False
        if self.device == "cuda":
            # sd-turbo fp16 (~2.6 GB) fits in 4 GB VRAM; slicing keeps attention peaks low.
            self.pipe.enable_attention_slicing()
            self.pipe.enable_vae_slicing()
            try:
                self.pipe.to("cuda")
            except torch.cuda.OutOfMemoryError:
                torch.cuda.empty_cache()
                self.pipe.enable_model_cpu_offload()
                self.offloaded = True
        self._lock = threading.Lock()  # one GPU job at a time
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    def warm_up(self) -> float:
        start = time.perf_counter()
        self._run("a small red apple on a table", steps=1)
        return time.perf_counter() - start

    def _run(self, prompt: str, steps: int = IMAGE_STEPS):
        with self._lock, self._torch.inference_mode():
            result = self.pipe(
                prompt=prompt,
                num_inference_steps=steps,
                guidance_scale=IMAGE_GUIDANCE,
                height=IMAGE_SIZE,
                width=IMAGE_SIZE,
            )
        return result.images[0]

    def generate(self, prompt: str) -> tuple[bytes, int, int, float]:
        """Return (png_bytes, width, height, seconds) and save a copy in outputs/."""
        start = time.perf_counter()
        image = self._run(prompt)
        seconds = time.perf_counter() - start

        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        png = buffer.getvalue()

        slug = re.sub(r"[^a-z0-9]+", "-", prompt.lower()).strip("-")[:40] or "image"
        (OUTPUT_DIR / f"{datetime.now():%Y%m%d-%H%M%S}_{slug}.png").write_bytes(png)
        return png, image.width, image.height, seconds
