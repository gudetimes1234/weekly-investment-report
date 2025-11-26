"""Ollama LLM client wrapper."""

import json
import re
import asyncio
from functools import partial
from typing import Optional

import ollama

from config import get_settings

settings = get_settings()


class OllamaClient:
    """Client for interacting with Ollama LLM."""

    def __init__(self, model: str = None, host: str = None):
        self.model = model or settings.ollama_model
        self.host = host or settings.ollama_host
        self.client = ollama.Client(host=self.host)

    async def generate(
        self,
        prompt: str,
        system: Optional[str] = None,
        format: Optional[str] = None,
    ) -> str:
        """Generate completion from Ollama."""
        loop = asyncio.get_event_loop()

        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        # Run sync ollama call in thread pool
        response = await loop.run_in_executor(
            None,
            partial(
                self.client.chat,
                model=self.model,
                messages=messages,
                format=format,
            ),
        )

        return response["message"]["content"]

    async def generate_json(
        self, prompt: str, system: Optional[str] = None
    ) -> dict:
        """Generate JSON response."""
        response = await self.generate(prompt, system, format="json")

        try:
            return json.loads(response)
        except json.JSONDecodeError:
            # Try to extract JSON from response
            json_match = re.search(r"\{.*\}", response, re.DOTALL)
            if json_match:
                try:
                    return json.loads(json_match.group())
                except json.JSONDecodeError:
                    pass
            raise ValueError(f"Could not parse JSON from response: {response}")

    async def generate_streaming(
        self,
        prompt: str,
        system: Optional[str] = None,
    ):
        """Generate completion with streaming."""
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        stream = self.client.chat(
            model=self.model,
            messages=messages,
            stream=True,
        )

        for chunk in stream:
            yield chunk["message"]["content"]

    def check_model_available(self) -> bool:
        """Check if the configured model is available."""
        try:
            models = self.client.list()
            model_names = [m["name"] for m in models.get("models", [])]
            return any(self.model in name for name in model_names)
        except Exception:
            return False


# Singleton instance
llm_client = OllamaClient()
