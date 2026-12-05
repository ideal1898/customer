"""货盘产品 API：基于独立表 basic_product_hp 的增删改查。

与产品管理（basic_products）相互独立：
- 分类取独立的 /product-hp-categories，与产品管理的 /product-categories 彻底分开；
- 支持按供应商筛选：经 basic_product_hp_catgory_supplier 反查该供应商关联的分类集合；
- 不实现组合明细 / 线上来源链接，避免引入额外数据表。
"""

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import or_, select

from app.api.deps import DbSession, SuperUser
from app.models import (
    ProductHP,
    ProductHPCategory,
    ProductHPCategorySupplier,
    ProductHPGroup,
    ProductHPPackage,
    ProductHPSeries,
    ProductHpPdfRule,
    ProductHpPdfRuleDef,
    ProductHPWaterFreightRule,
)
from app.schemas.product_hp import (
    PDF_FIELDS,
    ApplySeriesDefaultCostIn,
    ApplySeriesDefaultCostOut,
    CancelSeriesDefaultIn,
    CancelSeriesDefaultOut,
    BatchAssignIn,
    BatchAssignOut,
    BatchWaterFreightIn,
    BatchWaterFreightOut,
    WaterFreightRuleIn,
    WaterFreightRuleOut,
    PdfIngestBatchIn,
    PdfIngestBatchOut,
    PdfIngestRowOut,
    PdfParseBatchOut,
    PdfParseItem,
    PdfRuleBindIn,
    PdfRuleBindingOut,
    PdfRuleBindingsSaveIn,
    PdfRuleBindingsSaveOut,
    PdfRuleFormat,
    PdfRuleManageItem,
    PdfRuleOption,
    PdfRulePromptOut,
    PdfRuleUpdateIn,
    PdfSampleOut,
    ProductHpCreate,
    ProductHpOut,
    ProductHpUpdate,
)
from app.services.product_hp_pdf import (
    PdfParseError,
    extract_text,
    list_rule_options,
    parse_folder_path,
    parse_pdf,
)

router = APIRouter(tags=["货盘产品"])

MAX_PDF_BYTES = 10 * 1024 * 1024   # 单文件 10MB
MAX_PDF_FILES = 50                 # 单批 50 个


def _check_code_unique(db: DbSession, code: str, exclude_id: int | None = None) -> None:
    query = db.query(ProductHP).filter(ProductHP.code == code)
    if exclude_id is not None:
        query = query.filter(ProductHP.id != exclude_id)
    if db.query(query.exists()).scalar():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="货盘产品编码已存在")


def _get_or_404(db: DbSession, hp_id: int) -> ProductHP:
    row = db.get(ProductHP, hp_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="货盘产品不存在")
    return row


def _check_category(db: DbSession, category_id: int | None) -> None:
    if category_id is not None and db.get(ProductHPCategory, category_id) is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="产品类别不存在")


def _check_series(db: DbSession, series_id: int | None) -> None:
    if series_id is not None and db.get(ProductHPSeries, series_id) is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="产品系列不存在")


def _check_group(db: DbSession, group_id: int | None) -> None:
    if group_id is not None and db.get(ProductHPGroup, group_id) is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="产品分组不存在")


_PACKAGE_FIELDS = [
    "package_name",
    "package_size_length_cm", "package_size_length_inch",
    "package_size_width_cm", "package_size_width_inch",
    "package_size_height_cm", "package_size_height_inch",
    "net_weight_kg", "net_weight_lbs", "gross_weight_kg", "gross_weight_lbs",
]


def _replace_packages(db: DbSession, product_id: int, packages: list) -> None:
    """按产品全量替换包裹明细：先删后插，保证重复导入幂等。"""
    db.query(ProductHPPackage).filter(ProductHPPackage.product_id == product_id).delete(
        synchronize_session=False
    )
    for item in packages:
        data = item.model_dump() if hasattr(item, "model_dump") else dict(item)
        row = ProductHPPackage(product_id=product_id, package_no=data["package_no"])
        for key in _PACKAGE_FIELDS:
            setattr(row, key, data.get(key))
        db.add(row)
    db.flush()


def _sync_package1_mirror(target: ProductHP, packages: list) -> None:
    """把包裹1 的尺寸/净重/毛重同步回主表旧列（兼容老接口与旧页面）。"""
    if not packages:
        return
    first = packages[0]
    data = first.model_dump() if hasattr(first, "model_dump") else dict(first)
    for key in _PACKAGE_FIELDS:
        if hasattr(target, key):
            setattr(target, key, data.get(key))


def _out(row: ProductHP) -> ProductHpOut:
    data = ProductHpOut.model_validate(row)
    data.category_name = row.category.name if row.category else None
    data.series_name = row.series_info.name if row.series_info else None
    data.group_name = row.group_info.name if row.group_info else None
    return data


def _load_spec_keys(db, supplier_id: int | None) -> list[str]:
    """从规则表读该供应商启用的规则 key（按 priority 升序）。未登记返回空列表。"""
    if not supplier_id:
        return []
    rows = (
        db.query(ProductHpPdfRule)
        .filter(
            ProductHpPdfRule.supplier_id == supplier_id,
            ProductHpPdfRule.is_active.is_(True),
        )
        .order_by(ProductHpPdfRule.priority, ProductHpPdfRule.id)
        .all()
    )
    return [r.rule_key for r in rows]


