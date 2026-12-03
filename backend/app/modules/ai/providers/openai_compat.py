import json
import re
from typing import Any

import httpx

from app.core.config import get_settings
from app.modules.ai.providers.base import AIProvider, ProviderResult
from app.modules.ai.providers.fallback import DeterministicFallbackProvider


class OpenAICompatibleLocalProvider(AIProvider):
    """Self-hosted vLLM / Ollama adapter (switchable via AI_PROVIDER=openai_compatible)."""

    provider_name = "openai_compatible"

    def __init__(self) -> None:
        settings = get_settings()
        self.base_url = settings.local_llm_base_url.rstrip("/")
        self.api_key = settings.local_llm_api_key
        self.model_name = settings.local_llm_model
        self._fallback = DeterministicFallbackProvider()

    async def generate_structured_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        schema_hint: str,
    ) -> ProviderResult:
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json={
                        "model": self.model_name,
                        "response_format": {"type": "json_object"},
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": f"{user_prompt}\n\nJSON schema:\n{schema_hint}"},
                        ],
                        "temperature": 0.2,
                    },
                )
                resp.raise_for_status()
                payload = resp.json()
            content = payload["choices"][0]["message"]["content"]
            match = re.search(r"\{.*\}", content, re.DOTALL)
            parsed: dict[str, Any] = json.loads(match.group(0) if match else content)
            usage = payload.get("usage", {})
            return ProviderResult(
                provider=self.provider_name,
                model_name=self.model_name,
                data=parsed,
                input_tokens=int(usage.get("prompt_tokens", 0)),
                output_tokens=int(usage.get("completion_tokens", 0)),
            )
        except Exception:
            return await self._fallback.generate_structured_json(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                schema_hint=schema_hint,
            )

    async def extract_vision_json(
        self,
        *,
        instruction: str,
        image_base64: str,
    ) -> ProviderResult:
        img_url = image_base64 if image_base64.startswith("data:") else f"data:image/webp;base64,{image_base64}"
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json={
                        "model": self.model_name,
                        "response_format": {"type": "json_object"},
                        "messages": [
                            {
                                "role": "user",
                                "content": [
                                    {"type": "text", "text": instruction},
                                    {"type": "image_url", "image_url": {"url": img_url}},
                                ],
                            }
                        ],
                    },
                )
                resp.raise_for_status()
                payload = resp.json()
            content = payload["choices"][0]["message"]["content"]
            return ProviderResult(
                provider=self.provider_name,
                model_name=self.model_name,
                data=json.loads(content),
            )
        except Exception:
            return await self._fallback.extract_vision_json(
                instruction=instruction,
                image_base64=image_base64,
            )
