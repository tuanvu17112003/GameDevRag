from __future__ import annotations

import hashlib
import math
import os
from pathlib import Path

from .text_utils import tokenize


def _pad_sequences(sequences: list[list[int]], pad_id: int) -> tuple[list[list[int]], list[list[int]]]:
    max_len = max((len(s) for s in sequences), default=0)
    input_ids = [list(s) + [pad_id] * (max_len - len(s)) for s in sequences]
    attention_mask = [[1] * len(s) + [0] * (max_len - len(s)) for s in sequences]
    return input_ids, attention_mask


def _build_ort_session(model_path: Path, *, prefer_cuda: bool = True):
    import onnxruntime as ort

    so = ort.SessionOptions()
    so.log_severity_level = 3
    so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL

    if prefer_cuda and "CUDAExecutionProvider" in ort.get_available_providers():
        try:
            if hasattr(ort, "preload_dlls"):
                ort.preload_dlls()
            cuda_options = {
                "arena_extend_strategy": "kSameAsRequested",
                "cudnn_conv_algo_search": "HEURISTIC",
            }
            sess = ort.InferenceSession(
                str(model_path),
                sess_options=so,
                providers=[("CUDAExecutionProvider", cuda_options), "CPUExecutionProvider"],
            )
            if "CUDAExecutionProvider" in sess.get_providers():
                return sess, True
        except Exception:
            pass

    so.intra_op_num_threads = min(8, os.cpu_count() or 4)
    return ort.InferenceSession(str(model_path), sess_options=so, providers=["CPUExecutionProvider"]), False


class HashEmbedder:
    """Fast deterministic hash embedder (no external model required, used for tests/CI)."""

    def __init__(self, dim: int = 1024):
        self.dim = dim
        self.name = f"hash-{dim}"

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(t) for t in texts]

    def _embed_one(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        for tok in tokenize(text):
            bucket = int(hashlib.md5(tok.encode("utf-8")).hexdigest(), 16) % self.dim
            vec[bucket] += 1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]


class OnnxBGEEmbedder:
    """Local multilingual BAAI/bge-m3 ONNX embedder (1024-dim, EN+VI, FP16/FP32 CUDA or INT8 CPU)."""

    FP16_FILE = "onnx/model_fp16.onnx"
    FP32_FILE = "onnx/model.onnx"
    INT8_FILE = "onnx/model_int8.onnx"
    TOKENIZER_FILE = "tokenizer.json"

    def __init__(self, model_dir: str | Path, max_length: int = 512, batch_size: int = 32):
        from tokenizers import Tokenizer
        import onnxruntime as ort

        self.model_dir = Path(model_dir)
        tok_path = self.model_dir / self.TOKENIZER_FILE
        fp16_path = self.model_dir / self.FP16_FILE
        fp32_path = self.model_dir / self.FP32_FILE
        int8_path = self.model_dir / self.INT8_FILE

        device_pref = os.environ.get("GAMEDEV_ORT_DEVICE", "auto").strip().lower()
        precision_pref = os.environ.get("GAMEDEV_ORT_PRECISION", "auto").strip().lower()
        prefer_cuda = device_pref != "cpu"
        has_cuda = prefer_cuda and "CUDAExecutionProvider" in ort.get_available_providers()

        if has_cuda and precision_pref != "fp32" and fp16_path.exists():
            chosen = fp16_path
            variant = "fp16-cuda"
        elif has_cuda and fp32_path.exists():
            chosen = fp32_path
            variant = "fp32-cuda"
        elif int8_path.exists():
            chosen = int8_path
            variant = "int8-cpu"
            prefer_cuda = False
        elif fp32_path.exists():
            chosen = fp32_path
            variant = "fp32"
        elif fp16_path.exists():
            chosen = fp16_path
            variant = "fp16"
        else:
            raise FileNotFoundError(
                f"Missing bge-m3 ONNX files under {self.model_dir}. "
                f"Expected {self.FP16_FILE}, {self.FP32_FILE}, or {self.INT8_FILE}."
            )
        if not tok_path.exists():
            raise FileNotFoundError(f"Missing tokenizer.json under {self.model_dir}")

        self._session, used_cuda = _build_ort_session(chosen, prefer_cuda=prefer_cuda)
        self.name = f"bge-m3-onnx-{variant if used_cuda else 'cpu'}"
        self.dim = 1024
        self._max_length = max_length
        self._batch_size = batch_size if used_cuda else 16
        self._tokenizer = Tokenizer.from_file(str(tok_path))
        self._tokenizer.enable_truncation(max_length=max_length)
        pad_id = self._tokenizer.token_to_id("<pad>")
        self._pad_id = 1 if pad_id is None else pad_id

    def embed(self, texts: list[str]) -> list[list[float]]:
        import numpy as np

        if not texts:
            return []

        # Length-bucketed batching minimizes padding waste while preserving original order
        encodings = self._tokenizer.encode_batch(texts)
        indexed = sorted(enumerate(encodings), key=lambda item: len(item[1].ids))
        out_vecs: list[list[float]] = [[]] * len(texts)

        for start in range(0, len(indexed), self._batch_size):
            batch = indexed[start : start + self._batch_size]
            input_ids, attention_mask = _pad_sequences([enc.ids for _, enc in batch], self._pad_id)
            outputs = self._session.run(
                None,
                {
                    "input_ids": np.array(input_ids, dtype=np.int64),
                    "attention_mask": np.array(attention_mask, dtype=np.int64),
                },
            )
            cls_vectors = np.asarray(outputs[0])[:, 0, :]
            norms = np.linalg.norm(cls_vectors, axis=1, keepdims=True)
            norms[norms == 0] = 1.0
            normalized = (cls_vectors / norms).astype(np.float32).tolist()
            for (orig_idx, _enc), vec in zip(batch, normalized):
                out_vecs[orig_idx] = vec
        return out_vecs


