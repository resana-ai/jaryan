"""
Async OpenSearch Client with Connection Pooling & Fallback

Provides an asynchronous HTTP client to communicate with OpenSearch clusters
using aiohttp connection pooling and graceful error handling.
"""

import logging
from typing import Any

import aiohttp
from aiohttp import ClientTimeout, TCPConnector

from app.core.config import settings

logger = logging.getLogger(__name__)


class AsyncOpenSearchClient:
    """Async client for OpenSearch with connection pooling and resilience"""

    def __init__(self, hosts: list[str] | None = None, timeout_seconds: float = 5.0):
        self.hosts = hosts or [settings.OPENSEARCH_URL]
        self.base_url = self.hosts[0].rstrip("/")
        self.timeout = ClientTimeout(total=timeout_seconds)
        self._session: aiohttp.ClientSession | None = None
        self._connector: TCPConnector | None = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._connector = TCPConnector(limit=50, keepalive_timeout=30)
            self._session = aiohttp.ClientSession(
                connector=self._connector, timeout=self.timeout, headers={"Content-Type": "application/json"}
            )
        return self._session

    async def ping(self) -> bool:
        """Check if OpenSearch is accessible"""
        try:
            session = await self._get_session()
            async with session.get(f"{self.base_url}/") as response:
                return response.status == 200
        except Exception:
            return False

    async def indices_exists(self, index: str) -> bool:
        """Check if index exists"""
        try:
            session = await self._get_session()
            async with session.head(f"{self.base_url}/{index}") as response:
                return response.status == 200
        except Exception as e:
            logger.warning(f"Error checking index existence {index}: {e}")
            return False

    async def indices_create(self, index: str, body: dict[str, Any]) -> dict[str, Any]:
        """Create index with configuration and mappings"""
        session = await self._get_session()
        async with session.put(f"{self.base_url}/{index}", json=body) as response:
            answer = await response.json()
            if response.status >= 400:
                raise RuntimeError(f"OpenSearch did not create {index}: {answer}")
            return answer

    async def indices_delete(self, index: str) -> dict[str, Any]:
        """Delete an index"""
        session = await self._get_session()
        async with session.delete(f"{self.base_url}/{index}") as response:
            return await response.json()

    async def index_document(self, index: str, doc_id: str, document: dict[str, Any]) -> dict[str, Any]:
        """Index or update a document"""
        session = await self._get_session()
        async with session.put(f"{self.base_url}/{index}/_doc/{doc_id}", json=document) as response:
            answer = await response.json()
            if response.status >= 400:
                raise RuntimeError(f"OpenSearch did not index {doc_id}: {answer}")
            return answer

    async def search(self, index: str, body: dict[str, Any]) -> dict[str, Any]:
        """Execute search query"""
        session = await self._get_session()
        async with session.post(f"{self.base_url}/{index}/_search", json=body) as response:
            if response.status == 200:
                return await response.json()
            error_text = await response.text()
            raise RuntimeError(f"OpenSearch search error {response.status}: {error_text}")

    async def close(self):
        """Close client session and connector"""
        if self._session and not self._session.closed:
            await self._session.close()


_global_client: AsyncOpenSearchClient | None = None


def get_opensearch_client() -> AsyncOpenSearchClient:
    """Dependency / accessor for singleton OpenSearch client"""
    global _global_client
    if _global_client is None:
        _global_client = AsyncOpenSearchClient()
    return _global_client
