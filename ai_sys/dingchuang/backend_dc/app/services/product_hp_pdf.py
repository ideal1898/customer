"""货盘产品 PDF 批量解析引擎。

设计要点：
- 文字版 PDF 用 PyMuPDF 提取；扫描件（无文字层）明确报 NO_TEXT_OR_SCANNED，不做 OCR。
- 按 supplier_id 注册格式集；每个供应商下可有多个「格式规格」，解析时先做指纹匹配，
  命中后用对应解析器提取字段。新供应商/新格式只需在 PARSER_REGISTRY 里加一条，不动主流程。
- 单个字段读不到 → None（写 NULL），不阻断；整体结构不匹配 → PdfParseError，
  错误自带 human_text / ai_prompt，前端可一键复制给 AI 报修。
- 单位原样识别后统一换算成双单位并存：尺寸 cm+inch，重量 kg+lbs；不做"只留一个单位"。
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Callable

# 换算系数
CM_PER_INCH = Decimal("2.54")
LBS_PER_KG = Decimal("2.20462")

# ---- 字段清单（22 个入库字段）----
SIZE_FIELDS = [
    "product_size_length_cm", "product_size_length_inch",
    "product_size_width_cm", "product_size_width_inch",
    "product_size_height_cm", "product_size_height_inch",
    "package_size_length_cm", "package_size_length_inch",
    "package_size_width_cm", "package_size_width_inch",
    "package_size_height_cm", "package_size_height_inch",
]
WEIGHT_FIELDS = [
    "net_weight_kg", "net_weight_lbs",
    "gross_weight_kg", "gross_weight_lbs",
    "load_capacity_kg", "load_capacity_lbs",
]
EXTRA_FIELDS = ["series", "purchase_price", "freight", "currency"]
ALL_FIELDS = EXTRA_FIELDS + SIZE_FIELDS + WEIGHT_FIELDS


class PdfParseError(ValueError):
    """PDF 结构异常。报错本身即修复工单，可直接复制给 AI。"""

    def __init__(
        self,
        code: str,
        filename: str,
        folder_path: str,
        supplier_id: int | None,
        human_text: str,
        expected: list[str] | None = None,
        missing: list[str] | None = None,
        raw_excerpt: str = "",
        fmt_hint: str = "",
    ):
        self.code = code
        self.filename = filename
        self.folder_path = folder_path
        self.supplier_id = supplier_id
        self._human = human_text
        self.expected = expected or []
        self.missing = missing or []
        self.raw_excerpt = raw_excerpt
        self.fmt_hint = fmt_hint
        super().__init__(human_text)

    def human_text(self) -> str:
        return self._human

    def ai_prompt(self) -> str:
        exp = " / ".join(self.expected) or "（见解析规则）"
        miss = " / ".join(self.missing) or "（见原文节选）"
        raw = "\n".join("  " + ln for ln in self.raw_excerpt.splitlines()) or "（无文字层）"
        return f"""我要适配一个新的货盘 PDF 格式，报错码 {self.code}。

【问题现场】
- 文件：{self.filename}
- 来源文件夹：{self.folder_path}
- supplier_id={self.supplier_id}，已匹配格式：{self.fmt_hint or '未匹配到任何注册格式'}
- 期望标签：{exp}
- 实际未命中：{miss}
- PDF 原文前 25 行：
{raw}

【请按这几步改，走 worktree 分支，别碰运行目录】
1. 打开 app/services/product_hp_pdf.py
2. 若为「结构变了/标签改名」：在对应格式的解析函数里补新标签别名（正则）；
   若确属新格式：在 COMMON_SPECS 里新增一个规格（指纹函数 + 解析函数）并告知我 rule_key。
