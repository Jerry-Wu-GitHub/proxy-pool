"""
monosans/proxy-list 代理列表采集器。
"""

from typing import ClassVar

from yarl import URL

from ..data_models import Scheme
from .socket_fetcher import SocketFetcher


class Monosans(SocketFetcher):
    """
    从 monosans/proxy-list 的 GitHub 仓库采集代理。

    仓库按协议提供纯文本列表（``proxies/http.txt``、``proxies/socks4.txt``、
    ``proxies/socks5.txt``），每行一个 ``ip:port``，且列表已按可用性筛选。
    数据源声明了协议，因此只为每个 socket 生成对应协议的 `Proxy`。
    """

    id: ClassVar[str] = "MONOSANS"

    DEFAULT_BASE_URL = URL("https://raw.githubusercontent.com/")

    # 10 分钟
    DEFAULT_REFRESH_INTERVAL = 60 * 10

    DEFAULT_SUB_PATHS: ClassVar[dict[str, tuple[Scheme, ...]]] = {
        "monosans/proxy-list/main/proxies/http.txt": (Scheme.HTTP,),
        "monosans/proxy-list/main/proxies/socks4.txt": (Scheme.SOCKS4,),
        "monosans/proxy-list/main/proxies/socks5.txt": (Scheme.SOCKS5,),
    }
