"""亚马逊 FBA 费用试算：规格指纹与幂等入库。

尺寸重量按页面原样存（不排序、不换算单位），dim_unit / weight_unit 记录页面原单位；
归一化只用于生成 dim_key 指纹，用于「同一物理规格」去重与后续分组统计。
"""

import hashlib
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy.orm import Session

from app.models.amazon_fee_quote import (
    AmazonFeeQuote,
    AmazonFeeQuoteItem,
    AmazonFbmOffer,
    AmazonListing,
)
from app.schemas.amazon_fee_quote import FeeQuoteIn

LENGTH_TO_CM = {
    "centimeters": Decimal("1"),
    "centimeter": Decimal("1"),
    "cm": Decimal("1"),
    "厘米": Decimal("1"),
    "millimeters": Decimal("0.1"),
    "millimeter": Decimal("0.1"),
    "mm": Decimal("0.1"),
    "毫米": Decimal("0.1"),
    "meters": Decimal("100"),
    "meter": Decimal("100"),
    "m": Decimal("100"),
    "米": Decimal("100"),
    "inches": Decimal("2.54"),
    "inch": Decimal("2.54"),
    "in": Decimal("2.54"),
    "英寸": Decimal("2.54"),
    "feet": Decimal("30.48"),
    "foot": Decimal("30.48"),
    "ft": Decimal("30.48"),
    "英尺": Decimal("30.48"),
}

WEIGHT_TO_KG = {
    "kilograms": Decimal("1"),
    "kilogram": Decimal("1"),
    "kg": Decimal("1"),
    "千克": Decimal("1"),
    "公斤": Decimal("1"),
    "grams": Decimal("0.001"),
    "gram": Decimal("0.001"),
    "g": Decimal("0.001"),
    "克": Decimal("0.001"),
    "pounds": Decimal("0.45359237"),
    "pound": Decimal("0.45359237"),
    "lb": Decimal("0.45359237"),
    "lbs": Decimal("0.45359237"),
    "磅": Decimal("0.45359237"),
    "ounces": Decimal("0.028349523"),
    "ounce": Decimal("0.028349523"),
    "oz": Decimal("0.028349523"),
    "盎司": Decimal("0.028349523"),
}

Q2 = Decimal("0.01")
Q3 = Decimal("0.001")
Q4 = Decimal("0.0001")


def _factor(table: dict, unit: str, kind: str) -> Decimal:
    key = (unit or "").strip().lower()
    if key not in table:
        raise ValueError(
            f"不认识的{kind}单位：{unit}，支持 {sorted(set(table))}"
        )
    return table[key]


def normalize_spec(
    length: Decimal,
    width: Decimal,
    height: Decimal,
    dim_unit: str,
    weight: Decimal,
    weight_unit: str,
) -> tuple[str, Decimal, Decimal, Decimal, Decimal]:
    """返回 (dim_key, 长, 宽, 高, 重量)，尺寸已按降序且统一为 cm/kg。"""
    f_len = _factor(LENGTH_TO_CM, dim_unit, "尺寸")
    f_wt = _factor(WEIGHT_TO_KG, weight_unit, "重量")

    sides = sorted(
        [
            (Decimal(length) * f_len).quantize(Q2, ROUND_HALF_UP),
            (Decimal(width) * f_len).quantize(Q2, ROUND_HALF_UP),
            (Decimal(height) * f_len).quantize(Q2, ROUND_HALF_UP),
        ],
        reverse=True,
    )
    kg = (Decimal(weight) * f_wt).quantize(Q3, ROUND_HALF_UP)

    a, b, c = sides
    src = f"{a:.2f}x{b:.2f}x{c:.2f}cm|{kg:.3f}kg"
    dim_key = hashlib.sha256(src.encode("utf-8")).hexdigest()[:32]
    return dim_key, a, b, c, kg


