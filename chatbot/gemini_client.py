"""Small server-side wrapper around the official google-genai SDK."""

import httpx2
from django.conf import settings
from google import genai
from google.genai import errors, types

REQUEST_TIMEOUT_MS = 30_000


class GeminiConfigError(Exception):
    """Raised when GEMINI_API_KEY is missing or rejected."""


class GeminiServiceError(Exception):
    """Raised when Gemini fails due to quota, network, or timeout errors."""


def _get_api_key():
    api_key = (getattr(settings, "GEMINI_API_KEY", "") or "").strip()
    if not api_key:
        raise GeminiConfigError(
            "API key not configured. Please add GEMINI_API_KEY in myproject/.env."
        )
    return api_key


def _get_client():
    # Create a Gemini client on the server using the key from settings/.env
    return genai.Client(
        api_key=_get_api_key(),
        http_options=types.HttpOptions(timeout=REQUEST_TIMEOUT_MS),
    )


def _handle_api_error(exc):
    """Turn SDK API errors into safe, user-friendly messages without logging secrets."""
    code = getattr(exc, "code", None)
    if code == 429:
        raise GeminiServiceError(
            "The AI service rate limit or quota was reached. Please wait a moment and try again."
        ) from exc
    if code in (401, 403):
        raise GeminiConfigError(
            "The configured Gemini API key was rejected. Please check GEMINI_API_KEY in myproject/.env."
        ) from exc
    raise GeminiServiceError(
        "The AI service could not complete your request right now. Please try again shortly."
    ) from exc


def generate_text(prompt, history=None, system_instruction=None):
    """Generate a text reply from Gemini, optionally including prior chat turns."""
    client = _get_client()

    contents = []
    for turn in history or []:
        role = "model" if turn.get("role") == "model" else "user"
        text = (turn.get("text") or "").strip()
        if text:
            contents.append(
                types.Content(role=role, parts=[types.Part.from_text(text=text)])
            )

    contents.append(
        types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
    )

    config = None
    if system_instruction:
        config = types.GenerateContentConfig(system_instruction=system_instruction)

    try:
        response = client.models.generate_content(
            model=settings.GEMINI_CHAT_MODEL,
            contents=contents,
            config=config,
        )
    except errors.APIError as exc:
        _handle_api_error(exc)
    except (httpx2.TimeoutException, TimeoutError) as exc:
        raise GeminiServiceError(
            "The AI request timed out. Please try again."
        ) from exc
    except (httpx2.RequestError, OSError) as exc:
        raise GeminiServiceError(
            "Network error while contacting the AI service. Check your connection and try again."
        ) from exc

    reply = (getattr(response, "text", None) or "").strip()
    if not reply:
        raise GeminiServiceError("The AI service returned an empty reply.")
    return reply


def embed_texts(list_of_texts, task="document"):
    """Return embedding vectors for a list of strings ('document' or 'query')."""
    if not list_of_texts:
        return []

    task_map = {
        "document": "RETRIEVAL_DOCUMENT",
        "query": "RETRIEVAL_QUERY",
    }
    if task not in task_map:
        raise ValueError(f"Unsupported embedding task: {task}")

    client = _get_client()
    config = types.EmbedContentConfig(task_type=task_map[task])

    try:
        response = client.models.embed_content(
            model=settings.GEMINI_EMBED_MODEL,
            contents=list_of_texts,
            config=config,
        )
    except errors.APIError as exc:
        _handle_api_error(exc)
    except (httpx2.TimeoutException, TimeoutError) as exc:
        raise GeminiServiceError(
            "Embedding request timed out. Please try again."
        ) from exc
    except (httpx2.RequestError, OSError) as exc:
        raise GeminiServiceError(
            "Network error while generating embeddings. Check your connection and try again."
        ) from exc

    embeddings = getattr(response, "embeddings", None) or []
    return [list(item.values) for item in embeddings]