class OnnxReranker:
    """Conditional ONNX cross-encoder reranker (used only for symptom/design queries)."""

    MODEL_FILE = "onnx/model_int8.onnx"
    TOKENIZER_FILE = "tokenizer.json"

    def __init__(self, model_dir: str | Path, max_length: int = 512):
        from tokenizers import Tokenizer

        self.model_dir = Path(model_dir)
        model_path = self.model_dir / self.MODEL_FILE
        tok_path = self.model_dir / self.TOKENIZER_FILE
        if not model_path.exists() or not tok_path.exists():
            raise FileNotFoundError(f"Missing reranker ONNX files under {self.model_dir}.")

        self._tokenizer = Tokenizer.from_file(str(tok_path))
        self._tokenizer.enable_truncation(max_length=max_length)
        pad_id = self._tokenizer.token_to_id("<pad>")
        self._pad_id = 0 if pad_id is None else pad_id
        # INT8 quantized model runs cleaner on CPU without memcpy overhead
        self._session, _ = _build_ort_session(model_path, prefer_cuda=False)
        self._input_names = {i.name for i in self._session.get_inputs()}

    def score_pairs(self, query: str, texts: list[str]) -> list[float]:
        import numpy as np

        if not texts:
            return []
        encodings = [self._tokenizer.encode(query, t) for t in texts]
        max_len = max(len(e.ids) for e in encodings)
        input_ids, attention_mask, token_type_ids = [], [], []
        for enc in encodings:
            pad = max_len - len(enc.ids)
            input_ids.append(list(enc.ids) + [self._pad_id] * pad)
            attention_mask.append([1] * len(enc.ids) + [0] * pad)
            token_type_ids.append(list(enc.type_ids) + [0] * pad)
        feed = {
            "input_ids": np.array(input_ids, dtype=np.int64),
            "attention_mask": np.array(attention_mask, dtype=np.int64),
        }
        if "token_type_ids" in self._input_names:
            feed["token_type_ids"] = np.array(token_type_ids, dtype=np.int64)
        logits = self._session.run(None, feed)[0]
        return [float(row[0]) if hasattr(row, "__len__") else float(row) for row in logits]


def get_embedder(name: str, models_dir: Path):
    choice = name.strip().lower()
    if choice.startswith("hash"):
        return HashEmbedder()
    if choice in ("bge-m3-onnx", "bge-onnx", "onnx"):
        return OnnxBGEEmbedder(models_dir / "bge-m3-onnx")
    raise ValueError(f"Unsupported embedder: {name!r} (expected 'hash' or 'bge-m3-onnx')")
