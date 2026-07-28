from __future__ import annotations

import os
import struct
from typing import Optional

import numpy as np

# Lazy-loaded singleton
_session = None
_tokenizer = None


def _resolve_model_path() -> str:
    """Find the model directory: BGE_MODEL_DIR env var or __file__ fallback."""
    return (
        os.getenv("BGE_MODEL_DIR")
        or os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
            "data/models/bge-small-zh-v1.5",
        )
    )


_DEFAULT_MAX_LEN = 512


def _ensure_loaded():
    global _session, _tokenizer
    if _session is not None:
        return

    model_dir = _resolve_model_path()
    onnx_path = os.path.join(model_dir, "model_fp16.onnx")
    tok_path = os.path.join(model_dir, "tokenizer.json")

    for p in (onnx_path, tok_path):
        if not os.path.isfile(p):
            raise FileNotFoundError(
                f"BGE model file not found: {p}. "
                f"Run 'bash scripts/download_models.sh' first."
            )

    import onnxruntime as ort

    _session = ort.InferenceSession(
        onnx_path, providers=["CPUExecutionProvider"]
    )
    from tokenizers import Tokenizer as Tok

    _tokenizer = Tok.from_file(tok_path)


def encode(text: str, max_length: int = _DEFAULT_MAX_LEN) -> list[float]:
    """Encode a single piece of text into a 512-dim float embedding vector."""
    _ensure_loaded()
    ids = _tokenizer.encode(text).ids
    if len(ids) > max_length - 2:
        ids = ids[: max_length - 2]
    input_ids = [101] + ids + [102]
    attention_mask = [1] * len(input_ids)
    token_type_ids = [0] * len(input_ids)
    pad_len = max_length - len(input_ids)
    if pad_len > 0:
        input_ids += [0] * pad_len
        attention_mask += [0] * pad_len
        token_type_ids += [0] * pad_len

    inp = {
        "input_ids": np.array([input_ids], dtype=np.int64),
        "attention_mask": np.array([attention_mask], dtype=np.int64),
        "token_type_ids": np.array([token_type_ids], dtype=np.int64),
    }
    out = _session.run(None, inp)
    return out[1][0].astype(np.float32).tolist()


def encode_batch(texts: list[str]) -> list[list[float]]:
    """Encode multiple texts; calls encode() per item (no ONNX batching)."""
    return [encode(t) for t in texts]


def serialize(embedding: list[float]) -> bytes:
    return struct.pack(f"{len(embedding)}f", *embedding)


def deserialize(data: bytes) -> list[float]:
    return list(struct.unpack(f"{len(data) // 4}f", data))
