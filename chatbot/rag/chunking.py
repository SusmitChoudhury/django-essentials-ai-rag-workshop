"""Step 2 (Chunk): split long document text into overlapping word chunks."""

from django.conf import settings


def split_text(text, chunk_words=None, overlap=None):
    """Split text into chunks of roughly chunk_words words with overlap words."""
    if chunk_words is None:
        chunk_words = getattr(settings, "RAG_CHUNK_WORDS", 400)
    if overlap is None:
        overlap = getattr(settings, "RAG_CHUNK_OVERLAP", 50)

    words = (text or "").split()
    if not words:
        return []

    if chunk_words <= 0:
        raise ValueError("chunk_words must be positive")
    if overlap < 0 or overlap >= chunk_words:
        overlap = 0

    step = chunk_words - overlap
    chunks = []
    start = 0
    while start < len(words):
        end = start + chunk_words
        chunks.append(" ".join(words[start:end]))
        if end >= len(words):
            break
        start += step
    return chunks
