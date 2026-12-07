"""Part 2 Step 1 & 2 (Embed query & Search): find the top k most similar chunks."""

import numpy as np
from django.conf import settings

from chatbot.gemini_client import embed_texts
from chatbot.models import Chunk


def _cosine_similarity(query_vec, chunk_vecs):
    """Compute cosine similarity between one query vector and a matrix of vectors."""
    q = np.asarray(query_vec, dtype=np.float64)
    q_norm = np.linalg.norm(q)
    if q_norm == 0.0:
        return np.zeros(len(chunk_vecs), dtype=np.float64)

    matrix = np.asarray(chunk_vecs, dtype=np.float64)
    norms = np.linalg.norm(matrix, axis=1)
    safe_norms = np.where(norms == 0.0, 1.0, norms)
    scores = (matrix @ q) / (safe_norms * q_norm)
    return np.where(norms == 0.0, 0.0, scores)


def retrieve(question, k=None):
    """Embed question as a query and return the top k chunks sorted by similarity."""
    top_k = k or getattr(settings, "RAG_TOP_K", 4)
    chunks = [
        c for c in Chunk.objects.select_related("document").all() if c.embedding
    ]
    if not chunks:
        return []

    query_vecs = embed_texts([question], task="query")
    if not query_vecs:
        return []
    query_vec = query_vecs[0]

    # Guard against any chunks whose embedding dimension differs from query_vec
    valid_chunks = [c for c in chunks if len(c.embedding) == len(query_vec)]
    if not valid_chunks:
        return []

    scores = _cosine_similarity(query_vec, [c.embedding for c in valid_chunks])
    ranked_indices = np.argsort(scores)[::-1][:top_k]

    results = []
    for idx in ranked_indices:
        chunk = valid_chunks[int(idx)]
        results.append(
            {
                "chunk": chunk,
                "title": chunk.document.title,
                "source_file": chunk.document.source_file,
                "text": chunk.text,
                "score": float(scores[int(idx)]),
            }
        )
    return results
