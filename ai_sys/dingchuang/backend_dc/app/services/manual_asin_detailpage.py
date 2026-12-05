"""ASIN 详情页 HTML 解析：亚马逊商品详情页 → 结构化字段。

用 Python 标准库 html.parser，不引入 bs4/lxml（服务器内存紧、依赖越少越稳）。
解析目标字段与 datasrc_manual_asin_detailpage 对齐，解析器只负责"尽力提取"，
取不到的字段留 None，由调用方/前端预览时人工补录。

实测样本：美国站 B0BX2971FT（空气炸锅垫），覆盖标题/品牌/评分/评论数/
现价/折扣/BSR 大类小类/类目路径/五点/主图/附图/卖家/A+/视频/变体等。
"""

from __future__ import annotations

import html as html_lib
import re
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
from urllib.parse import urlparse

# 详情页字段（与 model 对齐），解析结果统一返回这些 key
PARSED_FIELDS = [
    "market", "asin", "url", "title", "brand", "main_image_url", "image_urls",
    "highlights", "category_path", "category_large", "category_large_bsr",
    "category_small", "category_small_bsr", "price", "list_price", "coupon",
    "rating", "rating_count", "seller_name", "fulfillment", "has_a_plus",
    "has_video", "variant_count", "listed_at", "item_size", "item_weight",
]

AMAZON_DOMAIN_RE = re.compile(r"(?:^|\.)amazon\.([a-z.]+)$", re.I)
# 域名后缀 → 站点标识（与项目 markets 口径一致：US/UK/DE/...）
TLD_MARKET = {
    "com": "US", "ca": "CA", "com.mx": "MX", "com.br": "BR", "co.uk": "UK",
    "de": "DE", "fr": "FR", "it": "IT", "es": "ES", "nl": "NL", "se": "SE",
    "pl": "PL", "com.tr": "TR", "ae": "AE", "sa": "SA", "co.jp": "JP",
    "in": "IN", "com.au": "AU", "sg": "SG", "com.be": "BE", "eg": "EG",
}


def market_from_url(url: str | None) -> str | None:
    """由详情页 URL 域名判站点。www.amazon.com → US。"""
    if not url:
        return None
    host = (urlparse(url).hostname or "").lower()
    m = AMAZON_DOMAIN_RE.search(host)
    if not m:
        return None
    tld = m.group(1).lower()
    if tld in TLD_MARKET:
        return TLD_MARKET[tld]
    # amazon.com.mx / co.uk 等：AMAZON_DOMAIN_RE 只取最后一段，需整段匹配
    for suffix, market in TLD_MARKET.items():
        if "." in suffix and host.endswith("amazon." + suffix):
            return market
    return None


def _clean(text: str | None) -> str | None:
    if not text:
        return None
    text = html_lib.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text or None


def _to_decimal(text: str | None) -> Decimal | None:
    if not text:
        return None
    m = re.search(r"-?[\d,]+(?:\.\d+)?", text)
    if not m:
        return None
    try:
        return Decimal(m.group(0).replace(",", ""))
    except InvalidOperation:
        return None


def _to_int(text: str | None) -> int | None:
    d = _to_decimal(text)
    return int(d) if d is not None else None


