"""
Vertex AI Base Client — Shared authentication and request logic for all HAI-DEF
models deployed on Google Cloud Vertex AI Model Garden.

Supports two modes:
  - "vertex_ai": calls Vertex AI endpoints with GCP auth
  - "huggingface": falls back to HuggingFace Inference API (default for dev)
"""

import json
import logging
import time
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

# Cached token state
_cached_token: Optional[str] = None
_token_expiry: float = 0.0


def _get_gcp_access_token(credentials_path: Optional[str] = None) -> str:
    """
    Get a valid GCP access token. Uses google-auth library.
    Caches the token and refreshes when expired.
    """
    global _cached_token, _token_expiry

    # Return cached token if still valid (with 60s buffer)
    if _cached_token and time.time() < (_token_expiry - 60):
        return _cached_token

    try:
        import google.auth
        import google.auth.transport.requests

        if credentials_path:
            import google.auth.credentials
            from google.oauth2 import service_account
            credentials = service_account.Credentials.from_service_account_file(
                credentials_path,
                scopes=["https://www.googleapis.com/auth/cloud-platform"],
            )
        else:
            # Use Application Default Credentials
            credentials, _ = google.auth.default(
                scopes=["https://www.googleapis.com/auth/cloud-platform"]
            )

        auth_req = google.auth.transport.requests.Request()
        credentials.refresh(auth_req)

        _cached_token = credentials.token
        # google-auth tokens typically expire in 3600s
        _token_expiry = time.time() + 3500
        return _cached_token

    except Exception as e:
        logger.error(f"Failed to get GCP access token: {e}")
        raise


class VertexAIClient:
    """
    Base client for Vertex AI Model Garden endpoints.
    Provides authenticated HTTP calls to deployed model endpoints.
    """

    def __init__(
        self,
        project_id: str,
        location: str,
        endpoint_id: str,
        credentials_path: Optional[str] = None,
    ):
        self.project_id = project_id
        self.location = location
        self.endpoint_id = endpoint_id
        self.credentials_path = credentials_path
        self.base_url = (
            f"https://{location}-aiplatform.googleapis.com/v1/"
            f"projects/{project_id}/locations/{location}/"
            f"endpoints/{endpoint_id}"
        )
        self._http_client = httpx.AsyncClient(timeout=120.0)
        logger.info(
            f"Vertex AI client initialized: "
            f"project={project_id}, location={location}, endpoint={endpoint_id}"
        )

    def _get_headers(self) -> dict:
        """Get authenticated request headers."""
        token = _get_gcp_access_token(self.credentials_path)
        return {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }

    async def predict(self, instances: list[dict], parameters: Optional[dict] = None) -> dict:
        """
        Call the Vertex AI predict endpoint.
        Used for embedding models (HeAR, CXR Foundation, MedSigLIP).

        Args:
            instances: List of input instances
            parameters: Optional prediction parameters

        Returns:
            Prediction response dict with 'predictions' key
        """
        url = f"{self.base_url}:predict"
        payload = {"instances": instances}
        if parameters:
            payload["parameters"] = parameters

        try:
            response = await self._http_client.post(
                url, headers=self._get_headers(), json=payload
            )
            response.raise_for_status()
            result = response.json()
            logger.info(f"Vertex AI predict: {len(result.get('predictions', []))} predictions")
            return result
        except httpx.HTTPStatusError as e:
            logger.error(f"Vertex AI predict HTTP error: {e.response.status_code} - {e.response.text[:500]}")
            raise
        except Exception as e:
            logger.error(f"Vertex AI predict error: {e}")
            raise

    async def chat_completion(
        self,
        messages: list[dict],
        max_tokens: int = 1024,
        temperature: float = 0.3,
        top_p: float = 0.9,
    ) -> dict:
        """
        Call the OpenAI-compatible chat completions endpoint on Vertex AI.
        Used for MedGemma LLM inference via vLLM serving.

        Args:
            messages: Chat messages in OpenAI format
            max_tokens: Maximum tokens to generate
            temperature: Sampling temperature
            top_p: Nucleus sampling parameter

        Returns:
            Chat completion response dict
        """
        url = f"{self.base_url}:generateContent"
        # Try OpenAI-compatible endpoint first (vLLM-based deployments)
        openai_url = (
            f"https://{self.location}-aiplatform.googleapis.com/v1beta1/"
            f"projects/{self.project_id}/locations/{self.location}/"
            f"endpoints/{self.endpoint_id}/chat/completions"
        )

        payload = {
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "top_p": top_p,
        }

        try:
            response = await self._http_client.post(
                openai_url, headers=self._get_headers(), json=payload
            )
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError:
            # Fallback to standard Vertex AI generateContent
            logger.info("Falling back to Vertex AI generateContent endpoint")
            contents = []
            for msg in messages:
                contents.append({
                    "role": "model" if msg["role"] == "assistant" else msg["role"],
                    "parts": [{"text": msg["content"]}],
                })

            payload = {
                "contents": contents,
                "generationConfig": {
                    "maxOutputTokens": max_tokens,
                    "temperature": temperature,
                    "topP": top_p,
                },
            }
            response = await self._http_client.post(
                url, headers=self._get_headers(), json=payload
            )
            response.raise_for_status()
            return response.json()

    async def raw_predict(self, payload: dict) -> dict:
        """
        Send a raw prediction request. Useful for models with custom input formats.

        Args:
            payload: Complete request payload

        Returns:
            Raw response dict
        """
        url = f"{self.base_url}:predict"
        try:
            response = await self._http_client.post(
                url, headers=self._get_headers(), json=payload
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"Vertex AI raw predict error: {e}")
            raise

    async def close(self):
        """Close the HTTP client."""
        await self._http_client.aclose()