@router.post(
    "/product-hp/parse-pdf-batch",
    response_model=PdfParseBatchOut,
    summary="批量解析货盘PDF（预览，不入库）",
)
def parse_pdf_batch(
    _: SuperUser,
    files: list[UploadFile] = File(..., description="一批 PDF，最多 50 个"),
    supplier_id: int | None = Form(None, description="供应商ID，从规则表读绑定规则"),
    folder_paths: str | None = Form(None, description="JSON 数组：与 files 顺序对应的文件夹相对路径"),
    rule_keys: str | None = Form(None, description="JSON 数组：人工指定规则集重解析（覆盖表里绑定）"),
) -> PdfParseBatchOut:
    import json

    if not files:
        raise HTTPException(status_code=400, detail="请至少上传一个 PDF")
    if len(files) > MAX_PDF_FILES:
        raise HTTPException(status_code=413, detail=f"单次最多 {MAX_PDF_FILES} 个 PDF")
    paths: list[str] = []
    if folder_paths:
        try:
            parsed = json.loads(folder_paths)
            if isinstance(parsed, list):
                paths = [str(x) for x in parsed]
        except (ValueError, TypeError):
            paths = []

    # 规则集：优先用人工指定（分错时手动切换重解析），否则从规则表读绑定
    if rule_keys:
        try:
            override = json.loads(rule_keys)
            spec_keys = [str(x) for x in override] if isinstance(override, list) else []
        except (ValueError, TypeError):
            spec_keys = []
    else:
        # 由下方用真实 db session 统一加载，此处仅占位
        spec_keys = []

    from app.db.session import SessionLocal
    own = SessionLocal()
    try:
        spec_keys = _load_spec_keys(own, supplier_id) if not rule_keys else spec_keys
        items: list[PdfParseItem] = []
        for idx, upload in enumerate(files):
            data = upload.file.read(MAX_PDF_BYTES + 1)
            filename = upload.filename or f"file_{idx + 1}.pdf"
            folder = paths[idx] if idx < len(paths) else ""
            if len(data) > MAX_PDF_BYTES:
                items.append(PdfParseItem(
                    filename=filename, folder_path=folder, series="", code="",
                    status="error", error_code="FILE_TOO_LARGE",
                    human_text="PDF 超过 10MB 限制，未解析。", ai_prompt="请拆分或压缩该 PDF 后重试。",
                ))
                continue
            try:
                meta = parse_folder_path(folder)
                fields, blanks, fmt_label = parse_pdf(data, filename, folder, supplier_id, spec_keys)
                # 路径信息覆盖进 fields（series 可人工改，这里先给路径识别值）
                fields["series"] = meta["series"]
                fields["purchase_price"] = meta["purchase_price"]
                fields["freight"] = meta["freight"]
                fields["currency"] = "USD"
                exists = False
                if meta["code"]:
                    exists = db_code_exists(own, meta["code"])
                items.append(PdfParseItem(
                    filename=filename, folder_path=folder,
                    series=meta["series"], code=meta["code"],
                    purchase_price=meta["purchase_price"], freight=meta["freight"],
                    currency="USD", status="ok", exists_in_db=exists,
                    fields=fields, blanks=blanks, rule_name=fmt_label,
                ))
            except PdfParseError as exc:
                detail = exc.as_detail()
                meta = parse_folder_path(folder)
                items.append(PdfParseItem(
                    filename=filename, folder_path=folder,
                    series=meta["series"], code=meta["code"],
                    status="error", error_code=exc.code,
                    human_text=detail["human_text"], ai_prompt=detail["ai_prompt"],
                    raw_excerpt=detail["raw_excerpt"],
                ))
            except (RuntimeError, ValueError) as exc:
                items.append(PdfParseItem(
                    filename=filename, folder_path=folder, series="", code="",
                    status="error", error_code="PDF_READ_ERROR",
                    human_text=f"PDF 读取失败：{exc}", ai_prompt=f"PDF 读取失败：{exc}\n请确认文件未加密、非损坏。",
                ))

        ok = sum(1 for it in items if it.status == "ok")
        return PdfParseBatchOut(total=len(items), ok=ok, failed=len(items) - ok, items=items)
    finally:
        own.close()


def db_code_exists(db, code: str) -> bool:
    """判断编码是否已存在（供 parse 预览标注 新增/更新）。worktree 无 db 时用独立会话。"""
    from app.db.session import SessionLocal
    own = db is None
    sess = SessionLocal() if own else db
    try:
        return sess.query(ProductHP).filter(ProductHP.code == code).first() is not None
    finally:
        if own:
            sess.close()


# ---- PDF 规则绑定接口（规则表 basic_product_hp_sup_pdfrule） ----

@router.get(
    "/product-hp/pdf-rule-options",
    response_model=list[PdfRuleOption],
    summary="规则库选项（供应商档案绑定用）",
)
def list_pdf_rule_options(db: DbSession, _: SuperUser) -> list[PdfRuleOption]:
    from app.models import Supplier
    # 规则独占：查每条规则当前被哪家供应商占用（取首个占用者）
    occupied: dict[str, tuple[int, str]] = {}
    for r in db.query(ProductHpPdfRule).all():
        if r.rule_key not in occupied:
            sup = db.get(Supplier, r.supplier_id)
            occupied[r.rule_key] = (r.supplier_id, sup.name if sup else f"供应商#{r.supplier_id}")
    result = []
    for opt in list_rule_options():
        bound_id, bound_name = occupied.get(opt["rule_key"], (None, None))
        result.append(PdfRuleOption(
            **opt,
            bound_supplier_id=bound_id,
            bound_supplier_name=bound_name,
        ))
    return result


