"""
dpangestuw/Free-Proxy 代理列表采集器。
"""

from typing import ClassVar

from yarl import URL

from ..data_models import Scheme
from .socket_fetcher import SocketFetcher


class Dpangestuw(SocketFetcher):
    """
    从 dpangestuw/Free-Proxy 的 GitHub 仓库采集代理。

    仓库按协议提供纯文本列表（``http_proxies.txt``、
    ``socks5_proxies.txt``），每行一个 ``ip:port``。数据源声明了协议，
    因此只为每个 socket 生成对应协议的 `Proxy`。
    """

    id: ClassVar[str] = "DPANGESTUW"

    DEFAULT_BASE_URL = URL("https://raw.githubusercontent.com/")

    # 10 分钟
    DEFAULT_REFRESH_INTERVAL = 60 * 10

    DEFAULT_SUB_PATHS: ClassVar[dict[str, tuple[Scheme, ...]]] = {
        "dpangestuw/Free-Proxy/main/http_proxies.txt": (Scheme.HTTP,),
        "dpangestuw/Free-Proxy/main/socks5_proxies.txt": (Scheme.SOCKS5,),
    }
