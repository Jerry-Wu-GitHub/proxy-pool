"""
Zaeem20/FREE_PROXIES_LIST 代理列表采集器。
"""

from typing import ClassVar

from yarl import URL

from ..data_models import Scheme
from .socket_fetcher import SocketFetcher


class Zaeem20(SocketFetcher):
    """
    从 Zaeem20/FREE_PROXIES_LIST 的 GitHub 仓库采集代理。

    仓库按协议提供纯文本列表（``http.txt``、``https.txt``、``socks4.txt``、
    ``socks5.txt``），每行一个 ``ip:port``。这里只采集 ``http.txt``：
    ``https.txt`` 与 socks 列表的命中率较低，且 SOCKS4 不受 httpcore 支持。
    数据源声明了协议，因此只为每个 socket 生成 `Scheme.HTTP` 的 `Proxy`。
    """

    id: ClassVar[str] = "ZAEEM20"

    DEFAULT_BASE_URL = URL("https://raw.githubusercontent.com/")

    # 15 分钟
    DEFAULT_REFRESH_INTERVAL = 60 * 15

    DEFAULT_SUB_PATH: ClassVar[str] = "Zaeem20/FREE_PROXIES_LIST/master/http.txt"

    DEFAULT_SCHEMES: ClassVar[tuple[Scheme, ...]] = (Scheme.HTTP,)
