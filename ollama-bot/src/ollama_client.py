"""Ollama API client with cancellation support."""

import asyncio
import logging
from typing import AsyncIterator

import aiohttp

from .config import settings

logger = logging.getLogger(__name__)


class OllamaClient:
    """Async client for Ollama API."""

    def __init__(self) -> None:
        self.base_url = settings.ollama_host
        self._session: aiohttp.ClientSession | None = None

    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session."""
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    async def close(self) -> None:
        """Close the HTTP session."""
        if self._session and not self._session.closed:
            await self._session.close()

    async def check_health(self) -> bool:
        """Check if Ollama is available."""
        try:
            session = await self._get_session()
            async with session.get(f"{self.base_url}/api/tags", timeout=aiohttp.ClientTimeout(total=5)) as resp:
                return resp.status == 200
        except Exception as e:
            logger.error(f"Ollama health check failed: {e}")
            return False

    async def generate(
        self,
        messages: list[dict[str, str]],
        cancel_event: asyncio.Event | None = None,
    ) -> str:
        """Generate a response from the model.

        Args:
            messages: List of message dicts with 'role' and 'content'
            cancel_event: Event to signal cancellation

        Returns:
            Generated response text

        Raises:
            asyncio.CancelledError: If generation was cancelled
            aiohttp.ClientError: If request failed
        """
        session = await self._get_session()

        payload = {
            "model": settings.model_name,
            "messages": messages,
            "stream": False,
            "options": {
                "num_ctx": settings.context_size,
                "temperature": settings.temperature,
                "num_predict": settings.max_tokens,  # Limit response length
            },
        }

        timeout = aiohttp.ClientTimeout(total=300)  # 5 min max

        try:
            async with session.post(
                f"{self.base_url}/api/chat",
                json=payload,
                timeout=timeout,
            ) as resp:
                # Check for cancellation during response
                if cancel_event and cancel_event.is_set():
                    raise asyncio.CancelledError("Generation cancelled by user")

                if resp.status != 200:
                    error_text = await resp.text()
                    raise aiohttp.ClientError(f"Ollama error {resp.status}: {error_text}")

                data = await resp.json()
                return data.get("message", {}).get("content", "")

        except asyncio.CancelledError:
            raise
        except aiohttp.ClientError:
            raise
        except Exception as e:
            logger.error(f"Generation error: {e}")
            raise


# Global client instance
ollama_client = OllamaClient()
