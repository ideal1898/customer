"""财务模型：信用卡信息台账（从起源 ERP 完整复刻）。"""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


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
