"""
Argh94/Proxy-List 代理列表采集器。
"""

from typing import ClassVar

from yarl import URL

from ..data_models import Scheme
from .socket_fetcher import SocketFetcher


class Argh94(SocketFetcher):
    """
    从 Argh94/Proxy-List 的 GitHub 仓库采集 SOCKS5 代理。

    仓库按协议提供纯文本列表，其中 ``SOCKS5.txt`` 每行一个 ``ip:port``。
    ``HTTP.txt`` 经采样检测可用率极低，因此不纳入采集范围。
    """

    id: ClassVar[str] = "ARGH94"

    DEFAULT_BASE_URL = URL("https://raw.githubusercontent.com/")

    # 10 分钟
    DEFAULT_REFRESH_INTERVAL = 60 * 10

    DEFAULT_SUB_PATH: ClassVar[str] = "Argh94/Proxy-List/main/SOCKS5.txt"

    DEFAULT_SCHEMES: ClassVar[tuple[Scheme, ...]] = (Scheme.SOCKS5,)
