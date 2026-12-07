"""
Base abstractions for providers.
"""

from abc import ABC
from typing import ClassVar, Self

import httpx
from httpx import AsyncClient
from yarl import URL

from ..common import get_config, get_ssl_context


class BaseProvider(ABC):
    """
    Abstract base class for all providers.
    """

    # Provider 的唯一标识，用于查找配置，如 "HTTP_BIN"
    id: ClassVar[str]

    # 默认的 Base URL
    DEFAULT_BASE_URL: ClassVar[URL]

    def __init__(
        self,
        base_url: str | URL | None = None,
        *,
        http_client: AsyncClient | None = None,
        **kwargs
    ):
        """
        Args:
            base_url: The base URL of the provider. 缺省时优先使用配置项
                ``{ID}_BASE_URL``，没有配置时回退到 `DEFAULT_BASE_URL`。
            http_client: An HTTP‑client object with the same methods
                as `httpx.AsyncClient.request`, used for sending network requests.
            kwargs: The initialization parameters passed to `http_client`.
        """
        if not base_url:
            provider_id = getattr(self, "id", None)
            if provider_id:
                base_url = get_config().get_provider_base_url(provider_id)
        if not base_url:
            base_url = self.DEFAULT_BASE_URL
        self.base_url: URL = URL(base_url)

        # HTTP Client
        self._http_client_is_local: bool = http_client is None
        if self._http_client_is_local:
            # 复用全局 SSLContext，避免每个客户端重复加载 CA 证书
            kwargs.setdefault("verify", get_ssl_context())
            http_client = AsyncClient(**kwargs)
        self._http_client = http_client


    async def __aenter__(self) -> Self:
        if self._http_client_is_local:
            await self._http_client.__aenter__()
        return self


    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        if self._http_client_is_local:
            await self._http_client.__aexit__(exc_type, exc_val, exc_tb)


    async def aclose(self) -> None:
        """Close the client within the instance."""
        if self._http_client_is_local:
            await self._http_client.aclose()


    def get_url(self, subpath: str | None = None) -> URL:
        """
        拼接完整的 URL。

        `subpath` 可以携带查询字符串（如 ``"list?api=1&num=10"``）。
        查询部分需单独解析：直接用 `URL.__truediv__` 拼接会把 ``?``
        编码成 ``%3F``，导致查询参数失效。
        """
        if subpath is None:
            return self.base_url
        subpath_url = URL(subpath)
        url = self.base_url / subpath_url.path
        if subpath_url.query_string:
            url = url.with_query(subpath_url.query_string)
        return url


    async def request(self, subpath: str | None = None, **kwargs) -> httpx.Response:
        """
        用该客户端发送请求。
        """
        if "url" not in kwargs or subpath is not None:
            # httpx 只接受字符串或自身的 URL，因此这里显式转换 yarl.URL
            kwargs["url"] = str(self.get_url(subpath))
        response = await self._http_client.request(**kwargs)
        return response
