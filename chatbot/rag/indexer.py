"""Steps 3 & 4 (Embed and Store): create embeddings for chunks and save in DB."""

from django.db import transaction

from chatbot.gemini_client import embed_texts
from chatbot.models import Chunk, KnowledgeDocument

from .chunking import split_text


def build_index(documents=None, batch_size=20):
    """Chunk, embed (batched), and cleanly store Chunks without duplicates."""
    if documents is None:
        doc_list = list(KnowledgeDocument.objects.all().order_by("source_file"))
    else:
        doc_list = list(documents)

    if not doc_list:
        return {"documents": 0, "chunks": 0}

    # Chunk every document first
    pending = []
    for doc in doc_list:
        for idx, chunk_text in enumerate(split_text(doc.content)):
            pending.append((doc, idx, chunk_text))

    if not pending:
        with transaction.atomic():
            Chunk.objects.filter(document__in=doc_list).delete()
        return {"documents": len(doc_list), "chunks": 0}

    # Embed chunks in batches before modifying the database
    all_texts = [item[2] for item in pending]
    vectors = []
    for start in range(0, len(all_texts), batch_size):
        batch = all_texts[start : start + batch_size]
        vectors.extend(embed_texts(batch, task="document"))

    if len(vectors) != len(pending):
        raise ValueError("Embedding count did not match chunk count.")

    # Store atomically: clear old chunks for these docs, then bulk insert new ones
    chunk_objects = [
        Chunk(
            document=doc,
            chunk_index=idx,
            text=chunk_text,
            embedding=vector,
        )
        for (doc, idx, chunk_text), vector in zip(pending, vectors)
    ]

    with transaction.atomic():
        Chunk.objects.filter(document__in=doc_list).delete()
        Chunk.objects.bulk_create(chunk_objects)

    return {"documents": len(doc_list), "chunks": len(chunk_objects)}
