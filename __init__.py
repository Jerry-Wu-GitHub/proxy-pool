"""
代理池：并发采集、检测、补全代理，并对外提供查询接口。
"""

from .pipeline import (
    ProxyPipeline,
    get_pipeline,
    get_proxies,
    shutdown,
    start,
    stop,
)

__all__ = [
    "ProxyPipeline",
    "get_pipeline",
    "get_proxies",
    "shutdown",
    "start",
    "stop",
]
