"""卖家精灵 BSR 导出解析：字段定义 + 解析 + 模板/导出生成。

COLUMNS 是唯一事实来源：模型列、导入映射、模板表头、导出表头都由它驱动。

导入规则：
- 读第一个 sheet，首行为表头，按表头中文名映射，列顺序可打乱，多余列忽略；
- 表头兼容各站点币种符号：价格(€) / 价格(£) / 价格(R$) 都能匹配「价格」列；
- 数字容错：千分位逗号、货币符号、百分号、万/千后缀；
- 日期容错：字符串多格式 + Excel 日期序列号；
- 标识列 Y/是/1 → True，空/N/否 → False。
"""

from __future__ import annotations

import csv
import hashlib
import io
import re
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from urllib.parse import urlparse

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

FieldKind = str  # int / decimal / date / bool / text

# (卖家精灵表头, 数据库字段, 解析类型)
COLUMNS: list[tuple[str, str, str]] = [
    ("#", "seq_no", "int"),
    ("图片", "image_url", "text"),
    ("ASIN", "asin", "text"),
    ("SKU", "sku", "text"),
    ("详细参数", "detail_params", "text"),
    ("品牌", "brand", "text"),
    ("品牌链接", "brand_url", "text"),
    ("商品标题", "title", "text"),
    ("标题(翻译)", "title_translated", "text"),
    ("亮点", "highlights", "text"),
    ("亮点(翻译)", "highlights_translated", "text"),
    ("产品卖点", "selling_points", "text"),
    ("产品卖点(翻译)", "selling_points_translated", "text"),
    ("商品详情页链接", "product_url", "text"),
    ("商品主图", "main_image_url", "text"),
    ("父ASIN", "parent_asin", "text"),
    ("类目路径", "category_path", "text"),
    ("大类目", "category_large", "text"),
    ("大类BSR", "category_large_bsr", "int"),
    ("大类BSR增长数", "category_large_bsr_growth", "int"),
    ("大类BSR增长率", "category_large_bsr_growth_rate", "decimal"),
    ("小类目", "category_small", "text"),
    ("小类BSR", "category_small_bsr", "int"),
    ("月销量", "monthly_sales", "int"),
    ("月销量增长率", "monthly_sales_growth_rate", "decimal"),
    ("月销售额", "monthly_revenue", "decimal"),
    ("子体销量", "child_sales", "int"),
    ("子体销售额", "child_revenue", "decimal"),
    ("变体数", "variant_count", "int"),
    ("价格", "price", "decimal"),
    ("Prime价格", "prime_price", "decimal"),
    ("Coupon", "coupon", "text"),
    ("Q&A数", "qa_count", "int"),
    ("评分数", "rating_count", "int"),
    ("月新增评分数", "monthly_new_rating_count", "int"),
    ("评分", "rating", "decimal"),
    ("留评率", "review_rate", "decimal"),
    ("FBA", "fba_fee", "decimal"),
    ("毛利率", "gross_margin", "decimal"),
    ("评级", "grade", "text"),
    ("上架时间", "listed_at", "date"),
    ("上架天数", "listed_days", "int"),
    ("配送方式", "fulfillment", "text"),
    ("配送时长", "delivery_days", "text"),
    ("Prime配送时长", "prime_delivery_days", "text"),
    ("买家运费", "buyer_shipping_fee", "decimal"),
    ("LQS", "lqs", "int"),
    ("卖家数", "seller_count", "int"),
    ("Buybox卖家", "buybox_seller", "text"),
    ("BuyBox类型", "buybox_type", "text"),
    ("卖家所属地", "seller_location", "text"),
    ("卖家信息", "seller_info", "text"),
    ("卖家首页", "seller_url", "text"),
    ("Best Seller标识", "is_best_seller", "bool"),
    ("Amazon's Choice", "is_amazon_choice", "bool"),
    ("CPF绿标", "is_cpf", "bool"),
    ("CPF绿标信息", "cpf_info", "text"),
    ("New Release标识", "is_new_release", "bool"),
    ("A+页面", "has_a_plus", "bool"),
    ("视频介绍", "has_video", "bool"),
    ("SP广告", "has_sp_ad", "bool"),
    ("品牌故事", "has_brand_story", "bool"),
    ("品牌广告", "has_brand_ad", "bool"),
    ("秒杀", "has_deal", "bool"),
    ("AC关键词", "ac_keyword", "text"),
    ("商品重量", "item_weight", "text"),
    ("商品重量（单位换算）", "item_weight_converted", "text"),
    ("商品尺寸", "item_size", "text"),
    ("商品尺寸（单位换算）", "item_size_converted", "text"),
    ("包装重量", "package_weight", "text"),
    ("包装重量（单位换算）", "package_weight_converted", "text"),
    ("包装尺寸", "package_size", "text"),
    ("包装尺寸（单位换算）", "package_size_converted", "text"),
    ("包装尺寸分段", "package_size_segment", "text"),
]

