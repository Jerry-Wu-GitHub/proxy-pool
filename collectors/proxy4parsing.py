"""
proxy4parsing/proxy-list 代理列表采集器。
"""

from typing import ClassVar

from yarl import URL

from ..data_models import Scheme
from .socket_fetcher import SocketFetcher


class Proxy4Parsing(SocketFetcher):
    """
    从 proxy4parsing/proxy-list 的 GitHub 仓库采集代理。

    仓库只提供一份较大的纯文本 HTTP 列表（``http.txt``），每行一个
    ``ip:port``。数据源声明为 HTTP，因此只为每个 socket 生成
    `Scheme.HTTP` 的 `Proxy`。
    """

    id: ClassVar[str] = "PROXY4PARSING"

    DEFAULT_BASE_URL = URL("https://raw.githubusercontent.com/")

    # 10 分钟
    DEFAULT_REFRESH_INTERVAL = 60 * 10

    DEFAULT_SUB_PATH: ClassVar[str] = "proxy4parsing/proxy-list/main/http.txt"

    DEFAULT_SCHEMES: ClassVar[tuple[Scheme, ...]] = (Scheme.HTTP,)
