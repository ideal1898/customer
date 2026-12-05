from datetime import datetime
from decimal import Decimal

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class FinanceFundAccount(Base):
    """资金账号：银行/现金/微信/支付宝等资金账户。

    余额不入库，由「期初余额 + 有效异动明细」实时汇总得出，避免两处记账不一致。
    """

    __tablename__ = "finance_fund_accounts"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    account_name: Mapped[str] = mapped_column(String(64), unique=True, index=True, comment="账户名称")
    account_type: Mapped[str] = mapped_column(
        String(32), default="bank", comment="账户类型，自由填写：bank/cash/wechat/alipay/other..."
    )
    account_no: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="账号/卡号")
    bank_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="开户行")
    owner_entity: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="持有主体名称：个人姓名或公司名称"
    )
    account_nature: Mapped[str] = mapped_column(
        String(16),
        default="company",
        comment="持有主体类型：personal=个人 / company=公司（公司时在 owner_entity 存公司名快照）",
    )
    initial_balance: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), comment="期初余额"
    )
    currency: Mapped[str] = mapped_column(String(3), default="CNY", comment="币种")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否启用")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class PaymentTransaction(Base):
    """收付款异动明细：各付款流程统一写入的资金流水台账。

    设计约定：
    - 只增不改：金额等关键字段不允许 UPDATE，写错走「作废 + 重记」；
    - 幂等：idempotent_key 唯一索引兜底，调用方重复提交不会产生重复流水；
    - biz_type 由调用方自由传入，不做枚举限制，新流程接入零表结构改动；
    - 金额恒为正数，收付方向用 direction 区分。
    """

    __tablename__ = "finance_payment_transactions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    transaction_no: Mapped[str] = mapped_column(
        String(32), unique=True, index=True, comment="异动流水号，系统生成"
    )
    direction: Mapped[int] = mapped_column(comment="方向：1=收款 2=付款")
    biz_type: Mapped[str] = mapped_column(
        String(32), index=True, comment="业务类型，调用方传入，不做枚举限制"
    )
    biz_id: Mapped[int] = mapped_column(comment="来源单据ID（多态关联）")
    biz_no: Mapped[str] = mapped_column(String(64), comment="来源单据编号")
    counterparty: Mapped[str] = mapped_column(
        String(128), default="", comment="交易对方（客户/供应商名）"
    )
    counterparty_id: Mapped[int | None] = mapped_column(nullable=True, comment="交易对方ID")
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), comment="金额，恒为正数")
    currency: Mapped[str] = mapped_column(String(3), default="CNY", comment="币种")
    account_id: Mapped[int | None] = mapped_column(
        ForeignKey("finance_fund_accounts.id"), nullable=True, index=True, comment="资金账号"
    )
    pay_method: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="结算方式，自由填写：转账/现金/票据/线上支付..."
    )
    trans_time: Mapped[datetime] = mapped_column(DateTime, comment="业务发生时间")
    status: Mapped[int] = mapped_column(default=1, comment="1=有效 0=已作废")
    operator_id: Mapped[int] = mapped_column(comment="操作人用户ID")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    idempotent_key: Mapped[str] = mapped_column(
        String(128), unique=True, comment="幂等键，调用方传入或按 biz_type:biz_no:direction 生成"
    )
    extra: Mapped[dict | None] = mapped_column(
        JSON,
        nullable=True,
        comment="扩展字段：各付款流程表单的专属信息，JSON 自由结构",
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class FinanceCreditCard(Base):
    """信用卡信息：与资金账号同风格的手工登记卡片台账。"""

    __tablename__ = "finance_credit_cards"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    card_name: Mapped[str] = mapped_column(String(64), index=True, comment="卡简称，手工填写")
    card_no: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="信用卡卡号")
    bank_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="发卡银行")
    owner_entity: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="持有主体名称：个人姓名或公司名称"
    )
    account_nature: Mapped[str] = mapped_column(
        String(16),
        default="company",
        comment="持有主体类型：personal=个人 / company=公司（公司时在 owner_entity 存公司名快照）",
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否启用")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class FinanceFundAccountType(Base):
    """资金账号类型：账号类型下拉框的手工维护字典（所有人共享）。"""

    __tablename__ = "finance_fund_account_types"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, index=True, comment="类型名称")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否启用")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class FinanceExpenseType(Base):
    """费用类型：费用归类的手工维护字典。"""

    __tablename__ = "finance_expense_types"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, index=True, comment="类型名称")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否启用")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