@router.get(
    "/product-hp/pdf-rules",
    response_model=list[PdfRuleBindingOut],
    summary="查某供应商已绑定的 PDF 规则",
)
def list_pdf_rules(
    db: DbSession,
    _: SuperUser,
    supplier_id: int = Query(..., gt=0, description="供应商ID"),
) -> list[PdfRuleBindingOut]:
    rows = (
        db.query(ProductHpPdfRule)
        .filter(ProductHpPdfRule.supplier_id == supplier_id)
        .order_by(ProductHpPdfRule.priority, ProductHpPdfRule.id)
        .all()
    )
    return [PdfRuleBindingOut.model_validate(r) for r in rows]


@router.put(
    "/product-hp/pdf-rules",
    response_model=PdfRuleBindingsSaveOut,
    summary="整单保存某供应商的 PDF 规则绑定（回写 supplier_id）",
)
def save_pdf_rules(
    payload: PdfRuleBindingsSaveIn,
    db: DbSession,
    _: SuperUser,
) -> PdfRuleBindingsSaveOut:
    from app.models import Supplier
    if db.get(Supplier, payload.supplier_id) is None:
        raise HTTPException(status_code=400, detail="供应商不存在")

    # 独占校验：规则一旦被某供应商绑定，其他供应商不得引用（自己的旧绑定不算占用）
    submitted_keys = {r.rule_key for r in payload.rules}
    if submitted_keys:
        conflicts = (
            db.query(ProductHpPdfRule)
            .filter(
                ProductHpPdfRule.rule_key.in_(submitted_keys),
                ProductHpPdfRule.supplier_id != payload.supplier_id,
            )
            .all()
        )
        if conflicts:
            conflict = conflicts[0]
            sup = db.get(Supplier, conflict.supplier_id)
            owner = sup.name if sup else f"供应商#{conflict.supplier_id}"
            raise HTTPException(
                status_code=409,
                detail=f"规则「{conflict.rule_name or conflict.rule_key}」已被供应商「{owner}」占用，不能重复绑定（一条规则仅允许一家供应商使用）",
            )

    # 先删该供应商旧绑定，再按提交列表插入（实现勾选变更与优先级重排）
    db.query(ProductHpPdfRule).filter(
        ProductHpPdfRule.supplier_id == payload.supplier_id
    ).delete(synchronize_session=False)
    # 按前端下拉勾选顺序保存：序号即优先级，勾选即启用；去重 rule_key
    seen: set[str] = set()
    saved = 0
    for priority, r in enumerate(payload.rules):
        if r.rule_key in seen:
            continue
        seen.add(r.rule_key)
        db.add(ProductHpPdfRule(
            supplier_id=payload.supplier_id,
            rule_key=r.rule_key,
            rule_name=r.rule_name,
            priority=priority,
            is_active=True,
            rule_card=r.rule_card,
            sample_excerpt=r.sample_excerpt,
            remark=r.remark,
        ))
        saved += 1
    db.commit()
    return PdfRuleBindingsSaveOut(supplier_id=payload.supplier_id, saved=saved)


# ---- 产品 PDF 解析规则管理（采购管理页） ----
# 规则本体（正则/换算）在代码里；本页只管「规则名 / 规则卡 / 占用 / 提示词」。
# 规则卡默认值来自代码，绑定后存进规则表；已存库的值优先。

DEFAULT_RULE_META: dict[str, dict] = {
    "sofa_common": {
        "rule_card": (
            "【规则名】沙发厂通用(自动识别)\n"
            "【指纹】PDF 文字含「产品尺寸」+「产品承重」，且尺寸为两种写法之一：\n"
            "  ① 行式星号：产品尺寸：225*78*77.5cm（公制 cm）\n"
            "  ② 双单位括号：产品尺寸：83.5 × 31.5 × 35 inch（213 × 81 × 90 cm）\n"
            "【字段定位】产品尺寸/包装尺寸拆长宽高各双单位；净重/毛重/承重 kg 与 lbs\n"
            "【换算】1 inch = 2.54 cm；1 KG = 2.20462 LBS\n"
            "【路径】series=路径首段型号；采购价/运费=括号「产品409+运费147」；code=最末 file 目录父文件夹名\n"
            "【读不到】返回 None 写 NULL，不阻断\n"
            "【不覆盖】P87 中英双语表格（报 STRUCTURE_CHANGED）"
        ),
        "sample_excerpt": (
            "产品尺寸：225*78*77.5cm\n"
            "产品包装尺寸：175*65*45cm\n"
            "产品净重：51.35 KG\n"
            "产品毛重：56.35KG\n"
            "产品承重：750LBS\n\n"
            "—— 或 ——\n\n"
            "产品尺寸：83.5 × 31.5 × 35 inch（213 × 81 × 90 cm）\n"
            "产品毛重：55 KG\n"
            "产品承重：750 LBS（约340 KG）"
        ),
        "formats": [
            {"label": "行式星号(cm)", "sample": "产品尺寸：225*78*77.5cm", "models": "P31 / P32 / P33"},
            {"label": "双单位括号(inch/cm)", "sample": "产品尺寸：83.5 × 31.5 × 35 inch（213 × 81 × 90 cm）", "models": "P61 / P62 / P63"},
        ],
    },
}

