"""店铺关联资源模型：店铺 ↔ 信用卡 / 店铺 ↔ 手机号。

设计说明：
- 信用卡主表 finance_credit_cards、手机号主表 basic_telnum 均保持不变（不关联店铺）。
- 本模块用两张关联表把资源挂到店铺下，支持一卡多店、一店多卡、一号多店、一店多号。
- 紫鸟环境暂不建表，前端仅保留展示样式。
"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class ShopCreditCard(Base):
    """店铺信用卡关联：一行 = 某店铺下的一张信用卡。"""

    __tablename__ = "basic_shop_credit_cards"
    __table_args__ = (
        UniqueConstraint("shop_id", "card_id", name="uq_shop_credit_card"),
        Index("idx_shop_credit_card_shop", "shop_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    shop_id: Mapped[int] = mapped_column(
        ForeignKey("basic_shops.id", ondelete="CASCADE"), nullable=False, index=True, comment="所属店铺"
    )
    card_id: Mapped[int] = mapped_column(
        ForeignKey("finance_credit_cards.id", ondelete="CASCADE"), nullable=False, comment="关联信用卡ID"
    )
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="店铺维度备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class ShopPhone(Base):
    """店铺手机号关联：一行 = 某店铺下的一个云号/手机号。"""

    __tablename__ = "basic_shop_phones"
    __table_args__ = (
        UniqueConstraint("shop_id", "telnum_id", name="uq_shop_phone"),
        Index("idx_shop_phone_shop", "shop_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    shop_id: Mapped[int] = mapped_column(
        ForeignKey("basic_shops.id", ondelete="CASCADE"), nullable=False, index=True, comment="所属店铺"
    )
    telnum_id: Mapped[int] = mapped_column(
        ForeignKey("basic_telnum.id", ondelete="CASCADE"), nullable=False, comment="关联手机号ID"
    )
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="店铺维度备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
