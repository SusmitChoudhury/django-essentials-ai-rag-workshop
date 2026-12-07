import json
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from .gemini_client import GeminiConfigError, embed_texts, generate_text
from .models import Chunk, KnowledgeDocument
from .rag.answer import NO_MATCH_REPLY, answer_question
from .rag.chunking import split_text
from .rag.retriever import retrieve

User = get_user_model()


class ChatbotTests(TestCase):
    """Automated tests for General Gemini and Placement RAG chatbots (all Gemini calls mocked)."""

    def setUp(self):
        self.user = User.objects.create_user(
            username="student1",
            email="student1@example.com",
            password="StrongPassword123!",
        )

    def test_chat_pages_require_login(self):
        for url_name in ("chatbot:general_chat", "chatbot:placement_chat"):
            url = reverse(url_name)
            response = self.client.get(url)
            self.assertRedirects(response, f"{reverse('blog:login')}?next={url}")

        for url_name in ("chatbot:general_send", "chatbot:placement_send"):
            url = reverse(url_name)
            response = self.client.post(
                url,
                data=json.dumps({"message": "Hello"}),
                content_type="application/json",
            )
            self.assertRedirects(response, f"{reverse('blog:login')}?next={url}")

    def test_split_text_chunk_size_and_overlap(self):
        words = [f"word{i}" for i in range(120)]
        chunks = split_text(" ".join(words), chunk_words=50, overlap=10)

        self.assertEqual(len(chunks), 3)
        c0 = chunks[0].split()
        c1 = chunks[1].split()
        c2 = chunks[2].split()
        self.assertEqual(len(c0), 50)
        self.assertEqual(len(c1), 50)
        self.assertEqual(len(c2), 40)
        # Verify the 10-word overlap between adjacent chunks
        self.assertEqual(c0[-10:], c1[:10])
        self.assertEqual(c1[-10:], c2[:10])

    def test_retrieve_returns_most_similar_chunk_first(self):
        doc_match = KnowledgeDocument.objects.create(
            title="Eligibility Criteria",
            source_file="eligibility.md",
            content="Minimum CGPA is 6.75.",
        )
        doc_other = KnowledgeDocument.objects.create(
            title="Drive Day Rules",
            source_file="drive_day.md",
            content="Arrive at 8:15 AM.",
        )
        Chunk.objects.create(
            document=doc_other,
            chunk_index=0,
            text="Arrive at 8:15 AM.",
            embedding=[0.0, 0.1, 0.99],
        )
        Chunk.objects.create(
            document=doc_match,
            chunk_index=0,
            text="Minimum CGPA is 6.75.",
            embedding=[0.95, 0.05, 0.0],
        )

        with patch("chatbot.rag.retriever.embed_texts", return_value=[[1.0, 0.0, 0.0]]):
            results = retrieve("What is the CGPA cutoff?", k=2)

        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["title"], "Eligibility Criteria")
        self.assertGreater(results[0]["score"], results[1]["score"])

    def test_rag_answer_returns_sources_and_respects_threshold(self):
        doc = KnowledgeDocument.objects.create(
            title="Internship Policy",
            source_file="internship.md",
            content="Minimum CGPA for 6-month internship is 7.25.",
        )
        chunk = Chunk.objects.create(
            document=doc,
            chunk_index=0,
            text="Minimum CGPA for 6-month internship is 7.25.",
            embedding=[1.0, 0.0],
        )

        # Above threshold: calls LLM and includes sources
        with (
            patch("chatbot.rag.retriever.embed_texts", return_value=[[1.0, 0.0]]),
            patch(
                "chatbot.rag.answer.generate_text",
                return_value="You need a 7.25 CGPA for a 6-month internship.",
            ) as mock_gen,
        ):
            result = answer_question("What CGPA is needed for 6-month internship?")

        self.assertEqual(result["answer"], "You need a 7.25 CGPA for a 6-month internship.")
        self.assertEqual(len(result["sources"]), 1)
        self.assertEqual(result["sources"][0]["title"], "Internship Policy")
        mock_gen.assert_called_once()
        self.assertIn("Use ONLY the context below", mock_gen.call_args[0][0])

        # Below threshold (orthogonal query vector -> score 0.0): skips LLM
        chunk.embedding = [0.0, 1.0]
        chunk.save()
        with (
            patch("chatbot.rag.retriever.embed_texts", return_value=[[1.0, 0.0]]),
            patch("chatbot.rag.answer.generate_text") as mock_gen_low,
        ):
            low_result = answer_question("What is the canteen pizza menu?")

        self.assertEqual(low_result["answer"], NO_MATCH_REPLY)
        self.assertEqual(low_result["sources"], [])
        mock_gen_low.assert_not_called()

    def test_general_chat_validation_and_mocked_reply(self):
        self.client.force_login(self.user)
        send_url = reverse("chatbot:general_send")

        empty_resp = self.client.post(
            send_url,
            data=json.dumps({"message": "   "}),
            content_type="application/json",
        )
        self.assertEqual(empty_resp.status_code, 400)
        self.assertIn("error", empty_resp.json())

        long_resp = self.client.post(
            send_url,
            data=json.dumps({"message": "x" * 1001}),
            content_type="application/json",
        )
        self.assertEqual(long_resp.status_code, 400)
        self.assertIn("error", long_resp.json())

        with patch(
            "chatbot.views.generate_text",
            return_value="Highlight measurable project outcomes on your resume.",
        ):
            ok_resp = self.client.post(
                send_url,
                data=json.dumps({"message": "Any resume advice?"}),
                content_type="application/json",
            )

        self.assertEqual(ok_resp.status_code, 200)
        self.assertEqual(
            ok_resp.json(),
            {"reply": "Highlight measurable project outcomes on your resume."},
        )
        self.assertEqual(len(self.client.session["general_chat_history"]), 2)

        clear_resp = self.client.post(
            send_url,
            data=json.dumps({"clear": True}),
            content_type="application/json",
        )
        self.assertEqual(clear_resp.status_code, 200)
        self.assertEqual(self.client.session["general_chat_history"], [])

    @override_settings(GEMINI_API_KEY="")
    def test_missing_gemini_api_key_produces_friendly_error(self):
        with self.assertRaises(GeminiConfigError):
            generate_text("Hello")
        with self.assertRaises(GeminiConfigError):
            embed_texts(["Hello"])

        self.client.force_login(self.user)
        for url_name in ("chatbot:general_chat", "chatbot:placement_chat"):
            page_resp = self.client.get(reverse(url_name))
            self.assertEqual(page_resp.status_code, 200)
            self.assertContains(page_resp, "API key not configured")

        send_resp = self.client.post(
            reverse("chatbot:general_send"),
            data=json.dumps({"message": "Hello"}),
            content_type="application/json",
        )
        self.assertEqual(send_resp.status_code, 503)
        self.assertIn("API key not configured", send_resp.json()["error"])
