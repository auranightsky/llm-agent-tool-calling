"""Semantic (embedding) search over the same chunks as the keyword index.

Uses a multilingual sentence-embedding model (default: intfloat/multilingual-e5-small,
which supports Korean). E5 models expect the prefixes "query: " and "passage: ".
Embeddings are L2-normalised, so cosine similarity is a dot product. Passage
embeddings are cached in ./data so the model only encodes the documents once.

The model is optional: if sentence-transformers is not installed, the agent
falls back to keyword search only (see AcademicAgent).
"""

import hashlib
import os

import numpy as np

from src.config import LOCAL_DATA_DIR

DEFAULT_MODEL = "intfloat/multilingual-e5-small"


def embedding_model_name():
    return os.getenv("EMBEDDING_MODEL", DEFAULT_MODEL)


def load_encoder(model_name=None):
    """Return encode(texts, kind) -> np.ndarray, or None if unavailable."""
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError:
        return None
    model_name = model_name or embedding_model_name()
    model = SentenceTransformer(model_name)
    use_prefix = "e5" in model_name.lower()

    def encode(texts, kind):
        if use_prefix:
            texts = [f"{kind}: {t}" for t in texts]
        return model.encode(texts, normalize_embeddings=True, convert_to_numpy=True,
                            show_progress_bar=False, batch_size=16)

    encode.model_name = model_name
    return encode


class SemanticIndex:
    def __init__(self, chunks, encode, cache=True):
        self.chunks = chunks
        self.encode = encode
        self.model_name = getattr(encode, "model_name", "custom")
        self.matrix = self._load_or_encode(cache)

    def _load_or_encode(self, cache):
        texts = [c["text"] for c in self.chunks]
        key = hashlib.sha1(("\x00".join(texts) + self.model_name).encode("utf-8")).hexdigest()[:16]
        path = LOCAL_DATA_DIR / f".embeddings_{key}.npy"
        if cache and path.exists():
            return np.load(path)
        matrix = np.asarray(self.encode(texts, "passage"), dtype=np.float32)
        if cache:
            LOCAL_DATA_DIR.mkdir(exist_ok=True)
            np.save(path, matrix)
        return matrix

    def search(self, query, top_k=5, source_id=None):
        q = np.asarray(self.encode([query], "query"), dtype=np.float32)[0]
        scores = self.matrix @ q
        order = np.argsort(-scores)
        results = []
        for i in order:
            chunk = self.chunks[i]
            if source_id and chunk["source_id"] != source_id:
                continue
            results.append({
                "chunk_id": chunk["chunk_id"],
                "source": chunk["source_title"],
                "page": chunk["page"],
                "score": round(float(scores[i]), 3),
                "snippet": chunk["text"][:250].replace("\n", " "),
            })
            if len(results) == top_k:
                break
        return results


def hybrid_search(keyword_index, semantic_index, query, top_k=5, k_rrf=60):
    """Reciprocal rank fusion of keyword and semantic rankings (used in offline checks)."""
    scores = {}
    for ranking in (keyword_index.search(query, top_k=20), semantic_index.search(query, top_k=20)):
        for rank, hit in enumerate(ranking):
            scores[hit["chunk_id"]] = scores.get(hit["chunk_id"], 0.0) + 1.0 / (k_rrf + rank + 1)
    best = sorted(scores, key=scores.get, reverse=True)[:top_k]
    return [{"chunk_id": cid, "page": keyword_index.by_id[cid]["page"]} for cid in best]
