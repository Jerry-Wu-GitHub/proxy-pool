"""
themiralay/Proxy-List-World 代理列表采集器。
"""

from typing import ClassVar

from yarl import URL

from ..data_models import Scheme
from .socket_fetcher import SocketFetcher


class Themiralay(SocketFetcher):
    """
    从 themiralay/Proxy-List-World 的 GitHub 仓库采集代理。

    仓库提供一份纯文本列表（``data.txt``），每行一个 ``ip:port``。
    数据源主要为 HTTP 代理，因此只为每个 socket 生成 `Scheme.HTTP`。
    """

    id: ClassVar[str] = "THEMIRALAY"

    DEFAULT_BASE_URL = URL("https://raw.githubusercontent.com/")

    # 10 分钟
    DEFAULT_REFRESH_INTERVAL = 60 * 10

    DEFAULT_SUB_PATH: ClassVar[str] = "themiralay/Proxy-List-World/master/data.txt"

    DEFAULT_SCHEMES: ClassVar[tuple[Scheme, ...]] = (Scheme.HTTP,)
