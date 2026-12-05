"""货盘销售定价 API。

数据口径（与前端 demo 完全一致）：
- 定价行来源：basic_product_hp 中 is_series_default=1 的产品（每个系列默认产品）。
- 竞品来源：amz_asin_category → pro_dev_projects（分类名）→ datasrc_tool_spr_asin，
  按「产品分类名 = 货盘产品系列名」匹配；每个 ASIN 取一条（market+asin 唯一）。
  ★ 只显示已被「加入定价」的 ASIN（basic_product_hp_pricing_asin）。
- 佣金基数 = 售价 + 买家运费（免运费则运费 0），阶梯：前 200 按 15%，超出按 10%。
- 成本 = 采购价 + 对应尾程（旺季 peak_freight / 淡季 off_peak_freight / 跑水 water_freight），
  某口径尾程为空则该口径不可算。
- 常规利润 = 基数 − 佣金 − 成本；常规利润率 = 常规利润 ÷ 基数 × 100%。
- 新手口径（新手大礼包佣金全额返现，实付佣金 0）：新手利润 = 基数 − 成本；新手利润率 = 新手利润 ÷ 基数 × 100%。
- 广告费比率 / 退货比例可维护（落售价表），暂不参与利润计算（用户未给计算口径）。
- 免运费/运费、平台销售价、站点、广告费比率、退货比例均可维护，落在两张独立表。
"""

from decimal import Decimal, ROUND_HALF_UP

from fastapi import APIRouter, HTTPException, Query, status
from app.api.deps import DbSession, SuperUser
from app.models import ProductHP, ProductHPSeries
from app.models.new_product import NewProductProject, NewProductProjectImage
from app.models.product_hp_free_ship import ProductHpFreeShip
from app.models.product_hp_pricing_asin import ProductHpPricingAsin
from app.models.product_hp_sale_price import ProductHpSalePrice, DEFAULT_SITE
from app.schemas.hp_pricing import (
    CompetitorOut,
    FreeShipIn,
    JoinAsinIn,
    JoinedAsinOut,
    PricingRowOut,
    SalePriceIn,
    SaveOut,
)
from app.schemas.product_hp import ProductHpOut

router = APIRouter(tags=["货盘销售定价"])

Q2 = Decimal("0.01")


def _q(v: Decimal | None) -> Decimal | None:
    return None if v is None else v.quantize(Q2, rounding=ROUND_HALF_UP)


def _commission(base: Decimal | None) -> tuple[Decimal | None, Decimal | None]:
    """返回 (佣金, 基数)；基数 = 售价 + 运费。"""
    if base is None or base <= 0:
        return None, None
    if base <= 200:
        return _q(base * Decimal("0.15")), base
    return _q(Decimal("200") * Decimal("0.15") + (base - 200) * Decimal("0.10")), base


def _calc(base: Decimal | None, commission: Decimal | None, purchase: Decimal | None,
          legs: dict[str, Decimal | None]) -> dict:
    """算成本/常规利润/常规利润率 + 新手利润/新手利润率 三口径。

    常规：利润 = 基数 − 佣金 − 成本；新手：佣金全额返现实付 0，利润 = 基数 − 成本。
    """
    out = {
        "base": _q(base), "commission": _q(commission),
        "cost_peak": None, "cost_off": None, "cost_water": None,
        "profit_peak": None, "profit_off": None, "profit_water": None,
        "rate_peak": None, "rate_off": None, "rate_water": None,
        "newbie_profit_peak": None, "newbie_profit_off": None, "newbie_profit_water": None,
        "newbie_rate_peak": None, "newbie_rate_off": None, "newbie_rate_water": None,
    }
    for key, leg in (("peak", "peak"), ("off", "off"), ("water", "water")):
        lv = legs.get(leg)
        if lv is None or base is None or purchase is None:
            continue
        cost = purchase + lv
        out[f"cost_{key}"] = _q(cost)
        # 成本在 base/purchase 齐备时即可算（即便无佣金）
        if base <= 0:
            continue
        # 新手利润：佣金全额返现（实付 0）
        nb_profit = base - cost
        out[f"newbie_profit_{key}"] = _q(nb_profit)
        out[f"newbie_rate_{key}"] = _q(nb_profit / base * 100)
        # 常规利润：扣全额佣金
        if commission is not None:
            profit = base - commission - cost
            out[f"profit_{key}"] = _q(profit)
            out[f"rate_{key}"] = _q(profit / base * 100)
    return out


def _num(v):
    if v is None:
        return None
    if isinstance(v, Decimal):
        return v
    try:
        return Decimal(str(v))
    except Exception:
        return None


@router.get("/product-hp-pricing/list", response_model=list[PricingRowOut],
            summary="货盘销售定价列表（含竞品匹配与计算）")
