"""Part 2 Step 3 & 4 (Build prompt & Generate): answer using retrieved context."""

from django.conf import settings

from chatbot.gemini_client import generate_text

from .retriever import retrieve

NO_MATCH_REPLY = (
    "No matching information was found in the Sunrise Placement Cell documents. "
    "Please contact the Placement Cell at placements@sunrise-tech.example.edu for help."
)


def build_prompt(question, chunks):
    """Combine retrieved context chunks and the user's question into one prompt."""
    context_parts = []
    for idx, item in enumerate(chunks, start=1):
        title = item.get("title", "Placement Document")
        text = item.get("text", "")
        context_parts.append(f"[{idx}] Source: {title}\n{text}")

    context_block = "\n\n".join(context_parts)
    return (
        "Use ONLY the context below to answer. "
        "If the answer is not in the context, say you don't know and suggest "
        "contacting the placement cell. Keep the answer short and clear.\n\n"
        f"Context:\n{context_block}\n\n"
        f"Question: {question}"
    )


def answer_question(question):
    """Retrieve relevant chunks, check minimum similarity threshold, and generate answer."""
    results = retrieve(question, k=getattr(settings, "RAG_TOP_K", 4))
    min_score = getattr(settings, "RAG_MIN_SCORE", 0.40)

    if not results or results[0]["score"] < min_score:
        return {"answer": NO_MATCH_REPLY, "sources": []}

    prompt = build_prompt(question, results)
    answer = generate_text(prompt)

    sources = []
    for item in results:
        text = item["text"]
        snippet = text[:180].strip() + ("..." if len(text) > 180 else "")
        sources.append(
            {
                "title": item["title"],
                "score": round(item["score"], 3),
                "snippet": snippet,
            }
        )
    return {"answer": answer, "sources": sources}