# 站点 → (亚马逊域名, 币种)：币种与商品链接都由站点推导，导入时自动写入
MARKET_INFO: dict[str, tuple[str, str]] = {
    "US": ("amazon.com", "USD"),
    "CA": ("amazon.ca", "CAD"),
    "MX": ("amazon.com.mx", "MXN"),
    "BR": ("amazon.com.br", "BRL"),
    "UK": ("amazon.co.uk", "GBP"),
    "GB": ("amazon.co.uk", "GBP"),
    "DE": ("amazon.de", "EUR"),
    "FR": ("amazon.fr", "EUR"),
    "IT": ("amazon.it", "EUR"),
    "ES": ("amazon.es", "EUR"),
    "NL": ("amazon.nl", "EUR"),
    "BE": ("amazon.com.be", "EUR"),
    "SE": ("amazon.se", "SEK"),
    "PL": ("amazon.pl", "PLN"),
    "TR": ("amazon.com.tr", "TRY"),
    "AE": ("amazon.ae", "AED"),
    "SA": ("amazon.sa", "SAR"),
    "EG": ("amazon.eg", "EGP"),
    "JP": ("amazon.co.jp", "JPY"),
    "AU": ("amazon.com.au", "AUD"),
    "SG": ("amazon.sg", "SGD"),
    "IN": ("amazon.in", "INR"),
    "ZA": ("amazon.co.za", "ZAR"),
}

# 由系统推导、不参与导入解析的字段（导出时追加在卖家精灵原始列之后）
DERIVED_COLUMNS: list[tuple[str, str]] = [
    ("币种", "currency"),
    ("商品链接(自动)", "amazon_url"),
]


def market_currency(market: str | None) -> str | None:
    """按站点取币种代码，未收录的站点返回 None。"""
    if not market:
        return None
    info = MARKET_INFO.get(market.strip().upper())
    return info[1] if info else None


def build_product_url(market: str | None, asin: str | None) -> str | None:
    """按亚马逊规则拼商品详情链接：https://www.<站点域名>/dp/<ASIN>。"""
    if not market or not asin:
        return None
    info = MARKET_INFO.get(market.strip().upper())
    if not info:
        return None
    return f"https://www.{info[0]}/dp/{asin.strip().upper()}"


def build_market_home_url(market: str | None) -> str | None:
    """站点前台首页：https://www.<站点域名>/（页面「去前台」超链接用）。"""
    if not market:
        return None
    info = MARKET_INFO.get(market.strip().upper())
    if not info:
        return None
    return f"https://www.{info[0]}/"


# 域名 → 站点码（MARKET_INFO 反查表；同一域名取先登记的站点码，如 amazon.co.uk → UK）
DOMAIN_TO_MARKET: dict[str, str] = {}
for _code, (_domain, _currency) in MARKET_INFO.items():
    DOMAIN_TO_MARKET.setdefault(_domain, _code)

# 按域名长度降序：长域名优先匹配，避免 amazon.com.be 被 amazon.com 抢先命中
DOMAIN_MATCHERS: list[tuple[str, str]] = sorted(
    DOMAIN_TO_MARKET.items(), key=lambda item: len(item[0]), reverse=True
)

