from __future__ import annotations

import json
import os
import numpy as np
from PIL import Image


def _resolve_model_path(filename: str) -> str:
    """Find a model file: check /app/data/models first (Docker bind mount),
    then fall back to DATA_DIR/models/ (legacy)."""
    data_dir = os.getenv("DATA_DIR", "/data")
    candidates = [
        os.path.join("/app/data/models", filename),
        os.path.join(data_dir, "models", filename),
    ]
    for p in candidates:
        if os.path.isfile(p):
            return p
    return candidates[0]


MODEL_PATH = _resolve_model_path("vision_model.onnx")
CONFIG_PATH = _resolve_model_path("preprocess_config.json")


class MobileCLIPEmbedder:
    _instance: MobileCLIPEmbedder | None = None

    def __init__(self):
        self.session = None
        self.mean = np.array([0.48145466, 0.4578275, 0.40821073], dtype=np.float32)
        self.std = np.array([0.26862954, 0.26130258, 0.27577711], dtype=np.float32)
        self.image_size = 256
        self._load_model()

    def _load_model(self) -> None:
        if not os.path.exists(MODEL_PATH):
            return
        try:
            import onnxruntime
            self.session = onnxruntime.InferenceSession(
                MODEL_PATH, providers=["CPUExecutionProvider"]
            )
        except Exception:
            self.session = None

    @classmethod
    def get_instance(cls) -> MobileCLIPEmbedder:
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def encode(self, image: Image.Image) -> list[float]:
        if self.session is None:
            return [0.0] * 256
        img = image.convert("RGB").resize((self.image_size, self.image_size), Image.LANCZOS)
        arr = np.array(img, dtype=np.float32) / 255.0
        arr = (arr - self.mean) / self.std
        arr = np.transpose(arr, (2, 0, 1))[np.newaxis, :, :, :]
        outputs = self.session.run(None, {"pixel_values": arr})
        emb = outputs[0].flatten()
        norm = np.linalg.norm(emb)
        if norm > 0:
            emb = emb / norm
        return emb.tolist()
