"""
IP 情报补全器基类：定义所有补全器共享的查询协议。
"""

from abc import abstractmethod

from ..data_models import IpInfo
from ..providers import BaseProvider


class EnrichError(Exception):
    """
    IP 情报查询失败。

    数据源明确返回错误（如无效 IP、额度耗尽）或响应结构不符合预期时抛出；
    网络层异常（`httpx.HTTPError`）不做包装，便于调用方按情况决定是否重试。
    """


def normalize_asn(value: object) -> str | None:
    """
    把各种来源的 ASN 字段规范化为 ``"AS15169"`` 形式。

    兼容三种常见形态：整数（`15169`）、纯数字字符串（`"15169"`）
    以及带前缀或描述的字符串（`"AS15169"`、``"AS15169 Google LLC"``）。
    无法识别时返回 `None`，避免因单个字段丢弃整条情报。
    """
    # bool 是 int 的子类，需要先排除
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return f"AS{value}" if value > 0 else None
    if not isinstance(value, str):
        return None

    # 只取第一个空白分隔的片段，忽略其后的描述（如组织名称）
    token = value.strip().split(" ", 1)[0]
    if token.upper().startswith("AS"):
        token = token[2:]
    return f"AS{token}" if token.isdigit() else None


class BaseEnricher(BaseProvider):
    """
    Abstract base class for all IP enrichers.

    子类实现 `enrich`，根据 IP 地址查询并返回 `IpInfo`。
    查询失败时应当抛出异常，而不是返回伪造的部分数据。
    """

    @abstractmethod
    async def enrich(self, ip: str) -> IpInfo:
        """
        查询 `ip` 的情报信息。

        Args:
            ip: 待查询的 IP 地址。

        Returns:
            IpInfo: 该 IP 的地理位置、运营商与自治系统号等信息。

        Raises:
            EnrichError: 数据源返回错误或响应无效。
            httpx.HTTPError: 网络请求失败或响应状态码非 2xx。
        """
        raise NotImplementedError()
