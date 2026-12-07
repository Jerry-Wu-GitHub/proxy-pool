"""
databay-labs/free-proxy-list 代理列表采集器。
"""

from typing import ClassVar

from yarl import URL

from ..data_models import Scheme
from .socket_fetcher import SocketFetcher


class DatabayLabs(SocketFetcher):
    """
    从 databay-labs/free-proxy-list 的 GitHub 仓库采集代理。

    仓库按协议提供纯文本列表（``http.txt``、``https.txt``、``socks4.txt``、
    ``socks5.txt``），每行一个 ``ip:port``，条目在发布前经过 HTTPS 请求验证。
    这里只采集 ``http.txt`` 与 ``socks5.txt``：``https.txt`` 是 TLS-to-proxy
    （对应 `Scheme.HTTPS`）且命中率低，``socks4.txt`` 则不受 httpcore 支持。
    """

    id: ClassVar[str] = "DATABAY_LABS"

    DEFAULT_BASE_URL = URL("https://raw.githubusercontent.com/")

    # 5 分钟
    DEFAULT_REFRESH_INTERVAL = 60 * 5

    DEFAULT_SUB_PATHS: ClassVar[dict[str, tuple[Scheme, ...]]] = {
        "databay-labs/free-proxy-list/master/http.txt": (Scheme.HTTP,),
        "databay-labs/free-proxy-list/master/socks5.txt": (Scheme.SOCKS5,),
    }