def list_pricing(
    db: DbSession,
    _: SuperUser,
    site: str = Query(DEFAULT_SITE, description="站点筛选，默认 US"),
    keyword: str | None = Query(None, description="编码/名称/系列 模糊搜索"),
) -> list[PricingRowOut]:
    # 1. 默认货盘产品（带系列名、分类名）
    rows = (
        db.query(ProductHP)
        .outerjoin(ProductHPSeries, ProductHP.series_id == ProductHPSeries.id)
        .filter(ProductHP.is_series_default.is_(True))
        .order_by(ProductHPSeries.sort, ProductHPSeries.name, ProductHP.code)
        .all()
    )
    if keyword:
        like = f"%{keyword}%"
        rows = [r for r in rows if like.strip("%") in (r.code or "")
                or like.strip("%") in (r.name or "")
                or like.strip("%") in ((r.series_info.name if r.series_info else "") or "")]

    hp_ids = [r.id for r in rows]
    series_names = [r.series_info.name for r in rows if r.series_info and r.series_info.name]
    if not hp_ids:
        return []

    # 2. 定价配置（按 hp_id + site）
    prices = {
        p.hp_id: p for p in db.query(ProductHpSalePrice)
        .filter(ProductHpSalePrice.hp_id.in_(hp_ids), ProductHpSalePrice.site == site).all()
    }

    # 2.2 产品系列封面图：维护在产品分类（pro_dev_projects.name = 系列名），is_cover=1
    cover_by_name: dict[str, int] = {}
    if series_names:
        for name, image_id in (
            db.query(NewProductProject.name, NewProductProjectImage.id)
            .join(NewProductProjectImage, NewProductProjectImage.project_id == NewProductProject.id)
            .filter(NewProductProject.name.in_(series_names),
                    NewProductProjectImage.is_cover.is_(True))
            .order_by(NewProductProjectImage.id)
            .all()
        ):
            cover_by_name.setdefault(name, image_id)

    # 2.5 已加入定价的 ASIN 集合：只有这些才显示（★ 过滤核心）
    joined_asins = {j.asin for j in db.query(ProductHpPricingAsin).all()}

    # 3. 竞品（按产品分类名 = 系列名）去重：market+asin 一条
    comp_by_cat: dict[str, list[dict]] = {}
    if series_names and joined_asins:
        from sqlalchemy import text as _text
        conn = db.connection()
        # 每个分类取最新一条快照（按 updated_at desc），再按 asin 去重
        placeholders = ",".join([f":n{i}" for i in range(len(series_names))])
        sql_text = _text(f"""
            SELECT p.name AS cat, a.asin, a.brand, a.price, a.monthly_sales AS sales,
                   a.rating, a.rating_count AS reviews, a.category_small AS small, a.market,
                   a.category_large AS category_large, a.category_large_bsr AS category_large_bsr,
                   a.category_small AS category_small, a.category_small_bsr AS category_small_bsr
            FROM pro_dev_projects p
            JOIN amz_asin_category sc ON sc.category_id = p.id
            JOIN datasrc_tool_spr_asin a ON a.market = sc.market AND a.asin = sc.asin
            WHERE p.name IN ({placeholders})
            ORDER BY p.name, a.asin, a.updated_at DESC
        """)
        params = {f"n{i}": name for i, name in enumerate(series_names)}
        seen = set()
        for rec in conn.execute(sql_text, params).mappings().all():
            # ★ 只保留已加入定价的 ASIN
            if rec["asin"] not in joined_asins:
                continue
            key = (rec["cat"], rec["asin"], rec["market"])
            if key in seen:
                continue
            seen.add(key)
            comp_by_cat.setdefault(rec["cat"], []).append(dict(rec))

    # 4. 竞品免运费配置
    all_asins = {c["asin"] for lst in comp_by_cat.values() for c in lst}
    free_map = {}
    if all_asins:
        asin_list = list(all_asins)
        # 分块避免 IN 过多
        for i in range(0, len(asin_list), 500):
            chunk = asin_list[i:i + 500]
            for f in db.query(ProductHpFreeShip).filter(
                ProductHpFreeShip.asin.in_(chunk), ProductHpFreeShip.site == site
            ).all():
                free_map[(f.asin, f.site)] = f

    result: list[PricingRowOut] = []
    for r in rows:
        p = prices.get(r.id)
        price = _num(p.platform_price) if p else None
        free = bool(p.free_ship) if p else False
        freight = _num(p.freight) if p and not free else Decimal("0")
        base = (price + (freight or Decimal("0"))) if price is not None else None
        comm, base2 = _commission(base)
        legs = {
            "peak": _num(r.peak_freight),
            "off": _num(r.off_peak_freight),
            "water": _num(r.water_freight),
        }
        calc = _calc(base2, comm, _num(r.purchase_price), legs)
        cat_name = r.series_info.name if r.series_info else None
        comp_out: list[CompetitorOut] = []
        for c in comp_by_cat.get(cat_name or "", []):
            cf = free_map.get((c["asin"], site))
            c_free = bool(cf.free_ship) if cf else False
            c_freight = _num(cf.freight) if cf and not c_free else Decimal("0")
            c_price = _num(c["price"])
            c_base = (c_price + (c_freight or Decimal("0"))) if c_price is not None else None
            c_comm, c_base2 = _commission(c_base)
            c_calc = _calc(c_base2, c_comm, _num(r.purchase_price), legs)
            comp_out.append(CompetitorOut(
                asin=c["asin"], cat=cat_name, brand=c["brand"],
                price=c_price, sales=c["sales"], rating=_num(c["rating"]),
                reviews=c["reviews"], small=c["small"], market=c["market"],
                category_large=c["category_large"], category_large_bsr=c["category_large_bsr"],
                category_small=c["category_small"], category_small_bsr=c["category_small_bsr"],
                free_ship=c_free, freight=_q(c_freight),
                **{k: c_calc[k] for k in (
                    "base", "cost_peak", "cost_off", "cost_water", "commission",
                    "profit_peak", "profit_off", "profit_water",
                    "rate_peak", "rate_off", "rate_water",
                    "newbie_profit_peak", "newbie_profit_off", "newbie_profit_water",
                    "newbie_rate_peak", "newbie_rate_off", "newbie_rate_water")},
            ))
        cat_name = r.category.name if r.category else None
        result.append(PricingRowOut(
            product=ProductHpOut.model_validate(r, from_attributes=True),
            series_name=(r.series_info.name if r.series_info else None),
            series_image_id=cover_by_name.get(r.series_info.name) if r.series_info else None,
            cat_name=cat_name,
            site=site, platform_price=_q(price), free_ship=free, freight=_q(freight),
            ad_rate=_q(_num(p.ad_rate)) if p else None,
            return_rate=_q(_num(p.return_rate)) if p else None,
            **{k: calc[k] for k in (
                "base", "commission", "cost_peak", "cost_off", "cost_water",
                "profit_peak", "profit_off", "profit_water",
                "rate_peak", "rate_off", "rate_water",
                "newbie_profit_peak", "newbie_profit_off", "newbie_profit_water",
                "newbie_rate_peak", "newbie_rate_off", "newbie_rate_water")},
            competitors=comp_out,
        ))
    return result