FIELDS_BLOCK = """【入库字段（共 22 个，缺的写 None / NULL，不要填 0、不要阻断整批）】
- 基础：series(系列)、purchase_price(采购价)、freight(运费)、currency(币种，默认 USD)
- 产品尺寸：长/宽/高 × cm 与 inch（6 个字段）
- 包装尺寸：长/宽/高 × cm 与 inch（6 个字段）
- 净重 / 毛重 / 承重：各 kg 与 lbs（6 个字段）
- 单位换算：1 inch = 2.54 cm；1 KG = 2.20462 LBS；两种单位字段始终并存
【路径规则】
- series = 路径首段型号（如 P31），导入时可在分组标题修改并确认后重新分组
- 采购价 / 运费 = 文件夹括号里的「产品409+运费147」
- code = 最末 file 目录的父文件夹名（颜色），是幂等键，按它 upsert，重复导入是更新不是新增
【错误处理】
- 整体结构不符 → 报 STRUCTURE_CHANGED 阻断，不硬套规则写脏数据
- 扫描件无文字层 → 报 NO_TEXT_OR_SCANNED；该供应商未绑规则 → 报 NO_RULE_BOUND
- 单行字段错/空 → 结果里标出，方便一键复制提示词修正
【规则独占】一条规则仅一家供应商可用"""


def _fmt_time(value) -> str | None:
    return value.strftime("%Y-%m-%d %H:%M") if value else None


def _seed_rule_defs(db) -> None:
    """按代码规则库惰性补齐规则定义行；已有行不覆盖（人工改名/改卡不会被冲掉）。"""
    import json
    existing = {r.rule_key for r in db.query(ProductHpPdfRuleDef).all()}
    for opt in list_rule_options():
        key = opt["rule_key"]
        if key in existing:
            continue
        meta = DEFAULT_RULE_META.get(key, {})
        db.add(ProductHpPdfRuleDef(
            rule_key=key,
            rule_name=opt["rule_name"],
            fingerprint_desc=opt["fingerprint_desc"],
            rule_card=meta.get("rule_card", ""),
            sample_excerpt=meta.get("sample_excerpt", ""),
            formats_json=json.dumps(meta.get("formats", []), ensure_ascii=False),
        ))
    db.commit()


def _get_rule_def(db, rule_key: str) -> ProductHpPdfRuleDef:
    row = db.query(ProductHpPdfRuleDef).filter(ProductHpPdfRuleDef.rule_key == rule_key).first()
    if row is None:
        raise HTTPException(status_code=404, detail="规则标识不存在")
    return row


@router.get(
    "/product-hp/pdf-rule-manage",
    response_model=list[PdfRuleManageItem],
    summary="规则管理列表（规则定义 + 占用信息）",
)
def list_pdf_rule_manage(db: DbSession, _: SuperUser) -> list[PdfRuleManageItem]:
    import json as _json
    from app.models import Supplier

    _seed_rule_defs(db)
    bound: dict[str, ProductHpPdfRule] = {}
    for r in db.query(ProductHpPdfRule).all():
        bound.setdefault(r.rule_key, r)  # 独占：正常一规则一行，取首行兜底
    defs = db.query(ProductHpPdfRuleDef).order_by(ProductHpPdfRuleDef.id).all()
    result: list[PdfRuleManageItem] = []
    for d in defs:
        occ = bound.get(d.rule_key)
        sup = db.get(Supplier, occ.supplier_id) if occ else None
        try:
            formats = [PdfRuleFormat(**f) for f in _json.loads(d.formats_json or "[]")]
        except (ValueError, TypeError):
            formats = []
        result.append(PdfRuleManageItem(
            id=d.id,
            rule_key=d.rule_key,
            rule_name=d.rule_name,
            fingerprint_desc=d.fingerprint_desc or "",
            rule_card=d.rule_card or "",
            sample_excerpt=d.sample_excerpt or "",
            formats=formats,
            bound_supplier_id=occ.supplier_id if occ else None,
            bound_supplier_name=(sup.name if sup else (f"供应商#{occ.supplier_id}" if occ else None)),
            created_at=_fmt_time(d.created_at),
            updated_at=_fmt_time(d.updated_at),
            remark=d.remark,
        ))
    return result


@router.patch(
    "/product-hp/pdf-rule-manage/{rule_key}",
    response_model=PdfRuleManageItem,
    summary="编辑规则名称/规则卡/备注（存库即生效）",
)
def update_pdf_rule_manage(
    rule_key: str, payload: PdfRuleUpdateIn, db: DbSession, _: SuperUser
) -> PdfRuleManageItem:
    _seed_rule_defs(db)
    row = _get_rule_def(db, rule_key)
    data = payload.model_dump(exclude_unset=True)
    if "rule_name" in data:
        if not data["rule_name"] or not str(data["rule_name"]).strip():
            raise HTTPException(status_code=400, detail="规则名不能为空")
        data["rule_name"] = str(data["rule_name"]).strip()
    # 允许编辑的字段：规则名/规则卡/指纹/样本/备注；格式清单由 AI 写入规则卡，不在本接口覆盖
    for key, value in data.items():
        if key == "formats":
            continue
        setattr(row, key, value)
    db.commit()
    db.refresh(row)
    # 同步规则名到占用行，让供应商档案下拉显示改名后的名称
    db.query(ProductHpPdfRule).filter(ProductHpPdfRule.rule_key == rule_key).update(
        {"rule_name": row.rule_name}, synchronize_session=False
    )
    db.commit()
    return next(r for r in list_pdf_rule_manage(db, _) if r.rule_key == rule_key)