3. 新规则写好后在供应商档案页给该供应商绑定规则（写入 basic_product_hp_sup_pdfrule）。
4. 复用现有换算：1 inch = 2.54 cm、1 KG = 2.20462 LBS；尺寸拆长宽高各自 cm/inch，重量 kg/lbs。
5. 读不到的字段返回 None（写 NULL），不要填 0、不要阻断整批。
6. 不要改数据库已有的 22 列结构。
7. 验证：对 {self.filename} 调用 parse-pdf-batch，确认返回 ok，且双单位字段齐全。"""

    def as_detail(self) -> dict:
        return {
            "code": self.code,
            "message": self._human,
            "filename": self.filename,
            "folder_path": self.folder_path,
            "human_text": self._human,
            "ai_prompt": self.ai_prompt(),
            "raw_excerpt": self.raw_excerpt,
        }


# ---- 基础工具 ---------------------------------------------------------------

def _decimal(s: str | int | float | Decimal | None) -> Decimal | None:
    if s is None:
        return None
    try:
        v = Decimal(str(s).strip())
        return v if v.is_finite() else None
    except (InvalidOperation, ValueError):
        return None


def _q(v: Decimal | None) -> Decimal | None:
    """统一保留 2 位小数。"""
    return v.quantize(Decimal("0.01")) if v is not None else None


def _cm_to_inch(cm: Decimal | None) -> Decimal | None:
    return _q(cm / CM_PER_INCH) if cm is not None else None


def _inch_to_cm(inch: Decimal | None) -> Decimal | None:
    return _q(inch * CM_PER_INCH) if inch is not None else None


def _kg_to_lbs(kg: Decimal | None) -> Decimal | None:
    return _q(kg * LBS_PER_KG) if kg is not None else None


def _lbs_to_kg(lbs: Decimal | None) -> Decimal | None:
    return _q(lbs / LBS_PER_KG) if lbs is not None else None


def _set_size(fields: dict, prefix: str, cm: list[Decimal] | None, inch: list[Decimal] | None) -> None:
    """写一组尺寸（长宽高 × cm/inch）。"""
    for i, axis in enumerate(("length", "width", "height")):
        c = cm[i] if cm and i < len(cm) else None
        n = inch[i] if inch and i < len(inch) else None
        if c is None and n is not None:
            c = _inch_to_cm(n)
        if n is None and c is not None:
            n = _cm_to_inch(c)
        fields[f"{prefix}_{axis}_cm"] = _q(c)
        fields[f"{prefix}_{axis}_inch"] = _q(n)


def _set_weight(fields: dict, key: str, kg: Decimal | None, lbs: Decimal | None) -> None:
    if kg is None and lbs is not None:
        kg = _lbs_to_kg(lbs)
    if lbs is None and kg is not None:
        lbs = _kg_to_lbs(kg)
    fields[f"{key}_kg"] = _q(kg)
    fields[f"{key}_lbs"] = _q(lbs)


def _num_triplet(s: str) -> list[Decimal] | None:
    """从 '225*78*77.5' / '83.5 × 31.5 × 35' / '217x81x88.5' 提取三个数。"""
    nums = re.findall(r"\d+(?:\.\d+)?", s)
    if len(nums) < 3:
        return None
    vals = [_decimal(n) for n in nums[:3]]
    return vals if all(v is not None for v in vals) else None


def extract_text(data: bytes) -> str:
    """从 PDF 字节提取文字层。缺依赖/加密/损坏时抛可复制错误。"""
    try:
        import fitz  # PyMuPDF
    except ImportError as exc:
        raise RuntimeError(
            "后端缺少 PyMuPDF 依赖，请在 venv 执行 pip install -r requirements.txt 后重启服务"
        ) from exc
    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"PDF 无法打开或已损坏：{exc}") from exc
    pages = []
    for page in doc:
        pages.append(page.get_text("text"))
    doc.close()
    return "\n".join(pages)


def _excerpt(text: str, limit: int = 25) -> str:
    lines = [ln.rstrip() for ln in text.splitlines() if ln.strip()]
    return "\n".join(lines[:limit])


def parse_folder_path(folder_path: str) -> dict:
    """从相对路径解析 series / 采购价 / 运费 / code（颜色文件夹名）。

    形如：P31（产品409+运费147）/P31（产品409+运费147）/P31PU浅棕
    价格/运费可能出现在任意层级，如：沙发项目/P87（产品379+运费147）/.../P87黑色
    """
    parts = [p for p in re.split(r"[/\\]", (folder_path or "").strip()) if p]
    if not parts:
        return {"series": "", "purchase_price": None, "freight": None, "code": ""}
    first = parts[0]
    m = re.match(r"\s*([A-Za-z0-9]+)", first)
    series = m.group(1) if m else first
    # 价格/运费写在任意层级都算（如第二段 P87（产品379+运费147））
    path_text = " ".join(parts)
    price_m = re.search(r"产品\s*(\d+(?:\.\d+)?)", path_text)
    freight_m = re.search(r"运费\s*(\d+(?:\.\d+)?)", path_text)
    # code = 最末 file 目录的上一层（颜色款式文件夹名）
    code = ""
    if len(parts) >= 2:
        if parts[-1].lower() == "file":
            code = parts[-2]
        else:
            code = parts[-1]
    return {
        "series": series,
        "purchase_price": _decimal(price_m.group(1)) if price_m else None,
        "freight": _decimal(freight_m.group(1)) if freight_m else None,
        "code": code,
    }


# ---- 格式规格：指纹 + 解析函数 ---------------------------------------------

def _fingerprint_line_star(text: str) -> tuple[bool, list[str]]:
    """行式星号格式：产品尺寸用 * 分隔，公制 cm。"""
    miss = []
    if "产品尺寸" not in text:
        miss.append("产品尺寸")
    if not re.search(r"产品尺寸[：:]\s*\d+\s*\*\s*\d+\s*\*\s*\d+", text):
        miss.append("产品尺寸星号格式(如 225*78*77.5cm)")
    if "产品承重" not in text:
        miss.append("产品承重")
    return (not miss), miss


def _parse_line_star(text: str) -> tuple[dict, list[str]]:
    fields: dict = {k: None for k in ALL_FIELDS}
    blanks: list[str] = []

    def grab(pattern: str, group: int = 1) -> str | None:
        m = re.search(pattern, text, re.I)
        return m.group(group) if m else None

    # 产品尺寸：225*78*77.5cm
    s = grab(r"产品尺寸[：:]\s*([^\n\r]+)")
    if s:
        cm = _num_triplet(s)
        _set_size(fields, "product_size", cm, None)
    else:
        blanks.append("产品尺寸")

    # 包装尺寸：175*65*45cm
    s = grab(r"产品包装尺寸[：:]\s*([^\n\r]+)")
    if s:
        cm = _num_triplet(s)
        _set_size(fields, "package_size", cm, None)
    else:
        blanks.append("产品包装尺寸")

    # 净重：产品净重：51.35 KG / 产品净重（不带包材）：49.55 KG
    net = grab(r"产品净重(?:（[^）]*）)?[：:]\s*(\d+(?:\.\d+)?)\s*(KG|kg|LBS|lbs)?")
    if net:
        val = _decimal(net)
        unit = (grab(r"产品净重(?:（[^）]*）)?[：:]\s*\d+(?:\.\d+)?\s*(KG|kg|LBS|lbs)?") or "").upper()
        if unit.startswith("LB"):
            _set_weight(fields, "net_weight", None, val)
        else:
            _set_weight(fields, "net_weight", val, None)
    else:
        blanks.append("产品净重")

    # 毛重：产品毛重:56.35KG / 产品毛重：55 KG
    gross_s = grab(r"产品毛重[：:]\s*(\d+(?:\.\d+)?)\s*(KG|kg|LBS|lbs)?")
    if gross_s:
        unit = (grab(r"产品毛重[：:]\s*\d+(?:\.\d+)?\s*(KG|kg|LBS|lbs)?") or "").upper()
        val = _decimal(gross_s)
        if unit.startswith("LB"):
            _set_weight(fields, "gross_weight", None, val)
        else:
            _set_weight(fields, "gross_weight", val, None)
    else:
        blanks.append("产品毛重")

    # 承重：产品承重：750LBS
    load_s = grab(r"产品承重[：:]\s*(\d+(?:\.\d+)?)\s*(KG|kg|LBS|lbs)?")
    if load_s:
        unit = (grab(r"产品承重[：:]\s*\d+(?:\.\d+)?\s*(KG|kg|LBS|lbs)?") or "").upper()
        val = _decimal(load_s)
        if unit.startswith("KG"):
            _set_weight(fields, "load_capacity", val, None)
        else:
            _set_weight(fields, "load_capacity", None, val)
    else:
        blanks.append("产品承重")

    return fields, blanks


def _fingerprint_dual_unit(text: str) -> tuple[bool, list[str]]:
    """双单位括号格式：产品尺寸 inch（cm），只有毛重无净重。"""
    miss = []
    if "产品尺寸" not in text:
        miss.append("产品尺寸")
    if not re.search(r"产品尺寸[：:][^\n]*inch", text, re.I):
        miss.append("产品尺寸英寸标记(inch)")
    if not re.search(r"产品承重", text):
        miss.append("产品承重")
    return (not miss), miss


def _parse_dual_unit(text: str) -> tuple[dict, list[str]]:
    fields: dict = {k: None for k in ALL_FIELDS}
    blanks: list[str] = []

    def grab(pattern: str, group: int = 1) -> str | None:
        m = re.search(pattern, text, re.I)
        return m.group(group) if m else None

    # 产品尺寸：83.5 × 31.5 × 35 inch（213 × 81 × 90 cm）
    inch_s = grab(r"产品尺寸[：:]\s*([^\n（(]+?)\s*inch")
    cm_s = grab(r"产品尺寸[：:][^\n（(]*inch\s*[（(]\s*([^）)]+)", 1)
    inch = _num_triplet(inch_s) if inch_s else None
    cm = _num_triplet(cm_s) if cm_s else None
    if inch or cm:
        _set_size(fields, "product_size", cm, inch)
    else:
        blanks.append("产品尺寸")

    # 包装尺寸（P61 有，P62/P63 没有）
    p_inch = grab(r"产品包装尺寸[：:]\s*([^\n（(]+?)\s*inch")
    p_cm = grab(r"产品包装尺寸[：:][^\n（(]*inch\s*[（(]\s*([^）)]+)", 1)
    p_i = _num_triplet(p_inch) if p_inch else None
    p_c = _num_triplet(p_cm) if p_cm else None
    if p_i or p_c:
        _set_size(fields, "package_size", p_c, p_i)
    else:
        blanks.append("产品包装尺寸")

    # 净重：这种格式原文通常没有
    net_s = grab(r"产品净重(?:（[^）]*）)?[：:]\s*(\d+(?:\.\d+)?)")
    if net_s:
        _set_weight(fields, "net_weight", _decimal(net_s), None)
    else:
        blanks.append("产品净重")

    # 毛重：产品毛重：55 KG / 61KG / 61.5KG
    gross_s = grab(r"产品毛重[：:]\s*(\d+(?:\.\d+)?)\s*(KG|kg|LBS|lbs)?")
    if gross_s:
        unit = (grab(r"产品毛重[：:]\s*\d+(?:\.\d+)?\s*(KG|kg|LBS|lbs)?") or "").upper()
        val = _decimal(gross_s)
        if unit.startswith("LB"):
            _set_weight(fields, "gross_weight", None, val)
        else:
            _set_weight(fields, "gross_weight", val, None)
    else:
        blanks.append("产品毛重")

    # 承重：产品承重：750 LBS（约340 KG）
    load_s = grab(r"产品承重[：:]\s*(\d+(?:\.\d+)?)\s*(KG|kg|LBS|lbs)?")
    if load_s:
        unit = (grab(r"产品承重[：:]\s*\d+(?:\.\d+)?\s*(KG|kg|LBS|lbs)?") or "").upper()
        val = _decimal(load_s)
        if unit.startswith("KG"):
            _set_weight(fields, "load_capacity", val, None)
        else:
            _set_weight(fields, "load_capacity", None, val)
    else:
        blanks.append("产品承重")

    return fields, blanks


def _block_after_label(text: str, label: str) -> str | None:
    """标签独占一行（可带英文括号），取其后连续值行，直到下一个中文标签行或空行。"""
    lines = text.splitlines()
    for i, ln in enumerate(lines):
        if ln.strip().startswith(label):
            buf: list[str] = []
            for nxt in lines[i + 1:]:
                t = nxt.strip()
                if not t:
                    break
                if re.match(r"^[\u4e00-\u9fa5][^\uff08(]*[\uff08(]", t) or t.lower().startswith("note"):
                    break
                buf.append(t)
            return "\n".join(buf) if buf else None
    return None


def _fingerprint_line_label(text: str) -> tuple[bool, list[str]]:
    """换行标签式：中文标签（English）独占一行、值在下一行，尺寸含 inch/cm。"""
    miss: list[str] = []
    if "产品尺寸" not in text:
        miss.append("产品尺寸")
    if not re.search(r"产品尺寸[（(][^）)]*[）)]\s*[\r\n]+\s*[\d.]+\s*[×*xX]", text):
        miss.append("产品尺寸换行标签式(标签带英文括号,值在下一行)")
    if "产品承重" not in text:
        miss.append("产品承重")
    if "产品毛重" not in text:
        miss.append("产品毛重")
    return (not miss), miss


def _parse_line_label(text: str) -> tuple[dict, list[str]]:
    """换行标签式解析：产品尺寸/包装尺寸/承重/毛重/净重；缺字段留 None 不阻断。"""
    fields: dict = {k: None for k in ALL_FIELDS}
    blanks: list[str] = []
    triplet = r"([\d.]+)\s*[×*xX]\s*([\d.]+)\s*[×*xX]\s*([\d.]+)"

    # 产品尺寸：inch / cm 双写法，如 "82.2 × 31.2 × 29.5 inch / 209 × 79.5 × 76 cm"
    size_block = _block_after_label(text, "产品尺寸")
    if size_block:
        flat = re.sub(r"\s+", " ", size_block)
        inch_m = re.search(triplet + r"\s*inch", flat, re.I)
        cm_m = re.search(r"inch\s*/\s*" + triplet + r"\s*cm", flat, re.I)
        if not cm_m:
            cm_m = re.search(triplet + r"\s*cm", flat, re.I)
        inch = [_decimal(x) for x in inch_m.groups()] if inch_m else None
        cm = [_decimal(x) for x in cm_m.groups()] if cm_m else None
        got = ((inch and all(v is not None for v in inch)) or
               (cm and all(v is not None for v in cm)))
        if got:
            _set_size(fields, "product_size", cm, inch)
        else:
            blanks.append("产品尺寸")
    else:
        blanks.append("产品尺寸")

    # 包装尺寸（有则解析，无则留空）
    pkg_block = _block_after_label(text, "产品包装尺寸")
    if pkg_block:
        flat = re.sub(r"\s+", " ", pkg_block)
        inch_m = re.search(triplet + r"\s*inch", flat, re.I)
        cm_m = re.search(triplet + r"\s*cm", flat, re.I)
        inch = [_decimal(x) for x in inch_m.groups()] if inch_m else None
        cm = [_decimal(x) for x in cm_m.groups()] if cm_m else None
        got = ((inch and all(v is not None for v in inch)) or
               (cm and all(v is not None for v in cm)))
        if got:
            _set_size(fields, "package_size", cm, inch)
        else:
            blanks.append("产品包装尺寸")
    else:
        blanks.append("产品包装尺寸")

    # 承重 / 毛重 / 净重：换行取值，识别 KG/LBS（未标单位默认 LBS）
    for label, key in (("产品承重", "load_capacity"), ("产品毛重", "gross_weight"), ("产品净重", "net_weight")):
        blk = _block_after_label(text, label)
        if blk:
            m = re.search(r"(\d+(?:\.\d+)?)\s*(KG|LBS)?", blk, re.I)
            if m:
                val = _decimal(m.group(1))
                unit = (m.group(2) or "").upper()
                if unit.startswith("KG"):
                    _set_weight(fields, key, val, None)
                else:
                    _set_weight(fields, key, None, val)
                continue
        blanks.append(label)

    return fields, blanks


def _fingerprint_p80_star_alias(text: str) -> tuple[bool, list[str]]:
    """P80 老款货盘：行式星号(cm) + 承重写作「沙发承重」+ 毛重/净重/包装尺寸省略「产品」前缀。

    与 sofa_common 的 line_star 区别：后者要求「产品承重」，本规则以「沙发承重/承重」为特征，
    由供应商档案按优先级并存绑定，指纹自动分流，互不修改旧规则。
    """
    miss: list[str] = []
    if "产品尺寸" not in text:
        miss.append("产品尺寸")
    if not re.search(r"产品尺寸[：:]\s*\d+\s*\*\s*\d+\s*\*\s*\d+", text):
        miss.append("产品尺寸星号格式(如 224*77*77.5cm)")
    if not re.search(r"(?<!产品)(?:沙发承重|承重)\s*[：:]\s*\d+", text):
        miss.append("沙发承重/承重")
    return (not miss), miss


def _parse_p80_star_alias(text: str) -> tuple[dict, list[str]]:
    """P80 老款标签别名解析：复用公共换算工具，不触碰 sofa_common 解析函数。"""
    fields: dict = {k: None for k in ALL_FIELDS}
    blanks: list[str] = []

    def grab(pattern: str, group: int = 1) -> str | None:
        m = re.search(pattern, text, re.I)
        return m.group(group) if m else None

    def num_unit(label_pattern: str) -> tuple[Decimal | None, str]:
        m = re.search(label_pattern + r"[：:]\s*(\d+(?:\.\d+)?)\s*(KG|kg|LBS|lbs)?", text, re.I)
        if not m:
            return None, ""
        return _decimal(m.group(1)), (m.group(2) or "").upper()

    # 产品尺寸：224*77*77.5cm
    s = grab(r"产品尺寸[：:]\s*([^\n\r]+)")
    cm = _num_triplet(s) if s else None
    if cm:
        _set_size(fields, "product_size", cm, None)
    else:
        blanks.append("产品尺寸")

    # 包装尺寸：176*65*45cm（别名：包装尺寸|产品包装尺寸）
    s = grab(r"(?:产品包装尺寸|包装尺寸)[：:]\s*([^\n\r]+)")
    cm = _num_triplet(s) if s else None
    if cm:
        _set_size(fields, "package_size", cm, None)
    else:
        blanks.append("包装尺寸")

    # 净重：54.5kg（别名：净重|产品净重）
    val, unit = num_unit(r"(?:产品净重(?:（[^）]*）)?|净重)")
    if val is not None:
        _set_weight(fields, "net_weight", None, val) if unit.startswith("LB") else _set_weight(fields, "net_weight", val, None)
    else:
        blanks.append("净重")

    # 毛重：64kg（别名：毛重|产品毛重）
    val, unit = num_unit(r"(?:产品毛重|毛重)")
    if val is not None:
        _set_weight(fields, "gross_weight", None, val) if unit.startswith("LB") else _set_weight(fields, "gross_weight", val, None)
    else:
        blanks.append("毛重")

    # 沙发承重：750LBS（别名：沙发承重|承重|产品承重）
    val, unit = num_unit(r"(?:产品承重|沙发承重|承重)")
    if val is not None:
        _set_weight(fields, "load_capacity", val, None) if unit.startswith("KG") else _set_weight(fields, "load_capacity", None, val)
    else:
        blanks.append("沙发承重")

    return fields, blanks


def _fingerprint_p81_star_noload(text: str) -> tuple[bool, list[str]]:
    """P81 老款货盘：行式星号(cm) + 有毛重标签，但全文无承重规格。

    与 sofa_common / cn_star_cm_alias 区别：后两者把承重当必填特征；本规则明确不要求承重，
    承重字段由解析器留 None（写 NULL），不阻断整批。按 priority 排在两条之后，仅在两者都不命中时兜底。
    """
    miss: list[str] = []
    if "产品尺寸" not in text:
        miss.append("产品尺寸")
    if not re.search(r"产品尺寸[：:]\s*\d+\s*\*\s*\d+\s*\*\s*\d+", text):
        miss.append("产品尺寸星号格式(如 215*78*77.5cm)")
    if not re.search(r"(?:产品毛重|毛重)\s*[：:]\s*\d+", text):
        miss.append("产品毛重/毛重")
    return (not miss), miss


def _parse_p81_star_noload(text: str) -> tuple[dict, list[str]]:
    """P81 老款：尺寸/毛重/净重按别名解析；承重缺失留 None，不阻断。"""
    fields: dict = {k: None for k in ALL_FIELDS}
    blanks: list[str] = []

    def grab(pattern: str, group: int = 1) -> str | None:
        m = re.search(pattern, text, re.I)
        return m.group(group) if m else None

    def num_unit(label_pattern: str) -> tuple[Decimal | None, str]:
        m = re.search(label_pattern + r"[：:]\s*(\d+(?:\.\d+)?)\s*(KG|kg|LBS|lbs)?", text, re.I)
        if not m:
            return None, ""
        return _decimal(m.group(1)), (m.group(2) or "").upper()

    # 产品尺寸：215*78*77.5cm
    s = grab(r"产品尺寸[：:]\s*([^\n\r]+)")
    cm = _num_triplet(s) if s else None
    if cm:
        _set_size(fields, "product_size", cm, None)
    else:
        blanks.append("产品尺寸")

    # 包装尺寸：P81 只有「包装：1 箱包」无三围，留 None
    s = grab(r"(?:产品包装尺寸|包装尺寸)[：:]\s*([^\n\r]+)")
    cm = _num_triplet(s) if s else None
    if cm:
        _set_size(fields, "package_size", cm, None)
    else:
        blanks.append("包装尺寸")

    # 净重：产品净重：44KGS
    val, unit = num_unit(r"(?:产品净重(?:（[^）]*）)?|净重)")
    if val is not None:
        _set_weight(fields, "net_weight", None, val) if unit.startswith("LB") else _set_weight(fields, "net_weight", val, None)
    else:
        blanks.append("净重")

    # 毛重：产品毛重：50KG
    val, unit = num_unit(r"(?:产品毛重|毛重)")
    if val is not None:
        _set_weight(fields, "gross_weight", None, val) if unit.startswith("LB") else _set_weight(fields, "gross_weight", val, None)
    else:
        blanks.append("毛重")

    # 承重：P81 无承重规格（描述句里的「承重能力」不算），留 None
    val, unit = num_unit(r"(?:产品承重|沙发承重|承重)")
    if val is not None:
        _set_weight(fields, "load_capacity", val, None) if unit.startswith("KG") else _set_weight(fields, "load_capacity", None, val)
    else:
        blanks.append("承重")

    return fields, blanks


def _fingerprint_p11_star_inch(text: str) -> tuple[bool, list[str]]:
    """P11 老款货盘：产品尺寸行式星号(inch, 可带小数) + 有毛重标签，全文无承重规格。

    与 sofa_common / cn_star_cm_alias / cn_star_cm_noload 区别：后三者尺寸要求 cm 且正则不支持小数首位；
    本规则以「尺寸星号后带 inch 单位」为特征，承重允许缺失（写 NULL 不阻断）。
    按 priority 排在三条之后，仅在它们都不命中时接管，互不修改旧规则。
    """
    miss: list[str] = []
    if "产品尺寸" not in text:
        miss.append("产品尺寸")
    if not re.search(
        r"产品尺寸[：:]\s*\d+(?:\.\d+)?\s*\*\s*\d+(?:\.\d+)?\s*\*\s*\d+(?:\.\d+)?\s*inch",
        text, re.I,
    ):
        miss.append("产品尺寸星号英寸格式(如 87.60*30.71*30.12inch)")
    if not re.search(r"(?:产品毛重|毛重)\s*[：:]\s*\d+", text):
        miss.append("产品毛重/毛重")
    return (not miss), miss


def _parse_p11_star_inch(text: str) -> tuple[dict, list[str]]:
    """P11 老款：尺寸按行内单位(cm/inch)双向换算；重量 kg/lbs 双向换算；承重缺失留 None。"""
    fields: dict = {k: None for k in ALL_FIELDS}
    blanks: list[str] = []

    def grab(pattern: str, group: int = 1) -> str | None:
        m = re.search(pattern, text, re.I)
        return m.group(group) if m else None

    def num_unit(label_pattern: str) -> tuple[Decimal | None, str]:
        m = re.search(label_pattern + r"[：:]\s*(\d+(?:\.\d+)?)\s*(KG|kg|LBS|lbs)?", text, re.I)
        if not m:
            return None, ""
        return _decimal(m.group(1)), (m.group(2) or "").upper()

    def set_size_line(prefix: str, line: str | None) -> None:
        """从一行三围数 + 行内单位(cm/inch)写入双单位尺寸。"""
        vals = _num_triplet(line) if line else None
        if not vals:
            blanks.append(prefix)
            return
        if re.search(r"inch", line or "", re.I):
            _set_size(fields, prefix, None, vals)
        else:
            _set_size(fields, prefix, vals, None)

    # 产品尺寸：87.60*30.71*30.12inch
    set_size_line("product_size", grab(r"产品尺寸[：:]\s*([^\n\r]+)"))

    # 产品包装尺寸：191*65.5*38.5cm（别名：包装尺寸|产品包装尺寸）
    set_size_line("package_size", grab(r"(?:产品包装尺寸|包装尺寸)[：:]\s*([^\n\r]+)"))

    # 净重：103.07LBS（别名：净重|产品净重）
    val, unit = num_unit(r"(?:产品净重(?:（[^）]*）)?|净重)")
    if val is not None:
        _set_weight(fields, "net_weight", None, val) if unit.startswith("LB") else _set_weight(fields, "net_weight", val, None)
    else:
        blanks.append("净重")

    # 毛重：53.5kg（别名：毛重|产品毛重）
    val, unit = num_unit(r"(?:产品毛重|毛重)")
    if val is not None:
        _set_weight(fields, "gross_weight", None, val) if unit.startswith("LB") else _set_weight(fields, "gross_weight", val, None)
    else:
        blanks.append("毛重")

    # 承重：P11 无承重规格（描述句里的「承重能力」不算），留 None 不阻断
    val, unit = num_unit(r"(?:产品承重|沙发承重|承重)")
    if val is not None:
        _set_weight(fields, "load_capacity", val, None) if unit.startswith("KG") else _set_weight(fields, "load_capacity", None, val)
    else:
        blanks.append("承重")

    return fields, blanks


def _fingerprint_p18_en_cm(text: str) -> tuple[bool, list[str]]:
    """P18 英文货盘：Product Dimensions 星号(cm) + Gross/Net Weight 英文标签，无承重规格。

    与现有四条中文规则区别：本规则以英文标签为特征，尺寸单位 cm；承重允许缺失（写 NULL）。
    按 priority 排在中文规则之后，仅在它们都不命中时接管，互不修改旧规则。
    """
    miss: list[str] = []
    if not re.search(r"Product\s*Dimensions?\s*[：:]", text, re.I):
        miss.append("Product Dimensions")
    if not re.search(
        r"Product\s*Dimensions?\s*[：:]\s*\d+(?:\.\d+)?\s*\*\s*\d+(?:\.\d+)?\s*\*\s*\d+(?:\.\d+)?\s*cm",
        text, re.I,
    ):
        miss.append("Product Dimensions 星号cm格式(如 218*77*77.8cm)")
    if not re.search(r"(?:Gross Weight|Net Weight)\s*[：:]\s*\d+", text, re.I):
        miss.append("Gross Weight/Net Weight")
    return (not miss), miss


def _parse_p18_en_cm(text: str) -> tuple[dict, list[str]]:
    """P18 英文货盘：尺寸 cm→inch、重量 kg→lbs；承重/包装三围缺失留 None。"""
    fields: dict = {k: None for k in ALL_FIELDS}
    blanks: list[str] = []

    def num_unit(label_pattern: str) -> tuple[Decimal | None, str]:
        m = re.search(label_pattern + r"[：:]\s*(\d+(?:\.\d+)?)\s*(KG|kg|LBS|lbs)?", text, re.I)
        if not m:
            return None, ""
        return _decimal(m.group(1)), (m.group(2) or "").upper()

    # Product Dimensions: 218*77*77.8cm
    m = re.search(r"Product\s*Dimensions?\s*[：:]\s*([^\n\r]+)", text, re.I)
    vals = _num_triplet(m.group(1)) if m else None
    if vals:
        _set_size(fields, "product_size", vals, None)
    else:
        blanks.append("产品尺寸")

    # 包装尺寸：P18 的 Packaging 只有纸箱描述无三围，留 None
    blanks.append("包装尺寸")

    # Gross Weight: 52kg
    val, unit = num_unit(r"Gross\s*Weight")
    if val is not None:
        _set_weight(fields, "gross_weight", None, val) if unit.startswith("LB") else _set_weight(fields, "gross_weight", val, None)
    else:
        blanks.append("毛重")

    # Net Weight: 47kg
    val, unit = num_unit(r"Net\s*Weight")
    if val is not None:
        _set_weight(fields, "net_weight", None, val) if unit.startswith("LB") else _set_weight(fields, "net_weight", val, None)
    else:
        blanks.append("净重")

    # 承重：P18 无承重规格，留 None 不阻断
    val, unit = num_unit(r"(?:Load\s*Capacity|Weight\s*Capacity|产品承重|沙发承重|承重)")
    if val is not None:
        _set_weight(fields, "load_capacity", val, None) if unit.startswith("KG") else _set_weight(fields, "load_capacity", None, val)
    else:
        blanks.append("承重")

    return fields, blanks


FormatSpec = tuple[str, Callable[[str], tuple[bool, list[str]]], Callable[[str], tuple[dict, list[str]]]]


def _fingerprint_sofa_common(text: str) -> tuple[bool, list[str]]:
    """沙发厂通用规则：行式星号(cm) 或 双单位括号(inch/cm) 任一命中即可。"""
    ok_star, miss_star = _fingerprint_line_star(text)
    if ok_star:
        return True, []
    ok_dual, miss_dual = _fingerprint_dual_unit(text)
    if ok_dual:
        return True, []
    ok_label, miss_label = _fingerprint_line_label(text)
    if ok_label:
        return True, []
    # 三种都不命中：合并缺失提示，便于排错
    return False, list(dict.fromkeys(miss_star + miss_dual + miss_label))


def _parse_sofa_common(text: str) -> tuple[dict, list[str]]:
    """按内容自动分流到对应子解析器；两者都不命中时按行式尽量提取。"""
    if _fingerprint_line_star(text)[0]:
        return _parse_line_star(text)
    if _fingerprint_dual_unit(text)[0]:
        return _parse_dual_unit(text)
    if _fingerprint_line_label(text)[0]:
        return _parse_line_label(text)
    return _parse_line_star(text)


# ---- 规则库 ---------------------------------------------------------------
# rule_key → (显示名, 指纹函数, 解析函数)。这是「规则本体」的唯一注册表。
# 同一供应商的多种写法合并为一条规则，内部按内容自动分流，避免前端出现多个选项。
COMMON_SPECS: dict[str, FormatSpec] = {
    "sofa_common": ("沙发厂通用(自动识别)", _fingerprint_sofa_common, _parse_sofa_common),
    "cn_star_cm_alias": ("中文星号尺寸(承重别名)", _fingerprint_p80_star_alias, _parse_p80_star_alias),
    "cn_star_cm_noload": ("中文星号尺寸(无承重)", _fingerprint_p81_star_noload, _parse_p81_star_noload),
    "cn_star_inch": ("中文星号尺寸(inch)", _fingerprint_p11_star_inch, _parse_p11_star_inch),
    "en_star_cm": ("英文星号尺寸(cm)", _fingerprint_p18_en_cm, _parse_p18_en_cm),
}

# 规则特征描述（规则卡用，给人看这条规则认什么格式）
RULE_FINGERPRINT_DESC: dict[str, str] = {
    "sofa_common": "沙发厂 PDF 通用规则：自动识别「行式星号(cm)」「双单位括号(inch/cm)」「换行标签式(标签带英文括号+值换行)」三种写法",
    "cn_star_cm_alias": "中文标签：产品尺寸行式星号(cm)；承重写作「沙发承重/承重」；毛重/净重/包装尺寸省略「产品」前缀。例：224*77*77.5cm / 沙发承重：750LBS / 毛重：64kg / 净重：54.5kg",
    "cn_star_cm_noload": "中文标签：产品尺寸行式星号(cm) + 有毛重标签，但全文无承重规格（承重写 NULL 不阻断）。例：215*78*77.5cm / 产品毛重：50KG / 产品净重：44KGS",
    "cn_star_inch": "中文标签：产品尺寸行式星号(inch, 可带小数) + 有毛重标签，全文无承重规格（承重写 NULL 不阻断）。例：87.60*30.71*30.12inch / 产品毛重：53.5kg / 产品净重：103.07LBS / 产品包装尺寸：191*65.5*38.5cm",
    "en_star_cm": "英文标签：Product Dimensions 星号(cm) + Gross Weight/Net Weight，无承重/包装三围（写 NULL 不阻断）。例：Product Dimensions: 218*77*77.8cm / Gross Weight: 52kg / Net Weight: 47kg",
}

# 旧规则 key 别名：存量绑定若仍写 line_star/dual_unit，自动指向合并后的通用规则，避免失效。
LEGACY_RULE_ALIASES: dict[str, str] = {
    "line_star": "sofa_common",
    "dual_unit": "sofa_common",
}


def list_rule_options() -> list[dict]:
    """规则库下拉选项：供供应商档案绑定页选规则。"""
    return [
        {"rule_key": key, "rule_name": label, "fingerprint_desc": RULE_FINGERPRINT_DESC.get(key, "")}
        for key, (label, _fp, _parser) in COMMON_SPECS.items()
    ]


# ---- 主解析入口 -------------------------------------------------------------

def parse_pdf(
    data: bytes,
    filename: str,
    folder_path: str,
    supplier_id: int | None,
    spec_keys: list[str] | None = None,
) -> tuple[dict, list[str], str]:
    """解析单个 PDF。返回 (fields, blanks, fmt_label)。

    spec_keys：由 API 从规则表按 supplier_id 查出的、已启用规则的 rule_key 列表（按 priority 排序）。
    为空则该供应商未绑定任何规则 → 报 NO_RULE_BOUND，不做全局兜底（避免串味）。
    字段读不到留 None（不阻断）；整体结构异常抛 PdfParseError。
    """
    text = extract_text(data)
    if len(text.strip()) < 20:
        raise PdfParseError(
            code="NO_TEXT_OR_SCANNED",
            filename=filename,
            folder_path=folder_path,
            supplier_id=supplier_id,
            human_text="PDF 没有文字层（疑似扫描件），当前不支持 OCR，无法提取字段。",
            expected=["产品尺寸", "产品承重"],
            raw_excerpt=_excerpt(text),
        )

    if not spec_keys:
        raise PdfParseError(
            code="NO_RULE_BOUND",
            filename=filename,
            folder_path=folder_path,
            supplier_id=supplier_id,
            human_text="该供应商尚未在档案里绑定任何 PDF 解析规则，已阻断入库。请到「供应商档案 → 编辑 → PDF 导入规则」勾选规则后重试。",
            expected=["需在供应商档案绑定至少一条规则"],
            missing=["规则表无该供应商的启用规则"],
            raw_excerpt=_excerpt(text),
        )

    has_dimension = "产品尺寸" in text or "Product Size" in text
    matched_key = None
    matched_miss: list[str] = []
    for key in spec_keys:
        # 兼容存量绑定的旧 key，映射到合并后的通用规则
        key = LEGACY_RULE_ALIASES.get(key, key)
        spec = COMMON_SPECS.get(key)
        if spec is None:
            matched_miss.append(f"未知规则 {key}")
            continue
        label, fingerprint, _parser = spec
        ok, miss = fingerprint(text)
        if ok:
            matched_key = key
            break
        matched_miss = miss

    if matched_key is None:
        # 有尺寸标签但指纹不符 → 结构变了/标签改名；完全没有 → 未知格式
        code = "STRUCTURE_CHANGED" if has_dimension else "UNKNOWN_FORMAT"
        raise PdfParseError(
            code=code,
            filename=filename,
            folder_path=folder_path,
            supplier_id=supplier_id,
            human_text=(
                "PDF 里能识别到产品尺寸标签，但格式与该供应商已绑定的规则都不一致（可能标签改名或结构变化），已阻断入库。"
                if has_dimension else
                "PDF 结构未匹配到该供应商任何已绑定规则，无法可靠提取字段，已阻断入库。"
            ),
            expected=["产品尺寸", "产品承重", "产品毛重"],
            missing=matched_miss or ["未匹配到格式"],
            raw_excerpt=_excerpt(text),
            fmt_hint=" / ".join(spec_keys),
        )

    label, _fp, parser = COMMON_SPECS[matched_key]
    fields, blanks = parser(text)
    return fields, blanks, label


def build_field_prompt(
    filename: str,
    code: str,
    field_key: str,
    current_value: str,
    raw_excerpt: str,
) -> str:
    """单字段修复提示词（前端「复制此字段」用）。"""
    return f"""我要修正货盘 PDF 的一个识别字段，请改解析器规则。

【问题现场】
- 文件：{filename}（编码 {code}）
- 字段：{field_key}
- 当前识别值：{current_value or '（空，未识别）'}
- PDF 原文节选：
{chr(10).join('  ' + ln for ln in raw_excerpt.splitlines())}

【请按这几步改，走 worktree 分支】
1. 打开 app/services/product_hp_pdf.py，找到对应格式的解析函数（_parse_line_star / _parse_dual_unit）。
2. 修正 {field_key} 的提取正则，注意双单位换算：1 inch = 2.54 cm、1 KG = 2.20462 LBS。
3. 读不到时返回 None（写 NULL），不要填 0。
4. 验证：对该 PDF 调用 parse-pdf-batch，确认 {field_key} 输出正确。"""