@router.get("/product-hp-pricing/joined-asins", response_model=list[JoinedAsinOut],
            summary="已加入定价的 ASIN 列表")
def list_joined_asins(db: DbSession, _: SuperUser) -> list[JoinedAsinOut]:
    rows = db.query(ProductHpPricingAsin).order_by(ProductHpPricingAsin.created_at.desc()).all()
    return [JoinedAsinOut.model_validate(r, from_attributes=True) for r in rows]


@router.post("/product-hp-pricing/join-asin", response_model=JoinedAsinOut,
             summary="加入定价（记录 ASIN）")
def join_asin(payload: JoinAsinIn, db: DbSession, _: SuperUser) -> JoinedAsinOut:
    row = (db.query(ProductHpPricingAsin)
           .filter(ProductHpPricingAsin.asin == payload.asin,
                   ProductHpPricingAsin.market == payload.market).first())
    if not row:
        row = ProductHpPricingAsin(
            asin=payload.asin, market=payload.market, category_name=payload.category_name,
        )
        db.add(row)
        db.commit()
        db.refresh(row)
    return JoinedAsinOut.model_validate(row, from_attributes=True)


@router.delete("/product-hp-pricing/join-asin", response_model=SaveOut,
               summary="移出定价（删除 ASIN 记录）")
def unjoin_asin(
    db: DbSession,
    _: SuperUser,
    asin: str = Query(..., description="竞品 ASIN"),
    market: str = Query(DEFAULT_SITE, description="站点"),
) -> SaveOut:
    db.query(ProductHpPricingAsin).filter(
        ProductHpPricingAsin.asin == asin,
        ProductHpPricingAsin.market == market,
    ).delete(synchronize_session=False)
    db.commit()
    return SaveOut()


@router.put("/product-hp-pricing/sale-price", response_model=SaveOut,
            summary="维护货盘售价/站点/免运费/运费")
def save_sale_price(payload: SalePriceIn, db: DbSession, _: SuperUser) -> SaveOut:
    hp = db.query(ProductHP).filter(ProductHP.id == payload.hp_id).first()
    if not hp:
        raise HTTPException(status_code=404, detail="货盘产品不存在")
    row = (db.query(ProductHpSalePrice)
           .filter(ProductHpSalePrice.hp_id == payload.hp_id,
                   ProductHpSalePrice.site == payload.site).first())
    if not row:
        row = ProductHpSalePrice(hp_id=payload.hp_id, site=payload.site)
        db.add(row)
    row.platform_price = payload.platform_price
    row.free_ship = payload.free_ship
    row.freight = None if payload.free_ship else payload.freight
    row.ad_rate = payload.ad_rate
    row.return_rate = payload.return_rate
    db.commit()
    return SaveOut()


@router.put("/product-hp-pricing/free-ship", response_model=SaveOut,
            summary="维护竞品 ASIN 免运费/运费")
def save_free_ship(payload: FreeShipIn, db: DbSession, _: SuperUser) -> SaveOut:
    row = (db.query(ProductHpFreeShip)
           .filter(ProductHpFreeShip.asin == payload.asin,
                   ProductHpFreeShip.site == payload.site).first())
    if not row:
        row = ProductHpFreeShip(asin=payload.asin, site=payload.site)
        db.add(row)
    row.free_ship = payload.free_ship
    row.freight = None if payload.free_ship else payload.freight
    db.commit()
    return SaveOut()
