"""Regression tests for local routing and the Ollama protocol."""

import asyncio
import json
import os
import unittest
from unittest.mock import patch

import httpx

from ai.errors import ModelUnavailableError, ProviderUnavailableError
from ai.models import AIRequest, ModelRegistry
from ai.providers import get_provider_adapter
from ai.providers.ollama_provider import OllamaAdapter


class OllamaInferenceTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {
            "SARALA_OLLAMA_MODEL": "test-model:latest",
            "SARALA_LOCAL_ONLY": "1",
            "DEFAULT_AI_MODEL": "gpt-4o-mini",
            "FALLBACK_AI_MODEL": "gpt-4o-mini",
        })
        env.start()
        self.addCleanup(env.stop)
        self.request = AIRequest(
            model="ollama/test-model:latest",
            system_context="Reply in the user's language.",
            messages=[{"role": "user", "content": "नमस्ते"}],
            metadata={"request_id": "local-test"},
        )
        self.adapter = OllamaAdapter()

    def test_local_only_blocks_cloud_defaults_explicit_models_and_fallback(self):
        registry = ModelRegistry()
        model = registry.get_default_model()
        self.assertEqual(model.model_name, self.request.model)
        self.assertEqual([m["id"] for m in registry.list_public_models()], [self.request.model])
        with self.assertRaises(ModelUnavailableError):
            registry.validate_model("gpt-4o-mini")
        self.assertIsNone(registry.get_fallback_model(model))
        self.assertIsNone(get_provider_adapter("openai"))

    def test_local_generation_preserves_unicode_and_usage(self):
        def respond(request):
            self.assertEqual(str(request.url), "http://127.0.0.1:11434/api/chat")
            payload = json.loads(request.content)
            self.assertEqual(payload["model"], "test-model:latest")
            self.assertEqual(payload["messages"][0]["role"], "system")
            self.assertEqual(payload["messages"][1]["content"], "नमस्ते")
            return httpx.Response(200, json={
                "message": {"content": "नमस्ते"}, "done": True,
                "prompt_eval_count": 8, "eval_count": 2,
            })

        client = httpx.Client(transport=httpx.MockTransport(respond))
        with patch("ai.providers.ollama_provider.httpx.Client", return_value=client):
            response = self.adapter.generate(self.request)
        self.assertEqual(response.content, "नमस्ते")
        self.assertEqual(response.provider, "ollama")
        self.assertEqual(response.usage.total_tokens, 10)

    def test_health_checks_for_the_configured_model_in_local_inventory(self):
        def respond(request):
            self.assertEqual(str(request.url), "http://127.0.0.1:11434/api/tags")
            return httpx.Response(200, json={"models": [{"name": "test-model:latest", "digest": "test-digest"}]})

        client = httpx.Client(transport=httpx.MockTransport(respond))
        with patch("ai.providers.ollama_provider.httpx.Client", return_value=client):
            self.assertTrue(self.adapter.check_health())

    def test_local_only_disables_server_speech(self):
        from fastapi.testclient import TestClient
        from web.app import app

        with TestClient(app) as client:
            self.assertEqual(client.get("/voice/health").json()["status"], "disabled")
            self.assertEqual(client.get("/voice/stream", params={"text": "Example"}).status_code, 503)
            self.assertEqual(client.post("/voice/stream", json={"text": "Example"}).status_code, 503)
            self.assertEqual(client.post("/voice/synthesize", json={"text": "Example"}).status_code, 503)

    def test_stream_reports_usage_only_on_completion(self):
        records = [
            {"message": {"content": "नमस्ते", "thinking": "internal"}, "done": False},
            {"done": True, "done_reason": "stop", "eval_count": 2},
        ]

        async def collect(complete):
            lines = records if complete else records[:1]

            def respond(request):
                self.assertTrue(json.loads(request.content)["stream"])
                return httpx.Response(200, text="\n".join(map(json.dumps, lines)))

            client = httpx.AsyncClient(transport=httpx.MockTransport(respond))
            with patch("ai.providers.ollama_provider.httpx.AsyncClient", return_value=client):
                return [chunk async for chunk in self.adapter.stream(self.request)]

        chunks = asyncio.run(collect(complete=True))
        self.assertEqual("".join(chunk.content for chunk in chunks), "नमस्ते")
        self.assertEqual(chunks[-1].finish_reason, "stop")
        self.assertEqual(chunks[-1].usage.output_tokens, 2)
        with self.assertRaises(ProviderUnavailableError):
            asyncio.run(collect(complete=False))
