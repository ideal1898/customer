from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

# 请款申请单状态机：draft → pending → approved → paid
#                        ↘ rejected         ↘ cancelled
PAYMENT_REQUEST_STATUSES: list[str] = [
    "draft",
    "pending",
    "approved",
    "rejected",
    "paid",
    "cancelled",
]

SETTLE_TYPE_LABELS: dict[str, str] = {
    "normal": "普通付款",
    "deposit": "保证金/押金",
}

SETTLE_WAY_LABELS: dict[str, str] = {
    "refund": "退回",
    "deduct": "抵扣货款",
    "expense": "转费用",
    "other": "其他",
}

STATUS_LABELS: dict[str, str] = {
    "draft": "草稿",
    "pending": "待审批",
    "approved": "已批准",
    "rejected": "已驳回",
    "paid": "已付款",
    "cancelled": "已取消",
}


class PaymentRequest(Base):
    """请款申请单：各部门提交的付款申请，批准后进入「请款池」由出纳统一付款。

    设计约定：
    - 币种默认 CNY；非 CNY 必须填汇率，amount_cny 为折算人民币金额，落库时算好，
      避免列表/汇总时反复换算出现口径不一致；
    - 付款动作同时写一条 finance_payment_transactions（biz_type=payment_request），
      单据状态置 paid 并记录 transaction_id，账与钱一次动作两处留痕；
    - 审批权限一期不按角色/金额分档限制，任何登录用户都可提交与审批。
    """

    __tablename__ = "finance_payment_requests"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    request_no: Mapped[str] = mapped_column(
        String(32), unique=True, index=True, comment="请款申请单号，系统生成"
    )

    # --- 申请人信息（部门/联系电话手工填写，一期不挂组织架构表）---
    applicant_id: Mapped[int] = mapped_column(comment="申请人用户ID")
    applicant_name: Mapped[str] = mapped_column(String(64), default="", comment="申请人姓名")
    department: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="申请部门")
    apply_date: Mapped[date] = mapped_column(Date, comment="申请日期")

    # --- 款项信息 ---
    purpose: Mapped[str] = mapped_column(String(255), comment="用途/事由")
    expense_type_id: Mapped[int | None] = mapped_column(
        ForeignKey("finance_expense_types.id"), nullable=True, index=True, comment="费用类型"
    )
    expense_type_name: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="费用类型名称快照"
    )
    subject_id: Mapped[int | None] = mapped_column(
        ForeignKey("finance_accounting_subjects.id"), nullable=True, index=True, comment="会计科目"
    )
    subject_code: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="科目编码快照")
    subject_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="科目名称快照")
    auxiliary: Mapped[str | None] = mapped_column(Text, nullable=True, comment="辅助核算，JSON 字符串")
    pool_no: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True, comment="来源请款池单号")
    pool_cat: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True, comment="来源请款池类型（决定分录）")
    product_cat: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="产品分类（父级），辅助核算维度")
    entity: Mapped[str] = mapped_column(String(16), default="mainland", comment="付款主体 mainland/hk")
    account_type: Mapped[str] = mapped_column(String(24), default="bank", comment="账号类型")
    rcv_account: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="收款账号")
    rcv_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="收款姓名")
    rcv_bank: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="开户行/渠道")
    rcv_remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="收款备注")
    fee: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), comment="手续费")
    voucher_id: Mapped[int | None] = mapped_column(nullable=True, comment="审批通过后生成的凭证ID")
    is_paid: Mapped[bool] = mapped_column(Boolean, default=False, comment="是否已付款，默认否")

    # --- 金额与币种 ---
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), comment="申请金额（原币）")
    currency: Mapped[str] = mapped_column(String(3), default="CNY", comment="币种，默认 CNY")
    exchange_rate: Mapped[Decimal] = mapped_column(
        Numeric(12, 6), default=Decimal("1"), comment="汇率，CNY 恒为 1"
    )
    amount_cny: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), comment="折算人民币金额 = amount × exchange_rate"
    )

    # --- 收款方 ---
    payee: Mapped[str] = mapped_column(String(128), comment="收款方名称")
    payee_account_no: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="收款账号")
    payee_bank: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="收款开户行")
    expect_pay_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="期望付款日")

    # --- 状态与流程留痕 ---
    status: Mapped[str] = mapped_column(
        String(16), default="draft", index=True, comment="draft/pending/approved/rejected/paid/cancelled"
    )
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="提交时间")
    wf_instance_id: Mapped[int | None] = mapped_column(
        nullable=True, index=True, comment="当前审批流程实例ID，空表示未走流程或已结束"
    )
    current_node_name: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="当前审批节点名称快照，审批中时展示"
    )
    approved_by: Mapped[int | None] = mapped_column(nullable=True, comment="审批人用户ID")
    approved_by_name: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="审批人姓名")
    approved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="审批时间")
    reject_reason: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="驳回原因")

    # --- 付款留痕 ---
    pay_account_id: Mapped[int | None] = mapped_column(
        ForeignKey("finance_fund_accounts.id"), nullable=True, index=True, comment="付款账户"
    )
    pay_account_name: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="付款账户名称快照")
    pay_method: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="结算方式")
    paid_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="付款时间")
    paid_by: Mapped[int | None] = mapped_column(nullable=True, comment="付款操作人用户ID")
    transaction_id: Mapped[int | None] = mapped_column(nullable=True, comment="对应资金流水ID")

    # --- 款项性质与保证金核销 ---
    settle_type: Mapped[str] = mapped_column(
        String(16), default="normal", comment="normal 普通付款 / deposit 保证金押金"
    )
    settled_cny: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), comment="保证金押金累计已核销（折人民币）"
    )

    # --- 企业微信原生审批（请款申请单直连，替代自建工作流）---
    payment_note: Mapped[str | None] = mapped_column(Text, nullable=True, comment="请款说明，必填，推企微审批")
    wecom_sp_no: Mapped[str | None] = mapped_column(
        String(64), nullable=True, index=True, comment="企微审批单号 sp_no"
    )
    wecom_sp_status: Mapped[str | None] = mapped_column(
        String(16), nullable=True, comment="企微审批状态镜像 SpStatus 1/2/3/4..."
    )

    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    attachments: Mapped[list["PaymentRequestAttachment"]] = relationship(
        back_populates="request",
        cascade="all, delete-orphan",
        order_by="PaymentRequestAttachment.id",
        lazy="selectin",
    )

    settlements: Mapped[list["PaymentRequestSettlement"]] = relationship(
        back_populates="request",
        cascade="all, delete-orphan",
        order_by="PaymentRequestSettlement.id",
        lazy="selectin",
    )


