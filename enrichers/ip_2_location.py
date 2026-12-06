"""
基于 ip2location.io 的 IP 情报补全器。
"""

from typing import ClassVar, Optional, override

from yarl import URL

from ..data_models import IpInfo
from .base import BaseEnricher, EnrichError, normalize_asn


class Ip2Location(BaseEnricher):
    """
    借助 ip2location.io 查询 IP 的地理位置、ISP 与 ASN 信息。

    免费额度无需 API Key（约 1000 次/天），但字段较少且不含地区代码；
    如需更高额度或完整字段，可在构造时传入 `api_key`。
    """

    id: ClassVar[str] = "IP2_LOCATION"

    DEFAULT_BASE_URL = URL("https://api.ip2location.io/")

    def __init__(
        self,
        base_url: Optional[str | URL] = None,
        *,
        api_key: Optional[str] = None,
        **kwargs
    ):
        """
        Args:
            base_url: 服务的基础 URL，缺省时使用 `DEFAULT_BASE_URL`。
            api_key: 可选的 API Key，用于提升额度或获取更多字段。
            kwargs: 透传给 `BaseProvider` 的参数（如 `http_client`、`timeout`）。
        """
        super().__init__(base_url=base_url, **kwargs)
        self._api_key = api_key

    @override
    async def enrich(self, ip: str) -> IpInfo:
        """
        查询 `ip` 的情报信息。

        Args:
            ip: 待查询的 IP 地址。

        Returns:
            IpInfo: 该 IP 的地理位置、运营商与自治系统号等信息。

        Raises:
            EnrichError: 数据源返回错误或响应结构不符合预期。
            httpx.HTTPError: 网络请求失败或响应状态码非 2xx。
        """
        params: dict[str, str] = {"ip": ip}
        if self._api_key:
            params["key"] = self._api_key

        response = await self.request(method="GET", params=params)

        # 先解析响应体：错误信息（如无效 IP）位于 JSON 的 error 字段中，
        # 若直接 raise_for_status 会丢失这些信息
        try:
            data = response.json()
        except ValueError as exc:
            response.raise_for_status()
            raise EnrichError(f"ip2location 返回了无法解析的响应：{ip}") from exc

        if not isinstance(data, dict):
            response.raise_for_status()
            raise EnrichError(f"ip2location 返回了非预期的响应结构：{ip}")

        error = data.get("error")
        if isinstance(error, dict):
            message = error.get("error_message")
            detail = f"：{message}" if message else ""
            raise EnrichError(f"ip2location 查询 {ip} 失败{detail}")

        # 无事报错后再检查 HTTP 状态码（如限流、服务端错误）
        response.raise_for_status()

        return IpInfo(
            ip=data.get("ip") or ip,
            country=data.get("country_name"),
            country_code=data.get("country_code"),
            region=data.get("region_name"),
            city=data.get("city_name"),
            zip_code=data.get("zip_code"),
            lat=data.get("latitude"),
            lon=data.get("longitude"),
            isp=data.get("as"),
            # ip2location 的 asn 是不带 "AS" 前缀的数字（如 "15169"）
            asn=normalize_asn(data.get("asn")),
        )
