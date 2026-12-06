"""
代理池管道：并发采集、检测、补全，并提供代理查询入口。
"""

from .checker import CheckerPool, CheckError
from .collector import collect
from .enricher import EnricherPool
from .pipeline import (
    ProxyPipeline,
    get_pipeline,
    get_proxies,
    shutdown,
    start,
    stop,
)

__all__ = [
    "CheckError",
    "CheckerPool",
    "EnricherPool",
    "ProxyPipeline",
    "collect",
    "get_pipeline",
    "get_proxies",
    "shutdown",
    "start",
    "stop",
]
