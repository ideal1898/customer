"""货盘产品文件导入解析引擎（Excel 草稿口径 + PDF 分流）。

口径（与产品需求一致）：
- 文件类型自动判断：先看扩展名，再看内容魔数（%PDF / ZIP-xlsx），最后文件名兜底；判断不了返回 unknown。
- Excel 是草稿口径：按表头名（经别名库归一）定位，有什么字段抓什么字段；
  读不到留 None、缺字段不阻断、不报错；列顺序变化不算新规则。
- 指纹 = 表头归一后的锚点字段集合 + 排除字段 + 列数区间，容忍同义表头与列顺序变化。
  按 file_type 分流：PDF 规则不参与 Excel 文件匹配，反之亦然。
- 规则按规则组内 priority 逐条试指纹，命中即停；未命中返回结构化错误供 AI 报修，不改旧规则。
- PDF：导入类型固定「货盘产品信息」，只抓编码/型号/MPN/图片/产品尺寸/包装尺寸/毛重，
  价格/尾程/赔付/库存忽略（调用现有 PDF 引擎取产品字段，本模块不重复实现正则）。
"""
from __future__ import annotations

import io
import json
import re
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

# ---------- 标准字段与别名库 ----------
# target 对应后台表列（Excel 草稿口径下缺列留 None）
FIELD_ALIASES: dict[str, list[str]] = {
    "code": ["编码", "商品编码", "SKU", "产品编码", "商品编号"],
    "name": ["型号", "产品名称", "款号", "品名", "产品型号"],
    "mpn": ["MPN", "外部料号", "厂商编码", "料号"],
    "image": ["图片", "图片链接", "主图", "Image"],
    "product_size": ["产品尺寸 cm", "产品尺寸", "尺寸", "产品尺寸(CM)"],
    "package_size": ["包装尺寸 cm", "包装尺寸", "装箱尺寸", "外箱尺寸"],
    "package_count": ["包装（箱数）", "箱数", "包装数量", "件数"],
    "gross_weight": ["毛重 KGS", "毛重", "毛重(kg)", "重量(KGS)"],
    "purchase_price": ["价格", "供货价", "售价", "单价", "供货价USD"],
    "peak_freight": ["旺季附加尾程", "旺季运费", "旺季尾程", "旺季附加"],
    "off_peak_freight": ["非旺季附加尾程", "淡季运费", "淡季尾程", "非旺季附加"],
    "water_freight": ["跑水赔付", "赔付", "扣货赔付", "跑水赔付(USD)"],
    "stock_qty": ["实时在库库存", "库存", "在库数量", "库存数", "实时库存"],
    "remark": ["特殊备注", "备注", "特殊说明", "说明"],
}
# PDF 货盘产品信息口径：只抓这些，价格/尾程/赔付/库存忽略
PDF_PRODUCT_FIELDS = ["code", "name", "mpn", "image", "product_size", "package_size", "package_count", "gross_weight"]
PDF_IGNORE_FIELDS = ["purchase_price", "peak_freight", "off_peak_freight", "water_freight", "stock_qty"]

FILE_TYPE_PDF = "pdf"
FILE_TYPE_EXCEL = "excel"


class FileImportError(ValueError):
    """文件结构异常，报错本身即修复工单。"""

    def __init__(self, code: str, message: str, detail: dict | None = None):
        self.code = code
        self.message = message
        self.detail = detail or {}
        super().__init__(message)

    def as_detail(self) -> dict:
        return {"code": self.code, "message": self.message, **self.detail}


def detect_file_type(filename: str, data: bytes | None = None) -> dict:
    """自动判断文件类型：扩展名 → 内容魔数 → 文件名兜底。"""
    name = (filename or "").lower()
    if name.endswith(".pdf"):
        return {"type": FILE_TYPE_PDF, "by": "扩展名 .pdf", "ok": True}
    if name.endswith((".xlsx", ".xlsm", ".xls")):
        return {"type": FILE_TYPE_EXCEL, "by": "扩展名 " + name[name.rfind("."):], "ok": True}
    head = (data or b"")[:8]
    if head.startswith(b"%PDF"):
        return {"type": FILE_TYPE_PDF, "by": "内容魔数 %PDF", "ok": True}
    # xlsx 是 ZIP 包（PK\x03\x04）；单靠魔数无法与 docx 区分，配合文件名关键词
    if head.startswith(b"PK") and re.search(r"xls|excel|供货价|库存", name):
        return {"type": FILE_TYPE_EXCEL, "by": "内容魔数 PK(ZIP) + 文件名特征", "ok": True}
    if re.search(r"pdf|报价|合同", name):
        return {"type": FILE_TYPE_PDF, "by": "文件名特征", "ok": True}
    if re.search(r"xls|excel|供货价|库存", name):
        return {"type": FILE_TYPE_EXCEL, "by": "文件名特征", "ok": True}
    return {"type": "unknown", "by": "扩展名与内容均未命中", "ok": False}


