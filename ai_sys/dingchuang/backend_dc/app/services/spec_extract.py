"""按分类从标题里提取规格（「硅胶盘-空气炸锅」「硅胶盘-双耳结构」共用一档 profile）。

背景：品类ASIN库里配件类标题几乎不写自身容积，写的是「适配的炸锅容量」
（`for 4 to 8 QT`、`Fits Ninja 9.5L`）；整机标题写的是炸锅本体容量（`6.2L`、`5-Quart`）。
两类都要抓——整机容量代表「这个盘能配多大的锅」，同样是选品依据。统一换算成 qt。

设计约束：
- 纯函数、无数据库依赖，方便单测与批量回算复用；
- 提取失败的字段返回 None，绝不猜值；
- 原文一并返回（capacity_raw），前端能看到「这条是怎么来的」。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

QT_IN_LITRE = Decimal("0.9463529")

# 标题里的噪声：功率、重量、温度区间、功能数（4-in-1 / 8 in 1）都不是容量
_NOISE_PATTERNS = [
    r"\d+(?:[.,]\d+)?\s*(?:w|watts?)\b",
    r"\d+(?:[.,]\d+)?\s*(?:kg|kgs?|kilograms?)\b",
    r"\d+\s*(?:°|deg\.?)\s*[cf]\b",
    r"\d+\s*-\s*\d+\s*(?:°|deg\.?)\s*[cf]?\b",
    r"\b\d+\s*-?\s*in\s*-?\s*1\b",
]
_NOISE_RE = re.compile("|".join(f"(?:{p})" for p in _NOISE_PATTERNS), re.I)

# 单位覆盖英语 + 德/西/葡/法常见写法：litre/liter/litros/litro
_UNIT = r"(qt|qts|quart|quarts|l|lt|ltr|litre|litres|liter|liters|litro|litros|ml)"
_NUM = r"\d{1,3}(?:[.,]\d{1,2})?"
_SEP = r"[\s\-]*"  # 「5-Quart」「4-Qt」这类连字符写法
_RANGE = rf"{_NUM}\s*(?:-|–|~|to)\s*{_NUM}"

# 「适配」语义前缀：for / fits / compatible with / suitable for
_FIT_PREFIX = r"(?:for|fits?|compatible\s+with|suitable\s+for|works\s+with)"
_FIT_RANGE_RE = re.compile(rf"{_FIT_PREFIX}\s+(?:most\s+)?(?:the\s+)?({_RANGE})\s*{_UNIT}\b", re.I)
_FIT_SINGLE_RE = re.compile(rf"{_FIT_PREFIX}\s+(?:most\s+)?(?:the\s+)?({_NUM}){_SEP}{_UNIT}\b", re.I)
_QT_RE = re.compile(rf"({_NUM}){_SEP}(qt|qts|quart|quarts)\b", re.I)
_LITRE_RE = re.compile(
    rf"({_NUM}){_SEP}(l|lt|ltr|litre|litres|liter|liters|litro|litros|litri)\b", re.I
)
_ML_RE = re.compile(rf"({_NUM}){_SEP}ml\b", re.I)
# 中文站点（日本站也常见中文标题）写「2升」，中文没有 \b 边界，单独一条
_LITRE_CN_RE = re.compile(rf"({_NUM})\s*升")


@dataclass
class CapacityHit:
    """一次容量提取结果：qt 数值 + 原文 + 置信度 + 原意单位。

    qt 是统一基准（排序、比较都用它）；unit 记录标题原文用的单位（qt / l / ml），
    前端据此决定回显时先显示哪个单位。
    """

    qt: Decimal | None
    raw: str | None
    confidence: str
    unit: str = "qt"


def _to_decimal(text: str) -> Decimal | None:
    try:
        return Decimal(text.replace(",", "."))
    except (InvalidOperation, AttributeError):
        return None


def norm_unit(unit: str) -> str:
    """把各种写法归一成 qt / l / ml 三种。"""
    u = (unit or "").lower()
    if u.startswith("qt") or u.startswith("quart"):
        return "qt"
    if u == "ml":
        return "ml"
    return "l"


def _unit_to_qt(value: Decimal, unit: str) -> Decimal:
    unit = unit.lower()
    if unit.startswith("qt") or unit.startswith("quart"):
        return value
    if unit == "ml":
        return value / (QT_IN_LITRE * 1000)
    return value * QT_IN_LITRE  # l / lt / litre / liter


def _pick_range(text: str) -> tuple[Decimal, str] | None:
    """区间写法（4 to 8 QT）取上界：能适配到的最大容量更有用。"""
    parts = re.split(r"\s*(?:-|–|~|to)\s*", text)
    numbers = [n for n in (_to_decimal(p) for p in parts) if n is not None]
    if not numbers:
        return None
    return numbers[-1], text.strip()


def clean_title(title: str) -> str:
    """去掉功率/重量/温度/功能数等噪声，避免把 1500W、1.2KG 当容量。"""
    return _NOISE_RE.sub(" ", title or "")


def extract_airfryer_capacity(title: str) -> CapacityHit:
    """从标题提取炸锅容量（整机本体容量 + 配件适配容量），统一换算成 qt。

    优先级：for/fits 前缀（明确「适用于多大锅」）> 裸 qt > 裸 L > 中文「升」> 裸 ml。
    同一优先级里取标题中最先出现的那个：双仓机型（`5.7L & 2.3L`、`8L (2x4L)`）
    先写的通常是主仓或总额，比后面那个更可用。
    """
    text = clean_title(title)
    if not text.strip():
        return CapacityHit(None, None, "low")

    m = _FIT_RANGE_RE.search(text)
    if m:
        picked = _pick_range(m.group(1))
        if picked and picked[0] is not None:
            value, _ = picked
            return CapacityHit(
                _round(_unit_to_qt(value, m.group(2))),
                m.group(0).strip(),
                "high",
                norm_unit(m.group(2)),
            )

    m = _FIT_SINGLE_RE.search(text)
    if m:
        value = _to_decimal(m.group(1))
        if value is not None:
            return CapacityHit(
                _round(_unit_to_qt(value, m.group(2))),
                m.group(0).strip(),
                "high",
                norm_unit(m.group(2)),
            )

    # 裸容量：整机标题通常直接写 6.2L / 5-Quart，单位明确即视为可信
    for regex, confidence in (
        (_QT_RE, "high"),
        (_LITRE_RE, "high"),
        (_LITRE_CN_RE, "high"),
        (_ML_RE, "low"),
    ):
        m = regex.search(text)
        if m:
            value = _to_decimal(m.group(1))
            if value is not None:
                unit = m.group(2) if m.lastindex and m.lastindex >= 2 else "l"
                return CapacityHit(
                    _round(_unit_to_qt(value, unit)),
                    m.group(0).strip(),
                    confidence,
                    norm_unit(unit),
                )

    return CapacityHit(None, None, "low")


def _round(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"))


# 分类名 → 提取器。只有出现在这里的分类才允许批量提取，其余分类返回「未配置规则」。
CATEGORY_EXTRACTORS = {
    "硅胶盘-空气炸锅": extract_airfryer_capacity,
    "硅胶盘-双耳结构": extract_airfryer_capacity,
}


def extractor_for(category_name: str | None):
    """按分类名取提取器：只认白名单里的分类，不做模糊匹配。

    需求是「抓取按钮仅限开放容量规则的分类（硅胶盘-空气炸锅 / 双耳结构）」，模糊匹配会让别的含「空气炸锅」
    的分类也冒出按钮，口径却未必适用，所以这里改成精确命中。
    """
    if not category_name:
        return None
    return CATEGORY_EXTRACTORS.get(category_name.strip())
