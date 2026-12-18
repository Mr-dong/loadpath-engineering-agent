"""OpenAI-compatible asynchronous model gateway with bounded retries."""
import asyncio
import os
import random

import httpx


class ContextFull(Exception):
    pass


class Gateway:
    def __init__(self):
        self.name = os.environ.get("MODEL_NAME", "gemini-3.8-flash")
        base = os.environ.get("OPENAI_BASE_URL") or os.environ.get("MODEL_BASE_URL", "")
        self.url = base.rstrip("/") + "/chat/completions"
        key = os.environ.get("OPENAI_API_KEY") or os.environ.get("MODEL_API_KEY", "")
        self.client = httpx.AsyncClient(headers={"Authorization": "Bearer " + key},
                                        timeout=httpx.Timeout(1500, connect=30))

    async def close(self):
        await self.client.aclose()

    async def ask(self, messages, tools, remaining):
        body = {"model": self.name, "messages": messages, "tools": tools,
                "max_tokens": 12000, "stream": False}
        for attempt in range(6):
            if remaining() < 15:
                raise TimeoutError("Task deadline approaching")
            try:
                response = await asyncio.wait_for(
                    self.client.post(self.url, json=body),
                    timeout=min(1450, max(1, remaining() - 8)))
                if response.status_code == 400:
                    detail = response.text[:1500].lower()
                    if any(x in detail for x in ("context length", "context window", "too long", "maximum context")):
                        raise ContextFull()
                    if any(isinstance(m.get("content"), list) for m in body["messages"]):
                        body["messages"] = [
                            {**m, "content": "[Image omitted: endpoint rejected image input. Use text extraction.]"}
                            if isinstance(m.get("content"), list) else m
                            for m in body["messages"]]
                        continue
                if response.status_code not in (408, 429, 500, 502, 503, 504):
                    response.raise_for_status()
                    data = response.json()
                    choice = data["choices"][0]
                    return {**choice["message"], "_finish_reason": choice.get("finish_reason")}, data.get("usage", {})
            except (httpx.TransportError, TimeoutError):
                if attempt == 5:
                    raise
            if attempt == 5:
                response.raise_for_status()
            await asyncio.sleep(min(2 ** attempt + random.random(), max(0, remaining() - 10)))
        raise RuntimeError("Model retry limit reached")
