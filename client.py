"""OpenAI-compatible, single-endpoint request transport. No SDK defaults or fallback."""
from __future__ import annotations

import asyncio
import os
from urllib.parse import urlsplit

import httpx


class ContextFull(RuntimeError):
    pass


class EndpointError(RuntimeError):
    """Safe to report without request bodies, credentials or provider error details."""


class Endpoint:
    def __init__(self, model, base, key, *, max_output=8192, extra=None, transport=None, trust_env=True):
        if not model or not base or not key:
            raise ValueError("Model name, endpoint and authentication must be set explicitly")
        parsed = urlsplit(base)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.query:
            raise ValueError("Invalid base URL")
        self.model = model
        self.url = base.rstrip("/") + "/chat/completions"
        self.client = httpx.AsyncClient(
            headers={"Authorization": "Bearer " + key},
            timeout=httpx.Timeout(1700, connect=20, write=90, pool=20),
            follow_redirects=False, transport=transport, trust_env=trust_env,
        )
        self.max_output = max_output
        self.extra = extra or {}

    @classmethod
    def official(cls):
        extra = {}
        if (os.environ.get("MODEL_API", "").startswith("openai-compatible/") and
                os.environ.get("PLE_LOCAL_QWEN") == "1"):
            extra = {"chat_template_kwargs": {"enable_thinking": False}, "temperature": 0}
        return cls(os.environ["MODEL_NAME"], os.environ["OPENAI_BASE_URL"],
                   os.environ["OPENAI_API_KEY"], max_output=int(os.getenv("PLE_OUTPUT_TOKENS", "16384")),
                   extra=extra)

    async def close(self):
        await self.client.aclose()

    async def __call__(self, messages, tools, *, max_output=None):
        body = {
            "model": self.model, "messages": messages,
            "max_completion_tokens": min(self.max_output, max_output or self.max_output),
            **self.extra,
        }
        if tools:
            body.update(tools=tools, tool_choice="auto")
        for delay in (1, 3, 9, 25, None):
            try:
                response = await self.client.post(self.url, json=body)
                status = response.status_code
                if status == 400:
                    text = response.text[:2000].lower()
                    if any(marker in text for marker in ("context length", "context_length",
                            "prompt is too long", "maximum prompt", "context window",
                            "max_model_len", "input tokens", "context limit")):
                        raise ContextFull("input too long")
                if status < 400:
                    data = response.json()
                    choice = data["choices"][0]
                    message = choice["message"]
                    if isinstance(message, dict) and choice.get("finish_reason"):
                        return message, choice["finish_reason"], data.get("usage") or {}
                elif status not in {408, 409, 429} and status < 500:
                    raise EndpointError(f"model request refused, HTTP {status}")
            except (httpx.TransportError, KeyError, TypeError, ValueError, IndexError):
                pass
            if delay is not None:
                await asyncio.sleep(delay)
        raise EndpointError("model did not return a complete response after bounded retries")