# 图片/静态资源 CDN 域名：各站点共用，不含站点信息，识别站点时必须忽略
CDN_DOMAINS = {
    "images-na.ssl-images-amazon.com",
    "images-eu.ssl-images-amazon.com",
    "m.media-amazon.com",
    "images-amazon.com",
}


def _market_from_url(url: object) -> str | None:
    """从链接里解析亚马逊站点码；非亚马逊域名 / CDN / 脏数据返回 None。"""
    if not url:
        return None
    text = str(url).strip().lower()
    if not text:
        return None
    parsed = urlparse(text if "://" in text else f"https://{text}")
    host = (parsed.netloc or parsed.path.split("/", 1)[0]).split("@")[-1].split(":")[0]
    if host.startswith("www."):
        host = host[4:]
    if not host or host in CDN_DOMAINS:
        return None
    for domain, code in DOMAIN_MATCHERS:
        # 只认完整匹配或子域名（amazon.de 后面必须跟 . 或结束），
        # 避免 amazon.deundefined 这类脏值被误判成 amazon.de
        if host == domain or host.startswith(domain + "."):
            return code
    return None


# 逐行站点识别的取链顺序：商品详情页链接 → 品牌链接 → 卖家首页
MARKET_URL_FIELDS: tuple[str, ...] = ("product_url", "brand_url", "seller_url")


def market_from_url(url: object) -> str | None:
    """从链接域名解析站点码（导入逐行判定用，公开入口）。"""
    return _market_from_url(url)


def resolve_record_market(record: dict) -> str | None:
    """按亚马逊链接规则判定单行站点：依次尝试详情页、品牌页、卖家首页链接。

    站点只由链接域名决定，不采信任何人工指定的站点参数。
    """
    for field in MARKET_URL_FIELDS:
        code = _market_from_url(record.get(field))
        if code:
            return code
    return None


def group_asins_by_market(records: list[dict]) -> dict[str, list[str]]:
    """把数据行按链接域名归到站点，返回 {站点码: [ASIN, ...]}。

    三条链接都为空的脏行不会出现在结果里，由调用方决定继承同批站点还是跳过。
    同一文件出现多个站点说明文件本身是混站导出，调用方据此拒收并提示 ASIN。
    """
    grouped: dict[str, list[str]] = {}
    for record in records:
        code = resolve_record_market(record)
        if not code:
            continue
        grouped.setdefault(code, []).append(str(record.get("asin") or ""))
    return grouped


def detect_market(rows: list[dict]) -> tuple[str | None, str | None]:
    """从解析出的数据行识别站点：优先商品详情页链接，其次品牌链接、卖家首页。

    返回 (站点码, 错误提示)。站点码为 None 时错误提示说明原因。
    """
    codes = group_asins_by_market(rows)
    if not codes:
        return None, "无法从文件识别站点：数据行里没有可用的亚马逊商品链接"
    if len(codes) > 1:
        return None, f"文件里包含多个站点的数据（{', '.join(sorted(codes))}），请按站点拆分后分别导入"
    return next(iter(codes)), None


KIND_LABELS = {
    "int": "整数",
    "decimal": "数值",
    "date": "日期",
    "bool": "Y/空",
    "text": "文本",
}


def _norm_header(text: object) -> str:
    s = str(text if text is not None else "").strip()
    s = s.replace("（", "(").replace("）", ")").replace("：", ":")
    s = s.replace("’", "'").replace("‘", "'")
    s = re.sub(r"\s+", "", s)
    return s.lower()


HEADER_INDEX: dict[str, tuple[str, str]] = {
    _norm_header(header): (field, kind) for header, field, kind in COLUMNS
}

# 表头末尾括号里含中文的是「单位换算」「翻译」这类语义后缀，不能去；其余括号内容当作币种
_HAS_CJK = re.compile(r"[\u4e00-\u9fff]")


def _strip_currency(header: str) -> str:
    """去掉表头末尾括号里的币种符号/代码：价格(€) / 价格(R$) / 价格(zł) → 价格。

    卖家精灵按站点导出时币种符号不一样（德国 €、英国 £、巴西 R$、波兰 zł…），
    导入匹配必须与符号无关，否则价格类列会整列丢失。
    """

    def repl(match: re.Match[str]) -> str:
        return "" if not _HAS_CJK.search(match.group(1)) else match.group(0)

    return re.sub(r"\(([^()]*)\)$", repl, header)


