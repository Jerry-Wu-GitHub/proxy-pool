"""
公共对象。
"""

from functools import lru_cache

from httpx import AsyncClient

from .config import Config


@lru_cache(maxsize=1)
def get_config() -> Config:
    """
    获取全局唯一的 Config 单例对象。
    """
    return Config()


@lru_cache(maxsize=1)
def get_http_client() -> AsyncClient:
    """
    获取全局唯一的 AsyncClient 单例对象。
    """
    return AsyncClient()