@router.put(
    "/product-hp/pdf-rule-manage/{rule_key}/binding",
    response_model=PdfRuleManageItem,
    summary="绑定/改绑供应商（规则独占：释放旧占用后写入新供应商）",
)
def bind_pdf_rule_manage(
    rule_key: str, payload: PdfRuleBindIn, db: DbSession, _: SuperUser
) -> PdfRuleManageItem:
    from app.models import Supplier

    if rule_key not in {opt["rule_key"] for opt in list_rule_options()}:
        raise HTTPException(status_code=400, detail="规则标识不存在")
    if db.get(Supplier, payload.supplier_id) is None:
        raise HTTPException(status_code=400, detail="供应商不存在")

    _seed_rule_defs(db)
    definition = _get_rule_def(db, rule_key)
    # 释放该规则的所有旧占用（独占：一规则仅一家）；元数据以规则定义表为准
    db.query(ProductHpPdfRule).filter(ProductHpPdfRule.rule_key == rule_key).delete(
        synchronize_session=False
    )
    db.add(ProductHpPdfRule(
        supplier_id=payload.supplier_id,
        rule_key=rule_key,
        rule_name=definition.rule_name,
        priority=0,
        is_active=True,
        fingerprint_desc=definition.fingerprint_desc,
        rule_card=definition.rule_card,
        sample_excerpt=definition.sample_excerpt,
        remark=definition.remark,
    ))
    db.commit()
    return next(r for r in list_pdf_rule_manage(db, _) if r.rule_key == rule_key)


@router.delete(
    "/product-hp/pdf-rule-manage/{rule_key}/binding",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="解除规则占用（规则可被其他供应商绑定）",
)
def unbind_pdf_rule_manage(rule_key: str, db: DbSession, _: SuperUser) -> None:
    db.query(ProductHpPdfRule).filter(ProductHpPdfRule.rule_key == rule_key).delete(
        synchronize_session=False
    )
    db.commit()


@router.post(
    "/product-hp/pdf-rule-manage/prompt",
    response_model=PdfRulePromptOut,
    summary="新增规则：按样本生成给 AI 的提示词（整批找规律 / 单份精准解析）",
)
def build_rule_prompt(
    db: DbSession,
    _: SuperUser,
    files: list[UploadFile] = File(..., description="样本 PDF"),
    supplier_id: int = Form(..., description="指定供应商（提示词带上 supplier_id）"),
    mode: str = Form("folder", description="folder=整批找规律；file=单份精准解析"),
    folder_paths: str | None = Form(None, description="JSON 数组：与 files 顺序对应的相对路径"),
) -> PdfRulePromptOut:
    import json

    from app.models import Supplier
    if not files:
        raise HTTPException(status_code=400, detail="请至少选择一个样本 PDF")
    if len(files) > MAX_PDF_FILES:
        raise HTTPException(status_code=413, detail=f"单次最多 {MAX_PDF_FILES} 个 PDF")
    if mode not in ("folder", "file"):
        raise HTTPException(status_code=400, detail="mode 只能是 folder 或 file")

    sup = db.get(Supplier, supplier_id)
    if sup is None:
        raise HTTPException(status_code=400, detail="供应商不存在")
    supplier_info = f"{sup.name}（supplier_id={supplier_id}）"

    paths: list[str] = []
    if folder_paths:
        try:
            parsed = json.loads(folder_paths)
            if isinstance(parsed, list):
                paths = [str(x) for x in parsed]
        except (ValueError, TypeError):
            paths = []

    excerpts: list[str] = []
    for idx, upload in enumerate(files):
        data = upload.file.read(MAX_PDF_BYTES + 1)
        if len(data) > MAX_PDF_BYTES:
            raise HTTPException(status_code=413, detail=f"「{upload.filename}」超过 10MB 限制")
        try:
            text = extract_text(data)
        except (RuntimeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"「{upload.filename}」PDF 读取失败：{exc}")
        path = paths[idx] if idx < len(paths) else (upload.filename or "sample.pdf")
        line = f"{idx + 1}. {path}\n   {text.strip()[:1200] or '（无文字层，疑似扫描件）'}"
        excerpts.append(line)

    file_lines = "\n".join(
        f"  - {paths[i] if i < len(paths) else (f.filename or 'sample.pdf')}"
        for i, f in enumerate(files)
    )

    if mode == "folder":
        prompt = f"""我要为「货盘产品 · 产品PDF解析规则」新增一条规则：请从**整批 PDF 中找出通用规律**，让一条规则能解析这批全部文件。

【供应商】{supplier_info}
【来源】本地文件夹（整批 {len(files)} 份）
【文件与相对路径】
{file_lines}

【整批原文节选】
{chr(10).join(excerpts)}

【请按整批规律来做，走 worktree 分支】
1. 通读整批，归纳共有几种写法：若只是单位/标签写法不同但结构一致（如行式星号与双单位括号），**合并成一条规则**内部自动分流；确实结构不同的（如中英双语表格）才拆成另一条规则；
2. 给出每条规则的格式指纹：用哪些标签/写法认出它、如何与已注册的规则区分，避免误命中；
3. 逐字段定位原文标签与取值正则（下面 22 个字段都要覆盖）；
4. 说明这批里哪些字段原文确实没有值，这类字段保持 None，不要编造；
5. 先回一张人话「规则卡」给我确认，确认后再写解析函数并发版；
6. 加好回归样本：每条规则留一份代表 PDF，改解析器时自动跑一遍防回归。

{FIELDS_BLOCK}
【输出】每条规则给：rule_key(英文标识) + 规则名 + 指纹 + 字段定位 + 单位换算 + 路径规则 + 代表样本。我确认后再写入代码，并把新规则绑定到上面【供应商】指定的这家（规则独占）。"""
    else:
        prompt = f"""我要针对**这一份 PDF** 精准解析，用于新增/修正「货盘产品 · 产品PDF解析规则」。

【供应商】{supplier_info}
【来源】本地单个文件
【文件与相对路径】
{file_lines}

【PDF 全文节选】
{chr(10).join(excerpts)}

【请针对这一份做，走 worktree 分支】
1. 逐字段核对：把每个字段在这份 PDF 里的**原文标签、值、所在行**列出来，不要按别的格式猜；
2. 重点处理：原文为空的字段 → 返回 None；尺寸双写 → 两个单位字段都要有值；承重同时给 LBS 和约 KG → 分别落到对应字段；
3. 从路径提取 series / 采购价 / 运费 / code（颜色），说明提取依据；
4. 判断这份是已知格式还是新格式：已知则指出命中的规则与偏差字段；新格式则给指纹；
5. 先回一张人话「规则卡」给我确认，确认后再写解析函数并发版。

{FIELDS_BLOCK}
【输出】rule_key(英文标识) + 规则名 + 指纹 + 22 字段逐项定位 + 路径提取依据 + 代表样本。我确认后再写入代码，并把新规则绑定到上面【供应商】指定的这家（规则独占）。"""

    return PdfRulePromptOut(prompt=prompt)