# 与符号无关的表头兼容：价格 → 价格(€)/价格(£)/价格(R$) 都能命中
for _header, _field, _kind in COLUMNS:
    HEADER_INDEX.setdefault(_strip_currency(_norm_header(_header)), (_field, _kind))


def _lookup_header(
    cell: object, header_index: dict[str, tuple[str, str]] | None = None
) -> tuple[str, str] | None:
    """表头单元格 → (字段, 类型)。header_index 为空时用商品列定义。"""
    index = HEADER_INDEX if header_index is None else header_index
    key = _norm_header(cell)
    hit = index.get(key)
    if hit is None and key:
        hit = index.get(_strip_currency(key))
    return hit

_TRUE_TOKENS = {"y", "yes", "true", "1", "是", "有", "√", "✓"}


def _to_text(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        s = value.strip()
        return s or None
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, date):
        return value.strftime("%Y-%m-%d")
    return str(value).strip() or None


def _to_number(value: object) -> Decimal | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float, Decimal)):
        try:
            return Decimal(str(value))
        except InvalidOperation:
            return None
    s = str(value).strip()
    if not s:
        return None
    s = s.replace(",", "").replace("，", "")
    for token in ("R$", "US$", "$", "¥", "￥", "%", " ", "\u00a0"):
        s = s.replace(token, "")
    scale = Decimal(1)
    if s.endswith("万"):
        s, scale = s[:-1], Decimal(10000)
    elif s.endswith("千"):
        s, scale = s[:-1], Decimal(1000)
    try:
        return Decimal(s) * scale
    except InvalidOperation:
        return None


def _to_date(value: object) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, (int, float)):
        # Excel 日期序列号（1900 基准）
        if 20000 < float(value) < 80000:
            return (datetime(1899, 12, 30) + timedelta(days=float(value))).date()
        return None
    s = str(value).strip()
    if not s:
        return None
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d", "%d/%m/%Y", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(s[: len(fmt) + 2].strip(), fmt).date()
        except ValueError:
            continue
    return None


def _to_bool(value: object) -> bool:
    if value is None:
        return False
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    return str(value).strip().lower() in _TRUE_TOKENS


def _coerce(kind: str, value: object) -> object:
    if kind == "int":
        number = _to_number(value)
        return int(number) if number is not None else None
    if kind == "decimal":
        return _to_number(value)
    if kind == "date":
        return _to_date(value)
    if kind == "bool":
        return _to_bool(value)
    return _to_text(value)


def _iter_csv(content: bytes) -> list[list[object]]:
    text = None
    for encoding in ("utf-8-sig", "utf-8", "gbk", "latin-1"):
        try:
            text = content.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise ValueError("无法识别文件编码，请另存为 UTF-8 或 xlsx 后重试")
    return [list(row) for row in csv.reader(io.StringIO(text))]


def _iter_xlsx(content: bytes) -> list[list[object]]:
    workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    try:
        sheet = workbook[workbook.sheetnames[0]]
        return [list(row) for row in sheet.iter_rows(values_only=True)]
    finally:
        workbook.close()


