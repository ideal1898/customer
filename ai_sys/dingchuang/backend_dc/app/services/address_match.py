"""公司主体「注册地址」→「基础地址」自动匹配（纯计算，不写库）。

设计要点：
* 匹配是只读的纯计算，可随时重跑；写 basic_address_usages 必须由用户在弹窗中确认。
* 只按 country = Company.region 过滤候选，大陆公司不会匹配到香港地址。
* 打分 = bigram Dice(归一化 address1, 归一化 registered_address)
        + 地址简称中的建筑关键词命中加权。
* 阈值分三档：>= threshold 高置信建议；>= LOW_THRESHOLD 中置信建议复核；其余不建议生成。
* seq 从注册地址尾部门牌号提取；详情按既有规则 address1 + 空格 + seq + address2 拼接。

本模块不依赖 SQLAlchemy / Session，方便单测；数据由 API 层查好后传入。
"""

from __future__ import annotations

import re
import unicodedata

DEFAULT_THRESHOLD = 0.72
LOW_THRESHOLD = 0.50
ANCHOR_BONUS = 0.35

# 各种横杠/连字符统一成半角 -，避免 11‑17 与 11-17 被判成不同地址
_DASH_RE = re.compile(r"[\u2010\u2011\u2012\u2013\u2014\u2015\u2212\uFE58\uFE63\uFF0D]")
_WS_RE = re.compile(r"\s+")
# 只统一地址里高频、且不影响语义的繁简差异；不做全量繁简转换（避免误伤专名）
_CHAR_MAP = str.maketrans({"號": "号", "樓": "楼", "廈": "厦", "廣": "广", "龍": "龙", "東": "东"})
# 香港基础地址常带「新界」，公司注册地址常省略，归一化时去掉
_NOISE_WORDS = ("新界", "中国香港", "香港特别行政区")
_SEQ_RE = re.compile(r"(\d+[A-Za-z]?)\s*室?$")
_TAIL_NUM_RE = re.compile(r"\d+\s*$")

DECISION_LABELS = {
    "high": "高置信·自动建议",
    "review": "中置信·建议复核",
    "none": "相似度不足·不建议生成",
}


def normalize_address(text: str | None) -> str:
    """地址归一化：全角转半角、横杠统一、去空白、繁简关键字统一、去噪声词。"""
    if not text:
        return ""
    s = _DASH_RE.sub("-", str(text))
    s = unicodedata.normalize("NFKC", s)
    s = _WS_RE.sub("", s)
    s = s.translate(_CHAR_MAP)
    for word in _NOISE_WORDS:
        s = s.replace(word, "")
    return s.lower()


def _bigrams(s: str) -> set[str]:
    return {s[i : i + 2] for i in range(len(s) - 1)}


def dice_similarity(a: str, b: str) -> float:
    """字符二元组 Dice 系数，适合中文地址这种没有分词的长串。"""
    A, B = _bigrams(a), _bigrams(b)
    if not A or not B:
        return 0.0
    return 2 * len(A & B) / (len(A) + len(B))


def address_anchor(address_short: str | None) -> str:
    """从地址简称里取建筑关键词，如「香港_葵星中心」→「葵星中心」。"""
    s = re.sub(r"^(香港|中国香港)[_－\-]?", "", address_short or "")
    return re.split(r"[_(（]", s)[0].strip()


def score_address(reg_normalized: str, address) -> tuple[float, float, bool]:
    """返回 (综合分, Dice 分, 建筑关键词是否命中)。"""
    base = dice_similarity(normalize_address(address.address1), reg_normalized)
    anchor = normalize_address(address_anchor(address.address_short))
    hit = bool(anchor and anchor in reg_normalized)
    return min(1.0, base + (ANCHOR_BONUS if hit else 0.0)), base, hit


def extract_seq(registered_address: str | None) -> str:
    """从注册地址尾部门牌号提取序号，如「...67-E號122室」→「122」。"""
    m = _SEQ_RE.search(registered_address or "")
    return m.group(1) if m else ""


def join_detail(address1: str | None, seq: str | None, address2: str | None) -> str:
    """与 app.schemas.address._join_detail 保持一致的拼接规则。"""
    return f"{address1 or ''} {seq or ''}{address2 or ''}".strip()


def duplicate_tail_warning(address, seq: str | None) -> str | None:
    """基础地址 address1 已自带尾号时，再拼 seq 会出现重复门牌号。"""
    if (
        address is not None
        and _TAIL_NUM_RE.search(address.address1 or "")
        and address.address2
        and seq
    ):
        return "该基础地址 address1 已带尾号，再拼 seq 会出现重复门牌号，建议清洗地址或把 seq 留空"
    return None


def build_suggestion(
    company,
    all_addresses: list,
    *,
    has_usage: bool,
    threshold: float = DEFAULT_THRESHOLD,
) -> dict:
    """为单个公司主体生成一条匹配建议（含可选地址清单），不产生任何写操作。"""
    registered = company.registered_address or ""
    reg_n = normalize_address(registered)
    pool = [a for a in all_addresses if a.country == company.region]

    scored: list[tuple[float, object]] = []
    for a in pool:
        score, _base, _hit = score_address(reg_n, a)
        scored.append((score, a))
    scored.sort(key=lambda x: (-x[0], x[1].id))

    options = [
        {
            "address_id": a.id,
            "address_short": a.address_short,
            "country": a.country,
            "score": round(score, 4),
        }
        for score, a in scored
    ]

    best_score, best = (scored[0] if scored else (0.0, None))
    if best_score >= threshold:
        decision = "high"
    elif best_score >= LOW_THRESHOLD:
        decision = "review"
    else:
        decision = "none"

    # 低分不给默认地址，避免误导；但 options 仍全部返回，允许人工改选
    chosen = best if decision != "none" else None
    seq = extract_seq(registered) if chosen is not None else ""

    return {
        "company_id": company.id,
        "company_name": company.company_name,
        "region": company.region,
        "registered_address": registered,
        "address_id": chosen.id if chosen is not None else None,
        "address_short": chosen.address_short if chosen is not None else None,
        "score": round(best_score, 4),
        "seq": seq,
        "detail_cn": join_detail(chosen.address1, seq, chosen.address2) if chosen else "",
        "detail_en": (
            join_detail(chosen.address1_en, seq, chosen.address2_en) if chosen else ""
        ),
        "decision": decision,
        "decision_label": DECISION_LABELS[decision],
        "has_usage": has_usage,
        "warning": duplicate_tail_warning(chosen, seq),
        "options": options,
    }