@router.post(
    "/product-hp/pdf-sample",
    response_model=PdfSampleOut,
    summary="生成可复制的 PDF 格式样本包（给 AI 适配新规则）",
)
def build_pdf_sample(
    _: SuperUser,
    file: UploadFile = File(..., description="单份代表 PDF"),
    supplier_id: int | None = Form(None),
    folder_path: str | None = Form(None),
) -> PdfSampleOut:
    data = file.file.read(MAX_PDF_BYTES + 1)
    if len(data) > MAX_PDF_BYTES:
        raise HTTPException(status_code=413, detail="PDF 超过 10MB 限制")
    try:
        text = extract_text(data)
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=f"PDF 读取失败：{exc}")
    filename = file.filename or "sample.pdf"
    # 尝试按该供应商已绑定规则解析一遍，把识别情况也写进样本包
    from app.db.session import SessionLocal
    own = SessionLocal()
    try:
        spec_keys = _load_spec_keys(own, supplier_id)
        parse_note = ""
        if spec_keys:
            try:
                _fields, blanks, fmt = parse_pdf(data, filename, folder_path or "", supplier_id, spec_keys)
                parse_note = f"- 当前命中规则：{fmt}\n- 未识别字段：{'、'.join(blanks) if blanks else '无'}\n"
            except PdfParseError as exc:
                parse_note = f"- 当前解析状态：{exc.code}（{exc.human_text}）\n"
        else:
            parse_note = "- 当前解析状态：该供应商未绑定规则\n"
    finally:
        own.close()
    sample = f"""我要适配一个新的货盘 PDF 格式，以下是完整样本，请提取规则。

【问题现场】
- 文件：{filename}
- 来源文件夹：{folder_path or '（未提供）'}
- supplier_id：{supplier_id or '（未提供）'}
{parse_note}
【文件夹路径规则】
请据此识别 系列 series / 采购价 / 运费 / 编码 code（颜色文件夹名）。

【PDF 全文】
{text}

【请输出规则卡】
1. 格式指纹：用哪些标签/写法认出这个格式
2. 字段定位：产品尺寸/包装尺寸/净重/毛重/承重 各自的原文标签与取值正则
3. 单位换算：1 inch = 2.54 cm、1 KG = 2.20462 LBS；读不到写 None
4. rule_key 建议：给这条规则起一个英文标识（如 table_bilingual）
我确认后再写入代码与供应商绑定。"""
    return PdfSampleOut(sample_text=sample)


@router.post(
    "/product-hp/ingest-pdf-batch",
    response_model=PdfIngestBatchOut,
    summary="批量入库货盘PDF（按编码 upsert）",
)
def ingest_pdf_batch(payload: PdfIngestBatchIn, db: DbSession, _: SuperUser) -> PdfIngestBatchOut:
    rows_out: list[PdfIngestRowOut] = []
    seen: set[str] = set()
    for row in payload.rows:
        if row.code in seen:
            continue  # 同批重复编码只处理第一条
        seen.add(row.code)
        existing = db.query(ProductHP).filter(ProductHP.code == row.code).first()
        created = existing is None
        target = existing or ProductHP(code=row.code, name=row.name or row.code)
        # 基础字段
        if row.name is not None:
            target.name = row.name
        if row.category_id is not None:
            _check_category(db, row.category_id)
            target.category_id = row.category_id
        if row.series is not None:
            target.series = row.series
        if row.purchase_price is not None:
            target.purchase_price = row.purchase_price
        if row.freight is not None:
            target.freight = row.freight
        if row.currency is not None:
            target.currency = row.currency
        if row.sales_country is not None:
            target.sales_country = row.sales_country
        # 22 字段中的尺寸重量：只写前端提交的键，且只在值非 None 时覆盖（读不到写 NULL）
        for key, value in row.fields.items():
            if key in PDF_FIELDS and hasattr(target, key):
                setattr(target, key, value)
        if created:
            db.add(target)
        db.flush()
        # 包裹明细：按产品全量替换；包裹1 同步回主表旧列
        if row.packages:
            _replace_packages(db, target.id, row.packages)
            _sync_package1_mirror(target, row.packages)
        target.package_count = row.package_count if row.package_count else 1
        rows_out.append(PdfIngestRowOut(code=row.code, action="created" if created else "updated", id=target.id))
    db.commit()
    return PdfIngestBatchOut(
        total=len(rows_out),
        created=sum(1 for r in rows_out if r.action == "created"),
        updated=sum(1 for r in rows_out if r.action == "updated"),
        rows=rows_out,
    )