def _norm(s: Any) -> str:
    return re.sub(r"[\s\r\n（）()【】\[\]：:，,、/_\-]", "", str(s or "")).strip().lower()


def canonical_field(header: str, aliases_override: dict | None = None) -> str | None:
    """表头名归一到标准字段。aliases_override: {标准字段: [别名...]} 来自规则 fp_json。"""
    n = _norm(header)
    pool = aliases_override or FIELD_ALIASES
    for target, aliases in pool.items():
        if any(_norm(a) == n for a in aliases):
            return target
    return None


def read_excel_headers(data: bytes) -> list[list[str]]:
    """读 Excel 前两行（处理双行表头：第 2 行仅个别格有值），返回前 2 行字符串矩阵。"""
    try:
        from openpyxl import load_workbook
    except ImportError as exc:  # pragma: no cover
        raise FileImportError("OPENPYXL_MISSING", "服务端缺少 openpyxl，无法解析 Excel") from exc
    try:
        wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception as exc:
        raise FileImportError("EXCEL_READ_FAILED", f"Excel 读取失败：{exc}") from exc
    ws = wb.active
    rows: list[list[str]] = []
    for i, row in enumerate(ws.iter_rows(min_row=1, max_row=2, values_only=True)):
        rows.append(["" if c is None else str(c) for c in row])
    wb.close()
    return rows


def resolve_header_row(rows: list[list[str]]) -> tuple[int, list[str]]:
    """双行表头：第 2 行若有更多非空且能归一的表头，用第 2 行；否则用第 1 行。"""
    if len(rows) < 2:
        return (0, rows[0] if rows else [])
    r1, r2 = rows[0], rows[1]
    n1 = sum(1 for c in r1 if canonical_field(c))
    n2 = sum(1 for c in r2 if canonical_field(c))
    return (1, r2) if n2 > n1 else (0, r1)


@dataclass
class FingerprintRule:
    rule_key: str
    rule_name: str
    file_type: str
    priority: int = 10
    required: list[str] = field(default_factory=list)
    forbidden: list[str] = field(default_factory=list)
    min_cols: int = 3
    max_cols: int = 40
    aliases: dict | None = None


def rule_from_row(row: Any) -> FingerprintRule:
    """从 ProductHpFileRule + GroupRule 关联行构造指纹规则。"""
    fp = {}
    if getattr(row, "fp_json", None):
        try:
            fp = json.loads(row.fp_json)
        except (ValueError, TypeError):
            fp = {}
    aliases = None
    if getattr(row, "aliases_json", None):
        try:
            aliases = json.loads(row.aliases_json)
        except (ValueError, TypeError):
            aliases = None
    return FingerprintRule(
        rule_key=row.rule_key,
        rule_name=row.rule_name,
        file_type=getattr(row, "file_type", FILE_TYPE_EXCEL),
        priority=int(getattr(row, "priority", 10) or 10),
        required=list(fp.get("required") or []),
        forbidden=list(fp.get("forbidden") or []),
        min_cols=int(fp.get("min_cols") or 3),
        max_cols=int(fp.get("max_cols") or 40),
        aliases=aliases,
    )


