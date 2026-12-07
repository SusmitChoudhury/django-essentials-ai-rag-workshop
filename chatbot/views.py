import json

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_POST

from .gemini_client import GeminiConfigError, GeminiServiceError, generate_text
from .models import Chunk, KnowledgeDocument
from .rag.answer import answer_question

GENERAL_HISTORY_KEY = "general_chat_history"
MAX_TURNS = 6
MAX_MESSAGE_LENGTH = 1000

GENERAL_SYSTEM_INSTRUCTION = (
    "You are a friendly career-guidance assistant for college students. "
    "Answer using general knowledge only. Keep answers clear, encouraging, "
    "and concise. Do not invent specific rules for any particular college."
)

SUGGESTED_COMPARE_QUESTIONS = [
    "What is the minimum CGPA to sit for placements at our college?",
    "What documents do I need to carry on campus drive day and when must I report?",
    "What is the 6-month final semester internship policy and PPO deadline?",
]

PLACEMENT_EXAMPLE_QUESTIONS = [
    "What is the minimum CGPA to sit for placements at our college?",
    "What documents must I carry on drive day and what is the reporting time?",
    "What is the 6-month final semester internship policy?",
    "Which companies visited recently and what were the salary packages?",
    "When does placement registration open and what is the Dream Upgrade rule?",
]


def _parse_chat_payload(request):
    """Parse JSON body for chat endpoints, handling clear and validation rules."""
    try:
        data = json.loads(request.body.decode("utf-8") or "{}")
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None, False, JsonResponse({"error": "Invalid JSON payload."}, status=400)

    if data.get("clear"):
        return None, True, None

    message = (data.get("message") or "").strip()
    if not message:
        return None, False, JsonResponse({"error": "Please enter a message."}, status=400)
    if len(message) > MAX_MESSAGE_LENGTH:
        return (
            None,
            False,
            JsonResponse(
                {"error": f"Message must be {MAX_MESSAGE_LENGTH} characters or fewer."},
                status=400,
            ),
        )
    return message, False, None


def assistant_home(request):
    """Landing page comparing General Gemini Assistant and Placement RAG Assistant."""
    return render(
        request,
        "chatbot/assistant_home.html",
        {
            "api_configured": bool(settings.GEMINI_API_KEY),
            "suggested_questions": SUGGESTED_COMPARE_QUESTIONS,
            "doc_count": KnowledgeDocument.objects.count(),
            "chunk_count": Chunk.objects.count(),
        },
    )


@login_required
def general_chat(request):
    """Render Chatbot 1 (normal Gemini career assistant without RAG)."""
    history = request.session.get(GENERAL_HISTORY_KEY, [])
    prefill = request.GET.get("q", "").strip()
    return render(
        request,
        "chatbot/general_chat.html",
        {
            "history": history,
            "prefill": prefill,
            "api_configured": bool(settings.GEMINI_API_KEY),
        },
    )


@login_required
@require_POST
def general_send(request):
    """Handle JSON message POST for Chatbot 1 and store up to 6 turns in session."""
    message, should_clear, error_response = _parse_chat_payload(request)
    if error_response:
        return error_response

    if should_clear:
        request.session[GENERAL_HISTORY_KEY] = []
        request.session.modified = True
        return JsonResponse({"cleared": True})

    history = request.session.get(GENERAL_HISTORY_KEY, [])
    recent_history = history[-(MAX_TURNS * 2) :]

    try:
        reply = generate_text(
            message,
            history=recent_history,
            system_instruction=GENERAL_SYSTEM_INSTRUCTION,
        )
    except (GeminiConfigError, GeminiServiceError) as exc:
        return JsonResponse({"error": str(exc)}, status=503)

    updated = recent_history + [
        {"role": "user", "text": message},
        {"role": "model", "text": reply},
    ]
    request.session[GENERAL_HISTORY_KEY] = updated[-(MAX_TURNS * 2) :]
    request.session.modified = True
    return JsonResponse({"reply": reply})


@login_required
def placement_chat(request):
    """Render Chatbot 2 (RAG assistant grounded in Sunrise Placement Cell docs)."""
    prefill = request.GET.get("q", "").strip()
    return render(
        request,
        "chatbot/placement_chat.html",
        {
            "prefill": prefill,
            "example_questions": PLACEMENT_EXAMPLE_QUESTIONS,
            "api_configured": bool(settings.GEMINI_API_KEY),
            "chunk_count": Chunk.objects.count(),
        },
    )


@login_required
@require_POST
def placement_send(request):
    """Handle JSON question POST for Chatbot 2 and return answer plus RAG sources."""
    message, should_clear, error_response = _parse_chat_payload(request)
    if error_response:
        return error_response

    if should_clear:
        return JsonResponse({"cleared": True})

    try:
        result = answer_question(message)
    except (GeminiConfigError, GeminiServiceError) as exc:
        return JsonResponse({"error": str(exc)}, status=503)

    return JsonResponse({"reply": result["answer"], "sources": result["sources"]})
