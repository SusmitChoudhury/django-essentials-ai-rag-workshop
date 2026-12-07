"""Step 1 (Load): read placement knowledge files into KnowledgeDocument records."""

from pathlib import Path

from django.conf import settings

from chatbot.models import KnowledgeDocument

DEFAULT_KNOWLEDGE_DIR = Path(settings.BASE_DIR) / "chatbot" / "knowledge"


def _extract_title(text, fallback_stem):
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            title = stripped.lstrip("#").strip()
            if title:
                return title[:200]
    return fallback_stem.replace("_", " ").replace("-", " ").title()[:200]


def load_documents(knowledge_dir=None):
    """Load *.md and *.txt files from knowledge_dir into KnowledgeDocument."""
    folder = Path(knowledge_dir or DEFAULT_KNOWLEDGE_DIR)
    if not folder.exists():
        return []

    files = sorted(
        [p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in {".md", ".txt"}]
    )

    loaded = []
    for file_path in files:
        content = file_path.read_text(encoding="utf-8").strip()
        title = _extract_title(content, file_path.stem)
        doc, _ = KnowledgeDocument.objects.update_or_create(
            source_file=file_path.name,
            defaults={"title": title, "content": content},
        )
        loaded.append(doc)
    return loaded
