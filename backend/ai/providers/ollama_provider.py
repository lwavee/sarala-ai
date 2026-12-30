"""Text inference over the local Ollama REST API."""

import json
import os
import time
from typing import AsyncIterator

import httpx

from ai.errors import ModelUnavailableError, ProviderUnavailableError, TimeoutError
from ai.models import AIRequest, AIResponse, AIStreamChunk, AIUsage, validate_local_model_name
from ai.providers.base import BaseProviderAdapter


class OllamaAdapter(BaseProviderAdapter):
    base_url = "http://127.0.0.1:11434"

    def __init__(self):
        super().__init__("ollama")

    def validate_configuration(self) -> bool:
        return bool(os.getenv("SARALA_OLLAMA_MODEL", "").strip())

    def is_available(self) -> bool:
        # The request itself checks connectivity and installed-model status.
        return self.validate_configuration()

    def check_health(self) -> bool:
        model = os.getenv("SARALA_OLLAMA_MODEL", "").strip()
        if not model:
            return False
        try:
            return self.model_digest(model) is not None
        except (httpx.HTTPError, ValueError):
            return False

    def model_digest(self, model: str) -> str | None:
        name = validate_local_model_name(model)
        if ":" not in name:
            name += ":latest"
        with httpx.Client(timeout=1.0, trust_env=False) as client:
            response = client.get(f"{self.base_url}/api/tags")
            response.raise_for_status()
            return next(
                (item.get("digest") for item in response.json().get("models", []) if item.get("name") == name),
                None,
            )

    def embed(self, model: str, texts: list[str]) -> list[list[float]]:
        with httpx.Client(timeout=self._timeout(), trust_env=False) as client:
            response = client.post(f"{self.base_url}/api/embed", json={
                "model": validate_local_model_name(model),
                "input": texts,
                "truncate": True,
                "keep_alive": 0,
            })
            response.raise_for_status()
            return response.json()["embeddings"]

    def _payload(self, request: AIRequest, stream: bool) -> dict:
        messages = []
        if request.system_context:
            messages.append({"role": "system", "content": request.system_context})
        for message in request.messages:
            role = message.get("role", "user")
            messages.append({
                "role": "assistant" if role == "sarla" else role,
                "content": message.get("content", ""),
            })
        return {
            "model": request.model.removeprefix("ollama/"),
            "messages": messages,
            "stream": stream,
            "options": {
                "num_ctx": 4096,
                "num_predict": request.max_output_tokens or 800,
                "temperature": 0.7 if request.temperature is None else request.temperature,
            },
        }

    def _timeout(self) -> httpx.Timeout:
        return httpx.Timeout(120.0, connect=2.0)

    def _check_status(self, response: httpx.Response, model: str) -> None:
        if response.status_code == 404:
            raise ModelUnavailableError(
                "The configured model was not found in local Ollama.", provider=self.name, model=model
            )
        response.raise_for_status()

    def _usage(self, data: dict) -> AIUsage:
        input_tokens = data.get("prompt_eval_count", 0)
        output_tokens = data.get("eval_count", 0)
        return AIUsage(
            input_tokens=input_tokens, output_tokens=output_tokens, total_tokens=input_tokens + output_tokens
        )

    def generate(self, request: AIRequest) -> AIResponse:
        start = time.monotonic()
        try:
            with httpx.Client(timeout=self._timeout(), trust_env=False) as client:
                response = client.post(f"{self.base_url}/api/chat", json=self._payload(request, stream=False))
                self._check_status(response, request.model)
                data = response.json()
                if not data.get("done") or data.get("error"):
                    raise ValueError("Incomplete Ollama response")
                return AIResponse(
                    content=data["message"]["content"],
                    finish_reason=data.get("done_reason", "stop"),
                    model=request.model,
                    provider=self.name,
                    request_id=request.metadata.get("request_id", ""),
                    usage=self._usage(data),
                    metadata={"duration_ms": (time.monotonic() - start) * 1000},
                )
        except httpx.TimeoutException as exc:
            raise TimeoutError("Local Ollama inference timed out.", provider=self.name, model=request.model) from exc
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            raise ProviderUnavailableError(
                "Local Ollama could not complete inference.", provider=self.name, model=request.model
            ) from exc

    async def stream(self, request: AIRequest) -> AsyncIterator[AIStreamChunk]:
        metadata = {"provider": self.name, "model": request.model}
        try:
            async with httpx.AsyncClient(timeout=self._timeout(), trust_env=False) as client:
                async with client.stream(
                    "POST", f"{self.base_url}/api/chat", json=self._payload(request, stream=True)
                ) as response:
                    self._check_status(response, request.model)
                    async for line in response.aiter_lines():
                        if not line:
                            continue
                        data = json.loads(line)
                        if data.get("error"):
                            raise ValueError("Ollama inference error")
                        content = data.get("message", {}).get("content", "")
                        if data.get("done"):
                            yield AIStreamChunk(
                                content=content, finish_reason=data.get("done_reason", "stop"),
                                usage=self._usage(data), metadata=metadata,
                            )
                            return
                        if content:
                            yield AIStreamChunk(content=content, metadata=metadata)
                    raise ValueError("Ollama stream ended before completion")
        except httpx.TimeoutException as exc:
            raise TimeoutError("Local Ollama inference timed out.", provider=self.name, model=request.model) from exc
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            raise ProviderUnavailableError(
                "Local Ollama could not complete inference.", provider=self.name, model=request.model
            ) from exc
