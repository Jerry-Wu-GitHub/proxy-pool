"""
mmpx12/proxy-list 代理列表采集器。
"""

from typing import ClassVar

from yarl import URL

from ..data_models import Scheme
from .socket_fetcher import SocketFetcher


class Mmpx12(SocketFetcher):
    """
    从 mmpx12/proxy-list 的 GitHub 仓库采集代理。

    仓库按协议提供纯文本列表。这里只采集更新稳定的 ``http.txt``，
    每行一个 ``ip:port``；该仓库的 socks 列表会被 Cloudflare 拦截，
    因此不纳入采集范围。
    """

    id: ClassVar[str] = "MMPX12"

    DEFAULT_BASE_URL = URL("https://raw.githubusercontent.com/")

    # 10 分钟
    DEFAULT_REFRESH_INTERVAL = 60 * 10

    DEFAULT_SUB_PATH: ClassVar[str] = "mmpx12/proxy-list/master/http.txt"

    DEFAULT_SCHEMES: ClassVar[tuple[Scheme, ...]] = (Scheme.HTTP,)
