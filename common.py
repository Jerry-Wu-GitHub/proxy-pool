"""
公共对象。
"""

import ssl
from functools import lru_cache

import httpx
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


@lru_cache(maxsize=1)
def get_ssl_context() -> ssl.SSLContext:
    """
    获取全局唯一的 SSLContext 单例对象。

    创建 SSLContext 需要加载并解析 CA 证书，开销较大；复用同一个对象
    可以避免每次新建客户端时重复初始化。
    """
    return httpx.create_ssl_context()
