"""
AWS SageMaker Base Client — Shared request logic for all medical AI models
deployed on Amazon SageMaker real-time endpoints.

Uses boto3 SageMaker Runtime to invoke endpoints. Authentication is handled
automatically via IAM roles (ECS task role) — no explicit credentials needed.
"""

import json
import logging
from typing import Optional

import boto3

from config import get_settings

logger = logging.getLogger(__name__)

# Module-level client cache
_sagemaker_client = None


def _get_sagemaker_client():
    """Get or create a cached SageMaker Runtime client."""
    global _sagemaker_client
    if _sagemaker_client is None:
        settings = get_settings()
        _sagemaker_client = boto3.client(
            "sagemaker-runtime",
            region_name=settings.AWS_REGION,
        )
    return _sagemaker_client


class SageMakerClient:
    """
    Base client for SageMaker real-time endpoints.
    Invokes deployed HuggingFace models via SageMaker Runtime API.
    """

    def __init__(self, endpoint_name: str):
        self.endpoint_name = endpoint_name
        self.client = _get_sagemaker_client()
        logger.info(f"SageMaker client initialized: endpoint={endpoint_name}")

    def invoke(self, payload: dict, content_type: str = "application/json") -> dict:
        """
        Invoke a SageMaker endpoint synchronously.

        Args:
            payload: Request payload (will be JSON-serialized)
            content_type: MIME type of the request body

        Returns:
            Parsed JSON response from the endpoint
        """
        response = self.client.invoke_endpoint(
            EndpointName=self.endpoint_name,
            ContentType=content_type,
            Body=json.dumps(payload),
        )
        result = json.loads(response["Body"].read().decode("utf-8"))
        return result

    async def invoke_async(self, payload: dict, content_type: str = "application/json") -> dict:
        """
        Invoke a SageMaker endpoint (async wrapper for sync boto3 call).
        Uses asyncio.to_thread to avoid blocking the event loop.
        """
        import asyncio
        return await asyncio.to_thread(self.invoke, payload, content_type)

    async def chat_completion(
        self,
        messages: list[dict],
        max_tokens: int = 1024,
        temperature: float = 0.3,
    ) -> str:
        """
        Chat completion via TGI-based SageMaker endpoint (MedGemma).

        Args:
            messages: Chat messages in OpenAI format
            max_tokens: Maximum tokens to generate
            temperature: Sampling temperature

        Returns:
            Generated text content
        """
        payload = {
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
        }

        result = await self.invoke_async(payload)

        # TGI returns OpenAI-compatible format
        if isinstance(result, dict) and "choices" in result:
            return result["choices"][0]["message"]["content"]
        elif isinstance(result, list) and len(result) > 0:
            item = result[0]
            if isinstance(item, dict) and "generated_text" in item:
                return item["generated_text"]
        # Fallback
        return str(result)

    async def predict(self, instances: list[dict], parameters: Optional[dict] = None) -> dict:
        """
        Predict endpoint for embedding/classification models.

        Args:
            instances: Input instances
            parameters: Optional parameters

        Returns:
            Prediction response dict
        """
        payload = {"instances": instances}
        if parameters:
            payload["parameters"] = parameters
        return await self.invoke_async(payload)

    async def feature_extraction(self, payload: dict) -> list:
        """
        Extract feature embeddings from a model.

        Args:
            payload: Input payload with image/audio data

        Returns:
            List of embeddings
        """
        result = await self.invoke_async(payload)
        if isinstance(result, list):
            return result
        if isinstance(result, dict) and "embeddings" in result:
            return result["embeddings"]
        return [result]
