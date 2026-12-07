from django.db import models


class KnowledgeDocument(models.Model):
    """Stores a placement cell document loaded from chatbot/knowledge/."""

    title = models.CharField(max_length=200)
    source_file = models.CharField(max_length=255, unique=True)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["source_file"]

    def __str__(self):
        return self.title


class Chunk(models.Model):
    """Stores a word chunk and its embedding vector for RAG similarity search."""

    document = models.ForeignKey(
        KnowledgeDocument,
        on_delete=models.CASCADE,
        related_name="chunks",
    )
    chunk_index = models.PositiveIntegerField()
    text = models.TextField()
    embedding = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["document", "chunk_index"]

    def __str__(self):
        return f"{self.document.title} (chunk {self.chunk_index})"