class PaymentRequestAttachment(Base):
    """请款申请单附件：发票/合同/报价单等，文件落磁盘，不对外直链，走鉴权下载接口读取。"""

    __tablename__ = "finance_payment_request_attachments"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    request_id: Mapped[int] = mapped_column(
        ForeignKey("finance_payment_requests.id", ondelete="CASCADE"), index=True, comment="所属请款申请单"
    )
    file_name: Mapped[str] = mapped_column(String(255), comment="原始文件名")
    stored_path: Mapped[str] = mapped_column(String(512), comment="磁盘相对路径")
    file_size: Mapped[int] = mapped_column(Integer, default=0, comment="文件字节数")
    content_type: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="MIME 类型")
    uploaded_by: Mapped[int | None] = mapped_column(nullable=True, comment="上传人用户ID")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    request: Mapped[PaymentRequest] = relationship(back_populates="attachments")


class PaymentRequestSettlement(Base):
    """保证金/押金核销记录。

    保证金押金性质的请款付款后形成"我方对外的债权"，后续通过退回、抵扣货款、
    转费用等方式核销；累计核销额不得超过付款金额（折人民币）。
    """

    __tablename__ = "finance_payment_request_settlements"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    request_id: Mapped[int] = mapped_column(
        ForeignKey("finance_payment_requests.id", ondelete="CASCADE"), index=True, comment="所属请款申请单"
    )
    settle_way: Mapped[str] = mapped_column(
        String(16), default="refund", comment="refund 退回 / deduct 抵扣 / expense 转费用 / other 其他"
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), comment="核销金额（原币）")
    amount_cny: Mapped[Decimal] = mapped_column(Numeric(14, 2), comment="核销金额（折人民币）")
    settled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="核销日期")
    ref_no: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="关联单号")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_by: Mapped[int | None] = mapped_column(nullable=True, comment="操作人用户ID")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    request: Mapped[PaymentRequest] = relationship(back_populates="settlements")
