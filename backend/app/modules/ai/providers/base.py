from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass
class ProviderResult:
    data: dict[str, Any]
    provider: str
    model_name: str
    input_tokens: int = 0
    output_tokens: int = 0


class AIProvider(ABC):
    provider_name: str = "base"
    model_name: str = "base"

    @abstractmethod
    async def generate_structured_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        schema_hint: str,
    ) -> ProviderResult:
        raise NotImplementedError

    @abstractmethod
    async def extract_vision_json(
        self,
        *,
        instruction: str,
        image_base64: str,
    ) -> ProviderResult:
        raise NotImplementedError
