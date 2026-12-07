"""
hookzof/socks5_list 代理列表采集器。
"""

from typing import ClassVar

from yarl import URL

from ..data_models import Scheme
from .socket_fetcher import SocketFetcher


class Hookzof(SocketFetcher):
    """
    从 hookzof/socks5_list 的 GitHub 仓库采集 SOCKS5 代理。

    仓库只提供一份纯文本列表（``proxy.txt``），每行一个 ``ip:port``，
    数据源声明为 SOCKS5，因此只为每个 socket 生成 `Scheme.SOCKS5` 的 `Proxy`。
    """

    id: ClassVar[str] = "HOOKZOF"

    DEFAULT_BASE_URL = URL("https://raw.githubusercontent.com/")

    # 10 分钟
    DEFAULT_REFRESH_INTERVAL = 60 * 10

    DEFAULT_SUB_PATH: ClassVar[str] = "hookzof/socks5_list/master/proxy.txt"

    DEFAULT_SCHEMES: ClassVar[tuple[Scheme, ...]] = (Scheme.SOCKS5,)