@router.get("/product-hp", response_model=list[ProductHpOut], summary="货盘产品列表")
def list_product_hp(
    db: DbSession,
    _: SuperUser,
    skip: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=1000),
    category_id: int | None = Query(None, description="产品类别筛选"),
    series_id: int | None = Query(None, description="产品系列筛选"),
    group_id: int | None = Query(None, description="产品分组筛选"),
    supplier_id: int | None = Query(None, description="供应商筛选(按三套维度×供应商交叉表)"),
    sales_country: str | None = Query(None, description="销售国家筛选"),
    status_flag: str | None = Query(None, alias="status", description="状态筛选"),
    keyword: str | None = Query(None, description="编码/名称 模糊搜索"),
) -> list[ProductHpOut]:
    query = db.query(ProductHP)
    if category_id:
        query = query.filter(ProductHP.category_id == category_id)
    if series_id:
        query = query.filter(ProductHP.series_id == series_id)
    if group_id:
        query = query.filter(ProductHP.group_id == group_id)
    if sales_country:
        query = query.filter(ProductHP.sales_country == sales_country)
    if supplier_id:
        from app.models import ProductHPGroupSupplier, ProductHPSeriesSupplier
        cat_ids = [
            r[0] for r in db.query(ProductHPCategorySupplier.category_id)
            .filter(ProductHPCategorySupplier.supplier_id == supplier_id).all()
        ]
        ser_ids = [
            r[0] for r in db.query(ProductHPSeriesSupplier.series_id)
            .filter(ProductHPSeriesSupplier.supplier_id == supplier_id).all()
        ]
        grp_ids = [
            r[0] for r in db.query(ProductHPGroupSupplier.group_id)
            .filter(ProductHPGroupSupplier.supplier_id == supplier_id).all()
        ]
        clauses = []
        if cat_ids:
            clauses.append(ProductHP.category_id.in_(cat_ids))
        if ser_ids:
            clauses.append(ProductHP.series_id.in_(ser_ids))
        if grp_ids:
            clauses.append(ProductHP.group_id.in_(grp_ids))
        if not clauses:
            return []
        query = query.filter(or_(*clauses))
    if status_flag:
        query = query.filter(ProductHP.status == status_flag)
    if keyword:
        like = f"%{keyword}%"
        query = query.filter(or_(ProductHP.code.like(like), ProductHP.name.like(like)))
    rows = query.order_by(ProductHP.id).offset(skip).limit(limit).all()
    return [_out(row) for row in rows]


@router.post(
    "/product-hp",
    response_model=ProductHpOut,
    status_code=status.HTTP_201_CREATED,
    summary="新建货盘产品",
)
def create_product_hp(payload: ProductHpCreate, db: DbSession, _: SuperUser) -> ProductHpOut:
    _check_code_unique(db, payload.code)
    _check_category(db, payload.category_id)
    _check_series(db, payload.series_id)
    _check_group(db, payload.group_id)
    data = payload.model_dump(exclude={"packages"})
    packages = payload.packages
    row = ProductHP(**data)
    db.add(row)
    db.flush()
    if packages:
        _replace_packages(db, row.id, packages)
        _sync_package1_mirror(row, packages)
    elif (row.package_count or 1) > 1:
        # 明确声明多包裹但未提供明细时，按编号建空包裹行，保证页面逐编号展示
        _replace_packages(db, row.id, [{"package_no": i} for i in range(1, row.package_count + 1)])
    db.commit()
    db.refresh(row)
    return _out(row)


@router.get("/product-hp/{hp_id}", response_model=ProductHpOut, summary="货盘产品详情")
def get_product_hp(hp_id: int, db: DbSession, _: SuperUser) -> ProductHpOut:
    return _out(_get_or_404(db, hp_id))


@router.patch("/product-hp/{hp_id}", response_model=ProductHpOut, summary="更新货盘产品")
def update_product_hp(
    hp_id: int, payload: ProductHpUpdate, db: DbSession, _: SuperUser
) -> ProductHpOut:
    row = _get_or_404(db, hp_id)
    data = payload.model_dump(exclude_unset=True)
    new_code = data.get("code")
    if new_code and new_code != row.code:
        _check_code_unique(db, new_code, exclude_id=row.id)
    if "category_id" in data:
        _check_category(db, data["category_id"])
    if "series_id" in data:
        _check_series(db, data["series_id"])
        if data["series_id"] != row.series_id:
            row.is_series_default = False
    if "group_id" in data:
        _check_group(db, data["group_id"])
    packages = data.pop("packages", None)
    for key, value in data.items():
        setattr(row, key, value)
    if packages is not None:
        _replace_packages(db, row.id, packages)
        _sync_package1_mirror(row, packages)
    elif (row.package_count or 1) > 1 and not row.packages:
        _replace_packages(db, row.id, [{"package_no": i} for i in range(1, row.package_count + 1)])
    db.commit()
    db.refresh(row)
    return _out(row)


@router.delete(
    "/product-hp/{hp_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除货盘产品"
)
def delete_product_hp(hp_id: int, db: DbSession, _: SuperUser) -> None:
    row = _get_or_404(db, hp_id)
    db.delete(row)
    db.commit()