class _FieldExtractor(HTMLParser):
    """轻量提取器：按 id / class 命中目标节点，抓取文本或属性。

    只做单层抓取，不维护完整 DOM：详情页 3MB+，全量建树太重。
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.by_id: dict[str, dict] = {}
        self.class_hits: dict[str, list[dict]] = {}
        self.meta: dict[str, str] = {}
        self._capture: dict | None = None  # 当前正在抓文本的目标
        self._depth = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        node = {"tag": tag, "attrs": a, "text": ""}
        nid = a.get("id")
        if nid:
            self.by_id.setdefault(nid, node)
        # 关键 class：多图、五点、类目面包屑
        for cls in ("a-list-item", "a-unordered-list", "a-link-normal"):
            if cls in (a.get("class") or "").split():
                self.class_hits.setdefault(cls, []).append(node)
        if tag == "meta":
            name = a.get("name") or a.get("property")
            if name and a.get("content"):
                self.meta[name] = a["content"]
        if nid in (
            "productTitle", "bylineInfo", "acrCustomerReviewText",
            "priceblock_ourprice", "sellerProfileTriggerId",
        ):
            self._capture = node
            self._depth = 1

    def handle_endtag(self, tag):
        if self._capture and self._capture["tag"] == tag:
            self._depth -= 1
            if self._depth <= 0:
                self._capture = None

    def handle_data(self, data):
        if self._capture:
            self._capture["text"] += data


def parse_detail_html(raw_html: str, url: str | None = None, asin_hint: str | None = None) -> dict:
    """解析详情页 HTML，返回 PARSED_FIELDS 字典（取不到的为 None）。"""
    out: dict = {k: None for k in PARSED_FIELDS}
    out["has_a_plus"] = False
    out["has_video"] = False
    out["url"] = url

    if not raw_html:
        return out

    p = _FieldExtractor()
    try:
        p.feed(raw_html)
    except Exception:
        pass  # HTML 不规范时 feed 可能抛错，已抓到的部分照常返回

    market = market_from_url(url) or market_from_url(p.by_id.get("landingImage", {}).get("attrs", {}).get("href"))
    out["market"] = market

    # ASIN：URL / 参数提示 / meta / 页面隐藏字段
    asin = asin_hint
    if not asin:
        m = re.search(r"/(?:dp|gp/product)/([A-Z0-9]{10})", url or "")
        asin = m.group(1) if m else None
    if not asin:
        m = re.search(r'name="ASIN"[^>]*value="([A-Z0-9]{10})"', raw_html)
        asin = m.group(1) if m else None
    if not asin:
        m = re.search(r'"ASIN"\s*:\s*"([A-Z0-9]{10})"', raw_html)
        asin = m.group(1) if m else None
    out["asin"] = asin

    # 标题
    t = p.by_id.get("productTitle", {}).get("text")
    if t:
        out["title"] = _clean(t)[:500]

    # 品牌：bylineInfo 文案常见 "Visit the XXX Store" / "Brand: XXX"
    brand = _clean(p.by_id.get("bylineInfo", {}).get("text"))
    if brand:
        brand = re.sub(r"^(?:Visit the|Brand:)\s*", "", brand, flags=re.I)
        brand = re.sub(r"\s*Store$", "", brand, flags=re.I).strip()
        out["brand"] = brand[:120]

    # 评分：acrPopover title = "4.6 out of 5 stars"
    popover = p.by_id.get("acrPopover", {}).get("attrs", {}).get("title")
    if popover:
        m = re.search(r"([\d.]+)\s*out of\s*5", popover, re.I)
        if m:
            out["rating"] = _to_decimal(m.group(1))

    # 评论数：acrCustomerReviewText aria-label = "1,258 Reviews"
    rc = p.by_id.get("acrCustomerReviewText", {}).get("attrs", {}).get("aria-label")
    if not rc:
        rc = p.by_id.get("acrCustomerReviewText", {}).get("text")
    if rc:
        out["rating_count"] = _to_int(rc)

    # 价格：apex 区块 offscreen（常有值）→ a-price-whole+fraction 拼接 → priceblock
    m = re.search(r'apex-pricetopay-value.{0,400}?class="a-offscreen">\s*([^<]+)', raw_html, re.S)
    raw_price = _clean(m.group(1)) if m else None
    if not raw_price:
        # a-price-whole / a-price-fraction 分段（9 + 99 → 9.99）
        m = re.search(
            r'a-price-whole">\s*([\d,]+)\s*<[^>]*class="a-price-decimal"[^>]*>.*?</span>\s*'
            r'<span[^>]*class="a-price-fraction">\s*(\d+)',
            raw_html, re.S,
        )
        if m:
            raw_price = f"{m.group(1)}.{m.group(2)}"
    if not raw_price:
        m = re.search(r'id="priceblock_(?:ourprice|dealprice)"[^>]*>.{0,300}?([£€$R$][\d,.]+)', raw_html, re.S)
        raw_price = _clean(m.group(1)) if m else None
    out["price"] = _to_decimal(raw_price)
    # 划线价（a-text-strikethrough / basisPrice / listPrice 的 offscreen）
    m = re.search(
        r'(?:a-text-strikethrough|basisPrice|listPrice|priceblock_listprice).{0,400}?class="a-offscreen">\s*([^<]+)',
        raw_html, re.S,
    )
    if m:
        out["list_price"] = _to_decimal(_clean(m.group(1)))

    # 折扣文案：xx% off / Save xx%
    m = re.search(r"(\d+\s*%\s*off|Save\s+\d+\s*%)", raw_html, re.I)
    if m:
        out["coupon"] = _clean(m.group(1))[:200]

    # BSR 与类目：Best Sellers Rank ... #N in Cat (...), #M in SubCat
    # 先去标签避免 <a> 把类目名截断，只留纯文本再匹配两段
    m = re.search(r"Best Sellers Rank(.{0,1200})", raw_html, re.S | re.I)
    if m:
        seg = _clean(re.sub(r"<[^>]+>", " ", m.group(1))) or ""
        # 每段 "#N in 类目名"；类目名由标题式词组成，遇到 ASIN/Customer 等区块词停止
        ranks = re.findall(
            r"#([\d,]+)\s+in\s+((?:[A-Z&][A-Za-z0-9&'\-]*\s*)+)",
            seg,
        )
        cleaned = []
        for num, name in ranks:
            name = re.split(r"\s+(?:ASIN|Customer|See|Product|Brand)\b", name.strip())[0].strip()
            if name:
                cleaned.append((num, name))
        ranks = cleaned
        if ranks:
            out["category_large_bsr"] = _to_int(ranks[0][0])
            out["category_large"] = _clean(ranks[0][1])[:120]
        if len(ranks) > 1:
            out["category_small_bsr"] = _to_int(ranks[1][0])
            out["category_small"] = _clean(ranks[1][1])[:120]

    # 类目路径：面包屑
    crumb = re.search(r'wayfinding-breadcrumbs_feature_div(.{0,2500})', raw_html, re.S)
    if crumb:
        items = re.findall(r">\s*([^<>]{3,100}?)\s*<", crumb.group(1))
        items = [_clean(x) for x in items if _clean(x)]
        if items:
            out["category_path"] = " > ".join(items[:8])[:500]

    # 五点描述：feature-bullets 下的 a-list-item span
    fb = re.search(r'id="feature-bullets"(.{0,5000})', raw_html, re.S)
    if fb:
        bullets = re.findall(r'<span class="a-list-item">(.{0,600}?)</span>', fb.group(1), re.S)
        bullets = [_clean(b) for b in bullets if _clean(b)]
        if bullets:
            out["highlights"] = "\n".join(bullets)

    # 主图：landingImage data-old-hires / data-a-dynamic-image
    landing = p.by_id.get("landingImage", {}).get("attrs", {})
    img = landing.get("data-old-hires") or landing.get("src")
    if not img:
        m = re.search(r'id="landingImage"[^>]*data-a-dynamic-image="([^"]+)"', raw_html)
        if m:
            try:
                import json
                imgs = json.loads(html_lib.unescape(m.group(1)))
                img = next(iter(imgs)) if imgs else None
            except Exception:
                img = None
    if img:
        out["main_image_url"] = _clean(img)[:500]

    # 附图：data-old-hires 全部（去重，排除主图）
    imgs = []
    for m in re.finditer(r'data-old-hires="([^"]+)"', raw_html):
        u = html_lib.unescape(m.group(1))
        if u and u not in imgs:
            imgs.append(u)
    if out["main_image_url"] and out["main_image_url"] in imgs:
        imgs.remove(out["main_image_url"])
    if imgs:
        out["image_urls"] = "\n".join(imgs)

    # 卖家：sellerProfileTriggerId 文本
    seller = _clean(p.by_id.get("sellerProfileTriggerId", {}).get("text"))
    if seller:
        out["seller_name"] = seller[:255]
    else:
        m = re.search(r"Ships from and sold by\s+([^<]{2,80})", raw_html)
        if m:
            out["seller_name"] = _clean(m.group(1))[:255]

    # 配送方式
    if re.search(r"Fulfilled by Amazon|Amazon Fulfillment", raw_html, re.I):
        out["fulfillment"] = "FBA"
    elif out["seller_name"]:
        out["fulfillment"] = "FBM"

    # A+ / 视频 / 变体
    out["has_a_plus"] = bool(re.search(r'id="aplus|_aplus|aplus_feature_div|a-plus', raw_html, re.I))
    out["has_video"] = bool(re.search(r'videoBlock|vse-vsw|video-player|landingVideo', raw_html, re.I))
    variant = len(re.findall(r'id="twister[^"]*"|twister-plus', raw_html))
    if variant:
        out["variant_count"] = variant

    # 上架时间 / 尺寸 / 重量：detail bullets 或 product details
    m = re.search(r"Date First Available\s*</th>\s*<td[^>]*>(.{0,120}?)</td>", raw_html, re.S | re.I)
    if not m:
        m = re.search(r"Date First Available.{0,100}?([A-Z][a-z]+\s+\d{1,2},\s+\d{4})", raw_html, re.S)
    if m:
        ds = _clean(m.group(1))
        for fmt in ("%B %d, %Y", "%b %d, %Y"):
            try:
                from datetime import datetime
                out["listed_at"] = datetime.strptime(ds, fmt).date().isoformat()
                break
            except ValueError:
                continue
    m = re.search(r"Product Dimensions\s*</th>\s*<td[^>]*>(.{0,120}?)</td>", raw_html, re.S | re.I)
    if m:
        out["item_size"] = _clean(m.group(1))[:200]
    m = re.search(r"Item Weight\s*</th>\s*<td[^>]*>(.{0,120}?)</td>", raw_html, re.S | re.I)
    if m:
        out["item_weight"] = _clean(m.group(1))[:100]

    return out


def parse_html_bytes(data: bytes, url: str | None = None, asin: str | None = None) -> dict:
    """从 bytes 解析，按常见编码解码。"""
    text = None
    for enc in ("utf-8", "gb18030", "latin-1"):
        try:
            text = data.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        text = data.decode("utf-8", errors="replace")
    return parse_detail_html(text, url=url, asin_hint=asin)
