"""
elliottophellia/proxylist 代理列表采集器。
"""

from typing import ClassVar

from yarl import URL

from ..data_models import Scheme
from .socket_fetcher import SocketFetcher


class Elliottophellia(SocketFetcher):
    """
    从 elliottophellia/proxylist 的 GitHub 仓库采集代理。

    仓库提供经过检测的纯文本列表（``results/http/global/http_checked.txt``、
    ``results/socks5/global/socks5_checked.txt``），每行一个 ``ip:port``。
    数据源声明了协议，因此只为每个 socket 生成对应协议的 `Proxy`。
    """

    id: ClassVar[str] = "ELLIOTTOPHELLIA"

    DEFAULT_BASE_URL = URL("https://raw.githubusercontent.com/")

    # 10 分钟
    DEFAULT_REFRESH_INTERVAL = 60 * 10

    DEFAULT_SUB_PATHS: ClassVar[dict[str, tuple[Scheme, ...]]] = {
        "elliottophellia/proxylist/master/results/http/global/http_checked.txt": (
            Scheme.HTTP,
        ),
        "elliottophellia/proxylist/master/results/socks5/global/socks5_checked.txt": (
            Scheme.SOCKS5,
        ),
    }
