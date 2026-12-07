from django.contrib import admin, messages

from .gemini_client import GeminiConfigError, GeminiServiceError
from .models import Chunk, KnowledgeDocument
from .rag.indexer import build_index


@admin.register(KnowledgeDocument)
class KnowledgeDocumentAdmin(admin.ModelAdmin):
    list_display = ("title", "source_file", "chunk_count", "created_at")
    search_fields = ("title", "source_file", "content")
    actions = ["reindex_selected_documents"]

    @admin.display(description="Chunks")
    def chunk_count(self, obj):
        return obj.chunks.count()

    @admin.action(description="Re-index selected documents")
    def reindex_selected_documents(self, request, queryset):
        try:
            stats = build_index(documents=queryset)
        except (GeminiConfigError, GeminiServiceError) as exc:
            self.message_user(request, str(exc), level=messages.ERROR)
            return

        self.message_user(
            request,
            f"Re-indexed {stats['documents']} document(s) into {stats['chunks']} chunk(s).",
            level=messages.SUCCESS,
        )


@admin.register(Chunk)
class ChunkAdmin(admin.ModelAdmin):
    list_display = ("document", "chunk_index", "created_at")
    list_filter = ("document",)
    search_fields = ("text",)