def match_fingerprint(headers: list[str], candidates: list[FingerprintRule], file_type: str) -> dict:
    """按 priority 逐条试指纹，命中即停；只在同 file_type 的规则里试。"""
    pool = [r for r in candidates if r.file_type == file_type]
    checked = []
    base_cols = {canonical_field(h) for h in headers}
    base_cols.discard(None)
    for r in sorted(pool, key=lambda x: x.priority):
        # 每条规则用自己的别名库归一，未配置则用默认
        cols = {canonical_field(h, r.aliases) for h in headers}
        cols.discard(None)
        miss = []
        for need in r.required:
            if need not in cols:
                miss.append(f"缺少锚点「{need}」")
        for ban in r.forbidden:
            if ban in cols:
                miss.append(f"不应出现「{ban}」")
        if not (r.min_cols <= len(headers) <= r.max_cols):
            miss.append(f"列数 {len(headers)} 不在 {r.min_cols}–{r.max_cols}")
        checked.append({"rule_key": r.rule_key, "rule_name": r.rule_name, "hit": not miss, "miss": miss})
        if not miss:
            return {"hit": r, "checked": checked, "code": "HIT"}
    code = "STRUCTURE_CHANGED" if base_cols else "UNKNOWN_FORMAT"
    return {"hit": None, "checked": checked, "code": code, "cols": sorted(base_cols)}


def clean_cell(v: Any) -> Any:
    """去换行/首尾空格；数字型保持原值。"""
    if v is None:
        return None
    if isinstance(v, (int, float, Decimal)):
        return v
    s = re.sub(r"[\r\n]+", " ", str(v))
    s = re.sub(r"\s+", " ", s).strip()
    return s or None


def to_number(v: Any) -> Decimal | None:
    if v is None or v == "" or v == "/":
        return None
    if isinstance(v, (int, float, Decimal)):
        return Decimal(str(v))
    m = re.search(r"-?\d+(?:\.\d+)?", str(v).replace(",", ""))
    return Decimal(m.group()) if m else None


def parse_excel_draft(
    data: bytes,
    chosen: dict[str, str] | None = None,
    file_type: str = FILE_TYPE_EXCEL,
) -> dict:
    """Excel 草稿口径解析：按表头名定位，有什么字段抓什么字段，缺字段留 None 不阻断。
    chosen: {标准字段: 实际表头名}，来自前端字段兼容选择（仅本次）。
    """
    try:
        from openpyxl import load_workbook
    except ImportError as exc:  # pragma: no cover
        raise FileImportError("OPENPYXL_MISSING", "服务端缺少 openpyxl") from exc
    rows = read_excel_headers(data)
    hr, headers = resolve_header_row(rows)
    chosen = chosen or {}
    # 列定位：优先用人工改选，其次按别名库归一（按表头名，不按固定列字母；列顺序无关）
    col_map: dict[str, int] = {}
    for idx, h in enumerate(headers):
        f = chosen_field_for_header(h, chosen) or canonical_field(h)
        if f and f not in col_map:
            col_map[f] = idx

    wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    ws = wb.active
    out: list[dict] = []
    numeric_fields = {"purchase_price", "peak_freight", "off_peak_freight", "water_freight", "stock_qty", "package_count", "gross_weight"}
    for row in ws.iter_rows(min_row=hr + 2, values_only=True):
        rec: dict[str, Any] = {}
        for f, idx in col_map.items():
            if idx >= len(row):
                continue
            raw = row[idx]
            rec[f] = to_number(raw) if f in numeric_fields else clean_cell(raw)
        # 全空行跳过
        if not any(v not in (None, "") for v in rec.values()):
            continue
        # 幂等键
        code = clean_cell(rec.get("code"))
        if not code:
            continue
        rec["code"] = code
        rec["model"] = rec.get("name")
        out.append(rec)
    wb.close()

    # PDF 口径过滤：只保留产品字段，价格/尾程/赔付/库存忽略
    if file_type == FILE_TYPE_PDF:
        for rec in out:
            for f in PDF_IGNORE_FIELDS:
                rec.pop(f, None)
    return {
        "header_row": hr + 1,
        "headers": headers,
        "mapped_fields": sorted(col_map),
        "ignored_fields": PDF_IGNORE_FIELDS if file_type == FILE_TYPE_PDF else [],
        "rows": out,
        "total": len(out),
    }


def chosen_field_for_header(header: str, chosen: dict[str, str]) -> str | None:
    n = _norm(header)
    for f, hname in chosen.items():
        if hname and _norm(hname) == n:
            return f
    return None


def build_parse_error(detail: dict, filename: str) -> FileImportError:
    return FileImportError(
        code=detail.get("code", "UNKNOWN_FORMAT"),
        message=f"{filename}：{detail.get('message', '文件结构不符合任何规则')}",
        detail=detail,
    )
