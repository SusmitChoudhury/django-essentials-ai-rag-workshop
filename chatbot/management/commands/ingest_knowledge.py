from django.core.management.base import BaseCommand, CommandError

from chatbot.gemini_client import GeminiConfigError, GeminiServiceError
from chatbot.rag.chunking import split_text
from chatbot.rag.indexer import build_index
from chatbot.rag.loader import load_documents


class Command(BaseCommand):
    help = "Load placement documents, split into chunks, embed with Gemini, and store in DB."

    def handle(self, *args, **options):
        # Step 1: Load
        docs = load_documents()
        self.stdout.write(f"[1/4] Load: {len(docs)} document(s) loaded.")
        if not docs:
            self.stdout.write("No files found in chatbot/knowledge/.")
            return

        # Step 2: Chunk
        chunk_total = sum(len(split_text(doc.content)) for doc in docs)
        self.stdout.write(
            f"[2/4] Chunk: {chunk_total} chunk(s) prepared across {len(docs)} document(s)."
        )

        # Steps 3 & 4: Embed and Store
        try:
            stats = build_index(documents=docs)
        except (GeminiConfigError, GeminiServiceError) as exc:
            raise CommandError(str(exc)) from exc

        self.stdout.write(
            f"[3/4] Embed: {stats['chunks']} embedding vector(s) generated."
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"[4/4] Store: {stats['chunks']} chunk(s) stored for {stats['documents']} document(s)."
            )
        )
