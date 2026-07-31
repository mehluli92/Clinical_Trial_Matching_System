import hashlib
import math
import os
import re
from functools import lru_cache


EMBEDDING_PROVIDER = os.getenv("EMBEDDING_PROVIDER", "fastembed").lower()
EMBEDDING_MODEL_NAME = os.getenv("EMBEDDING_MODEL_NAME", "BAAI/bge-small-en-v1.5")
EMBEDDING_DIMENSIONS = int(os.getenv("EMBEDDING_DIMENSIONS", "1024"))


def normalize_embedding_for_pgvector(values: list[float]) -> list[float]:
    if len(values) == EMBEDDING_DIMENSIONS:
        return values
    if len(values) > EMBEDDING_DIMENSIONS:
        return values[:EMBEDDING_DIMENSIONS]
    return values + [0.0] * (EMBEDDING_DIMENSIONS - len(values))


def _l2_normalize(values: list[float]) -> list[float]:
    norm = math.sqrt(sum(value * value for value in values))
    if norm == 0:
        return values
    return [value / norm for value in values]


def _hash_embedding(text_value: str) -> list[float]:
    vector = [0.0] * EMBEDDING_DIMENSIONS
    tokens = re.findall(r"[a-z0-9]+", text_value.lower())
    for token in tokens:
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        index = int.from_bytes(digest[:4], "big") % EMBEDDING_DIMENSIONS
        sign = 1.0 if digest[4] & 1 else -1.0
        vector[index] += sign
    return _l2_normalize(vector)


@lru_cache(maxsize=1)
def _get_fastembed_model():
    from fastembed import TextEmbedding

    return TextEmbedding(model_name=EMBEDDING_MODEL_NAME)


def embed_texts(text_values: list[str]) -> list[list[float]]:
    if EMBEDDING_PROVIDER == "hash":
        return [_hash_embedding(text_value) for text_value in text_values]

    model = _get_fastembed_model()
    embeddings = []
    for embedding in model.embed(text_values):
        values = [float(value) for value in embedding.tolist()]
        embeddings.append(normalize_embedding_for_pgvector(values))
    return embeddings


def embed_text(text_value: str) -> list[float]:
    return embed_texts([text_value])[0]
