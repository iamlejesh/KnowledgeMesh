
import os
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer
from dotenv import load_dotenv

load_dotenv()

MODEL_PATH = os.getenv("ONNX_MODEL_PATH")

if not MODEL_PATH:
    raise ValueError("ONNX_MODEL_PATH is missing from .env")


class Embedder:

    def __init__(self):
        tokenizer_path = os.path.join(MODEL_PATH, "tokenizer.json")
        model_path = os.path.join(MODEL_PATH, "onnx", "model.onnx")

        self.tokenizer = Tokenizer.from_file(tokenizer_path)
        self.tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")
        self.tokenizer.enable_truncation(max_length=256)

        self.session = ort.InferenceSession(
            model_path,
            providers=["CPUExecutionProvider"]
        )

        self.input_names = {
            item.name for item in self.session.get_inputs()
        }

    def embed(self, texts):
        if isinstance(texts, str):
            texts = [texts]

        if not texts:
            return np.empty((0, 384), dtype=np.float32)

        encoded = self.tokenizer.encode_batch(texts)

        inputs = {
            "input_ids": np.array(
                [item.ids for item in encoded], dtype=np.int64
            ),
            "attention_mask": np.array(
                [item.attention_mask for item in encoded], dtype=np.int64
            )
        }

        if "token_type_ids" in self.input_names:
            inputs["token_type_ids"] = np.array(
                [item.type_ids for item in encoded], dtype=np.int64
            )

        outputs = self.session.run(None, inputs)
        token_embeddings = outputs[0]

        mask = inputs["attention_mask"][:, :, None].astype(np.float32)

        sentence_embeddings = (
            (token_embeddings * mask).sum(axis=1)
            / mask.sum(axis=1)
        )

        norms = np.linalg.norm(
            sentence_embeddings, axis=1, keepdims=True
        )

        sentence_embeddings = sentence_embeddings / np.maximum(
            norms, 1e-12
        )

        return sentence_embeddings.astype(np.float32)


embedder = Embedder()
