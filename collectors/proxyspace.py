"""
proxyspace.pro 代理列表采集器。
"""

from typing import ClassVar

from yarl import URL

from ..data_models import Scheme
from .socket_fetcher import SocketFetcher


class ProxySpace(SocketFetcher):
    """
    从 proxyspace.pro 采集代理。

    站点按协议提供纯文本列表（``http.txt``、``https.txt``、``socks5.txt``），
    每行一个 ``ip:port``。``https.txt`` 是支持 HTTPS 目标的 HTTP 代理，
    与仓库中其他采集器一致按 `Scheme.HTTP` 采集。
    """

    id: ClassVar[str] = "PROXY_SPACE"

    DEFAULT_BASE_URL = URL("https://proxyspace.pro/")

    # 10 分钟
    DEFAULT_REFRESH_INTERVAL = 60 * 10

    DEFAULT_SUB_PATHS: ClassVar[dict[str, tuple[Scheme, ...]]] = {
        "http.txt": (Scheme.HTTP,),
        "https.txt": (Scheme.HTTP,),
        "socks5.txt": (Scheme.SOCKS5,),
    }
