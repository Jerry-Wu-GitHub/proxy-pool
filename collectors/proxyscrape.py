"""
ProxyScrape/free-proxy-list 代理列表采集器。
"""

from typing import ClassVar

from yarl import URL

from ..data_models import Scheme
from .socket_fetcher import SocketFetcher


class ProxyScrape(SocketFetcher):
    """
    从 ProxyScrape/free-proxy-list 的 GitHub 仓库采集代理。

    仓库按协议提供纯文本列表（``protocols/http/data.txt``、
    ``protocols/socks5/data.txt``），每行一个 ``ip:port``。数据源声明了
    协议，因此只为每个 socket 生成对应协议的 `Proxy`。
    """

    id: ClassVar[str] = "PROXY_SCRAPE"

    DEFAULT_BASE_URL = URL("https://raw.githubusercontent.com/")

    # 10 分钟
    DEFAULT_REFRESH_INTERVAL = 60 * 10

    DEFAULT_SUB_PATHS: ClassVar[dict[str, tuple[Scheme, ...]]] = {
        "ProxyScrape/free-proxy-list/main/proxies/protocols/http/data.txt": (Scheme.HTTP,),
        "ProxyScrape/free-proxy-list/main/proxies/protocols/socks5/data.txt": (Scheme.SOCKS5,),
    }