def _parse_grid(
    filename: str,
    content: bytes,
    header_index: dict[str, tuple[str, str]],
    missing_asin_hint: str,
) -> tuple[list[dict], list[str]]:
    """通用表格解析：首行表头，按中文名映射，列顺序可打乱，多余列忽略。

    商品与评论共用这一套（CSV 编码探测、Excel 日期序列号、千分位/货币符号清洗），
    两者差异只在传入的 header_index（列定义）上。
    """
    name = (filename or "").lower()
    if name.endswith(".xls"):
        raise ValueError("不支持 .xls 旧格式，请在 Excel 里另存为 .xlsx 后重试")
    if name.endswith(".csv"):
        grid = _iter_csv(content)
    elif name.endswith((".xlsx", ".xlsm")):
        grid = _iter_xlsx(content)
    else:
        raise ValueError("仅支持 .xlsx / .xlsm / .csv 文件")

    if not grid:
        raise ValueError("文件内容为空")

    header_row: list[object] | None = None
    header_pos = 0
    for idx, row in enumerate(grid):
        if row and any(cell is not None and str(cell).strip() for cell in row):
            header_row = row
            header_pos = idx
            break
    if header_row is None:
        raise ValueError("文件内容为空")

    mapping: dict[int, tuple[str, str]] = {}
    matched: set[str] = set()
    for col_idx, cell in enumerate(header_row):
        hit = _lookup_header(cell, header_index)
        if hit is not None:
            field, kind = hit
            mapping[col_idx] = (field, kind)
            matched.add(field)

    if "asin" not in matched:
        raise ValueError(missing_asin_hint)

    rows: list[dict] = []
    errors: list[str] = []
    for offset, raw in enumerate(grid[header_pos + 1 :], start=header_pos + 2):
        if not raw or all(cell is None or str(cell).strip() == "" for cell in raw):
            continue
        record: dict = {}
        for col_idx, (field, kind) in mapping.items():
            value = raw[col_idx] if col_idx < len(raw) else None
            record[field] = _coerce(kind, value)

        asin = record.get("asin")
        if not asin:
            errors.append(f"第 {offset} 行：ASIN 为空，已跳过")
            continue
        asin = str(asin).strip().upper()
        if len(asin) > 20:
            errors.append(f"第 {offset} 行：ASIN「{asin}」超长，已跳过")
            continue
        record["asin"] = asin
        rows.append(record)

    return rows, errors


def parse_upload(filename: str, content: bytes) -> tuple[list[dict], list[str]]:
    """把上传文件解析成待写入的字段字典列表，返回 (rows, errors)。"""
    return _parse_grid(
        filename,
        content,
        HEADER_INDEX,
        "未找到 ASIN 列，请确认上传的是卖家精灵导出文件",
    )


def _style_header(sheet, headers: list[str], widths: list[int] | None = None) -> None:
    sheet.append(headers)
    fill = PatternFill("solid", fgColor="EEF2F7")
    for idx, _ in enumerate(headers, start=1):
        cell = sheet.cell(row=1, column=idx)
        cell.font = Font(bold=True)
        cell.fill = fill
        cell.alignment = Alignment(horizontal="center", vertical="center")
        sheet.column_dimensions[get_column_letter(idx)].width = (
            widths[idx - 1] if widths else max(12, min(28, len(headers[idx - 1]) * 2 + 4))
        )
    sheet.freeze_panes = "A2"


def build_template() -> bytes:
    """生成导入模板：Sheet1 只放表头（与卖家精灵导出一致），Sheet2 是字段说明。"""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "商品数据"
    _style_header(sheet, [header for header, _, _ in COLUMNS])

    guide = workbook.create_sheet("填写说明")
    _style_header(guide, ["列序号", "表头名称", "对应字段", "类型", "说明"], [10, 26, 26, 10, 42])
    notes = {
        "asin": "必填，站点由导入弹窗指定；同一站点同一 ASIN 重复导入会覆盖更新",
        "listed_at": "支持 2026-01-01 / 2026/1/1 / Excel 日期格式",
        "bool": "填 Y 表示是，留空或 N 表示否",
        "decimal": "支持千分位与百分号，如 1,000 / 12.5%；价格类列名可带各站点币种符号，如 价格(€)、价格(R$)",
    }
    for idx, (header, field, kind) in enumerate(COLUMNS, start=1):
        guide.append([idx, header, field, KIND_LABELS.get(kind, kind), notes.get(kind, "")])
    if "asin" in {field for _, field, _ in COLUMNS}:
        guide.cell(row=2, column=5).value = notes["asin"]

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def build_export(
    rows: list, category_map: dict[tuple[str, str], str] | None = None
) -> bytes:
    """把查询结果按卖家精灵原始列顺序导出为 xlsx（末尾追加币种、自动链接、产品分类）。"""
    category_map = category_map or {}
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "商品数据"
    _style_header(
        sheet,
        [header for header, _, _ in COLUMNS]
        + [header for header, _ in DERIVED_COLUMNS]
        + ["产品分类"],
    )
    for item in rows:
        line = []
        for _, field, kind in COLUMNS:
            value = getattr(item, field, None)
            if kind == "bool":
                line.append("Y" if value else "")
            elif isinstance(value, Decimal):
                line.append(float(value))
            elif isinstance(value, (date, datetime)):
                line.append(value.strftime("%Y-%m-%d"))
            else:
                line.append(value)
        for _, field in DERIVED_COLUMNS:
            line.append(getattr(item, field, None))
        line.append(category_map.get((item.market, item.asin), ""))
        sheet.append(line)

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


