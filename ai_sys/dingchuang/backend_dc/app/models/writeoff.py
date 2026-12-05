"""核销明细与资金流水（独立账）。

- finance_writeoff_detail：请款申请单与来源单据（请款池 / OA 审批 / 记账凭证）的核销流水。
  反核销不物理删除，追加一条 status=冲销 的反向记录，双方金额按有效记录重算。
- finance_cash_flow：统一账户「现金及银行存款」的资金流水，支持登记付款与手工新增收支。
  红冲不物理删除，追加一条 status=红冲 的反向记录。

金额口径：一律为折人民币金额（amount_cny），与请款申请单 amount_cny 对齐。
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, Index, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base

# 来源类型
WRITEOFF_SRC_TYPES: list[str] = ["pool", "oa", "voucher"]
WRITEOFF_SRC_LABELS: dict[str, str] = {
    "pool": "请款池单据",
    "oa": "OA 审批单",
    "voucher": "记账凭证",
}

# 核销来源（区分自动命中与人工指定）
WRITEOFF_SOURCES: list[str] = ["关联自动", "人工指定"]

# 核销状态（有效 / 冲销）
WRITEOFF_STATUSES: list[str] = ["有效", "冲销"]

# 核销状态机（回写到业务单据展示）
WRITEOFF_STATUS_LABELS: dict[str, str] = {
    "none": "未核销",
    "partial": "部分核销",
    "done": "已核销",
}

# 资金流水方向与状态
CASH_FLOW_DIRECTIONS: list[str] = ["in", "out"]
CASH_FLOW_DIRECTION_LABELS: dict[str, str] = {"in": "收入", "out": "支出"}
CASH_FLOW_STATUSES: list[str] = ["有效", "红冲"]
CASH_ACCOUNT_NAME = "现金及银行存款"


class FinanceWriteoffDetail(Base):
    """核销明细流水：一条记录 = 一次核销或一次反核销（反向记录）。"""

    __tablename__ = "finance_writeoff_detail"
    __table_args__ = (
        Index("ix_fwo_req", "req_id"),
        Index("ix_fwo_src", "src_type", "src_id"),
        Index("ix_fwo_reverse", "reversal_of"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    writeoff_no: Mapped[str] = mapped_column(
        String(32), unique=True, index=True, comment="核销明细号 HX-YYYYMMDD-NNNN"
    )
    req_id: Mapped[int] = mapped_column(comment="请款申请单ID")
    req_no: Mapped[str] = mapped_column(String(32), comment="请款申请单号快照")
    src_type: Mapped[str] = mapped_column(
        String(16), index=True, comment="pool / oa / voucher"
    )
    src_id: Mapped[int] = mapped_column(comment="来源单据ID；oa 场景为请款申请单自身ID")
    src_no: Mapped[str] = mapped_column(
        String(64), comment="来源单据号快照；oa 场景为 wecom_sp_no"
    )
    amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), comment="核销金额（折人民币，恒为正）"
    )
    source: Mapped[str] = mapped_column(
        String(16), default="关联自动", comment="关联自动 / 人工指定"
    )
    basis: Mapped[str | None] = mapped_column(
        String(255), nullable=True, comment="核销依据（关联字段说明）"
    )
    status: Mapped[str] = mapped_column(
        String(8), default="有效", index=True, comment="有效 / 冲销"
    )
    reversal_of: Mapped[int | None] = mapped_column(
        nullable=True, comment="反核销时指向被冲销的明细ID"
    )
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_by: Mapped[int | None] = mapped_column(nullable=True, comment="操作人用户ID")
    created_by_name: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="操作人姓名快照")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class FinanceCashFlow(Base):
    """资金流水：统一账户现金及银行存款，登记付款 / 手工新增收支。"""

    __tablename__ = "finance_cash_flow"
    __table_args__ = (
        Index("ix_fcf_req", "req_id"),
        Index("ix_fcf_reverse", "reversal_of"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    flow_no: Mapped[str] = mapped_column(
        String(32), unique=True, index=True, comment="流水号 LS-YYYYMMDD-NNNN"
    )
    direction: Mapped[str] = mapped_column(String(8), index=True, comment="in 收入 / out 支出")
    account: Mapped[str] = mapped_column(
        String(64), default=CASH_ACCOUNT_NAME, comment="账户，统一现金及银行存款"
    )
    req_id: Mapped[int | None] = mapped_column(
        nullable=True, index=True, comment="关联请款申请单ID，手工新增可为空"
    )
    req_no: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="请款申请单号快照")
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), comment="金额（恒为正）")
    summary: Mapped[str] = mapped_column(String(255), comment="摘要")
    trans_date: Mapped[date] = mapped_column(Date, comment="交易日期")
    status: Mapped[str] = mapped_column(
        String(8), default="有效", index=True, comment="有效 / 红冲"
    )
    reversal_of: Mapped[int | None] = mapped_column(nullable=True, comment="红冲时指向被冲销的流水ID")
    source: Mapped[str] = mapped_column(
        String(16), default="登记付款", comment="登记付款 / 手工新增"
    )
    created_by: Mapped[int | None] = mapped_column(nullable=True, comment="操作人用户ID")
    created_by_name: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="操作人姓名快照")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
