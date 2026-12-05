"""财务扩展模型：请款类型、收款账号档案、其他请款申请单、分录规则、记账凭证。

设计约定：
- 请款类型 = 原来的费用类型/业务类型，按单据(source)隔离；规则只存类型 ID，改名不影响分录。
- 主体(entity) 决定会计准则：mainland→CAS，hk→HKFRS。
- 收款三项做快照存在请款申请单上，档案日后改动不篡改历史单据。
- 凭证=主表+分录明细；香港万里汇付款的手续费以 is_fee 标记的第二条借方行体现。
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base

ENTITY_LABELS = {"mainland": "内地公司", "hk": "香港公司"}
SOURCE_LABELS = {"payment": "请款申请单", "request": "其他请款申请单", "receipt": "收款单"}

# 其他请款申请单状态机（不含审批流，全手工）
OTHER_REQUEST_STATUSES = ["draft", "approved", "paid", "cancelled"]


class RequestType(Base):
    """请款类型字典：替代原费用类型用于分录匹配，按单据隔离。"""

    __tablename__ = "finance_request_types"
    __table_args__ = (
        UniqueConstraint("source", "name", name="uq_fin_req_type_source_name"),
        Index("ix_fin_req_type_src", "source"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(64), comment="请款类型名称")
    source: Mapped[str] = mapped_column(
        String(16), default="request", comment="归属单据：payment/request/receipt"
    )
    nature: Mapped[str] = mapped_column(
        String(16), default="expense", comment="expense 费用 / asset 资产 / receipt 收款"
    )
    default_debit_subject: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="默认借方科目（CAS，供参考）"
    )
    default_debit_subject_hk: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="默认借方科目（HKFRS，供参考）"
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否启用")
    sort: Mapped[int] = mapped_column(Integer, default=0, comment="排序")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class PayeeAccount(Base):
    """收款账号档案：弹窗选择用。与我司付款账户(finance_fund_accounts)是两回事。"""

    __tablename__ = "finance_payee_accounts"
    __table_args__ = (Index("ix_fin_payee_type", "account_type"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    account_type: Mapped[str] = mapped_column(
        String(24), default="bank", comment="银行转账/wechat/alipay/jd/taobao/xianyu"
    )
    account_no: Mapped[str] = mapped_column(String(64), comment="收款账号")
    account_name: Mapped[str] = mapped_column(String(128), comment="收款姓名")
    bank_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="开户行/渠道")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class OtherPaymentRequest(Base):
    """其他请款申请单：全手工录入，不走审批流，直接生成分录与凭证。"""

    __tablename__ = "finance_other_payment_requests"
    __table_args__ = (
        Index("ix_fin_other_req_status", "status"),
        Index("ix_fin_other_req_entity", "entity"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    request_no: Mapped[str] = mapped_column(
        String(32), unique=True, index=True, comment="单号 QKQT-YYYYMMDD-NNN"
    )
    entity: Mapped[str] = mapped_column(String(16), default="mainland", comment="付款主体")
    applicant_name: Mapped[str] = mapped_column(String(64), default="", comment="申请人")
    department: Mapped[str | None] = mapped_column(String(64), nullable=True)
    apply_date: Mapped[date] = mapped_column(Date, comment="申请日期")
    purpose: Mapped[str] = mapped_column(String(255), default="", comment="用途说明")

    request_type_id: Mapped[int] = mapped_column(comment="请款类型 ID")
    request_type_name: Mapped[str] = mapped_column(String(64), comment="请款类型名称快照")
    subject_code: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="借方科目编码")
    subject_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="借方科目名称")

    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), comment="金额（原币）")
    currency: Mapped[str] = mapped_column(String(3), default="CNY")
    exchange_rate: Mapped[Decimal] = mapped_column(Numeric(12, 6), default=Decimal("1"))
    amount_cny: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"))
    fee: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), comment="手续费（香港万里汇）"
    )

    pay_account_id: Mapped[int | None] = mapped_column(
        ForeignKey("finance_fund_accounts.id"), nullable=True, index=True, comment="我司付款账户"
    )
    pay_account_name: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="付款账户快照")

    account_type: Mapped[str] = mapped_column(
        String(24), default="bank", comment="收款渠道类型"
    )
    payee: Mapped[str] = mapped_column(String(128), comment="收款方")
    payee_account_id: Mapped[int | None] = mapped_column(nullable=True, comment="收款账号档案ID")
    rcv_account: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="收款账号快照")
    rcv_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="收款姓名快照")
    rcv_bank: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="开户行快照")
    rcv_remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="收款备注/附言")

    expect_pay_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="draft", index=True)
    voucher_id: Mapped[int | None] = mapped_column(nullable=True, comment="生成的凭证ID")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_by: Mapped[int | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class AccountingRule(Base):
    """分录规则：主体 + 单据 + 请款类型 三维精确匹配，priority 小者优先。"""

    __tablename__ = "finance_accounting_rules"
    __table_args__ = (
        UniqueConstraint("entity", "source", "pool_cat", name="uq_fin_rule_match"),
        Index("ix_fin_rule_match", "entity", "source", "pool_cat", "priority"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(64), comment="规则名称（请款类型名）")
    entity: Mapped[str] = mapped_column(String(16), default="mainland", comment="主体")
    source: Mapped[str] = mapped_column(String(16), default="request", comment="单据")
    request_type_id: Mapped[int] = mapped_column(comment="请款类型 ID（旧，兼容）")
    pool_cat: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True, comment="来源请款池类型（新匹配维度）")
    debit_subject: Mapped[str] = mapped_column(String(128), comment="借方科目（全称）")
    credit_mode: Mapped[str] = mapped_column(
        String(16), default="account", comment="account 按付款账户动态 / fixed 固定科目"
    )
    credit_subject: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="固定贷方科目")
    fee_subject: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="手续费科目（香港万里汇）"
    )
    priority: Mapped[int] = mapped_column(Integer, default=99)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class Voucher(Base):
    """记账凭证主表。"""

    __tablename__ = "finance_vouchers"
    __table_args__ = (
        UniqueConstraint("entity", "voucher_no", name="uq_fin_voucher_no"),
        Index("ix_fin_voucher_source", "source_type", "source_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    voucher_no: Mapped[str] = mapped_column(String(32), comment="凭证号 记-YYYYMMDD-NNN")
    voucher_date: Mapped[date] = mapped_column(Date)
    entity: Mapped[str] = mapped_column(String(16), default="mainland")
    source_type: Mapped[str] = mapped_column(
        String(24), comment="other_payment_request / payment_request / receipt / manual"
    )
    voucher_kind: Mapped[str] = mapped_column(
        String(16), default="journal", comment="凭证类别 journal/receipt/payment/transfer"
    )
    source_id: Mapped[int | None] = mapped_column(nullable=True)
    source_no: Mapped[str | None] = mapped_column(String(32), nullable=True)
    summary: Mapped[str] = mapped_column(String(255), default="")
    currency: Mapped[str] = mapped_column(String(3), default="CNY")
    total_debit: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"))
    total_credit: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"))
    status: Mapped[str] = mapped_column(String(16), default="posted", comment="draft/posted/void")
    pay_account_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    rcv_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    account_type: Mapped[str | None] = mapped_column(String(24), nullable=True)
    rcv_account: Mapped[str | None] = mapped_column(String(64), nullable=True)
    rcv_remark: Mapped[str | None] = mapped_column(String(255), nullable=True)
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="手工凭证备注/附件号")
    posted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_by: Mapped[int | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class VoucherEntry(Base):
    """凭证明细：一行一个科目，is_fee 标记手续费行。"""

    __tablename__ = "finance_voucher_entries"
    __table_args__ = (Index("ix_fin_voucher_entry_vid", "voucher_id"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    voucher_id: Mapped[int] = mapped_column(ForeignKey("finance_vouchers.id", ondelete="CASCADE"), index=True)
    line_no: Mapped[int] = mapped_column(Integer, default=1)
    direction: Mapped[str] = mapped_column(String(8), comment="debit / credit")
    subject: Mapped[str] = mapped_column(String(128), comment="科目全称")
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    currency: Mapped[str] = mapped_column(String(3), default="CNY")
    exchange_rate: Mapped[Decimal] = mapped_column(Numeric(12, 6), default=Decimal("1"))
    auxiliary: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="辅助核算说明")
    summary: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_fee: Mapped[bool] = mapped_column(Boolean, default=False, comment="是否手续费行")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())



class VoucherEntryAuxiliary(Base):
    """凭证明细行的辅助核算项：由科目上勾选的维度决定，值来自业务档案。"""

    __tablename__ = "finance_voucher_entry_auxiliaries"
    __table_args__ = (
        UniqueConstraint("entry_id", "dimension_code", name="uq_fin_entry_aux_dim"),
        Index("ix_fin_entry_aux_dim_ref", "dimension_code", "ref_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    entry_id: Mapped[int] = mapped_column(
        ForeignKey("finance_voucher_entries.id", ondelete="CASCADE"), index=True
    )
    dimension_code: Mapped[str] = mapped_column(String(32), comment="维度编码")
    ref_id: Mapped[int] = mapped_column(Integer, comment="档案主键ID")
    ref_code: Mapped[str] = mapped_column(String(64), comment="档案编码")
    ref_name: Mapped[str] = mapped_column(String(128), comment="档案名称")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class VoucherAttachment(Base):
    """记账凭证附件：发票/截图/合同等，文件落磁盘，走鉴权下载接口读取。"""

    __tablename__ = "finance_voucher_attachments"
    __table_args__ = (Index("ix_fin_voucher_att_vid", "voucher_id"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    voucher_id: Mapped[int] = mapped_column(
        ForeignKey("finance_vouchers.id", ondelete="CASCADE"), index=True, comment="所属凭证"
    )
    file_name: Mapped[str] = mapped_column(String(255), comment="原始文件名")
    stored_path: Mapped[str] = mapped_column(String(512), comment="磁盘相对路径")
    file_size: Mapped[int] = mapped_column(Integer, default=0, comment="文件字节数")
    content_type: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="MIME 类型")
    uploaded_by: Mapped[int | None] = mapped_column(nullable=True, comment="上传人用户ID")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