def upsert_quote(db: Session, payload: FeeQuoteIn) -> tuple[str, AmazonFeeQuote]:
    """按唯一键写入一次试算，返回 (created/updated/unchanged, quote)。

    FBA：写 Core 9 项费用明细；FBM：写推荐报价详情（商品价格/运费/发货地/卖方），
    不写费用明细。两条路径共用主表与唯一键，按 fulfillment_type 分流。
    """
    is_fbm = payload.fulfillment_type == "FBM"
    items_in = [i for i in payload.items if i.is_afn is not False]
    if not is_fbm and not items_in:
        raise ValueError("没有可用的亚马逊物流费用项（isafn=true）")
    if is_fbm and payload.fbm_offer is None:
        raise ValueError("FBM 必须提供推荐报价详情 fbm_offer")

    # dim_key 由归一化后的规格算（保证 21.90cm 与 8.62in 落到同一指纹）
    dim_key = normalize_spec(
        payload.length,
        payload.width,
        payload.height,
        payload.dim_unit,
        payload.weight,
        payload.weight_unit,
    )[0]

    # 入库值保持页面原样：字段顺序、数值、单位都不动
    raw_len = Decimal(payload.length).quantize(Q4, ROUND_HALF_UP)
    raw_wid = Decimal(payload.width).quantize(Q4, ROUND_HALF_UP)
    raw_hgt = Decimal(payload.height).quantize(Q4, ROUND_HALF_UP)
    raw_wt = Decimal(payload.weight).quantize(Q4, ROUND_HALF_UP)
    raw_dim_unit = (payload.dim_unit or "").strip()
    raw_wt_unit = (payload.weight_unit or "").strip()

    listing = (
        db.query(AmazonListing)
        .filter(AmazonListing.site == payload.site, AmazonListing.asin == payload.asin)
        .first()
    )
    if not listing:
        listing = AmazonListing(site=payload.site, asin=payload.asin)
        db.add(listing)
        db.flush()
    if payload.msku:
        listing.msku = payload.msku
    if payload.fnsku:
        listing.fnsku = payload.fnsku
    if payload.product_id:
        listing.product_id = payload.product_id

    quote = (
        db.query(AmazonFeeQuote)
        .filter(
            AmazonFeeQuote.site == payload.site,
            AmazonFeeQuote.asin == payload.asin,
            AmazonFeeQuote.season_code == payload.season_code,
            AmazonFeeQuote.program == payload.program,
            AmazonFeeQuote.dim_key == dim_key,
            AmazonFeeQuote.item_price == Decimal(payload.item_price),
        )
        .first()
    )

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    status = "created"

    if quote:
        status = "unchanged"
        if is_fbm:
            of = payload.fbm_offer
            offer = quote.fbm_offer
            _values = dict(
                site=payload.site,
                asin=payload.asin,
                currency=payload.currency,
                item_price=Decimal(of.item_price).quantize(Q2, ROUND_HALF_UP),
                shipping_fee=Decimal(of.shipping_fee).quantize(Q2, ROUND_HALF_UP),
                ship_from=of.ship_from,
                seller_name=of.seller_name,
                raw_attrs=payload.raw_attrs,
            )
            if offer is None:
                db.add(AmazonFbmOffer(quote_id=quote.id, captured_at=datetime.now(), **_values))
                status = "updated"
            else:
                for _k, _v in _values.items():
                    if getattr(offer, _k) != _v:
                        setattr(offer, _k, _v)
                        status = "updated"
                offer.captured_at = datetime.now()
        else:
            existing = {i.fee_code: i for i in quote.items}
            for it in items_in:
                amount = Decimal(it.amount).quantize(Q2, ROUND_HALF_UP)
                row = existing.get(it.fee_code)
                if row is None:
                    db.add(
                        AmazonFeeQuoteItem(
                            quote_id=quote.id,
                            fee_code=it.fee_code,
                            amount=amount,
                            currency=payload.currency,
                            is_peak=it.is_peak,
                            amount_history=[{"at": now, "amount": str(amount)}],
                        )
                    )
                    status = "updated"
                elif Decimal(row.amount) != amount:
                    history = list(row.amount_history or [])
                    history.append({"at": now, "amount": str(amount)})
                    row.amount_history = history
                    row.amount = amount
                    row.is_peak = it.is_peak
                    status = "updated"
        quote.length = raw_len
        quote.width = raw_wid
        quote.height = raw_hgt
        quote.dim_unit = raw_dim_unit
        quote.weight = raw_wt
        quote.weight_unit = raw_wt_unit
        quote.last_captured_at = datetime.now()
        quote.product_group = payload.product_group or quote.product_group
        quote.raw_attrs = payload.raw_attrs or quote.raw_attrs
        if payload.product_id and not quote.product_id:
            quote.product_id = payload.product_id
        db.commit()
        db.refresh(quote)
        return status, quote

    quote = AmazonFeeQuote(
        listing_id=listing.id,
        site=payload.site,
        asin=payload.asin,
        season_code=payload.season_code,
        program=payload.program,
        fulfillment_type=payload.fulfillment_type,
        item_price=Decimal(payload.item_price).quantize(Q2, ROUND_HALF_UP),
        currency=payload.currency,
        dim_key=dim_key,
        length=raw_len,
        width=raw_wid,
        height=raw_hgt,
        dim_unit=raw_dim_unit,
        weight=raw_wt,
        weight_unit=raw_wt_unit,
        product_group=payload.product_group,
        product_id=payload.product_id or listing.product_id,
        source=payload.source,
        raw_attrs=payload.raw_attrs,
    )
    db.add(quote)
    db.flush()

    if is_fbm:
        of = payload.fbm_offer
        db.add(
            AmazonFbmOffer(
                quote_id=quote.id,
                site=payload.site,
                asin=payload.asin,
                currency=payload.currency,
                item_price=Decimal(of.item_price).quantize(Q2, ROUND_HALF_UP),
                shipping_fee=Decimal(of.shipping_fee).quantize(Q2, ROUND_HALF_UP),
                ship_from=of.ship_from,
                seller_name=of.seller_name,
                raw_attrs=payload.raw_attrs,
                captured_at=datetime.now(),
            )
        )
    else:
        for it in items_in:
            amount = Decimal(it.amount).quantize(Q2, ROUND_HALF_UP)
            db.add(
                AmazonFeeQuoteItem(
                    quote_id=quote.id,
                    fee_code=it.fee_code,
                    amount=amount,
                    currency=payload.currency,
                    is_peak=it.is_peak,
                    amount_history=[{"at": now, "amount": str(amount)}],
                )
            )

    db.commit()
    db.refresh(quote)
    return status, quote
