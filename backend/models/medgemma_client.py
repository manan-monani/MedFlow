"""
MedGemma API Client
Connects to MedGemma (4B or 27B) via HuggingFace Inference API, Google Vertex AI,
or AWS SageMaker. Primary clinical reasoning model for SOAP generation, diagnosis, and guidelines.
"""

import json
import logging
from typing import Optional
from config import get_settings

logger = logging.getLogger(__name__)


class MedGemmaClient:
    """
    Client for Google's MedGemma model.
    Supports HuggingFace (free/dev) and Vertex AI Model Garden (production).
    """

    def __init__(self):
        settings = get_settings()
        self.model_id = settings.MEDGEMMA_MODEL_ID
        self.backend = settings.MODEL_BACKEND
        self.max_tokens = settings.MAX_NEW_TOKENS
        self.temperature = settings.TEMPERATURE
        self.top_p = settings.TOP_P
        self.sagemaker_client = None
        self.vertex_client = None
        self.hf_client = None

        if self.backend == "sagemaker":
            from models.sagemaker_client import SageMakerClient
            self.sagemaker_client = SageMakerClient(settings.SAGEMAKER_MEDGEMMA_ENDPOINT)
            logger.info(f"MedGemma client initialized: SageMaker (endpoint={settings.SAGEMAKER_MEDGEMMA_ENDPOINT})")
        elif self.backend == "vertex_ai":
            from models.vertex_ai_base import VertexAIClient
            self.vertex_client = VertexAIClient()
            self.vertex_endpoint_id = settings.VERTEX_MEDGEMMA_ENDPOINT_ID
            logger.info(f"MedGemma client initialized: Vertex AI (endpoint={self.vertex_endpoint_id})")
        else:
            from huggingface_hub import AsyncInferenceClient
            endpoint = settings.MEDGEMMA_ENDPOINT or None
            self.hf_client = AsyncInferenceClient(
                model=endpoint or self.model_id,
                token=settings.HF_TOKEN,
            )
            mode = "Dedicated Endpoint" if endpoint else "Serverless API"
            logger.info(f"MedGemma client initialized: {self.model_id} ({mode})")

    async def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        response_format: Optional[str] = None,
    ) -> str:
        """
        Generate a response from MedGemma.

        Args:
            prompt: The user message / clinical input
            system_prompt: System instructions for the model's role
            max_tokens: Override default max tokens
            temperature: Override default temperature
            response_format: If "json", request JSON output

        Returns:
            Generated text response
        """
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        try:
            if self.sagemaker_client:
                result = await self.sagemaker_client.chat_completion(
                    messages=messages,
                    max_tokens=max_tokens or self.max_tokens,
                    temperature=temperature or self.temperature,
                )
            elif self.vertex_client:
                result = await self.vertex_client.chat_completion(
                    endpoint_id=self.vertex_endpoint_id,
                    messages=messages,
                    max_tokens=max_tokens or self.max_tokens,
                    temperature=temperature or self.temperature,
                )
            else:
                response = await self.hf_client.chat_completion(
                    messages=messages,
                    max_tokens=max_tokens or self.max_tokens,
                    temperature=temperature or self.temperature,
                    top_p=self.top_p,
                )
                result = response.choices[0].message.content

            logger.info(f"MedGemma response received ({len(result)} chars)")
            return result

        except Exception as e:
            logger.error(f"MedGemma API error: {e}")
            raise

    async def generate_structured(
        self,
        prompt: str,
        system_prompt: str = "",
        max_tokens: Optional[int] = None,
    ) -> dict:
        """
        Generate a response and parse it as JSON.
        Includes retry logic for malformed JSON.
        """
        json_instruction = (
            "\n\nIMPORTANT: Respond ONLY with valid JSON. "
            "Do not include any text before or after the JSON object. "
            "Do not use markdown code blocks."
        )

        raw = await self.generate(
            prompt=prompt + json_instruction,
            system_prompt=system_prompt,
            max_tokens=max_tokens,
        )

        # Try to extract JSON from the response
        return self._parse_json(raw)

    def _parse_json(self, text: str) -> dict:
        """Extract and parse JSON from model output, handling common formatting issues."""
        # Strip markdown code blocks if present
        cleaned = text.strip()
        if cleaned.startswith("```json"):
            cleaned = cleaned[7:]
        elif cleaned.startswith("```"):
            cleaned = cleaned[3:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        cleaned = cleaned.strip()

        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            # Try to find JSON object in the text
            start = cleaned.find("{")
            end = cleaned.rfind("}") + 1
            if start != -1 and end > start:
                try:
                    return json.loads(cleaned[start:end])
                except json.JSONDecodeError:
                    pass

            # Try to find JSON array
            start = cleaned.find("[")
            end = cleaned.rfind("]") + 1
            if start != -1 and end > start:
                try:
                    return json.loads(cleaned[start:end])
                except json.JSONDecodeError:
                    pass

            logger.warning(f"Failed to parse JSON from MedGemma response: {text[:200]}")
            return {"raw_text": text, "parse_error": True}

    async def health_check(self) -> bool:
        """Check if the MedGemma endpoint is responsive."""
        try:
            response = await self.generate(
                prompt="Say 'OK' if you are operational.",
                system_prompt="You are a health check bot. Respond with only 'OK'.",
                max_tokens=10,
            )
            return "OK" in response.upper()
        except Exception as e:
            logger.error(f"MedGemma health check failed: {e}")
            return False


# Singleton instance
_client: Optional[MedGemmaClient] = None


def get_medgemma_client() -> MedGemmaClient:
    """Get or create the MedGemma client singleton."""
    global _client
    if _client is None:
        _client = MedGemmaClient()
    return _client
