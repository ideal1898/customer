"""公司主体模型：大陆公司 / 香港公司主数据。

一条记录 = 一个公司主体。店铺通过 basic_shops.company_id 单选引用本表；
删除公司主体前必须校验是否仍被店铺引用。
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base

# 注册地区取值
REGION_MAINLAND = "mainland"
REGION_HONGKONG = "hongkong"
REGIONS = [REGION_MAINLAND, REGION_HONGKONG]

# 状态取值
ENTITY_STATUS_ACTIVE = "active"
ENTITY_STATUS_DISABLED = "disabled"


class Company(Base):
    """公司主体：大陆公司或香港公司的登记信息。"""

    __tablename__ = "basic_companies"
    __table_args__ = (
        UniqueConstraint("company_name", name="uq_company_name"),
        # 业务唯一键：香港公司注册编号 / 大陆统一社会信用代码。
        # MySQL 唯一索引允许多个 NULL，因此未填编号的大陆公司不冲突。
        UniqueConstraint("credit_code", name="uq_companies_credit_code"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    company_name: Mapped[str] = mapped_column(String(128), index=True, comment="公司名称（中文）")
    short_name: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="公司简称（人工录入，企查查等页面无此字段）"
    )
    company_name_en: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="公司名称（英文/香港注册名）"
    )
    region: Mapped[str] = mapped_column(
        String(16), index=True, comment="注册地区 mainland/hongkong"
    )
    entity_type: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="组织形式：有限责任公司/私人有限公司等"
    )
    credit_code: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="统一社会信用代码/公司注册编号"
    )
    registered_address: Mapped[str | None] = mapped_column(
        String(255), nullable=True, comment="注册地址"
    )
    legal_rep: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="法定代表人/董事"
    )
    established_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="成立日期")
    registered_capital: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 2), nullable=True, comment="注册资本/已发行股本"
    )
    currency: Mapped[str | None] = mapped_column(String(8), nullable=True, comment="币种 CNY/HKD/USD")
    business_scope: Mapped[str | None] = mapped_column(
        String(500), nullable=True, comment="经营范围/业务性质"
    )
    tax_type: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="纳税人类型/税务状态"
    )
    bank_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="主要开户行")
    status: Mapped[str] = mapped_column(
        String(16), default=ENTITY_STATUS_ACTIVE, comment="状态 active/disabled"
    )
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")

    # ---- 香港公司注册资料 PDF 导入的补充信息（13 项）----
    # 统一用 VARCHAR 保留 PDF 抽取原文：解析结果本就是字符串，手工补录也最宽容，
    # 避免日期/金额格式差异导致 Pydantic 校验 422 让整单导入失败。
    # 后续若要按日期做 BR 到期提醒，再单独迁移为 DATE / DECIMAL。
    br_certificate_no: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="商业登记证号码"
    )
    br_valid_from: Mapped[str | None] = mapped_column(
        String(16), nullable=True, comment="BR 生效日期（ISO 或原文）"
    )
    br_valid_until: Mapped[str | None] = mapped_column(
        String(16), nullable=True, comment="BR 届满日期（ISO 或原文）"
    )
    br_fee_hkd: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="BR 登记费及征费（港元，原文）"
    )
    share_count: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="已发行股份数目"
    )
    paid_up_capital: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="已缴股本"
    )
    company_secretary: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="公司秘书"
    )
    secretary_br_no: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="公司秘书 BR 编号"
    )
    tcsp_licence_no: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="TCSP 牌照编号"
    )
    legal_status: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="法律地位（如法人团体）"
    )
    nnc1_sign_date: Mapped[str | None] = mapped_column(
        String(16), nullable=True, comment="NNC1 签署日期（ISO 或原文）"
    )
    contact_email: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="NNC1 联络邮箱（原件常为空，可补录）"
    )
    contact_phone: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="NNC1 联络电话（原件常为空，可补录）"
    )

    # ---- PDF 导入溯源（不进 CompanyCreate/Update，由 upsert 接口写入）----
    source_doc_sha256: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="PDF 原件 SHA256 指纹（原件不上传，仅存单向指纹）"
    )
    source_doc_imported_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, comment="最后一次 PDF 导入时间"
    )

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
