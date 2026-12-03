import json
import re
from typing import Any

import httpx

from app.core.config import get_settings
from app.modules.ai.providers.base import AIProvider, ProviderResult
from app.modules.ai.providers.fallback import DeterministicFallbackProvider


def _extract_json_block(raw_text: str) -> dict[str, Any]:
    cleaned = raw_text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence:
        cleaned = fence.group(1)
    return json.loads(cleaned)


class GeminiProvider(AIProvider):
    provider_name = "gemini"

    def __init__(self) -> None:
        settings = get_settings()
        self.api_key = settings.gemini_api_key
        self.model_name = settings.gemini_model
        self._fallback = DeterministicFallbackProvider()

    async def generate_structured_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        schema_hint: str,
    ) -> ProviderResult:
        if not self.api_key:
            return await self._fallback.generate_structured_json(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                schema_hint=schema_hint,
            )

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model_name}:generateContent?key={self.api_key}"
        )
        body = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": f"{user_prompt}\n\nTrả về JSON hợp lệ theo schema:\n{schema_hint}"}],
                }
            ],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": 0.3,
            },
        }
        try:
            async with httpx.AsyncClient(timeout=25.0) as client:
                resp = await client.post(url, json=body)
                resp.raise_for_status()
                payload = resp.json()
            text = payload["candidates"][0]["content"]["parts"][0]["text"]
            usage = payload.get("usageMetadata", {})
            return ProviderResult(
                provider=self.provider_name,
                model_name=self.model_name,
                data=_extract_json_block(text),
                input_tokens=int(usage.get("promptTokenCount", 0)),
                output_tokens=int(usage.get("candidatesTokenCount", 0)),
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
        if not self.api_key:
            return await self._fallback.extract_vision_json(
                instruction=instruction,
                image_base64=image_base64,
            )

        mime_type = "image/webp"
        b64_data = image_base64
        if "," in image_base64:
            header, b64_data = image_base64.split(",", 1)
            if "png" in header:
                mime_type = "image/png"
            elif "jpeg" in header or "jpg" in header:
                mime_type = "image/jpeg"

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model_name}:generateContent?key={self.api_key}"
        )
        body = {
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {"text": instruction},
                        {"inline_data": {"mime_type": mime_type, "data": b64_data}},
                    ],
                }
            ],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1},
        }
        try:
            async with httpx.AsyncClient(timeout=25.0) as client:
                resp = await client.post(url, json=body)
                resp.raise_for_status()
                payload = resp.json()
            text = payload["candidates"][0]["content"]["parts"][0]["text"]
            usage = payload.get("usageMetadata", {})
            return ProviderResult(
                provider=self.provider_name,
                model_name=self.model_name,
                data=_extract_json_block(text),
                input_tokens=int(usage.get("promptTokenCount", 0)),
                output_tokens=int(usage.get("candidatesTokenCount", 0)),
            )
        except Exception:
            return await self._fallback.extract_vision_json(
                instruction=instruction,
                image_base64=image_base64,
            )
