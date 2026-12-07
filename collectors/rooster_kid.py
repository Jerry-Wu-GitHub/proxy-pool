"""
roosterkid/openproxylist 代理列表采集器。
"""

from typing import ClassVar

from yarl import URL

from ..data_models import Scheme
from .socket_fetcher import SocketFetcher


class RoosterKid(SocketFetcher):
    """
    从 roosterkid/openproxylist 的 GitHub 仓库采集代理。

    仓库按协议提供纯文本列表（``HTTPS.txt``、``SOCKS4.txt``、``SOCKS5.txt``），
    文件头部带有说明文字，正则只会提取其中的 ``ip:port``。``HTTPS.txt``
    是能够转发 HTTPS 请求的 HTTP 代理列表，因此按 `Scheme.HTTP` 采集。
    """

    id: ClassVar[str] = "ROOSTER_KID"

    DEFAULT_BASE_URL = URL("https://raw.githubusercontent.com/")

    # 10 分钟
    DEFAULT_REFRESH_INTERVAL = 60 * 10

    DEFAULT_SUB_PATHS: ClassVar[dict[str, tuple[Scheme, ...]]] = {
        "roosterkid/openproxylist/main/HTTPS.txt": (Scheme.HTTP,),
        "roosterkid/openproxylist/main/SOCKS4.txt": (Scheme.SOCKS4,),
        "roosterkid/openproxylist/main/SOCKS5.txt": (Scheme.SOCKS5,),
    }
