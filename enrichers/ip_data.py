"""
基于 ipdata.info 的 IP 情报补全器。
"""

from typing import ClassVar, override

from yarl import URL

from ..data_models import IpInfo
from .base import BaseEnricher, EnrichError, normalize_asn


class IpData(BaseEnricher):
    """
    借助 ipdata.info 查询 IP 的地理位置、ISP 与 ASN 信息。

    该接口目前无需 API Key，但免费额度有限，高频调用可能被限流。
    """

    id: ClassVar[str] = "IP_DATA"

    DEFAULT_BASE_URL = URL("https://ipdata.info/")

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
        response = await self.request(
            method="GET",
            subpath=f"api/v1/{ip}"
        )

        # 先解析响应体：错误信息（如无效 IP）位于 JSON 的 error 字段中，
        # 若直接 raise_for_status 会丢失这些信息
        try:
            data = response.json()
        except ValueError as exc:
            response.raise_for_status()
            raise EnrichError(f"ipdata 返回了无法解析的响应：{ip}") from exc

        if not isinstance(data, dict):
            response.raise_for_status()
            raise EnrichError(f"ipdata 返回了非预期的响应结构：{ip}")

        # error 字段可能是字符串，也可能是包含 message 的对象
        error = data.get("error")
        if error is not None:
            if isinstance(error, dict):
                error = error.get("message") or error.get("error_message") or error
            raise EnrichError(f"ipdata 查询 {ip} 失败：{error}")

        if data.get("success") is False:
            raise EnrichError(f"ipdata 查询 {ip} 失败")

        # 无业务错误后再检查 HTTP 状态码（如限流、服务端错误）
        response.raise_for_status()

        connection = data.get("connection")
        if not isinstance(connection, dict):
            connection = {}

        return IpInfo(
            ip=data.get("ip") or ip,
            country=data.get("country"),
            country_code=data.get("country_code"),
            # 该接口只提供地区名称，不提供地区代码
            region=data.get("region"),
            city=data.get("city"),
            zip_code=data.get("zip") or data.get("postal"),
            lat=data.get("latitude"),
            lon=data.get("longitude"),
            isp=data.get("isp") or connection.get("isp"),
            asn=normalize_asn(data.get("asn")),
        )
