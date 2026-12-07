"""
ALIILAPRO/Proxy 代理列表采集器。
"""

from typing import ClassVar

from yarl import URL

from ..data_models import Scheme
from .socket_fetcher import SocketFetcher


class Aliilapro(SocketFetcher):
    """
    从 ALIILAPRO/Proxy 的 GitHub 仓库采集代理。

    仓库按协议提供纯文本列表（``http.txt``、``socks4.txt``、``socks5.txt``），
    每行一个 ``ip:port``。数据源声明了协议，因此只为每个 socket 生成
    对应协议的 `Proxy`。
    """

    id: ClassVar[str] = "ALIILAPRO"

    DEFAULT_BASE_URL = URL("https://raw.githubusercontent.com/")

    # 10 分钟
    DEFAULT_REFRESH_INTERVAL = 60 * 10

    DEFAULT_SUB_PATHS: ClassVar[dict[str, tuple[Scheme, ...]]] = {
        "ALIILAPRO/Proxy/main/http.txt": (Scheme.HTTP,),
        "ALIILAPRO/Proxy/main/socks4.txt": (Scheme.SOCKS4,),
        "ALIILAPRO/Proxy/main/socks5.txt": (Scheme.SOCKS5,),
    }