# --- 评论导入 ---------------------------------------------------------------
#
# 与商品的根本差异：
# - 评论是累积资产，唯一键是 (market, review_id)，重复导入走 upsert，不做每日快照；
# - 一个评论文件天然含变体家族的多站点数据，必须逐行判站点、允许多站点混在一个文件里；
# - asin 只认文件里的 ASIN 列，评论链接 query 里的 ?ASIN= 在变体场景下不可信。

# (卖家精灵评论表头, 数据库字段, 解析类型)
REVIEW_COLUMNS: list[tuple[str, str, str]] = [
    ("ASIN", "asin", "text"),
    ("标题", "title", "text"),
    ("标题(翻译)", "title_translated", "text"),
    ("内容", "content", "text"),
    ("内容(翻译)", "content_translated", "text"),
    ("VP评论", "is_vp", "bool"),
    ("Vine Voice评论", "is_vine", "bool"),
    ("型号", "variation", "text"),
    ("星级", "rating", "decimal"),
    ("赞同数", "helpful_count", "int"),
    ("图片数量", "image_count", "int"),
    ("图片地址", "image_urls", "text"),
    ("是否有视频", "has_video", "bool"),
    ("视频地址", "video_urls", "text"),
    ("评论链接", "review_url", "text"),
    ("评论人", "reviewer_name", "text"),
    ("头像地址", "reviewer_avatar", "text"),
    ("所属国家", "country", "text"),
    ("评论人主页", "reviewer_profile_url", "text"),
    ("红人计划链接", "influencer_url", "text"),
    ("评论时间", "review_date", "date"),
]

REVIEW_HEADER_INDEX: dict[str, tuple[str, str]] = {
    _norm_header(header): (field, kind) for header, field, kind in REVIEW_COLUMNS
}

# 评论链接两种主流格式 + 移动端；ID 统一大写后再入库，否则大小写差异会让唯一键失效
REVIEW_ID_PATTERNS = (
    r"/portal/customer-reviews/srp/-/([A-Za-z0-9]{8,})",
    r"/gp/aw/reviews/([A-Za-z0-9]{8,})",
    r"/gp/customer-reviews/([A-Za-z0-9]{8,})",
    r"/customer-reviews/([A-Za-z0-9]{8,})",
)

# 段级兜底：路径里形如 R + 11~13 位字母数字的独立分段
_REVIEW_SEGMENT = re.compile(r"^R[A-Z0-9]{11,13}$")

# 评论场景的站点取链顺序：评论链接 → 评论人主页（没有商品详情页/品牌页）
REVIEW_MARKET_URL_FIELDS: tuple[str, ...] = ("review_url", "reviewer_profile_url")

_SIZE_NAME_RE = re.compile(r"Size\s*Name\s*[:：]\s*([^|]+)", re.IGNORECASE)
_COLOUR_NAME_RE = re.compile(r"Colou?r\s*Name\s*[:：]\s*([^|]+)", re.IGNORECASE)


