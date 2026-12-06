"""
代理数据模型：代理协议、匿名级别、检测状态以及代理本身。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
import time
from typing import Optional, Union

from yarl import URL

from .ip_info import IpInfo


class Scheme(StrEnum):
    """
    代理协议类型。
    """
    HTTP = "http"
    HTTPS = "https"
    SOCKS4 = "socks4"
    SOCKS5 = "socks5"


class Anonymity(StrEnum):
    """
    代理匿名级别，从高到低为 elite > anonymous > transparent。
    """

    # 隐藏真实IP，并移除所有可能暴露代理存在的HTTP头（如 Via, X-Forwarded-For, Proxy-Connection 等）。
    ELITE = "elite"

    # 会隐藏真实IP地址。
    # 然而，通常仍会保留 Via 或 Proxy-Connection 等头字段，从而暴露“你正在使用代理”这一事实。
    ANONYMOUS = "anonymous"

    # 会通过 X-Forwarded-For (XFF) 头字段直接泄露真实IP地址，
    # 还会通过 Via 等字段明确告诉网站“这个请求经过了代理”。
    TRANSPARENT = "transparent"


@dataclass(frozen=True, slots=True)
class ProxyStatus:
    """
    代理检测状态：连通性、可用性、响应时间与匿名级别。
    """

    reachable: bool = field(
        default=False,
        metadata={
            "description": "连通性：TCP 层是否可达。"
        }
    )

    usable: bool = field(
        default=False,
        metadata={
            "description": "可用性。不连通必定不可用。"
        }
    )

    response_time_ms: Optional[float] = field(
        default=None,
        metadata={
            "description": "响应时间（毫秒）。`None` 表示未测量。"
        }
    )

    anonymity_level: Optional[Anonymity] = field(
        default=None,
        metadata={
            "description": "匿名级别。`None` 表示未检测。"
        }
    )

    checked_at: float = field(
        default_factory=time.time,
        metadata={
            "description": "检测时间戳（秒）"
        }
    )


@dataclass(frozen=True, slots=True)
class Proxy:
    """
    单个代理：由 host、port、scheme 唯一标识，附带可选的检测状态与 IP 情报。

    相等性比较仅关注核心身份字段（host、port、scheme），
    status 与 metadata 不参与比较。
    """

    # 核心身份字段
    host: str = field(
        metadata={
            "description": "主机名或 IP 地址。"
        }
    )

    port: int = field(
        metadata={
            "description": "端口号。"
        }
    )

    scheme: Scheme = field(
        default=Scheme.HTTP,
        metadata={
            "description": "代理协议类型。"
        }
    )

    # 状态
    # `None` 表示还没测过
    status: Optional[ProxyStatus] = field(
        default=None,
        metadata={
            "description": "最近一次检测状态。`None` 表示尚未检测。"
        },
        compare=False
    )

    # 附加信息
    metadata: Optional[IpInfo] = field(
        default=None,
        metadata={
            "description": "代理出口 IP 的情报信息。`None` 表示尚未获取。"
        },
        compare=False
    )


    def __str__(self) -> str:
        return str(self.url)


    @property
    def url(self) -> URL:
        """
        以 URL 形式（``scheme://host:port``）表示该代理。
        """
        return URL.build(
            scheme=self.scheme,
            host=self.host,
            port=self.port,
        )


    @classmethod
    def from_url(cls, url: Union[str, URL]) -> Proxy:
        """
        从 URL 字符串或 URL 对象构造 Proxy，提取 host、port、scheme。
        """
        url = URL(url)
        return cls(
            host=url.host,
            port=url.port,
            scheme=url.scheme
        )


    @classmethod
    def from_socket(cls, socket: str, scheme: Scheme = Scheme.HTTP) -> Proxy:
        """
        Parse a `Proxy` object from a socket string.
        """
        host, port = socket.split(":")
        return cls(
            scheme = scheme,
            host = host,
            port = int(port),
        )