@router.post(
    "/product-hp/apply-series-default-cost",
    response_model=ApplySeriesDefaultCostOut,
    summary="按产品系列应用默认产品成本",
)
def apply_series_default_cost(
    payload: ApplySeriesDefaultCostIn, db: DbSession, _: SuperUser
) -> ApplySeriesDefaultCostOut:
    """把基准产品的采购价+三档物流价复制给同系列其他产品，并维护系列默认标记唯一。

    only_missing=True 时只补全成本缺失的产品，不覆盖已完整录入成本的产品。
    """
    default = _get_or_404(db, payload.default_id)
    if default.series_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="基准产品未设置产品系列"
        )
    series = db.query(ProductHP).filter(ProductHP.series_id == default.series_id).all()

    cost_fields = ("purchase_price", "freight", "peak_freight", "off_peak_freight", "water_freight")
    targets = []
    for row in series:
        row.is_series_default = (row.id == default.id)
        if payload.only_missing and not (
            row.purchase_price is None
            or (row.peak_freight is None and row.off_peak_freight is None)
        ):
            continue
        for f in cost_fields:
            setattr(row, f, getattr(default, f))
        targets.append(row)

    db.commit()
    return ApplySeriesDefaultCostOut(
        updated=len(targets), series_id=default.series_id, default_id=default.id
    )


@router.post(
    "/product-hp/cancel-series-default",
    response_model=CancelSeriesDefaultOut,
    summary="取消产品系列的默认成本产品",
)
def cancel_series_default(
    payload: CancelSeriesDefaultIn, db: DbSession, _: SuperUser
) -> CancelSeriesDefaultOut:
    """清除指定系列所有产品的 is_series_default 标记，不改任何成本数据。"""
    rows = db.query(ProductHP).filter(ProductHP.series_id == payload.series_id).all()
    cleared = 0
    for row in rows:
        if row.is_series_default:
            row.is_series_default = False
            cleared += 1
    if cleared:
        db.commit()
    return CancelSeriesDefaultOut(series_id=payload.series_id, cleared=cleared)


@router.post(
    "/product-hp/batch-assign",
    response_model=BatchAssignOut,
    summary="批量分配产品类别/分组/系列",
)
def batch_assign_product_hp(payload: BatchAssignIn, db: DbSession, _: SuperUser) -> BatchAssignOut:
    """对勾选产品批量分配单一维度；仅覆盖该维度，其余字段不动。"""
    model_cls = {
        "category": ProductHPCategory,
        "series": ProductHPSeries,
        "group": ProductHPGroup,
    }[payload.dim]
    if db.get(model_cls, payload.value_id) is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="目标档案不存在")

    field = {"category": "category_id", "series": "series_id", "group": "group_id"}[payload.dim]
    ids = list(dict.fromkeys(payload.ids))
    rows = db.query(ProductHP).filter(ProductHP.id.in_(ids)).all()
    found = {r.id for r in rows}
    missing = [i for i in ids if i not in found]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=f"部分货盘产品不存在：{missing[:5]}"
        )
    for row in rows:
        setattr(row, field, payload.value_id)
    db.commit()
    return BatchAssignOut(updated=len(rows), dim=payload.dim, value_id=payload.value_id)


# ---- 跑水物流价全局规则 + 批量写回 ----

WF_RULE_ID = 1


def _get_or_create_wf_rule(db: DbSession) -> ProductHPWaterFreightRule:
    rule = db.get(ProductHPWaterFreightRule, WF_RULE_ID)
    if rule is None:
        rule = ProductHPWaterFreightRule(
            id=WF_RULE_ID, unit_price=40, apply_condition="ups"
        )
        db.add(rule)
        db.commit()
        db.refresh(rule)
    return rule


@router.get(
    "/product-hp-water-freight-rule",
    response_model=WaterFreightRuleOut,
    summary="获取跑水物流价全局规则",
)
def get_water_freight_rule(db: DbSession, _: SuperUser) -> WaterFreightRuleOut:
    rule = _get_or_create_wf_rule(db)
    return WaterFreightRuleOut(
        unit_price=float(rule.unit_price), apply_condition=rule.apply_condition
    )


@router.put(
    "/product-hp-water-freight-rule",
    response_model=WaterFreightRuleOut,
    summary="保存跑水物流价全局规则",
)
def save_water_freight_rule(
    payload: WaterFreightRuleIn, db: DbSession, _: SuperUser
) -> WaterFreightRuleOut:
    rule = _get_or_create_wf_rule(db)
    rule.unit_price = payload.unit_price
    rule.apply_condition = payload.apply_condition
    db.commit()
    return WaterFreightRuleOut(
        unit_price=float(rule.unit_price), apply_condition=rule.apply_condition
    )


@router.post(
    "/product-hp/batch-water-freight",
    response_model=BatchWaterFreightOut,
    summary="批量写回跑水物流价",
)
def batch_water_freight(
    payload: BatchWaterFreightIn, db: DbSession, _: SuperUser
) -> BatchWaterFreightOut:
    """前端按 UPS 判定算好后写回；None 表示不计算，写 NULL。"""
    ids = list(dict.fromkeys(item.id for item in payload.items))
    rows = db.query(ProductHP).filter(ProductHP.id.in_(ids)).all()
    found = {r.id for r in rows}
    missing = [i for i in ids if i not in found]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=f"部分货盘产品不存在：{missing[:5]}"
        )
    values = {item.id: item.water_freight for item in payload.items}
    for row in rows:
        row.water_freight = values[row.id]
    db.commit()
    return BatchWaterFreightOut(updated=len(rows))