def parse_review_id(url: object) -> str | None:
    """从评论链接提取 review_id；取不到返回 None，由调用方决定是否指纹兜底。

    三个必须遵守的点：
    - 先 urlparse 取 path 再匹配，query（如 ?ie=UTF8&ASIN=xxx）是干扰源；
    - 结果统一 .upper()，否则 r3u8 与 R3U8 会被当成两条评论；
    - 不能匹配 product-reviews/<ASIN>（商品全部评论页，不是单条评论）。
    """
    if not url:
        return None
    path = urlparse(str(url).strip()).path or ""
    for pattern in REVIEW_ID_PATTERNS:
        hit = re.search(pattern, path)
        if hit:
            return hit.group(1).upper()
    for segment in reversed([part for part in path.split("/") if part]):
        if _REVIEW_SEGMENT.match(segment.upper()):
            return segment.upper()
    return None


def resolve_review_market(record: dict) -> str | None:
    """按评论链接（其次评论人主页）的域名判定站点码。"""
    for field in REVIEW_MARKET_URL_FIELDS:
        code = _market_from_url(record.get(field))
        if code:
            return code
    return None


def parse_variation(value: object) -> tuple[str | None, str | None]:
    """从「型号」列拆出 (尺寸, 颜色)。

    实测原值形如 `Size Name: 7.6-9.5L | Colour Name: Black`，
    拆开后可直接按规格维度做差评归因；原文仍存 variation 列，防格式变化丢信息。
    """
    text = str(value or "")
    if not text.strip():
        return None, None
    size = _SIZE_NAME_RE.search(text)
    colour = _COLOUR_NAME_RE.search(text)
    return (
        size.group(1).strip() if size else None,
        colour.group(1).strip() if colour else None,
    )


def review_fingerprint(record: dict) -> str:
    """评论 ID 取不到时的兜底指纹：同 ASIN + 同一人 + 同一天 + 同内容前 200 字视为同一条。"""
    raw = "|".join(
        [
            str(record.get("asin") or ""),
            str(record.get("reviewer_name") or ""),
            str(record.get("review_date") or ""),
            str(record.get("content") or "")[:200],
        ]
    )
    return "fp:" + hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def parse_review_upload(filename: str, content: bytes) -> tuple[list[dict], list[str]]:
    """解析评论导出文件，补齐 review_id / market / size_name / colour_name。

    返回 (rows, errors)。行里 review_id 一定非空（取不到走指纹），
    market 可能为空（该行链接都无法识别站点），由调用方按批次站点归属或跳过。
    """
    rows, errors = _parse_grid(
        filename,
        content,
        REVIEW_HEADER_INDEX,
        "未找到 ASIN 列，请确认上传的是卖家精灵评论导出文件",
    )

    fallback = 0
    for record in rows:
        review_id = parse_review_id(record.get("review_url"))
        if review_id is None:
            review_id = review_fingerprint(record)
            fallback += 1
        record["review_id"] = review_id
        record["market"] = resolve_review_market(record)
        record["size_name"], record["colour_name"] = parse_variation(
            record.get("variation")
        )
        # 计数列是 NOT NULL：Excel 空单元格语义是 0，不能落成 None。
        # 首次 INSERT 会被模型的 default=0 兜住，但重复导入走 UPDATE 时没有默认值，
        # 会直接撞 (1048, "Column xxx cannot be null")，所以必须在解析层归一。
        for field in ("helpful_count", "image_count"):
            if record.get(field) is None:
                record[field] = 0

    if fallback:
        # 这个数字平时应为 0；一旦上升说明卖家精灵换了链接格式，正则需要更新
        errors.append(f"{fallback} 行未取到评论ID，已用内容指纹兜底")
    return rows, errors


def build_review_export(rows: list) -> bytes:
    """把评论查询结果按原始列顺序导出为 xlsx（末尾追加站点、评论ID）。"""
    headers = [header for header, _, _ in REVIEW_COLUMNS] + ["站点", "评论ID"]
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "评论数据"
    _style_header(sheet, headers)

    for item in rows:
        line = []
        for _, field, kind in REVIEW_COLUMNS:
            value = getattr(item, field, None)
            if kind == "bool":
                line.append("Y" if value else "")
            elif isinstance(value, Decimal):
                line.append(float(value))
            elif isinstance(value, (date, datetime)):
                line.append(value.strftime("%Y-%m-%d"))
            else:
                line.append(value)
        line.extend([item.market, item.review_id])
        sheet.append(line)

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
