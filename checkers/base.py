"""
代理检测器基类：定义所有代理检测器共享的超时配置与检测协议。
"""

from abc import abstractmethod
from typing import ClassVar

from httpx import AsyncClient
from httpx import Proxy as HttpxProxy
from yarl import URL

from ..common import get_config, get_ssl_context
from ..data_models import Proxy, ProxyStatus
from ..providers import BaseProvider


class BaseChecker(BaseProvider):
    """
    Abstract base class for proxy checkers.

    All proxy checker implementations should inherit from this class
    and implement the `check` method.

    子类负责判定代理的连通性、可用性与匿名级别并返回 `ProxyStatus`；
    检测器本身不保存代理状态，`check` 应当是无副作用的。
    """

    # 单次检测请求的超时时间（秒）
    DEFAULT_TIMEOUT: ClassVar[float] = 8.0

    def __init__(
        self,
        base_url: str | URL | None = None,
        *,
        timeout: float | None = None,
        http_client: AsyncClient | None = None,
        **kwargs
    ):
        """
        Args:
            base_url: 检测服务的基础 URL，缺省时使用子类的 `DEFAULT_BASE_URL`。
            timeout: 单次检测请求的超时时间（秒），缺省时使用配置项
                `CHECK_TIMEOUT`（默认 8 秒）。
            http_client: 外部传入的 HTTP 客户端，用于不经代理的直连请求；
                缺省时会自行创建，并由本对象负责关闭。
            kwargs: 创建内部 HTTP 客户端时使用的参数。
        """
        if timeout is not None:
            kwargs.setdefault("timeout", timeout)
        super().__init__(
            base_url=base_url,
            http_client=http_client,
            **kwargs
        )
        self._timeout: float = (
            timeout if timeout is not None else get_config().check_timeout
        )


    def _proxy_client(self, proxy: Proxy) -> AsyncClient:
        """
        创建经由 `proxy` 发送请求的临时客户端；调用方负责关闭它。

        Raises:
            ValueError: 代理 URL 的协议不受支持（如 httpcore 不支持 SOCKS4）。
            ImportError: 缺少 SOCKS 支持所需的依赖（``httpx[socks]``）。
        """
        proxy_url = proxy.url
        # HTTPS 代理需要与代理本身建立 TLS。显式传入复用的 SSLContext，
        # 否则 httpcore 会为每次检测创建默认 SSLContext（在 Windows 上
        # 会重新加载系统证书，开销极大）。
        proxy_config: str | HttpxProxy = str(proxy_url)
        if proxy_url.scheme == "https":
            proxy_config = HttpxProxy(
                str(proxy_url),
                ssl_context=get_ssl_context(),
            )
        return AsyncClient(
            proxy=proxy_config,
            timeout=self._timeout,
            follow_redirects=True,
            # 检测必须真正经过指定代理，不能被环境变量中的代理覆盖
            trust_env=False,
            # 复用全局 SSLContext，避免每次检测都重复加载 CA 证书
            verify=get_ssl_context(),
        )


    @abstractmethod
    async def check(self, proxy: Proxy) -> ProxyStatus:
        """
        检测 `proxy` 并返回本次检测状态。

        实现方应自行处理网络异常，尽量为每个代理返回 `ProxyStatus`，
        而不是让单个代理的错误中断整体流程。
        """
        raise NotImplementedError()
