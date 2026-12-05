"""进销存报表计算。

口径：期初 + 期间入库 - 期间出库 = 期末。
数据来源统一为 inventory_movements（只增不改的流水），因此任何单据
审核/作废都能自动反映，不需要额外对账表。
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from io import BytesIO

from sqlalchemy import and_, case, func, or_

from app.models.product import Product
from app.models.warehouse import Inventory, InventoryMovement, Warehouse
from app.schemas.warehouse import StockReportRowOut, StockReportSummaryOut

ZERO = Decimal("0")

# 入库/出库分类顺序（前端与导出共用展示顺序）
IN_TYPE_ORDER = ["purchase_in", "return_in", "transfer_in", "stocking_in", "removal_in", "other_in"]
OUT_TYPE_ORDER = ["sale_out", "transfer_out", "stocking_out", "other_out"]

MOVEMENT_TYPE_LABELS = {
    "purchase_in": "采购入库",
    "return_in": "退货入库",
    "transfer_in": "调拨入库",
    "transfer_out": "调拨出库",
    "stocking_in": "备货入库",
    "stocking_out": "备货出库",
    "removal_in": "移除入库",
    "removal_out": "移除出库",
    "sale_out": "销售出库",
    "adjust": "盘点调整",
    "other_in": "其他入库",
    "other_out": "其他出库",
}


def _day_start(value: date) -> datetime:
    return datetime.combine(value, time.min)


def _day_end(value: date) -> datetime:
    """含当天：返回次日 0 点，作为开区间上界。"""
    return datetime.combine(value + timedelta(days=1), time.min)


def build_stock_report(
    db,
    *,
    warehouse_id: int | None = None,
    keyword: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    only_in_stock: bool = False,
    limit: int = 5000,
) -> tuple[list[StockReportRowOut], StockReportSummaryOut]:
    start = _day_start(date_from) if date_from else None
    end = _day_end(date_to) if date_to else None

    if start:
        opening_cond = InventoryMovement.created_at < start
    else:
        opening_cond = InventoryMovement.id < 0  # 不限起始日期 → 期初为 0

    period_conds = []
    if start:
        period_conds.append(InventoryMovement.created_at >= start)
    if end:
        period_conds.append(InventoryMovement.created_at < end)
    if period_conds:
        period_cond = and_(*period_conds)
    else:
        period_cond = InventoryMovement.id > 0  # 全区间

    query = db.query(
        InventoryMovement.warehouse_id,
        InventoryMovement.product_id,
        InventoryMovement.batch_no,
        InventoryMovement.direction,
        InventoryMovement.movement_type,
        func.sum(InventoryMovement.quantity).label("total_qty"),
        func.sum(case((opening_cond, InventoryMovement.quantity), else_=0)).label("opening_qty"),
        func.sum(case((period_cond, InventoryMovement.quantity), else_=0)).label("period_qty"),
    )
    if warehouse_id is not None:
        query = query.filter(InventoryMovement.warehouse_id == warehouse_id)
    if keyword:
        query = query.join(Product, InventoryMovement.product_id == Product.id)
        like = f"%{keyword}%"
        query = query.filter(
            or_(Product.code.like(like), Product.name.like(like), InventoryMovement.batch_no.like(like))
        )
    grouped = query.group_by(
        InventoryMovement.warehouse_id,
        InventoryMovement.product_id,
        InventoryMovement.batch_no,
        InventoryMovement.direction,
        InventoryMovement.movement_type,
    ).all()

    buckets: dict[tuple[int, int, str], dict] = defaultdict(
        lambda: {
            "opening": ZERO,
            "in": ZERO,
            "out": ZERO,
            "in_detail": defaultdict(lambda: ZERO),
            "out_detail": defaultdict(lambda: ZERO),
        }
    )
    for row in grouped:
        key = (row.warehouse_id, row.product_id, row.batch_no or "")
        bucket = buckets[key]
        opening = Decimal(row.opening_qty or 0)
        period = Decimal(row.period_qty or 0)
        is_out = row.direction == "out"
        if is_out:
            bucket["opening"] -= opening
            bucket["out"] += period
            if period:
                bucket["out_detail"][row.movement_type] += period
        else:
            bucket["opening"] += opening
            bucket["in"] += period
            if period:
                bucket["in_detail"][row.movement_type] += period

    # 实时结存（库存余额表），用于和期末数量对账
    inv_query = db.query(
        Inventory.warehouse_id,
        Inventory.product_id,
        Inventory.batch_no,
        func.sum(Inventory.quantity),
    )
    if warehouse_id is not None:
        inv_query = inv_query.filter(Inventory.warehouse_id == warehouse_id)
    current_map = {
        (wh_id, prod_id, batch or ""): Decimal(qty or 0)
        for wh_id, prod_id, batch, qty in inv_query.group_by(
            Inventory.warehouse_id, Inventory.product_id, Inventory.batch_no
        ).all()
    }

    product_ids = {key[1] for key in buckets} | {key[1] for key in current_map}
    products = {
        p.id: p for p in db.query(Product).filter(Product.id.in_(product_ids)).all()
    } if product_ids else {}
    warehouse_names = {w.id: w.name for w in db.query(Warehouse).all()}

    rows: list[StockReportRowOut] = []
    keys = set(buckets) | set(current_map)
    for key in keys:
        wh_id, product_id, batch_no = key
        bucket = buckets.get(key)
        opening = bucket["opening"] if bucket else ZERO
        in_qty = bucket["in"] if bucket else ZERO
        out_qty = bucket["out"] if bucket else ZERO
        closing = opening + in_qty - out_qty
        current = current_map.get(key, ZERO)
        if not (opening or in_qty or out_qty or current or closing):
            continue
        if only_in_stock and closing <= 0 and current <= 0:
            continue
        product = products.get(product_id)
        rows.append(
            StockReportRowOut(
                warehouse_id=wh_id,
                warehouse_name=warehouse_names.get(wh_id),
                product_id=product_id,
                product_code=product.code if product else None,
                product_name=product.name if product else None,
                batch_no=batch_no,
                opening_qty=opening,
                in_qty=in_qty,
                out_qty=out_qty,
                closing_qty=closing,
                current_qty=current,
                in_detail=dict(bucket["in_detail"]) if bucket else {},
                out_detail=dict(bucket["out_detail"]) if bucket else {},
            )
        )

    rows.sort(key=lambda r: (r.warehouse_name or "", r.product_code or "", r.batch_no))
    rows = rows[:limit]

    summary = StockReportSummaryOut(
        opening_qty=sum((r.opening_qty for r in rows), ZERO),
        in_qty=sum((r.in_qty for r in rows), ZERO),
        out_qty=sum((r.out_qty for r in rows), ZERO),
        closing_qty=sum((r.closing_qty for r in rows), ZERO),
        current_qty=sum((r.current_qty for r in rows), ZERO),
    )
    return rows, summary


def render_stock_report_xlsx(
    rows: list[StockReportRowOut],
    summary: StockReportSummaryOut,
    *,
    date_from: date | None = None,
    date_to: date | None = None,
) -> bytes:
    """把报表渲染为 xlsx 字节流。依赖 openpyxl。"""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active
    ws.title = "进销存报表"

    period = "全部期间"
    if date_from or date_to:
        period = f"{date_from or '不限'} ~ {date_to or '不限'}"

    ws["A1"] = "进销存报表"
    ws["A1"].font = Font(size=15, bold=True)
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=16)
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 26

    ws["A2"] = f"统计期间：{period}    导出时间：{datetime.now():%Y-%m-%d %H:%M}"
    ws["A2"].font = Font(size=10, color="808080")
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=16)

    headers = [
        "仓库",
        "产品编码",
        "产品名称",
        "批次号",
        "期初库存",
        "采购入库",
        "退货入库",
        "调拨入库",
        "其他入库",
        "入库合计",
        "销售出库",
        "调拨出库",
        "其他出库",
        "出库合计",
        "期末库存",
        "当前结存",
    ]
    header_row = 3
    for idx, title in enumerate(headers, start=1):
        cell = ws.cell(row=header_row, column=idx, value=title)
        cell.font = Font(bold=True)
        cell.fill = PatternFill("solid", fgColor="EDF2FA")
        cell.alignment = Alignment(horizontal="center", vertical="center")

    thin = Side(style="thin", color="D9D9D9")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    for r_idx, row in enumerate(rows, start=header_row + 1):
        def detail(source: dict, key: str) -> float:
            return float(source.get(key) or 0)

        in_purchase = detail(row.in_detail, "purchase_in")
        in_return = detail(row.in_detail, "return_in")
        in_transfer = detail(row.in_detail, "transfer_in")
        in_other = float(row.in_qty) - in_purchase - in_return - in_transfer
        out_sale = detail(row.out_detail, "sale_out")
        out_transfer = detail(row.out_detail, "transfer_out")
        out_other = float(row.out_qty) - out_sale - out_transfer
        values = [
            row.warehouse_name or "",
            row.product_code or "",
            row.product_name or "",
            row.batch_no or "无批次",
            float(row.opening_qty),
            in_purchase,
            in_return,
            in_transfer,
            in_other,
            float(row.in_qty),
            out_sale,
            out_transfer,
            out_other,
            float(row.out_qty),
            float(row.closing_qty),
            float(row.current_qty),
        ]
        for c_idx, value in enumerate(values, start=1):
            cell = ws.cell(row=r_idx, column=c_idx, value=value)
            cell.border = border
            if c_idx >= 5:
                cell.number_format = "#,##0.###"
                cell.alignment = Alignment(horizontal="right")

    total_row = header_row + len(rows) + 1
    ws.cell(row=total_row, column=1, value="合计").font = Font(bold=True)
    ws.merge_cells(start_row=total_row, start_column=1, end_row=total_row, end_column=4)
    ws.cell(row=total_row, column=1).alignment = Alignment(horizontal="center")
    totals = [
        (5, summary.opening_qty),
        (10, summary.in_qty),
        (14, summary.out_qty),
        (15, summary.closing_qty),
        (16, summary.current_qty),
    ]
    for col, value in totals:
        cell = ws.cell(row=total_row, column=col, value=float(value))
        cell.font = Font(bold=True)
        cell.number_format = "#,##0.###"
        cell.alignment = Alignment(horizontal="right")

    widths = [18, 16, 26, 14, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12]
    for idx, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = width
    ws.freeze_panes = ws.cell(row=header_row + 1, column=1)

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()
