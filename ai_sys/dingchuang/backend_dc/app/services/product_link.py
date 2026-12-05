"""线上商品链接解析：从粘贴文本里提取平台与商品唯一值。

当前支持自动解析的平台（SUPPORTED_PLATFORMS）：
- 1688：唯一值 = offerId，链接形态规范，直接正则即可；
- 京东：唯一值 = skuId，短链（u.jd.com / 3.cn）需跟随跳转展开。

暂不自动解析的平台：淘宝、天猫、拼多多。这三个平台的分享链接大多是短链，
展开后可能落到需要 JS 渲染的页面，跳转地址里不保证带商品 ID。此处只做平台识别，
把原始链接存下来，等以后接第三方接口或补规则再放开。

安全约束：服务端会主动发起 HTTP 请求，因此短链展开只对 _SHORT_HOSTS 白名单内的
域名执行，其余链接一律不请求（防 SSRF）。展开只跟随跳转、不解析页面内容。

不做的事：不抓标题 / 主图 / 价格。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlparse
from urllib.request import Request, urlopen

from app.models.product_source import (
    PLATFORM_1688,
    PLATFORM_JD,
    PLATFORM_LABELS,
    PLATFORM_PDD,
    PLATFORM_TAOBAO,
    PLATFORM_TMALL,
    PLATFORM_UNKNOWN,
)

# 支持自动解析的平台，其余平台只识别不解析
SUPPORTED_PLATFORMS = (PLATFORM_1688, PLATFORM_JD)

# 从分享文案里抠出 URL：只吃 ASCII URL 字符，中文标点和汉字自然被截断
URL_RE = re.compile(r"https?://[A-Za-z0-9\-._~:/?#\[\]@!$&'()*+,;=%]+")

# 平台 → 域名后缀（后缀匹配，避免 evil-1688.com 这类仿冒域名）
_PLATFORM_HOSTS: list[tuple[str, tuple[str, ...]]] = [
    (PLATFORM_1688, ("1688.com",)),
    (PLATFORM_TMALL, ("tmall.com", "tmall.hk")),
    (PLATFORM_TAOBAO, ("taobao.com", "taobao.hk", "tb.cn")),
    (PLATFORM_JD, ("jd.com", "jd.hk", "360buy.com", "3.cn")),
    (PLATFORM_PDD, ("yangkeduo.com", "pinduoduo.com")),
]

# 允许服务端主动请求的短链域名（防 SSRF 白名单）
_SHORT_HOSTS = (
    "u.jd.com",     # 京东短链
    "3.cn",         # 京东短链
    "qr.1688.com",  # 1688 二维码 / 分享短链
)

_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
)

_ID_RE = r"(\d{5,20})"


class LinkParseError(ValueError):
    """文本里根本没有可用链接，message 直接给用户看。"""


@dataclass(slots=True)
class ParsedLink:
    platform: str
    platform_label: str
    item_id: str | None
    url: str
    raw_text: str
    supported: bool
    message: str | None = None


def _host_matches(host: str, suffix: str) -> bool:
    host = host.lower().rstrip(".")
    return host == suffix or host.endswith("." + suffix)


def _host(url: str) -> str:
    return (urlparse(url).hostname or "").lower()


def detect_platform(url: str) -> str | None:
    host = _host(url)
    if not host:
        return None
    for platform, suffixes in _PLATFORM_HOSTS:
        if any(_host_matches(host, suffix) for suffix in suffixes):
            return platform
    return None


def _query_first(url: str, *keys: str) -> str | None:
    query = parse_qs(urlparse(url).query)
    for key in keys:
        for value in query.get(key, []):
            if value.isdigit():
                return value
    return None


def _extract_id(platform: str, url: str) -> str | None:
    """按平台规则从 URL 中取出唯一值；取不到返回 None。"""
    path = urlparse(url).path

    if platform == PLATFORM_1688:
        # detail.1688.com/offer/684912345678.html、m.1688.com/offer/xxx.html
        match = re.search(r"/offer/" + _ID_RE, path)
        if match:
            return match.group(1)
        return _query_first(url, "offerId", "offerid", "offer_id")

    if platform == PLATFORM_JD:
        # item.jd.com/100012043978.html、item.m.jd.com/product/xxx.html
        match = re.search(r"/" + _ID_RE + r"\.html", path)
        if match:
            return match.group(1)
        return _query_first(url, "sku", "skuId", "sku_id", "wareId")

    return None


def normalize_url(platform: str, item_id: str) -> str:
    """拼出该平台的标准商品链接，去掉 spm / tk / share 等追踪参数。"""
    if platform == PLATFORM_1688:
        return f"https://detail.1688.com/offer/{item_id}.html"
    if platform == PLATFORM_JD:
        return f"https://item.jd.com/{item_id}.html"
    return ""


def _is_short_host(host: str) -> bool:
    return any(_host_matches(host, suffix) for suffix in _SHORT_HOSTS)


def _expand_short_url(url: str, timeout: float = 5.0) -> str | None:
    """跟随短链跳转拿最终地址。白名单外的域名直接返回 None，不发请求。"""
    if not _is_short_host(_host(url)):
        return None
    request = Request(
        url, headers={"User-Agent": _UA, "Accept-Language": "zh-CN,zh;q=0.9"}
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            return response.geturl()
    except (HTTPError, URLError, TimeoutError, OSError):
        return None


def _clean_url(url: str) -> str:
    return url.rstrip(".,;:)]}'\"、，。")


def parse_link(text: str, *, expand: bool = True) -> ParsedLink:
    """解析一段粘贴内容。找不到任何链接时抛 LinkParseError，其余情况一律返回结果。

    解析不出商品 ID 不算失败：supported=False + message 说明原因，原始链接照样保留。
    """
    raw = (text or "").strip()
    if not raw:
        raise LinkParseError("请粘贴商品链接")

    urls = [_clean_url(u) for u in URL_RE.findall(raw)]
    if not urls:
        raise LinkParseError("没找到链接。淘口令、纯数字商品 ID 暂不支持，请粘贴商品页 URL")

    fallback: ParsedLink | None = None
    for url in urls[:3]:
        result = _parse_single(url, raw, expand=expand)
        if result.item_id:
            return result
        if fallback is None:
            fallback = result
    assert fallback is not None
    return fallback


def _parse_single(url: str, raw: str, *, expand: bool) -> ParsedLink:
    current = url
    platform: str | None = None
    saw_short = _is_short_host(_host(url))

    for _ in range(3):
        platform = detect_platform(current)
        if platform in SUPPORTED_PLATFORMS:
            item_id = _extract_id(platform, current)
            if item_id:
                return ParsedLink(
                    platform=platform,
                    platform_label=PLATFORM_LABELS[platform],
                    item_id=item_id,
                    url=normalize_url(platform, item_id),
                    raw_text=raw[:500],
                    supported=True,
                )
        if not expand:
            break
        nxt = _expand_short_url(current)
        if not nxt or nxt == current:
            break
        current = nxt
        saw_short = saw_short or _is_short_host(_host(current))

    # 走到这里说明没解析出唯一值，降级返回
    if platform is None:
        return ParsedLink(
            platform=PLATFORM_UNKNOWN,
            platform_label=PLATFORM_LABELS[PLATFORM_UNKNOWN],
            item_id=None,
            url=current,
            raw_text=raw[:500],
            supported=False,
            message="暂不支持这个站点的链接，已保留原始链接",
        )

    label = PLATFORM_LABELS.get(platform, platform)
    if platform in SUPPORTED_PLATFORMS:
        message = (
            "短链展开失败，请点开链接后复制浏览器里的完整地址"
            if saw_short
            else f"已识别为{label}，但没解析出商品 ID，可能是活动页、店铺页或链接已失效"
        )
    else:
        message = f"{label} 暂不支持自动解析，已保留原始链接"

    return ParsedLink(
        platform=platform,
        platform_label=label,
        item_id=None,
        url=current,
        raw_text=raw[:500],
        supported=False,
        message=message,
    )
